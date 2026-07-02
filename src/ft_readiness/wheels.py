"""Parse wheel/sdist filenames in a dist directory and classify their tags.

A wheel filename is:
    {name}-{version}(-{build})?-{pytag}-{abitag}-{plattag}.whl
where each tag field may be a compressed set joined by '.'.
See https://packaging.python.org/en/latest/specifications/binary-distribution-format/
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Set

# A free-threaded CPython ABI tag looks like cp314t, cp315t, ...
_FT_ABI_RE = re.compile(r"^cp\d{2,}t$")
# A versioned CPython ABI tag (non-FT) looks like cp313, cp314, cp39, ...
_CP_ABI_RE = re.compile(r"^cp\d{2,}$")


@dataclass
class Wheel:
    filename: str
    name: str
    version: str
    pytags: Set[str] = field(default_factory=set)
    abitags: Set[str] = field(default_factory=set)
    plattags: Set[str] = field(default_factory=set)

    @property
    def is_freethreaded(self) -> bool:
        return any(_FT_ABI_RE.match(t) for t in self.abitags) or any(
            _FT_ABI_RE.match(t) for t in self.pytags
        )

    @property
    def is_abi3(self) -> bool:
        return "abi3" in self.abitags

    @property
    def is_pure_python(self) -> bool:
        # abi 'none' + platform 'any' => no compiled extension in this wheel
        return self.abitags == {"none"} and self.plattags == {"any"}

    @property
    def is_extension(self) -> bool:
        # Ships a compiled extension: has a real platform tag (not 'any')
        return self.plattags != {"any"} and "any" not in self.plattags

    @property
    def cpython_versions(self) -> Set[str]:
        """Extract the numeric CPython versions this wheel's tags name (e.g. {'314'})."""
        out: Set[str] = set()
        for t in list(self.abitags) + list(self.pytags):
            m = re.match(r"^cp(\d{2,})t?$", t)
            if m:
                out.add(m.group(1))
        return out


def parse_wheel_filename(filename: str) -> Wheel | None:
    stem = filename[:-4] if filename.endswith(".whl") else filename
    parts = stem.split("-")
    if len(parts) < 5:
        return None
    # last three fields are the tag triple; name is parts[0], version parts[1],
    # anything between version and the tag triple is the optional build tag.
    plat = parts[-1]
    abi = parts[-2]
    py = parts[-3]
    name = parts[0]
    version = parts[1]
    return Wheel(
        filename=filename,
        name=name,
        version=version,
        pytags=set(py.split(".")),
        abitags=set(abi.split(".")),
        plattags=set(plat.split(".")),
    )


def collect_wheels(dist_dir: Path) -> List[Wheel]:
    wheels: List[Wheel] = []
    if not dist_dir.is_dir():
        return wheels
    for p in sorted(dist_dir.glob("*.whl")):
        w = parse_wheel_filename(p.name)
        if w is not None:
            wheels.append(w)
    return wheels


def find_sdists(dist_dir: Path) -> List[str]:
    if not dist_dir.is_dir():
        return []
    return sorted(p.name for p in dist_dir.glob("*.tar.gz"))
