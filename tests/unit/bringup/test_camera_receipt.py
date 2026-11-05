"""D-05 receipt acceptance over a fake capture; no camera library or device access."""

import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from kedalion.bringup.config import Week0Config

REPO = Path(__file__).resolve().parents[3]


@pytest.mark.parametrize(
    ("frames", "fourcc", "expected"),
    [(0, "MJPG", 1), (1, "MJPG", 1), (2, "MJPG", 1), (4, "YUYV", 1), (4, "", 0), (4, "MJPG", 0)],
)
def test_acceptance_needs_complete_capture_and_configured_format(
    tmp_path, monkeypatch, capsys, frames, fourcc, expected
):
    camera = Week0Config.from_yaml(REPO / "configs/bringup/week0.yaml").camera
    camera = camera.model_copy(update={"receipt_frames": 4})  # test-only sample count

    class Capture:
        count = 0
        released = False

        def set(self, prop, value):
            return True

        def read(self):
            self.count += 1
            return self.count <= frames, SimpleNamespace(shape=(camera.height, camera.width, 3))

        def get(self, prop):
            return {
                "width": camera.width,
                "height": camera.height,
                "fps": camera.nominal_fps,
                "fourcc": sum(ord(c) << (8 * i) for i, c in enumerate(fourcc)),
            }[prop]

        def release(self):
            self.released = True

    capture = Capture()
    monkeypatch.setitem(
        sys.modules,
        "cv2",
        SimpleNamespace(
            VideoCapture=lambda *args: capture,
            CAP_AVFOUNDATION="fake",
            CAP_PROP_FRAME_WIDTH="width",
            CAP_PROP_FRAME_HEIGHT="height",
            CAP_PROP_FPS="fps",
            CAP_PROP_FOURCC="fourcc",
        ),
    )
    spec = importlib.util.spec_from_file_location(
        "receipt_under_test", REPO / "src/kedalion/hardware/camera_receipt.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(
        module,
        "Week0Config",
        SimpleNamespace(from_yaml=lambda path: SimpleNamespace(camera=camera)),
    )
    stamps = iter(i * 33_333_333 for i in range(camera.receipt_frames))
    monkeypatch.setattr(module, "time", SimpleNamespace(perf_counter_ns=lambda: next(stamps)))
    recorded = []

    def record(root, evidence, **fields):
        recorded.append(fields)
        return SimpleNamespace(outcome="PASS"), root / "exit" / "camera.json"

    monkeypatch.setattr(module, "record_measurement", record)
    assert (
        module.main(
            [
                "--index",
                "0",
                "--evidence-dir",
                str(tmp_path / "evidence"),
                "--run-id",
                "camera-test",
                "--root",
                str(tmp_path),
            ]
        )
        == expected
    )
    assert capture.released
    assert len(recorded) == (1 if expected == 0 else 0)
    if expected == 0:
        receipt = json.loads((tmp_path / "evidence/camera_receipt.json").read_text())
        assert receipt["negotiated"]["fourcc_reported"] is bool(fourcc)
        assert receipt["negotiated"]["fourcc"] == (fourcc or None)
        if not fourcc:
            assert (
                "OpenCV/AVFoundation cannot report the negotiated format" in capsys.readouterr().out
            )
