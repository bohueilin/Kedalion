"""Table 7d action differences at selected chunk boundaries in supplied rollout slots."""

from __future__ import annotations

import argparse
import math
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from kedalion.bringup.eval_bundle import _observed_sidecar
from kedalion.evidence.canonical import canonical_json_line, sha256_hex, strict_json_loads
from kedalion.sim.model import MOTORS
from kedalion.stats import percentile_nearest_rank

FIELDS = ("a_raw", "a_clamped")
KEYS = tuple(f"{arm}_{motor}.pos" for arm in ("left", "right") for motor in MOTORS)


@dataclass
class _Sample:
    within: list[float] = field(default_factory=list)
    boundary_max: float | None = None
    boundary_n: int = 0

    def add(self, value, boundary):
        value = abs(value)
        if not math.isfinite(value):
            raise ValueError("unrepresentable action difference")
        if boundary:
            self.boundary_n += 1
            self.boundary_max = (
                value if self.boundary_max is None else max(self.boundary_max, value)
            )
        else:
            self.within.append(value)

    def report(self):
        return {
            "boundary_n": self.boundary_n,
            "boundary_max": self.boundary_max,
            "within_n": len(self.within),
            "within_p99": percentile_nearest_rank(self.within, 0.99) if self.within else None,
        }


def _values(row):
    frames = {}
    for name in FIELDS:
        values = row.get(name)
        if not isinstance(values, dict) or values.keys() != set(KEYS):
            raise ValueError(f"expected all bimanual follower keys in {name}")
        if any(type(v) not in (int, float) or not math.isfinite(v) for v in values.values()):
            raise ValueError(f"invalid action coordinate in {name}")
        frames[name] = {k: float(v) for k, v in values.items()}
    return frames


class _Group:
    def __init__(self):
        self.data = {name: {k: (_Sample(), _Sample()) for k in KEYS} for name in FIELDS}
        self.coverage = Counter(
            dict.fromkeys(
                (
                    "slots_with_sidecar",
                    "slots_without_bound_sidecar",
                    "observed_ticks",
                    "nonstreaming_ticks",
                    "unknown_source_ticks",
                    "streaming_ticks_with_marker",
                    "missing_tick_ids",
                    "delta2_after_boundary_excluded",
                ),
                0,
            )
        )

    def collect(self, data: bytes, episode: int):
        self.coverage["slots_with_sidecar"] += 1
        prev_seq = prev_values = previous_deltas = None
        last_tick = last_seq = -1
        for line in data.splitlines():
            row = strict_json_loads(line)
            if (
                not isinstance(row, dict)
                or row.get("phase") != "rollout"
                or type(row.get("episode_index")) is not int
                or row["episode_index"] != episode
            ):
                raise ValueError("source row disagrees with rollout identity")
            tick = row.get("tick")
            if type(tick) is not int or tick <= last_tick:
                raise ValueError("non-increasing rollout tick")
            gap = tick - last_tick - 1
            self.coverage["missing_tick_ids"] += gap
            self.coverage["observed_ticks"] += 1
            last_tick = tick
            flags = row.get("flags")
            if not isinstance(flags, list) or any(not isinstance(f, str) for f in flags):
                raise ValueError("malformed guard flags")
            seq = row.get("policy_chunk_seq")
            if seq is not None:
                if type(seq) is not int or seq < 1 or seq < last_seq:
                    raise ValueError("invalid selected policy chunk sequence")
                last_seq = seq
            stopped = any(
                f.startswith("HOLD") or f in {"PARK", "READ_FAIL", "NO_ACTION"} for f in flags
            )
            if stopped or not row.get("a_raw") or row.get("t_send_end") is None:
                self.coverage["nonstreaming_ticks"] += 1
                prev_values = previous_deltas = None
                continue
            if seq is None:
                self.coverage["unknown_source_ticks"] += 1
                prev_values = previous_deltas = None
                continue
            if type(row["t_send_end"]) is not int or row["t_send_end"] < 0:
                raise ValueError("invalid action completion timestamp")
            self.coverage["streaming_ticks_with_marker"] += 1
            values = _values(row)
            if gap:
                prev_values = previous_deltas = None
            if prev_values is not None:
                boundary = seq != prev_seq
                deltas = {
                    name: {k: values[name][k] - prev_values[name][k] for k in KEYS}
                    for name in FIELDS
                }
                after_boundary = previous_deltas is not None and previous_deltas[1] and not boundary
                if after_boundary:
                    self.coverage["delta2_after_boundary_excluded"] += 1
                for name in FIELDS:
                    for key, (first, second) in self.data[name].items():
                        d = deltas[name][key]
                        first.add(d, boundary)
                        if previous_deltas is not None and not after_boundary:
                            second.add(d - previous_deltas[0][name][key], boundary)
                previous_deltas = deltas, boundary
            prev_seq, prev_values = seq, values

    def report(self):
        return {
            "coverage": dict(self.coverage),
            **{
                name: {
                    key: {
                        "unit": "percent" if key.endswith("_gripper.pos") else "deg",
                        "delta": one.report(),
                        "delta2": two.report(),
                    }
                    for key, (one, two) in table.items()
                }
                for name, table in self.data.items()
            },
        }


def chunk_seams(launchers, sessions_dir: Path, backend_label: str) -> dict:
    if not backend_label.strip() or not launchers:
        raise ValueError("a backend label and at least one bound launcher are required")
    groups, seen, sources = {}, set(), []
    for path, expected in launchers:
        data = Path(path).read_bytes()
        if sha256_hex(data) != expected or expected in seen:
            raise ValueError("incorrect or repeated launcher digest")
        seen.add(expected)
        record = strict_json_loads(data)
        if not isinstance(record, dict):
            raise ValueError("invalid launcher record")
        checkpoint = record.get("checkpoint_sha256")
        if not isinstance(checkpoint, str) or not re.fullmatch("[0-9a-f]{64}", checkpoint):
            raise ValueError("invalid launcher checkpoint digest")
        if checkpoint not in groups:
            groups[checkpoint] = _Group()
        raw = _observed_sidecar(record, sessions_dir)
        source = {
            "launcher_sha256": expected,
            "checkpoint_sha256": checkpoint,
            "sidecar_sha256": None,
        }
        if raw is None:
            groups[checkpoint].coverage["slots_without_bound_sidecar"] += 1
        else:
            digest = sha256_hex(raw)
            if digest != record.get("sidecar_sha256") or digest in seen:
                raise ValueError("incorrect or repeated sidecar digest")
            seen.add(digest)
            source["sidecar_sha256"] = digest
            groups[checkpoint].collect(
                raw, int(Path(record["sidecar"]).stem.removeprefix("rollout_"))
            )
        sources.append(source)
    return {
        "schema_id": "kedalion.chunk-seams.v1",
        "backend_label_source": "analyst_supplied",
        "backend_label": backend_label,
        "sources": sources,
        "checkpoints": {k: v.report() for k, v in sorted(groups.items())},
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sessions-dir", required=True, type=Path)
    parser.add_argument("--backend-label", required=True)
    parser.add_argument(
        "--launcher", nargs=2, action="append", metavar=("RECORD", "SHA256"), required=True
    )
    args = parser.parse_args(argv)
    try:
        result = chunk_seams(args.launcher, args.sessions_dir, args.backend_label)
        print(canonical_json_line(result).decode("utf-8"), end="")
    except (OSError, ValueError, OverflowError) as error:
        print(f"REFUSED: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
