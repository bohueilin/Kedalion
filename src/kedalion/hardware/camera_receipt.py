"""D-05 camera receipt test: negotiated format/rate and arrival gaps (Table 6 arrival-gap row).

`uv run python -m kedalion.hardware.camera_receipt --index N --evidence-dir D --run-id R`
from Terminal.app (camera TCC permission belongs to the launching app; appendix Table 3).
"""

from __future__ import annotations

import argparse
import time
from itertools import pairwise
from pathlib import Path

import cv2

from kedalion.bringup.config import Week0Config
from kedalion.bringup.evidence import record_measurement, seal_measurement
from kedalion.bringup.timing import NS_PER_MS, summarize


def _fourcc(value: float) -> str:
    code = int(value)
    return "".join(chr((code >> 8 * i) & 0xFF) for i in range(4))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="camera_receipt")
    parser.add_argument("--index", type=int, required=True)
    parser.add_argument("--evidence-dir", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--root", default=".")
    args = parser.parse_args(argv)
    root = Path(args.root)
    cam = Week0Config.from_yaml(root / "configs/bringup/week0.yaml").camera
    cap = cv2.VideoCapture(args.index, cv2.CAP_AVFOUNDATION)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, cam.width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, cam.height)
    cap.set(cv2.CAP_PROP_FPS, cam.nominal_fps)
    stamps, shapes = [], set()
    for _ in range(cam.receipt_frames):
        ok, frame = cap.read()
        if not ok:
            break
        stamps.append(time.perf_counter_ns())
        shapes.add(tuple(frame.shape))
    reported_fourcc = cap.get(cv2.CAP_PROP_FOURCC)
    negotiated = {
        "width": cap.get(cv2.CAP_PROP_FRAME_WIDTH),
        "height": cap.get(cv2.CAP_PROP_FRAME_HEIGHT),
        "fps": cap.get(cv2.CAP_PROP_FPS),
        "fourcc": _fourcc(reported_fourcc) if reported_fourcc else None,
        "fourcc_reported": bool(reported_fourcc),
    }
    cap.release()
    if not reported_fourcc:
        print(
            "OpenCV/AVFoundation cannot report the negotiated format; "
            "D-05 format acceptance needs a separate observer and remains unverified"
        )
    if len(stamps) != cam.receipt_frames or (
        reported_fourcc and negotiated["fourcc"] != cam.fourcc
    ):
        print(
            f"received {len(stamps)}/{cam.receipt_frames} frames in {negotiated['fourcc']!r}; "
            f"D-05 requires a complete capture in {cam.fourcc}"
        )
        print("return to D-05 before buying more units; no exit record written")
        return 1
    gaps = [(b - a) / NS_PER_MS for a, b in pairwise(stamps)]
    stats = summarize(gaps)
    t_cam_ms = 1000.0 / cam.nominal_fps
    evidence = Path(args.evidence_dir)
    seal_measurement(
        evidence,
        {
            "camera_receipt.json": {
                "index": args.index,
                "frames": len(stamps),
                "shapes": sorted(list(s) for s in shapes),
                "negotiated": negotiated,
                "gap_ms": stats.__dict__,
                "achieved_fps": (len(stamps) - 1) / ((stamps[-1] - stamps[0]) / 1e9),
            }
        },
    )
    print(negotiated, stats)
    achieved_fps = (len(stamps) - 1) / ((stamps[-1] - stamps[0]) / 1e9)
    wanted = (cam.height, cam.width, 3)
    # D-05 / design 3.11: 640x480 at 30 fps; appendix Table 6: achieved frames >= 0.9 x fps.
    if shapes != {wanted} or achieved_fps < 0.9 * cam.nominal_fps:
        print(f"delivered {sorted(shapes)} at {achieved_fps:.1f} fps; D-05 wants {wanted}")
        print("return to D-05 before buying more units; no exit record written")
        return 1
    record, path = record_measurement(
        root,
        evidence,
        criterion="week0-06-camera-arrival-gap",
        threshold=cam.max_arrival_gap_factor * t_cam_ms,
        unit="ms",
        comparator="<=",
        label="experience appendix Table 6 (no arrival gap > 2 x T_cam)",
        measured_value=stats.max,
        run_id=args.run_id,
    )
    print(f"{record.outcome} {path.relative_to(root).as_posix()}")
    return 0 if record.outcome == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
