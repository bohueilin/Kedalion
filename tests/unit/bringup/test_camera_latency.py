"""Task 7.51 observations are decoded frames, not assumed camera timestamps."""

import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from kedalion.evidence.bundle import verify_bundle
from kedalion.evidence.canonical import canonical_json_line, sha256_hex

ROOT = Path(__file__).resolve().parents[3]


def camera_setup():
    return {
        "usb_serial": "serial-fixture",
        "model": "fixture-camera",
        "firmware": "fixture-v1",
        "driver": "OpenCV AVFoundation fixture",
        "render_delay_ms": 10.0,
        "render_delay_evidence_sha256": "a" * 64,
    }


def make_work(root, names=("left", "right")):
    work = root / "work"
    work.mkdir()
    cameras = {}
    for name in names:
        rows = []
        for i in range(120):
            frame = f"{name}-{i:06d}.png"
            (work / frame).write_bytes(f"planted image {i}".encode())
            rows.append(
                dict(
                    frame=frame,
                    frame_sha256=sha256_hex((work / frame).read_bytes()),
                    t_qr_ns=i * 1000000000,
                    t_receive_ns=i * 1000000000 + 110000000 + (i % 2) * 2000000,
                )
            )
        cameras[name] = dict(identity=camera_setup(), observations=rows)
    payload = dict(
        schema_version=1,
        captured_at_utc="2026-11-05T12:00:00Z",
        required_cameras=list(names),
        cameras=cameras,
    )
    (work / "capture.json").write_bytes(canonical_json_line(payload))
    return work, payload


def test_latency_rederives_render_corrected_mean_sd_and_seals(tmp_path):
    from kedalion.bringup.camera_latency import measure

    for rel in ("tools/verify_bundle.py", "configs/bringup/camera_latency.yaml"):
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, path)
    work, _ = make_work(tmp_path)
    record, _, report = measure(tmp_path, work, tmp_path / "evidence", "sync-1")
    assert record.outcome == "RECORDED"
    assert report["sd_method"] == "population"
    for data in report["cameras"].values():
        assert data["frames"] == 120
        assert data["mean_ms"] == 101.0
        assert data["sd_ms"] == 1.0
    assert verify_bundle(tmp_path / "evidence") == []
    assert (tmp_path / "evidence/left-000000.png").is_file()


@pytest.mark.parametrize("change", ["short", "unmeasured", "identity", "negative", "tampered"])
def test_latency_refuses_missing_or_invalid_observations(tmp_path, change):
    from kedalion.bringup.camera_latency import report

    work, capture = make_work(tmp_path)
    item = capture["cameras"]["left"]
    if change == "short":
        item["observations"].pop()
    elif change == "unmeasured":
        item["identity"]["render_delay_ms"] = "TBD-measure"
    elif change == "identity":
        del item["identity"]["usb_serial"]
    elif change == "negative":
        item["observations"][0]["t_receive_ns"] = 0
    else:
        (work / item["observations"][0]["frame"]).write_bytes(b"changed")
    with pytest.raises(ValueError):
        report(work, capture, 120)


def test_opencv_decode_uses_encoded_host_time_and_receive_time():
    from kedalion.lerobot_adapters.camera_latency import decode_frame

    frame = object()
    received = 1210000000
    detector = SimpleNamespace(detectAndDecode=lambda image: ("1.100000000", object(), None))
    assert decode_frame(detector, frame, received) == {
        "t_qr_ns": 1100000000,
        "t_receive_ns": received,
    }
    detector.detectAndDecode = lambda image: ("", None, None)
    assert decode_frame(detector, frame, received) is None
    detector.detectAndDecode = lambda image: ("nan", object(), None)
    with pytest.raises(ValueError):
        decode_frame(detector, frame, received)


def test_partial_capture_cannot_report_all_cameras(tmp_path):
    from kedalion.bringup.camera_latency import report

    work, capture = make_work(tmp_path)
    del capture["cameras"]["right"]
    with pytest.raises(ValueError, match="configured"):
        report(work, capture, 120)


@pytest.mark.parametrize("fail", [False, True])
def test_camera_capture_retains_images_and_closes_devices(tmp_path, fail):
    import itertools

    import yaml

    from kedalion.bringup.camera_latency import report
    from kedalion.lerobot_adapters.camera_latency import capture

    rig = yaml.safe_load((ROOT / "configs/robots/rig.yaml").read_bytes())
    names = [c["name"] for c in rig["cameras"]]
    for i, camera in enumerate(rig["cameras"]):
        camera["index_or_path"] = i
    for relative, content in [
        ("configs/robots/rig.yaml", yaml.safe_dump(rig)),
        (
            "configs/bringup/camera_latency.yaml",
            (ROOT / "configs/bringup/camera_latency.yaml").read_text(),
        ),
    ]:
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    setup = tmp_path / "setup.json"
    setup.write_text(json.dumps({name: camera_setup() for name in names}))
    devices, display = [], []

    class Device:
        def __init__(self, index, backend):
            self.index, self.closed, self.reads = index, False, 0
            devices.append(self)

        def isOpened(self):
            return True

        def set(self, *args):
            return True

        def read(self):
            self.reads += 1
            return (not fail, display[-1])

        def release(self):
            self.closed = True

    def image_write(path, image):
        Path(path).write_bytes(image.encode())
        return True

    cv = SimpleNamespace(
        VideoCapture=Device,
        CAP_AVFOUNDATION=1,
        CAP_PROP_FRAME_WIDTH=2,
        CAP_PROP_FRAME_HEIGHT=3,
        CAP_PROP_FPS=4,
        CAP_PROP_FOURCC=5,
        INTER_NEAREST=0,
        VideoWriter_fourcc=lambda *chars: 0,
        QRCodeDetector=lambda: SimpleNamespace(
            detectAndDecode=lambda image: (image, object(), None)
        ),
        QRCodeEncoder_create=lambda: SimpleNamespace(encode=lambda value: value),
        resize=lambda image, *args, **kw: image,
        imshow=lambda title, image: display.append(image),
        waitKey=lambda ms: 0,
        imwrite=image_write,
        destroyAllWindows=lambda: display.append("closed"),
    )
    clock = itertools.count(1000000000, 200000000).__next__
    if fail:
        with pytest.raises(ValueError, match="frame read failed"):
            capture(tmp_path, setup, tmp_path / "work", cv=cv, clock=clock, prompt=lambda _: None)
        assert not (tmp_path / "work/capture.json").exists()
    else:
        value = capture(
            tmp_path, setup, tmp_path / "work", cv=cv, clock=clock, prompt=lambda _: None
        )
        assert set(value["cameras"]) == set(names)
        assert all(len(v["observations"]) == 120 for v in value["cameras"].values())
        assert len(list((tmp_path / "work").glob("*.png"))) == 360
        result = report(tmp_path / "work", value, 120)
        assert all(v["mean_ms"] == 190.0 for v in result["cameras"].values())
        assert [d.index for d in devices] == [0, 1, 2]
    assert all(d.closed for d in devices)
    assert display[-1] == "closed"


def test_latency_report_labels_display_dwell_as_upper_bound(tmp_path):
    from kedalion.bringup.camera_latency import report

    work, capture = make_work(tmp_path)
    result = report(work, capture, 120)
    for camera in result["cameras"].values():
        assert camera["mean_ms_label"] == (
            "upper bound including up to one capture iteration of display dwell"
        )
        assert camera["mean_ms"] == 101.0
