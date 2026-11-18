"""Report Table 7d SPARC and velocity-peak counts from identified local raw sidecar files."""

from __future__ import annotations

import argparse
import math
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from kedalion.bringup import smoothness_metrics as metrics
from kedalion.evidence.canonical import canonical_json_line, sha256_hex, strict_json_loads

METHOD = "host-grid30-bout5-sparc-v1"
NS = 1_000_000_000
ARMS = ("left", "right")
BODY = ("shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll")


@dataclass
class Sample:
    tick: int
    time: int
    position: np.ndarray


def _natural(row, key):
    value = row.get(key)
    if type(value) is not int or value < 0:
        raise ValueError(f"expected a nonnegative integer {key}")
    return value


def _bus_error(row):
    for field in ("packet_error", "status_byte"):
        values = row.get(field)
        if values is None:
            continue
        if field == "status_byte" and isinstance(values, str):
            return True
        if not isinstance(values, dict) or any(
            type(v) is not int or not 0 <= v <= 255 for v in values.values()
        ):
            raise ValueError(f"invalid {field} byte map")
        if any(values.values()):
            return True
    telemetry = row.get("telemetry")
    if telemetry is not None and not isinstance(telemetry, dict):
        raise ValueError("invalid telemetry batch")
    return any(isinstance(value, str) for value in (telemetry or {}).values())


def _measurement(row):
    flags = row.get("flags")
    if not isinstance(flags, list) or any(not isinstance(f, str) for f in flags):
        raise ValueError("raw sidecar flags must be a list of strings")
    if "read_error" not in row or "q_follower" not in row or "t_send_end" not in row:
        raise ValueError("missing raw sidecar observation fields")
    if row["read_error"] is not None and not isinstance(row["read_error"], str):
        raise ValueError("invalid read_error")
    if row["read_error"] is not None or row["q_follower"] is None or "READ_FAIL" in flags:
        return None, "failed_read"
    if _bus_error(row):
        return None, "bus_error"
    if any(f.startswith("HOLD") or f in {"NO_ACTION", "PARK", "PINCH_RELEASE"} for f in flags):
        return None, "held_or_stopped"
    if row["t_send_end"] is None:
        return None, "no_send"
    if _natural(row, "t_send_end") < row["t_bus_read_end"]:
        raise ValueError("send ended before observation read")
    present = row["q_follower"]
    if not isinstance(present, dict):
        raise ValueError("expected a measured joint dictionary")
    coordinates = []
    for arm in ARMS:
        for name in BODY:
            key = f"{arm}_{name}.pos"
            if key not in present:
                return None, "incomplete_observation"
            value = present[key]
            if type(value) not in (int, float) or not math.isfinite(value):
                raise ValueError(f"expected a finite measured angle for {key}")
            coordinates.append(float(value))
    return np.asarray(coordinates).reshape(len(ARMS), len(BODY)), None


