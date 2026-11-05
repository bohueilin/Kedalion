import argparse
import hashlib
import json
import shutil
from pathlib import Path

import pytest

from kedalion import exit_cli

REPO = Path(__file__).resolve().parents[3]
VERIFIER = """import hashlib, sys
from pathlib import Path
root = Path(sys.argv[1])
for line in (root / "SHA256SUMS").read_text().splitlines():
    digest, name = line.split("  ", 1)
    if hashlib.sha256((root / name).read_bytes()).hexdigest() != digest:
        sys.exit(1)
"""


def run(argv):
    parser = argparse.ArgumentParser()
    exit_cli.register(parser.add_subparsers(dest="command", required=True))
    args = parser.parse_args(argv)
    return args.func(args)


@pytest.fixture
def root(tmp_path):
    (tmp_path / "configs" / "gates").mkdir(parents=True)
    shutil.copy(REPO / "configs/gates/week0.yaml", tmp_path / "configs/gates/week0.yaml")
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools" / "verify_bundle.py").write_text(VERIFIER)
    evidence = tmp_path / "evidence-run"
    evidence.mkdir()
    payload = b'{"free_gb":412.5}\n'
    (evidence / "storage.json").write_bytes(payload)
    line = f"{hashlib.sha256(payload).hexdigest()}  storage.json\n"
    (evidence / "SHA256SUMS").write_text(line)
    return tmp_path


def record_args(root, **overrides):
    args = {
        "--criterion": "week0-02-storage-free-space",
        "--threshold": "100",
        "--unit": "GB",
        "--label": "doc-stated design D-18",
        "--measured": "412.5",
        "--comparator": ">=",
        "--run-id": "week0-storage-1",
        "--evidence-dir": str(root / "evidence-run"),
        "--root": str(root),
    }
    args.update(overrides)
    return ["exit", "record", *[item for pair in args.items() for item in pair]]


def test_record_writes_pass(root, capsys):
    assert run(record_args(root)) == 0
    assert capsys.readouterr().out == "PASS exit/week0-02-storage-free-space.json\n"
    data = json.loads((root / "exit/week0-02-storage-free-space.json").read_bytes())
    assert data["verifier_exit_code"] == 0
    assert data["recorded_at_utc"].endswith("Z")


def test_record_marks_tampered_evidence_invalid(root, capsys):
    (root / "evidence-run" / "storage.json").write_bytes(b'{"free_gb":999}\n')
    assert run(record_args(root)) == 0
    assert capsys.readouterr().out.startswith("INVALID_EVIDENCE ")


def test_record_accepts_tbd_measure(root, capsys):
    argv = record_args(
        root, **{"--threshold": "TBD-measure", "--label": "TBD-measure", "--comparator": "record"}
    )
    assert run(argv) == 0
    assert capsys.readouterr().out.startswith("RECORDED ")


def test_seal_then_record_a_manual_measurement(root, capsys):
    photo = root / "scale.jpg"
    photo.write_bytes(b"photo bytes")
    evidence = root / "archive/week0-mass-1"
    assert (
        run(
            [
                "exit",
                "seal",
                "--evidence-dir",
                str(evidence),
                "--value",
                "mass_g=41.2",
                "--value",
                "scale=kitchen scale KS-1",
                "--attach",
                str(photo),
            ]
        )
        == 0
    )
    assert capsys.readouterr().out.startswith(f"sealed {evidence} SHA256SUMS ")
    assert json.loads((evidence / "measurement.json").read_bytes()) == {
        "mass_g": 41.2,
        "scale": "kitchen scale KS-1",
    }
    argv = record_args(
        root,
        **{
            "--criterion": "week0-08-camera-mass",
            "--threshold": "50",
            "--unit": "g",
            "--label": "doc-stated appendix Table 10b",
            "--measured": "41.2",
            "--comparator": "<=",
            "--run-id": "week0-mass-1",
            "--evidence-dir": str(evidence),
        },
    )
    assert run(argv) == 0
    assert capsys.readouterr().out == "PASS exit/week0-08-camera-mass.json\n"


def test_status_and_energize_check(root, capsys):
    assert run(["exit", "status", "--root", str(root)]) == 1
    out = capsys.readouterr().out
    assert "  week0-12-estop-checks MISSING" in out
    assert out.endswith("WEEK0 GATE OPEN\n")
    assert (
        run(["exit", "energize-check", "--supervising-human", "R. Roe", "--root", str(root)]) == 2
    )
    assert "REFUSED week0-12-estop-checks: MISSING" in capsys.readouterr().out


def test_record_into_a_session_directory(root, capsys):
    session = root / "sessions" / "s-1"
    argv = record_args(
        root,
        **{
            "--criterion": "8e-row4-01-deadline-watchdog",
            "--threshold": "0",
            "--unit": "missed reactions",
            "--label": "doc-stated appendix Table 8e row 4",
            "--measured": "0",
            "--comparator": "==",
            "--run-id": "s-1",
            "--supervising-human": "R. Roe",
            "--session-dir": str(session),
        },
    )
    assert run(argv) == 0
    assert capsys.readouterr().out == "PASS exit/8e-row4-01-deadline-watchdog.json\n"
    assert (session / "exit" / "8e-row4-01-deadline-watchdog.json").is_file()
    assert not (root / "exit" / "8e-row4-01-deadline-watchdog.json").exists()
