"""Task 7.51: sealed rolling-QR camera constants (appendix Tables 5 and 6).

No camera imports here. The adapter captures PNGs, decoded host time and receive
stamps. Render delay is an owner measurement, never a guessed camera offset.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import statistics
from pathlib import Path

from kedalion.bringup.evidence import record_measurement, seal_measurement
from kedalion.evidence.canonical import sha256_hex
from kedalion.safety.config import load_yaml

RULES = "configs/bringup/camera_latency.yaml"
CRITERION = "block1-20-camera-latency"
NS_PER_MS = 1_000_000  # unit conversion


def identity(value: dict) -> dict:
    """A timing constant must name its physical stream and measured screen delay."""
    for key in ("usb_serial", "model", "firmware", "driver"):
        if (
            not isinstance(value.get(key), str)
            or not value[key].strip()
            or value[key] == "TBD-measure"
        ):
            raise ValueError(f"camera identity needs {key}")
    delay = value.get("render_delay_ms")
    if (
        isinstance(delay, bool)
        or not isinstance(delay, (int, float))
        or not math.isfinite(delay)
        or delay < 0
    ):
        raise ValueError("render delay needs a measured nonnegative value")
    if not re.fullmatch("[0-9a-f]{64}", str(value.get("render_delay_evidence_sha256", ""))):
        raise ValueError("render delay needs its measured evidence digest")
    return value


def report(work: Path, capture: dict, minimum: int) -> dict:
    if capture.get("schema_version") != 1 or not capture.get("cameras"):
        raise ValueError("camera capture is empty or has an unknown schema")
    if not re.fullmatch(
        r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", capture.get("captured_at_utc", "")
    ):
        raise ValueError("capture needs its UTC date")
    if set(capture["cameras"]) != set(capture.get("required_cameras", [])):
        raise ValueError("capture must cover every configured recording camera")
    cameras = {}
    for name, stream in capture["cameras"].items():
        ident = identity(stream["identity"])
        observations = stream["observations"]
        if len(observations) < minimum:
            raise ValueError(f"{name}: need at least {minimum} decoded frames")
        delays, previous = [], None
        for row in observations:
            frame = Path(row["frame"])
            if frame.name != str(frame) or frame.suffix != ".png":
                raise ValueError("frame must name one captured PNG")
            path = Path(work) / frame
            if not path.is_file() or sha256_hex(path.read_bytes()) != row["frame_sha256"]:
                raise ValueError(f"{name}: captured frame digest differs")
            qr, recv = row["t_qr_ns"], row["t_receive_ns"]
            if type(qr) is not int or type(recv) is not int or qr < 0 or recv < qr:
                raise ValueError("camera timestamps are invalid")
            if previous is not None and recv <= previous:
                raise ValueError("receive timestamps must increase")
            previous = recv
            delay = (recv - qr) / NS_PER_MS - ident["render_delay_ms"]
            if delay < 0:
                raise ValueError("render delay exceeds observed glass-to-host interval")
            delays.append(delay)
        cameras[name] = dict(
            identity=ident,
            frames=len(delays),
            mean_ms=statistics.mean(delays),
            mean_ms_label="upper bound including up to one capture iteration of display dwell",
            sd_ms=statistics.pstdev(delays),
            render_corrected_ms=delays,
        )
    return dict(
        schema_version=1,
        method="rolling-QR time.time; receive minus QR minus render delay",
        sd_method="population",
        captured_at_utc=capture["captured_at_utc"],
        cameras=cameras,
    )


def measure(root: Path, work: Path, evidence: Path, run_id: str):
    root, work, evidence = Path(root), Path(work), Path(evidence)
    capture = json.loads((work / "capture.json").read_bytes())
    minimum = load_yaml(root / RULES)["min_frames"]
    result = report(work, capture, minimum)
    files = {"capture.json": work / "capture.json", "camera_latency.yaml": root / RULES}
    for stream in capture["cameras"].values():
        for row in stream["observations"]:
            files[row["frame"]] = work / row["frame"]
    seal_measurement(evidence, {"camera_latency.json": result}, files)
    record, path = record_measurement(
        root,
        evidence,
        criterion=CRITERION,
        threshold=float(minimum),
        comparator="record",
        unit="decoded frames per camera",
        label="doc-stated appendix Table 6 rolling-QR synchronisation",
        measured_value=float(min(v["frames"] for v in result["cameras"].values())),
        run_id=run_id,
    )
    return record, path, result


def main(argv=None):
    parser = argparse.ArgumentParser(prog="camera_latency")
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--evidence-dir", type=Path, required=True)
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args(argv)
    try:
        record, path, result = measure(args.root, args.work_dir, args.evidence_dir, args.run_id)
    except (ValueError, OSError, KeyError) as error:
        print(f"camera_latency: {error}")
        return 2
    print(json.dumps(result))
    print(f"{record.outcome} {path.as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
