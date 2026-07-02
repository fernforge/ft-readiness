"""The runtime GIL check only does real work on a free-threaded build. On a
normal build we assert it degrades to 'skipped' cleanly."""

from ft_readiness.runtime import check_import, check_imports, is_free_threaded


def test_skipped_on_gil_build():
    # This test suite runs on a GIL build in CI; check_import must skip, not error.
    if is_free_threaded():
        r = check_import("json")  # stdlib, declares no-GIL support
        assert r.status in ("ok", "gil_reenabled")
    else:
        r = check_import("json")
        assert r.status == "skipped"
        assert r.ok


def test_check_imports_batch():
    results = check_imports(["json", "os"])
    assert len(results) == 2
    assert all(r.module in ("json", "os") for r in results)
