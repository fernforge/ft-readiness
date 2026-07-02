"""Command-line entry point for ft-readiness."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List

from . import __version__
from .checks import ERROR, INFO, WARNING, Finding, run_static_checks
from .metadata import resolve_meta
from .runtime import check_imports, is_free_threaded

_LEVEL_ORDER = {ERROR: 0, WARNING: 1, INFO: 2}


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="ft-readiness",
        description="Pre-publish free-threading readiness gate for Python "
        "packages (catch a re-enabled GIL, a missing cp314t wheel, and a stale "
        "Free Threading classifier before you publish).",
    )
    p.add_argument("project", nargs="?", default=".",
                   help="project directory (default: current dir)")
    p.add_argument("--dist", default=None,
                   help="dist directory with built wheels/sdists (default: "
                        "<project>/dist)")
    p.add_argument("--import", dest="modules", action="append", default=[],
                   metavar="MODULE",
                   help="runtime check: import MODULE on a free-threaded build "
                        "and fail if it re-enables the GIL (repeatable, or "
                        "comma-separated)")
    p.add_argument("--strict", action="store_true",
                   help="treat warnings as failures (exit 1)")
    p.add_argument("--format", choices=("text", "json"), default="text",
                   help="output format (default: text)")
    p.add_argument("--version", action="version",
                   version=f"ft-readiness {__version__}")
    return p


def _split_modules(items: List[str]) -> List[str]:
    out: List[str] = []
    for it in items:
        out.extend(m.strip() for m in it.split(",") if m.strip())
    return out


def main(argv: List[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    project_dir = Path(args.project).resolve()
    dist_dir = Path(args.dist).resolve() if args.dist else project_dir / "dist"

    meta = resolve_meta(project_dir, dist_dir)
    findings: List[Finding] = run_static_checks(project_dir, dist_dir, meta)

    modules = _split_modules(args.modules)
    runtime_results = check_imports(modules) if modules else []
    for r in runtime_results:
        if r.status == "gil_reenabled":
            findings.append(Finding(
                "FT010", ERROR,
                f"Importing '{r.module}' re-enabled the GIL: {r.detail}",
                "Add the Py_mod_gil = Py_MOD_GIL_NOT_USED slot (multi-phase "
                "init) or call PyUnstable_Module_SetGIL(m, Py_MOD_GIL_NOT_USED) "
                "(single-phase) in the C extension, then rebuild.",
            ))
        elif r.status == "import_error":
            findings.append(Finding(
                "FT011", WARNING,
                f"Could not import '{r.module}' for the runtime GIL check: "
                f"{r.detail}",
            ))

    findings.sort(key=lambda f: (_LEVEL_ORDER.get(f.level, 9), f.code))

    if args.format == "json":
        payload = {
            "version": __version__,
            "project": str(project_dir),
            "dist": str(dist_dir),
            "meta_source": meta.source if meta else None,
            "free_threaded_interpreter": is_free_threaded(),
            "runtime_checks": [
                {"module": r.module, "status": r.status, "detail": r.detail}
                for r in runtime_results
            ],
            "findings": [f.to_dict() for f in findings],
        }
        print(json.dumps(payload, indent=2))
    else:
        _print_text(findings, runtime_results, modules)

    errors = [f for f in findings if f.level == ERROR]
    warnings_ = [f for f in findings if f.level == WARNING]
    if errors or (args.strict and warnings_):
        return 1
    return 0


def _print_text(findings, runtime_results, modules) -> None:
    icon = {ERROR: "✗", WARNING: "!", INFO: "·"}
    if not findings:
        print("ft-readiness: no issues found.")
    for f in findings:
        print(f"{icon.get(f.level, '?')} {f.code} [{f.level}] {f.message}")
        if f.hint:
            print(f"    → {f.hint}")
    if modules and not is_free_threaded():
        print()
        print("note: runtime --import checks were SKIPPED — this interpreter is "
              "not a free-threaded build.")
        print("      run under python3.14t (or CIBW/tox with a t-ABI env) to "
              "exercise them.")
    n_err = sum(1 for f in findings if f.level == ERROR)
    n_warn = sum(1 for f in findings if f.level == WARNING)
    print()
    print(f"ft-readiness {__version__}: {n_err} error(s), {n_warn} warning(s).")


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
