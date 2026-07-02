"""Static free-threading readiness checks over a built dist/ + project metadata.

These run on any interpreter (no free-threaded build required). They catch the
two genuinely-silent author-side failures: shipping no cp3XXt wheel for an
extension package, and a Free Threading classifier that doesn't match the wheels
actually shipped. The runtime GIL-slot check lives in runtime.py / the pytest
plugin.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

from .metadata import ProjectMeta, resolve_meta
from .wheels import Wheel, collect_wheels, find_sdists

ERROR = "error"
WARNING = "warning"
INFO = "info"


@dataclass
class Finding:
    code: str
    level: str
    message: str
    hint: str = ""

    def to_dict(self) -> dict:
        return {
            "code": self.code,
            "level": self.level,
            "message": self.message,
            "hint": self.hint,
        }


def _has_ext(wheels: List[Wheel]) -> bool:
    return any(w.is_extension for w in wheels)


def run_static_checks(
    project_dir: Path,
    dist_dir: Path,
    meta: Optional[ProjectMeta] = None,
) -> List[Finding]:
    findings: List[Finding] = []
    wheels = collect_wheels(dist_dir)
    sdists = find_sdists(dist_dir)
    if meta is None:
        meta = resolve_meta(project_dir, dist_dir)

    if not wheels and not sdists and meta is None:
        findings.append(
            Finding(
                "FT000",
                ERROR,
                f"Nothing to inspect: no wheels/sdists in {dist_dir} and no "
                "pyproject.toml with a [project] table.",
                "Run this after `python -m build` (or point --dist / --project "
                "at your artifacts).",
            )
        )
        return findings

    ft_wheels = [w for w in wheels if w.is_freethreaded]
    ext_wheels = [w for w in wheels if w.is_extension]
    abi3_wheels = [w for w in wheels if w.is_abi3]
    has_ft_wheel = bool(ft_wheels)
    has_ext = bool(ext_wheels)

    ft_classifier = meta.ft_classifier if meta else None
    ft_level = meta.ft_level if meta else None

    # FT001 — classifier claims free-threading, but no cp3XXt wheel ships for an
    # extension package. Users on a free-threaded build get zero parallelism.
    if ft_classifier and has_ext and not has_ft_wheel:
        findings.append(
            Finding(
                "FT001",
                ERROR,
                f"Declares '{ft_classifier}' but ships no free-threaded "
                "(cp3XXt) wheel for its compiled extension.",
                "Build a cp3XXt wheel (cibuildwheel with CIBW_ENABLE=cpython-"
                "freethreading, or CPython 3.14t + your build backend), or drop "
                "the Free Threading classifier until you ship one.",
            )
        )

    # FT002 — ships a free-threaded wheel but no classifier => FT support is
    # undiscoverable on PyPI; users can't filter for it.
    if has_ft_wheel and not ft_classifier:
        findings.append(
            Finding(
                "FT002",
                WARNING,
                "Ships a free-threaded (cp3XXt) wheel but declares no "
                "'Programming Language :: Python :: Free Threading' classifier.",
                "Add e.g. 'Programming Language :: Python :: Free Threading :: "
                "2 - Beta' to [project].classifiers so PyPI surfaces it.",
            )
        )

    # FT003 — extension package with per-platform CPython wheels but no
    # free-threaded wheel at all: the silent missing-wheel case (users fall back
    # to an sdist build, or get the GIL if they can't build).
    if has_ext and not has_ft_wheel and not ft_classifier:
        findings.append(
            Finding(
                "FT003",
                WARNING,
                "Ships compiled extension wheels but none for free-threaded "
                "Python (cp3XXt). Users on 3.14t fall back to an sdist build or "
                "lose parallelism.",
                "Add a cp3XXt target to your wheel matrix once the extension is "
                "free-threading ready.",
            )
        )

    # FT004 — abi3/limited-API wheels but no FT wheel. The limited C API / stable
    # ABI is NOT supported on the free-threaded build, so abi3 wheels do not
    # cover 3.14t users — a dedicated cp3XXt wheel is required.
    if abi3_wheels and not has_ft_wheel:
        findings.append(
            Finding(
                "FT004",
                WARNING,
                "Ships abi3 (limited-API) wheels but no cp3XXt wheel. The stable "
                "ABI is unsupported on the free-threaded build, so abi3 wheels "
                "do NOT cover 3.14t users.",
                "Build a separate free-threaded wheel; you can keep abi3 for the "
                "GIL build (e.g. py_limited_api=not sysconfig.get_config_var("
                "'Py_GIL_DISABLED')).",
            )
        )

    # FT005 — requires-python excludes the versions that have free-threading
    # while the package advertises FT support.
    if (ft_classifier or has_ft_wheel) and meta and meta.requires_python:
        if _excludes_free_threading(meta.requires_python):
            findings.append(
                Finding(
                    "FT005",
                    WARNING,
                    f"Advertises free-threading but requires-python "
                    f"'{meta.requires_python}' excludes 3.13+/3.14 where the "
                    "free-threaded build exists.",
                    "Widen requires-python to include the interpreter versions "
                    "that ship a free-threaded build.",
                )
            )

    # FT006 — pure-Python package declaring a Free Threading classifier is fine,
    # but flag over-claiming Stable/Resilient with no test signal we can see.
    if ft_classifier and not has_ext and ft_level and ft_level >= 3:
        findings.append(
            Finding(
                "FT006",
                INFO,
                f"Pure-Python package declares '{ft_classifier}'. Pure Python "
                "runs on the free-threaded build without a dedicated wheel; make "
                "sure the Stable/Resilient claim is backed by thread-safety "
                "tests.",
                "Run your suite under 3.14t (pytest-run-parallel is useful) "
                "before claiming level 3 - Stable or higher.",
            )
        )

    return findings


def _excludes_free_threading(requires_python: str) -> bool:
    """True if the requires-python specifier admits NO version >= 3.13."""
    try:
        from packaging.specifiers import SpecifierSet
        from packaging.version import Version

        spec = SpecifierSet(requires_python)
    except Exception:
        return False
    return not any(spec.contains(Version(v), prereleases=True) for v in ("3.13", "3.14", "3.15"))
