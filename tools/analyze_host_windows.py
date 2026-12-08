"""Reduce retained fake-device host timing records; no sampling or device access."""

import argparse
import bisect
import hashlib
import json
import math
from pathlib import Path


def distribution(samples):
    values = sorted(samples)
    if not values or any(value < 0 for value in values):
        raise ValueError("missing or negative interval")
    return {f"p{pct}": values[math.ceil(len(values) * pct / 100) - 1] for pct in (50, 95, 99)} | {
        "maximum": values[-1],
        "n": len(values),
    }


def exposure(samples, cond, beats, start, end):
    blocks = []
    for a, b in zip(samples[:-1], samples[1:], strict=True):
        valid = a["user_idle_level"] == b["user_idle_level"] == (128 if cond == "natural" else 0)
        if cond == "natural":
            valid = (
                valid
                and a["seconds_since_input"] is not None
                and b["seconds_since_input"] is not None
            )
            valid = (
                valid
                and a["seconds_since_input"] >= 300
                and b["seconds_since_input"] >= a["seconds_since_input"]
            )
        delta = b["ns"] - a["ns"]
        # Do not bridge a lost sample.
        valid = valid and 0 < delta <= 2_000_000_000
        if valid:
            left, right = max(a["ns"], start), min(b["ns"], end)
            if right <= left:
                continue
            if blocks and blocks[-1][1] == left:
                blocks[-1][1] = right
            else:
                blocks.append([left, right])
    lengths = [b - a for a, b in blocks]
    gaps = []
    for left, right in blocks:
        window = beats[bisect.bisect_left(beats, left) : bisect.bisect_right(beats, right)]
        gaps.extend(b - a for a, b in zip(window[:-1], window[1:], strict=True))
    return {
        "sampled_qualified_s": sum(lengths) / 1e9,
        "longest_sampled_block_s": max(lengths, default=0) / 1e9,
        "qualified_gap_ns": distribution(gaps) if gaps else None,
    }


def analyze(folder):
    meta = json.loads((folder / "window.json").read_bytes())
    phase, duration = meta["phase"], meta["end_ns"] - meta["start_ns"]
    period = 1e9 / meta["hz"]
    common = dict(
        phase=phase,
        duration_s=duration / 1e9,
        scope="HOST_ONLY",
        deployment_permission="NONE",
        measured=meta["measured"],
        raw_sha256=hashlib.sha256((folder / "window.json").read_bytes()).hexdigest(),
    )
    if phase == "sidecar":
        sidecar = folder / "sidecar.jsonl"
        if hashlib.sha256(sidecar.read_bytes()).hexdigest() != meta["sidecar_sha256"]:
            raise ValueError("sidecar digest mismatch")
        writes = meta["writes"]
        with sidecar.open("rb") as stream:
            for i, (line, w) in enumerate(zip(stream, writes, strict=True)):
                row = json.loads(line)
                if row["tick"] != i or w[0] < row["t_loop_start"] or w[1] < w[0]:
                    raise ValueError("sidecar/flush identity or clock differs")
        gaps = [b - a for a, b in writes]
        if len(writes) != meta["ticks"] or not meta["mach_granted"]:
            raise ValueError("wrong write count or missing clock policy")
        if meta["measured"] and (len(gaps) != 18_000 or duration < 600e9 - period):
            raise ValueError("incomplete measured sidecar window")
        return common | dict(
            write_flush_ns=distribution(gaps),
            over_period=sum(n > period for n in gaps),
            achieved_hz=len(gaps) / (duration / 1e9),
            sidecar_sha256=meta["sidecar_sha256"],
        )
    start, end = meta["start_ns"], meta["end_ns"]
    beats = [t for t in meta["beats_ns"] if start <= t <= end]
    if len(beats) < 2 or any(b <= a for a, b in zip(beats[:-1], beats[1:], strict=True)):
        raise ValueError("missing or unordered heartbeat observations")
    if meta["measured"] and duration < 600e9:
        raise ValueError("incomplete measured heartbeat window")
    gaps = [b - a for a, b in zip(beats[:-1], beats[1:], strict=True)]
    return common | dict(
        gap_ns=distribution(gaps),
        beat_count=len(beats),
        feed_count=len(meta["feeds_ns"]),
        first_edge_ns=beats[0] - start,
        last_edge_ns=end - beats[-1],
        above_period=sum(g > period for g in gaps),
        above_two_periods=sum(g > 2 * period for g in gaps),
        above_firmware_timeout=sum(g > meta["timeout_ms"] * 1e6 for g in gaps),
        loads=meta["loads"],
        exposure=(
            exposure(meta["activity"], phase, beats, start, end) if phase != "load" else None
        ),
        observed_levels=sorted({str(s["user_idle_level"]) for s in meta["activity"]}),
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory", type=Path)
    print(json.dumps(analyze(cli.parse_args().directory), indent=2))