def _blocks(rows, phase):
    """One uninterrupted block contains one observed row in each successive nearest grid slot."""
    criteria = Counter()
    blocks, current = [], []
    intervals = []
    episode = None
    previous_tick = previous_time = previous_slot = -1
    missing = restarts = max_grid_error = 0
    for row in rows:
        if not isinstance(row, dict) or row.get("phase") != phase:
            raise ValueError(f"expected a raw {phase} episode")
        number = _natural(row, "episode_index")
        if episode is not None and number != episode:
            raise ValueError("sidecar contains more than one episode")
        episode = number
        tick = _natural(row, "tick")
        stamp = _natural(row, "t_bus_read_end")
        if tick <= previous_tick or stamp <= previous_time:
            raise ValueError("ticks and host read completion times must be strictly increasing")
        gap = tick - previous_tick - 1
        previous_tick, previous_time = tick, stamp
        missing += gap
        if gap:
            current = []
        q, reason = _measurement(row)
        if reason:
            criteria[reason] += 1
            current = []
            continue
        if current:
            elapsed = (stamp - current[0].time) * metrics.SAMPLE_HZ
            slot = (elapsed + NS // 2) // NS  # nearest slot; a half-slot tie rounds forward
            if slot == previous_slot + 1:
                intervals.append(stamp - current[-1].time)
                max_grid_error = max(max_grid_error, abs(elapsed - slot * NS))
                previous_slot = slot
            else:
                restarts += 1
                current = []
        if not current:
            blocks.append(current)
            previous_slot = 0
        current.append(Sample(tick, stamp, q))
    if episode is None:
        raise ValueError("empty raw sidecar")
    timing = {
        "blocks": len(blocks),
        "intervals": len(intervals),
        "off_grid_restarts": restarts,
        "min_dt_ns": min(intervals, default=None),
        "max_dt_ns": max(intervals, default=None),
        "max_abs_grid_offset_ns": max_grid_error / metrics.SAMPLE_HZ if intervals else None,
    }
    return blocks, timing, episode, missing, dict(criteria)


def _arm(blocks, side):
    result = []
    trimmed = short = intervals = 0
    for block in blocks:
        if len(block) < 2:
            continue
        angles = np.array([sample.position[side] for sample in block])
        dt = np.array([b.time - a.time for a, b in zip(block[:-1], block[1:], strict=True)]) / NS
        with np.errstate(over="raise", invalid="raise"):
            velocity = np.diff(angles, axis=0) / dt[:, None]
            speed = np.hypot.reduce(velocity, axis=1)
        intervals += len(speed)
        bouts = metrics.movements(speed)
        trimmed += len(speed) - sum(last - first for first, last in bouts)
        for first, last in bouts:
            duration = block[last].time - block[first].time
            if duration < metrics.MIN_MOVEMENT_NS:
                short += last - first
                continue
            v = speed[first:last]
            score, cutoff = metrics.sparc(v)
            result.append(
                {
                    "first_tick": block[first].tick,
                    "last_tick": block[last].tick,
                    "first_read_end_ns": block[first].time,
                    "last_read_end_ns": block[last].time,
                    "duration_ns": duration,
                    "intervals": len(v),
                    "peak_deg_s": float(v.max()),
                    "sparc": score,
                    "cutoff_hz": cutoff,
                    "velocity_peaks": metrics.peak_count(v),
                }
            )
    return {
        "segments": result,
        "trimmed_or_dwell_intervals": trimmed,
        "short_intervals": short,
        "velocity_peaks": sum(s["velocity_peaks"] for s in result) if intervals else None,
    }


def measure_episode(path: Path, phase: str):
    raw = path.read_bytes()
    rows = [strict_json_loads(line) for line in raw.splitlines()]
    blocks, timing, episode, missing, excludes = _blocks(rows, phase)
    return {
        "sha256": sha256_hex(raw),
        "phase": phase,
        "episode_index": episode,
        "observed_ticks": len(rows),
        "excluded_observations": excludes,
        "missing_tick_ids": missing,
        "timing": timing,
        "arms": {arm: _arm(blocks, i) for i, arm in enumerate(ARMS)},
    }


def _distribution(values):
    if not values:
        return dict(n=0, median=None, q1=None, q3=None, iqr=None)
    q1, median, q3 = np.percentile(values, [25, 50, 75], method="linear")
    return dict(n=len(values), median=float(median), q1=float(q1), q3=float(q3), iqr=float(q3 - q1))


def _group(episodes):
    arms = {}
    for arm in ARMS:
        details = [e["arms"][arm] for e in episodes]
        arms[arm] = {
            "sparc_per_segment": _distribution(
                [s["sparc"] for a in details for s in a["segments"]]
            ),
            "velocity_peaks_per_episode": _distribution(
                [a["velocity_peaks"] for a in details if a["velocity_peaks"] is not None]
            ),
        }
    return {"episodes": len(episodes), "arms": arms}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--method", choices=[METHOD], required=True)
    parser.add_argument("--teleop", action="append", required=True, type=Path, metavar="SIDECAR")
    parser.add_argument("--policy", action="append", required=True, metavar="LABEL=SIDECAR")
    args = parser.parse_args(argv)
    try:
        sources = [("teleop", path) for path in args.teleop]
        for item in args.policy:
            label, equal, path = item.partition("=")
            if (
                not equal
                or not path
                or not re.fullmatch(r"[a-zA-Z0-9_-]+", label)
                or label == "teleop"
            ):
                raise ValueError("policy needs a distinct policy label and sidecar path")
            sources.append((label, Path(path)))
        by_group = defaultdict(list)
        seen = set()
        all_sources = []
        for label, file in sources:
            measurement = measure_episode(file, "record" if label == "teleop" else "rollout")
            if measurement["sha256"] in seen:
                raise ValueError("duplicate source bytes across the selected archives")
            seen.add(measurement["sha256"])
            by_group[label].append(measurement)
            all_sources.append({"group": label, **measurement})
        report = {
            "schema_id": "kedalion.smoothness-report.v1",
            "method": {
                "id": METHOD,
                "numpy": np.__version__,
                "code_sha256": {
                    Path(f).name: sha256_hex(Path(f).read_bytes())
                    for f in (metrics.__file__, __file__)
                },
            },
            "scope": "owner-labelled source sidecars; descriptive group comparison",
            "ldlj": "DEFERRED",
            "sources": all_sources,
            "groups": {label: _group(episodes) for label, episodes in sorted(by_group.items())},
        }
        data = canonical_json_line(report)
    except (OSError, ValueError, OverflowError, FloatingPointError) as error:
        print(f"REFUSED: {error}", file=sys.stderr)
        return 2
    print(data.decode("utf-8"), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
