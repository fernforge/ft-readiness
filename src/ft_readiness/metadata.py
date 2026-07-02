"""Read project classifiers + requires-python from pyproject.toml, a wheel's
METADATA, or an sdist's PKG-INFO.
"""

from __future__ import annotations

import email
import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

try:  # 3.11+
    import tomllib as _toml
except ModuleNotFoundError:  # pragma: no cover - exercised on <3.11
    try:
        import tomli as _toml  # type: ignore
    except ModuleNotFoundError:  # pragma: no cover
        _toml = None  # type: ignore

_FT_CLASSIFIER_RE = re.compile(
    r"^Programming Language :: Python :: Free Threading :: (\d)\s*-\s*(.+)$"
)


@dataclass
class ProjectMeta:
    source: str
    classifiers: List[str] = field(default_factory=list)
    requires_python: Optional[str] = None

    @property
    def ft_classifier(self) -> Optional[str]:
        for c in self.classifiers:
            if _FT_CLASSIFIER_RE.match(c.strip()):
                return c.strip()
        return None

    @property
    def ft_level(self) -> Optional[int]:
        c = self.ft_classifier
        if not c:
            return None
        m = _FT_CLASSIFIER_RE.match(c)
        return int(m.group(1)) if m else None


def from_pyproject(path: Path) -> Optional[ProjectMeta]:
    if not path.is_file() or _toml is None:
        return None
    with path.open("rb") as fh:
        data = _toml.load(fh)
    project = data.get("project")
    if not isinstance(project, dict):
        return None
    return ProjectMeta(
        source=str(path),
        classifiers=list(project.get("classifiers", []) or []),
        requires_python=project.get("requires-python"),
    )


def _from_metadata_text(text: str, source: str) -> ProjectMeta:
    msg = email.message_from_string(text)
    return ProjectMeta(
        source=source,
        classifiers=[v for v in msg.get_all("Classifier", []) or []],
        requires_python=msg.get("Requires-Python"),
    )


def from_wheel(path: Path) -> Optional[ProjectMeta]:
    try:
        with zipfile.ZipFile(path) as zf:
            names = [n for n in zf.namelist() if n.endswith(".dist-info/METADATA")]
            if not names:
                return None
            text = zf.read(names[0]).decode("utf-8", "replace")
    except (zipfile.BadZipFile, OSError):
        return None
    return _from_metadata_text(text, str(path))


def resolve_meta(project_dir: Path, dist_dir: Path) -> Optional[ProjectMeta]:
    """Prefer pyproject.toml (the source of truth an author edits), then fall
    back to a built wheel's METADATA."""
    pp = from_pyproject(project_dir / "pyproject.toml")
    if pp is not None:
        return pp
    if dist_dir.is_dir():
        for whl in sorted(dist_dir.glob("*.whl")):
            m = from_wheel(whl)
            if m is not None:
                return m
    return None
