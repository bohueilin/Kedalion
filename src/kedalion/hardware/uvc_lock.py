"""Manual-exposure write, read-back and persistence check through macuvc (import uvc_avf).

Run with `uv run --with macuvc==0.1.0 python -m kedalion.hardware.uvc_lock ...` from Terminal.app.
API per macuvc 0.1.0 README (facts-sim-env.md 2.3): uvc.device_list(), uvc.Capture(uid),
cap.controls[i].display_name / .value (GET_CUR / SET_CUR; a failed request returns None).
"""

from __future__ import annotations

import argparse
from pathlib import Path

import uvc_avf as uvc

from kedalion.bringup.evidence import record_measurement, seal_measurement

AUTO_EXPOSURE = "Auto Exposure Mode"
EXPOSURE = "Absolute Exposure Time"


def _controls(name: str) -> tuple[object, dict]:
    """(capture, controls by display name). The caller keeps the capture alive: each macuvc
    Control holds only a weakref to it (uvc_avf/__init__.py:381)."""
    device = next(d for d in uvc.device_list() if name in d["name"])
    capture = uvc.Capture(device["uid"])
    return capture, {c.display_name: c for c in capture.controls}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="uvc_lock")
    parser.add_argument("--camera-name", required=True, help="substring of the UVC device name")
    parser.add_argument("--exposure", type=int, required=True, help="units of 0.0001 s")
    parser.add_argument("--evidence-dir", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--root", default=".")
    args = parser.parse_args(argv)
    capture, controls = _controls(args.camera_name)
    available = sorted(controls)
    controls[AUTO_EXPOSURE].value = 1  # manual mode first (macuvc README "Usage")
    controls[EXPOSURE].value = args.exposure
    first = {AUTO_EXPOSURE: controls[AUTO_EXPOSURE].value, EXPOSURE: controls[EXPOSURE].value}
    capture.close()  # closes the libusb handle (macuvc README: cap.close())
    capture, reopened = _controls(args.camera_name)  # persistence across a re-open
    second = {AUTO_EXPOSURE: reopened[AUTO_EXPOSURE].value, EXPOSURE: reopened[EXPOSURE].value}
    capture.close()
    expected = {AUTO_EXPOSURE: 1, EXPOSURE: args.exposure}
    mismatches = [
        f"{when}:{k}"
        for when, got in (("readback", first), ("reopen", second))
        for k, v in expected.items()
        if got[k] != v
    ]
    root, evidence = Path(args.root), Path(args.evidence_dir)
    seal_measurement(
        evidence,
        {
            "uvc_lock.json": {
                "controls": available,
                "written": expected,
                "readback": first,
                "reopen": second,
                "mismatches": mismatches,
            }
        },
    )
    record, path = record_measurement(
        root,
        evidence,
        criterion="week0-07-camera-exposure-readback",
        threshold=0.0,
        unit="mismatches",
        comparator="==",
        run_id=args.run_id,
        label="experience appendix Table 6 photometric lock and Table 10b (read back)",
        measured_value=float(len(mismatches)),
    )
    print(mismatches or "read-back equals written values")
    print(f"{record.outcome} {path.relative_to(root).as_posix()}")
    return 0 if record.outcome == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
