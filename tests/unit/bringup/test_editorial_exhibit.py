"""The portable editorial edition can be rebuilt outside the checkout."""

import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def test_portable_edition(tmp_path):
    outputs = []
    for name in ("first", "again"):
        directory = tmp_path / name
        subprocess.run(
            [
                sys.executable,
                str(ROOT / "tools/build_website_prototype.py"),
                "--exhibit-dir",
                str(directory),
            ],
            check=True,
        )
        outputs.append(
            {
                p.relative_to(directory): hashlib.sha256(p.read_bytes()).digest()
                for p in directory.rglob("*")
                if p.is_file()
            }
        )
    assert outputs[0] == outputs[1]
    for route in ("index", "rig", "how", "findings", "corrections", "roadmap", "trust", "inspect"):
        assert Path(route + ".html") in outputs[0]
    assert (tmp_path / "first/roadmap.html").read_text().count('class="owner-step"') == 44
