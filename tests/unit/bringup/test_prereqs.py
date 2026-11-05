import shutil
from pathlib import Path

from kedalion.lerobot_adapters import prereqs

REPO = Path(__file__).resolve().parents[3]


def test_failed_prerequisite_is_recorded_as_fail(tmp_path, monkeypatch, capsys):
    (tmp_path / "tools").mkdir()
    shutil.copy(REPO / "tools/verify_bundle.py", tmp_path / "tools/verify_bundle.py")
    monkeypatch.setattr(
        prereqs,
        "probe",
        lambda index: {
            "ffmpeg_on_path": True,
            "torch_mps_available": True,
            "camera_tcc_granted": False,
            "pynput_accessibility_trusted": True,
        },
    )
    argv = [
        "--camera-index",
        "0",
        "--evidence-dir",
        str(tmp_path / "a/p1"),
        "--run-id",
        "week0-prereqs-1",
        "--root",
        str(tmp_path),
    ]
    assert prereqs.main(argv) == 1
    out = capsys.readouterr().out
    assert "['camera_tcc_granted']" in out
    assert "FAIL exit/week0-05-macos-prereqs.json" in out
