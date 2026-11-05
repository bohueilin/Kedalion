import json

import pytest

from kedalion.cli import main
from kedalion.evidence.bundle import write_manifest, write_sha256sums


def _sealed(root):
    root.mkdir()
    (root / "env.json").write_bytes(b'{"os":"test"}\n')
    write_manifest(root)
    write_sha256sums(root)
    return root


def test_consistent_bundle_exits_0(tmp_path, capsys):
    bundle = _sealed(tmp_path / "run-0001")
    assert main(["verify", str(bundle)]) == 0
    assert json.loads(capsys.readouterr().out) == {
        "bundle": "run-0001",
        "evidence_integrity": "INTERNALLY_CONSISTENT",
        "mismatches": [],
    }


def test_tampered_bundle_exits_1_and_names_the_file(tmp_path, capsys):
    bundle = _sealed(tmp_path / "run-0002")
    (bundle / "env.json").write_bytes(b"{}\n")
    assert main(["verify", str(bundle)]) == 1
    report = json.loads(capsys.readouterr().out)
    assert report["evidence_integrity"] == "INVALID_EVIDENCE"
    assert report["mismatches"] == ["changed:env.json"]


def test_missing_argument_is_a_usage_error(capsys):
    with pytest.raises(SystemExit) as exit_info:
        main(["verify"])
    assert exit_info.value.code == 2
    assert "bundle_dir" in capsys.readouterr().err
