"""pytest plugin: assert your extension modules keep the GIL disabled on a
free-threaded build.

Usage (in CI, ideally on a 3.14t interpreter)::

    pytest --ft-import mypkg._core --ft-import mypkg._fast

Each module is imported in a fresh subprocess; a module that re-enables the GIL
fails. On a non-free-threaded interpreter every check is skipped, so the same
command is safe to run across your whole CI matrix.
"""

from __future__ import annotations

import pytest

from .runtime import check_import, is_free_threaded


def pytest_addoption(parser):
    group = parser.getgroup("ft-readiness")
    group.addoption(
        "--ft-import",
        action="append",
        dest="ft_import",
        default=[],
        metavar="MODULE",
        help="import MODULE on a free-threaded build and fail if it re-enables "
             "the GIL (repeatable, or comma-separated)",
    )


def _requested_modules(config):
    mods = []
    for it in config.getoption("ft_import") or []:
        mods.extend(m.strip() for m in it.split(",") if m.strip())
    return mods


class FTImportItem(pytest.Item):
    def __init__(self, *, module, **kwargs):
        super().__init__(**kwargs)
        self.module = module

    def runtest(self):
        if not is_free_threaded():
            pytest.skip("interpreter is not a free-threaded build")
        result = check_import(self.module)
        if result.status == "gil_reenabled":
            raise FTGilReenabled(self.module, result.detail)
        if result.status == "import_error":
            raise AssertionError(
                f"could not import {self.module!r} for the GIL check: "
                f"{result.detail}"
            )

    def repr_failure(self, excinfo):
        if isinstance(excinfo.value, FTGilReenabled):
            return str(excinfo.value)
        return super().repr_failure(excinfo)

    def reportinfo(self):
        return self.path, 0, f"ft-gil import check: {self.module}"


class FTGilReenabled(Exception):
    def __init__(self, module, detail):
        self.module = module
        self.detail = detail
        super().__init__(
            f"Importing {module!r} re-enabled the GIL on a free-threaded build: "
            f"{detail}\n"
            "Add Py_mod_gil = Py_MOD_GIL_NOT_USED (multi-phase init) or call "
            "PyUnstable_Module_SetGIL(m, Py_MOD_GIL_NOT_USED) (single-phase) in "
            "the C extension, then rebuild."
        )


def pytest_collection_modifyitems(session, config, items):
    modules = _requested_modules(config)
    for module in modules:
        items.append(
            FTImportItem.from_parent(
                session, name=f"ft-gil::{module}", module=module
            )
        )
