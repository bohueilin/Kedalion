"""Capture a study's small YAML inputs once and pass their exact bytes to existing loaders."""

from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from kedalion.evidence.canonical import sha256_hex
from kedalion.sim.model import file_sha256


@contextmanager
def config_snapshot(root: Path, paths):
    """Yield a private config tree and portable input digests, including across paired runs."""
    with TemporaryDirectory(prefix="sim-inputs-") as folder:
        snapshot = Path(folder)
        digests = {}
        for name in paths:
            payload = (root / name).read_bytes()
            target = snapshot / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(payload)
            digests[name] = sha256_hex(payload)
        yield snapshot, digests
        for name, expected in digests.items():
            if file_sha256(root / name) != expected:
                raise ValueError(f"{name} changed during measurement")
