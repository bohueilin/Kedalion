"""macOS prerequisites probe (design 3.4, appendix Table 3): run from Terminal.app.

`uv run python -m kedalion.lerobot_adapters.prereqs --camera-index N --evidence-dir D --run-id R`
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

from kedalion.bringup.evidence import record_measurement, seal_measurement


def probe(camera_index: int) -> dict[str, bool]:
    import cv2
    import torch
    from lerobot.utils.keyboard_input import pynput_listener_is_trusted
    from pynput import keyboard

    cap = cv2.VideoCapture(camera_index, cv2.CAP_AVFOUNDATION)
    camera_ok = bool(cap.isOpened() and cap.read()[0])
    cap.release()
    listener = keyboard.Listener(on_press=lambda key: None)
    listener.start()
    trusted = pynput_listener_is_trusted(listener)
    listener.stop()
    return {
        "ffmpeg_on_path": shutil.which("ffmpeg") is not None,
        "torch_mps_available": bool(torch.backends.mps.is_available()),
        "camera_tcc_granted": camera_ok,
        "pynput_accessibility_trusted": trusted,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="prereqs")
    parser.add_argument("--camera-index", type=int, required=True)
    parser.add_argument("--evidence-dir", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--root", default=".")
    args = parser.parse_args(argv)
    checks = probe(args.camera_index)
    root, evidence = Path(args.root), Path(args.evidence_dir)
    seal_measurement(evidence, {"macos_prereqs.json": checks})
    failed = [name for name, ok in checks.items() if not ok]
    record, path = record_measurement(
        root,
        evidence,
        criterion="week0-05-macos-prereqs",
        threshold=0.0,
        unit="failed checks",
        comparator="==",
        run_id=args.run_id,
        measured_value=float(len(failed)),
        label="doc-stated appendix Table 3 macOS prerequisites",
    )
    print(failed or "all prerequisites pass")
    print(f"{record.outcome} {path.relative_to(root).as_posix()}")
    return 0 if record.outcome == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
