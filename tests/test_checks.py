import zipfile
from pathlib import Path

from ft_readiness.checks import run_static_checks
from ft_readiness.metadata import ProjectMeta, from_wheel
from ft_readiness.wheels import parse_wheel_filename


def touch_whl(dist: Path, name: str) -> Path:
    p = dist / name
    p.write_bytes(b"")  # filename-only parsing; content not needed
    return p


def make_meta(classifiers=None, requires_python=None) -> ProjectMeta:
    return ProjectMeta(
        source="test",
        classifiers=classifiers or [],
        requires_python=requires_python,
    )


def codes(findings):
    return {f.code for f in findings}


# ---- wheel parsing ----

def test_parse_freethreaded_wheel():
    w = parse_wheel_filename("pkg-1.0-cp314-cp314t-manylinux_2_17_x86_64.whl")
    assert w is not None
    assert w.is_freethreaded
    assert w.is_extension
    assert not w.is_abi3
    assert not w.is_pure_python


def test_parse_regular_ext_wheel():
    w = parse_wheel_filename("pkg-1.0-cp313-cp313-win_amd64.whl")
    assert not w.is_freethreaded
    assert w.is_extension


def test_parse_abi3_wheel():
    w = parse_wheel_filename("pkg-1.0-cp39-abi3-macosx_11_0_arm64.whl")
    assert w.is_abi3
    assert not w.is_freethreaded


def test_parse_pure_python_wheel():
    w = parse_wheel_filename("pkg-1.0-py3-none-any.whl")
    assert w.is_pure_python
    assert not w.is_extension


def test_parse_with_build_tag():
    w = parse_wheel_filename("pkg-1.0-1-cp314-cp314t-linux_x86_64.whl")
    assert w.name == "pkg"
    assert w.version == "1.0"
    assert w.is_freethreaded


# ---- static checks ----

def test_ft001_classifier_but_no_ft_wheel(tmp_path):
    dist = tmp_path / "dist"; dist.mkdir()
    touch_whl(dist, "pkg-1.0-cp313-cp313-manylinux_2_17_x86_64.whl")
    meta = make_meta(["Programming Language :: Python :: Free Threading :: 2 - Beta"])
    f = run_static_checks(tmp_path, dist, meta)
    assert "FT001" in codes(f)


def test_ft001_not_fired_for_pure_python(tmp_path):
    dist = tmp_path / "dist"; dist.mkdir()
    touch_whl(dist, "pkg-1.0-py3-none-any.whl")
    meta = make_meta(["Programming Language :: Python :: Free Threading :: 2 - Beta"])
    f = run_static_checks(tmp_path, dist, meta)
    assert "FT001" not in codes(f)


def test_ft002_ft_wheel_but_no_classifier(tmp_path):
    dist = tmp_path / "dist"; dist.mkdir()
    touch_whl(dist, "pkg-1.0-cp314-cp314t-manylinux_2_17_x86_64.whl")
    f = run_static_checks(tmp_path, dist, make_meta([]))
    assert "FT002" in codes(f)


def test_ft003_ext_no_ft_no_classifier(tmp_path):
    dist = tmp_path / "dist"; dist.mkdir()
    touch_whl(dist, "pkg-1.0-cp313-cp313-manylinux_2_17_x86_64.whl")
    f = run_static_checks(tmp_path, dist, make_meta([]))
    assert "FT003" in codes(f)


def test_ft004_abi3_only(tmp_path):
    dist = tmp_path / "dist"; dist.mkdir()
    touch_whl(dist, "pkg-1.0-cp39-abi3-manylinux_2_17_x86_64.whl")
    f = run_static_checks(tmp_path, dist, make_meta([]))
    assert "FT004" in codes(f)


def test_ft005_requires_python_excludes_ft(tmp_path):
    dist = tmp_path / "dist"; dist.mkdir()
    touch_whl(dist, "pkg-1.0-cp314-cp314t-manylinux_2_17_x86_64.whl")
    meta = make_meta(
        ["Programming Language :: Python :: Free Threading :: 2 - Beta"],
        requires_python=">=3.9,<3.13",
    )
    f = run_static_checks(tmp_path, dist, meta)
    assert "FT005" in codes(f)


def test_clean_ft_package_has_no_errors(tmp_path):
    dist = tmp_path / "dist"; dist.mkdir()
    touch_whl(dist, "pkg-1.0-cp314-cp314t-manylinux_2_17_x86_64.whl")
    touch_whl(dist, "pkg-1.0-cp313-cp313-manylinux_2_17_x86_64.whl")
    meta = make_meta(
        ["Programming Language :: Python :: Free Threading :: 2 - Beta"],
        requires_python=">=3.9",
    )
    f = run_static_checks(tmp_path, dist, meta)
    assert not [x for x in f if x.level == "error"]


def test_ft000_nothing_to_inspect(tmp_path):
    dist = tmp_path / "dist"
    f = run_static_checks(tmp_path, dist, None)
    assert "FT000" in codes(f)


def test_ft006_pure_python_stable(tmp_path):
    dist = tmp_path / "dist"; dist.mkdir()
    touch_whl(dist, "pkg-1.0-py3-none-any.whl")
    meta = make_meta(
        ["Programming Language :: Python :: Free Threading :: 3 - Stable"],
        requires_python=">=3.9",
    )
    f = run_static_checks(tmp_path, dist, meta)
    assert "FT006" in codes(f)


# ---- metadata from a real wheel zip ----

def test_from_wheel_reads_classifiers(tmp_path):
    whl = tmp_path / "pkg-1.0-cp314-cp314t-linux_x86_64.whl"
    with zipfile.ZipFile(whl, "w") as zf:
        zf.writestr(
            "pkg-1.0.dist-info/METADATA",
            "Metadata-Version: 2.1\nName: pkg\nVersion: 1.0\n"
            "Requires-Python: >=3.9\n"
            "Classifier: Programming Language :: Python :: Free Threading :: 2 - Beta\n",
        )
    meta = from_wheel(whl)
    assert meta is not None
    assert meta.ft_level == 2
    assert meta.requires_python == ">=3.9"
