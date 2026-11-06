"""Task 7.51 USB-camera procedure; ready for the owner, not executed.

The screen displays host time.time() as a rolling QR. OpenCV decodes each received
frame. Its encode/display-to-photons delay needs an independent owner measurement,
including this display path; without it the report refuses a camera-only constant.
No servo, serial adapter or MCU is used. Host-clock LED and sinusoid variants remain
deferred. The operator points each camera at the screen before its capture.
"""

from __future__ import annotations

import argparse
import json
import time
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from kedalion.bringup.camera_latency import RULES, identity
from kedalion.bringup.rig import RigConfig
from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from kedalion.safety.config import load_yaml

NS_PER_S = 1_000_000_000  # unit conversion


def decode_frame(detector, frame, received_ns: int) -> dict | None:
    encoded, points, _ = detector.detectAndDecode(frame)
    if not encoded or points is None:
        return None
    try:
        stamp = Decimal(encoded)
        if not stamp.is_finite() or stamp < 0:
            raise ValueError("QR needs a finite nonnegative host time")
        qr_ns = int(stamp * NS_PER_S)
    except InvalidOperation as error:
        raise ValueError("QR does not contain host time.time()") from error
    return {"t_qr_ns": qr_ns, "t_receive_ns": received_ns}


def capture(root: Path, setup_file: Path, work: Path, *, cv=None, clock=time.time_ns, prompt=input):
    """Open only configured cameras; record all decoded raw frames and timestamps."""
    root, work = Path(root), Path(work)
    rig = RigConfig.from_yaml(root / "configs/robots/rig.yaml")
    setup = json.loads(Path(setup_file).read_bytes())
    if set(setup) != {c.name for c in rig.cameras}:
        raise ValueError("setup identities must cover every configured recording camera")
    for value in setup.values():
        identity(value)
    minimum = load_yaml(root / RULES)["min_frames"]
    if work.exists():
        raise FileExistsError("camera latency capture needs a new work directory")
    if cv is None:
        import cv2 as cv
    work.mkdir(parents=True)
    detector, encoder = cv.QRCodeDetector(), cv.QRCodeEncoder_create()
    result = dict(
        schema_version=1,
        captured_at_utc=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        required_cameras=[c.name for c in rig.cameras],
        cameras={},
    )
    try:
        for camera in rig.cameras:
            prompt(
                f"Point {camera.name} at the host QR window; servo supplies disconnected; Enter: "
            )
            device = cv.VideoCapture(camera.index_or_path, cv.CAP_AVFOUNDATION)
            rows = []
            try:
                if not device.isOpened():
                    raise ValueError(f"{camera.name}: camera did not open")
                for prop, value in (
                    (cv.CAP_PROP_FRAME_WIDTH, camera.width),
                    (cv.CAP_PROP_FRAME_HEIGHT, camera.height),
                    (cv.CAP_PROP_FPS, camera.fps),
                ):
                    device.set(prop, value)
                device.set(cv.CAP_PROP_FOURCC, cv.VideoWriter_fourcc(*camera.fourcc))
                while len(rows) < minimum:
                    stamp = clock()
                    qr = encoder.encode(f"{stamp // NS_PER_S}.{stamp % NS_PER_S:09d}")
                    qr = cv.resize(qr, (camera.width, camera.width), interpolation=cv.INTER_NEAREST)
                    cv.imshow("Kedalion rolling host clock", qr)
                    if cv.waitKey(1) & 0xFF == 27:  # ESC key, not an evidence threshold
                        raise KeyboardInterrupt
                    ok, frame = device.read()
                    received = clock()  # before disk writes and decode work
                    if not ok:
                        raise ValueError(f"{camera.name}: frame read failed")
                    decoded = decode_frame(detector, frame, received)
                    if decoded is None:
                        continue
                    filename = f"{camera.name}-{len(rows):06d}.png"
                    if not cv.imwrite(str(work / filename), frame):
                        raise OSError("could not retain camera frame")
                    rows.append(
                        decoded
                        | dict(
                            frame=filename, frame_sha256=sha256_hex((work / filename).read_bytes())
                        )
                    )
            finally:
                device.release()
            result["cameras"][camera.name] = dict(identity=setup[camera.name], observations=rows)
            (work / "capture.json").write_bytes(canonical_json_line(result))
    finally:
        cv.destroyAllWindows()
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(prog="camera_latency capture")
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--setup", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        result = capture(args.root, args.setup, args.work_dir)
    except (ValueError, OSError, KeyError) as error:
        print(f"camera_latency capture: {error}")
        return 2
    print(
        json.dumps({name: len(value["observations"]) for name, value in result["cameras"].items()})
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
