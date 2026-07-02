"""Runtime check: import a module on a free-threaded interpreter and verify it
did NOT force the GIL back on.

An extension that omits the ``Py_mod_gil = Py_MOD_GIL_NOT_USED`` slot (or the
``PyUnstable_Module_SetGIL`` call for single-phase init) makes CPython
re-enable the GIL at import and print a warning. Every free-threaded user then
silently loses parallelism. This can only be observed at runtime, on a
free-threaded build, so it is separate from the static wheel/classifier checks.

Each module is imported in a fresh subprocess so the GIL-state transition is
attributable to that one module (the GIL, once re-enabled, stays on for the
process).
"""

from __future__ import annotations

import json
import subprocess
import sys
import sysconfig
from dataclasses import dataclass
from typing import List, Optional


def is_free_threaded(executable: Optional[str] = None) -> bool:
    """Whether the given interpreter (default: current) is a free-threaded build."""
    if executable is None or executable == sys.executable:
        return bool(sysconfig.get_config_var("Py_GIL_DISABLED"))
    try:
        out = subprocess.run(
            [executable, "-c", "import sysconfig,sys;"
             "sys.stdout.write('1' if sysconfig.get_config_var('Py_GIL_DISABLED') else '0')"],
            capture_output=True, text=True, timeout=30,
        )
        return out.stdout.strip() == "1"
    except (OSError, subprocess.SubprocessError):
        return False


@dataclass
class ImportResult:
    module: str
    status: str  # "ok" | "gil_reenabled" | "import_error" | "skipped"
    detail: str = ""

    @property
    def ok(self) -> bool:
        return self.status in ("ok", "skipped")


# Runs inside the target interpreter. Prints one JSON line.
_PROBE = r"""
import json, sys, warnings, importlib
mod = sys.argv[1]
before = sys._is_gil_enabled()
caught = []
try:
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        importlib.import_module(mod)
        caught = [str(x.message) for x in w]
except BaseException as e:
    print(json.dumps({"status": "import_error", "detail": f"{type(e).__name__}: {e}"}))
    sys.exit(0)
after = sys._is_gil_enabled()
gil_msg = next((m for m in caught if "GIL" in m or "global interpreter lock" in m), "")
if (after and not before) or gil_msg:
    print(json.dumps({"status": "gil_reenabled",
                      "detail": gil_msg or "GIL was enabled during import"}))
else:
    print(json.dumps({"status": "ok", "detail": ""}))
"""


def check_import(module: str, executable: Optional[str] = None,
                 timeout: float = 60.0) -> ImportResult:
    exe = executable or sys.executable
    if not is_free_threaded(exe):
        return ImportResult(module, "skipped",
                            "interpreter is not a free-threaded build")
    try:
        proc = subprocess.run(
            [exe, "-c", _PROBE, module],
            capture_output=True, text=True, timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return ImportResult(module, "import_error", "import timed out")
    line = (proc.stdout or "").strip().splitlines()
    if not line:
        return ImportResult(module, "import_error",
                            (proc.stderr or "no output from probe").strip()[:500])
    try:
        data = json.loads(line[-1])
    except json.JSONDecodeError:
        return ImportResult(module, "import_error", line[-1][:500])
    return ImportResult(module, data.get("status", "import_error"),
                        data.get("detail", ""))


def check_imports(modules: List[str], executable: Optional[str] = None,
                  timeout: float = 60.0) -> List[ImportResult]:
    return [check_import(m, executable, timeout) for m in modules]
