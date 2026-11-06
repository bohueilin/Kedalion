"""Promotion bundle producer: G3's promotion gate input, built from stored session evidence.

Appendix Table 8d guard 1 and D-N: replayed SHADOW envelope, hold-still stub loop latency
and measured SHADOW chunk turnaround; never task competence. Inputs, all stored bytes:

- shadow.json of a supervised SHADOW session (kedalion.bringup.shadow.shadow_record): one entry
  per supervisor tick with t_loop_start and t_send_end (perf_counter_ns; Table 7d L_loop = tick
  start to the return of the Goal_Position sync-write), the predicted chunks, the human actions
  and the checkpoint's SHA-256; chunk t_end minus t_start is checked against the configured
  Table 5 off-loop budget independently of the loop-bench latency;
- a sealed AUTONOMOUS loop-bench session with the hold-still stub and no leader reads: its
  L_loop supplies the latency denominator; SHADOW supplies the divergence denominator;
- an envelope check of every predicted action frame: G6's replay gate (joint ranges, contacts,
  cage, gravity torque; appendix Table 9 Deliverable 1), see envelope_check;
- Table 8e injection logs: the injections.jsonl attachment (one G3 InjectionRecord per line) of
  sealed evidence directories, each bound to a committed 8e-row exit record by its SHA256SUMS.

Output, in a new directory: promotion.json, ticks.jsonl, chunks.jsonl, envelope.jsonl,
injections.jsonl (G3's
PromotionHeader, TickRecord, EnvelopeFrame, InjectionRecord) and steps.jsonl (G2 hash chain
naming the SHADOW record, the envelope check's inputs (SHA-256 of the sim config, the joint
mapping and each calibration file; the base offset, yaw and payload) and every injection log
with its digest), sealed by G2's seal_bundle with G3's evaluate_promotion, so verdict.json
re-derives from the stored bytes. A
tick diverges (Table 8c, diagnostic) when a chunk's action for it at one of the horizons differs
from the human action by more than shadow.divergence_limit of configs/bringup/block1.yaml; while
that limit is TBD-measure (null) any difference counts, and G3 caps the verdict at CONDITIONAL.

`uv run python -m kedalion.bringup.promotion_bundle --shadow S/shadow.json --session-dir S
 --loop-bench E
 --injections E [--injections E ...] --bundle-dir B --calibration left=P --calibration right=P
 [--base-offset-m X Y Z --right-yaw-rad R --payload-kg M]`
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from kedalion.bringup.config import Block1Config
from kedalion.evidence.bundle import verify_bundle
from kedalion.evidence.canonical import canonical_json_bytes, sha256_hex
from kedalion.evidence.provenance import seal_hardware_bundle
from kedalion.evidence.trust import HwSession
from kedalion.exit_criteria import EXIT_DIR, load_exit_record, sha256sums_digest
from kedalion.experiments.spec import Sha256, UtcTimestamp
from kedalion.gates.gate2_thresholds import DEFAULT_THRESHOLDS_PATH, Gate2Thresholds
from kedalion.gates.promotion import InjectionRecord, evaluate_promotion

NS_PER_MS = 1_000_000  # unit conversion
FrameCheck = Callable[[Mapping[str, float]], Iterable[str]]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ShadowTick(_Model):
    tick: int = Field(ge=0)
    t_loop_start: int
    t_send_end: int


class ShadowChunk(_Model):
    tick: int = Field(ge=0)
    t_start: int
    t_end: int
    chunk: list[dict[str, float]]


class ShadowExecution(_Model):
    session_id: str = Field(min_length=1)
    task: str = Field(min_length=1)
    captured_at_utc: UtcTimestamp
    provenance_sha256: Sha256


class ShadowRecord(_Model):
    schema_version: Literal[1]
    checkpoint_sha256: Sha256
    horizons: tuple[int, ...]
    ticks: list[ShadowTick]
    chunks: list[ShadowChunk]
    human: list[dict[str, float]]
    divergence: dict[str, Any]
    execution: ShadowExecution | None = None  # pure diagnostics may omit hardware provenance


def divergence_flags(record: ShadowRecord, limit: float | None) -> list[bool]:
    """Per tick: does a chunk's action for it, at one of the horizons, differ from the human
    action by more than limit (any difference while limit is None)?"""
    bound = 0.0 if limit is None else limit
    flags = [False] * len(record.human)
    for chunk in record.chunks:
        for h in record.horizons:
            t = chunk.tick + h
            if h >= len(chunk.chunk) or t >= len(flags):
                continue
            human = record.human[t]
            flags[t] |= any(
                abs(value - human[key]) > bound
                for key, value in chunk.chunk[h].items()
                if key in human
            )
    return flags


def tick_rows(record: ShadowRecord, limit: float | None) -> list[dict[str, Any]]:
    """G3 TickRecord rows; the tap's tick numbers are kept, so a gap stays visible to the gate."""
    flags = divergence_flags(record, limit)
    return [
        {
            "tick": t.tick,
            "source": "SHADOW",
            "l_loop_ms": (t.t_send_end - t.t_loop_start) / NS_PER_MS,
            "shadow_divergence": flags[i] if i < len(flags) else False,
        }
        for i, t in enumerate(record.ticks)
    ]


def envelope_rows(record: ShadowRecord, check: FrameCheck) -> list[dict[str, Any]]:
    """G3 EnvelopeFrame rows: episode_ix = chunk index, frame = step within the chunk."""
    return [
        {"episode_ix": ix, "frame": step, "violations": sorted(check(action))}
        for ix, chunk in enumerate(record.chunks)
        for step, action in enumerate(chunk.chunk)
    ]


def injection_rows(
    root: Path, session_dir: Path, evidence_dirs: Sequence[Path]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """(G3 InjectionRecord rows, chain steps) from sealed evidence directories that a committed
    8e-row exit record (session exit/ first, then the repository's) binds by SHA256SUMS."""
    bound = {}
    for folder in (Path(session_dir) / EXIT_DIR, Path(root) / EXIT_DIR):
        for path in sorted(folder.glob("8e-row*.json")):
            record = load_exit_record(path)
            bound.setdefault(record.sha256sums_digest, record)
    rows, steps = [], []
    for evidence in map(Path, evidence_dirs):
        problems = verify_bundle(evidence)
        if problems:
            raise ValueError(f"{evidence}: evidence does not verify: {problems}")
        digest = sha256sums_digest(evidence)
        record = bound.get(digest)
        if record is None:
            raise ValueError(f"{evidence}: no 8e-row exit record binds SHA256SUMS {digest}")
        if record.outcome != "PASS":
            raise ValueError(f"{evidence}: bound exit record must be PASS, got {record.outcome}")
        lines = (evidence / "injections.jsonl").read_bytes().splitlines()
        rows += [
            InjectionRecord.model_validate_json(line).model_dump(mode="json") for line in lines
        ]
        steps.append(
            {
                "step": "injection_log",
                "criterion": record.criterion,
                "run_id": record.run_id,
                "sha256sums_digest": digest,
                "rows": len(lines),
            }
        )
    return rows, steps


def _write_jsonl(path: Path, rows: Iterable[Mapping[str, Any]]) -> None:
    path.write_bytes(b"".join(canonical_json_bytes(row) + b"\n" for row in rows))


def _shadow_packet(record: ShadowRecord, session_dir: Path) -> dict:
    """Require the exact execution packet captured with this SHADOW record."""
    try:
        execution = record.execution
        if execution is None:
            raise ValueError("execution binding missing")
        raw = (Path(session_dir) / "provenance.json").read_bytes()
        packet = json.loads(raw)
        auth = HwSession.model_validate_json(json.dumps(packet["authorization"]))
        captured = datetime.fromisoformat(execution.captured_at_utc)
        matches = (
            execution.provenance_sha256 == sha256_hex(raw)
            and execution.session_id == packet["session_id"]
            and execution.captured_at_utc == packet["captured_at_utc"]
            and execution.task == auth.task
            and record.checkpoint_sha256 == auth.checkpoint_digest
            and datetime.fromisoformat(auth.issued_at)
            <= captured
            < datetime.fromisoformat(auth.expires_at)
        )
        if not matches:
            raise ValueError("execution packet differs or permission did not cover capture")
    except (OSError, TypeError, ValueError, KeyError) as error:
        raise ValueError(f"SHADOW provenance: {error}") from error
    return packet


def write_promotion_bundle(
    bundle_dir: Path,
    shadow_path: Path,
    check: FrameCheck,
    injection_evidence: Sequence[Path],
    *,
    loop_bench: Path,
    root: Path,
    session_dir: Path,
    thresholds: Gate2Thresholds,
    divergence_limit: float | None,
    envelope_inputs: Mapping[str, Any],
) -> dict[str, Any]:
    """Write and seal the bundle; returns the stored verdict (G3's evaluate_promotion)."""
    from kedalion.bringup.loop_bench import load_bench
    from kedalion.safety.liveness import LivenessConfig

    block1 = Block1Config.from_yaml(Path(root) / "configs/bringup/block1.yaml")
    live = LivenessConfig.from_yaml(Path(root) / "configs/safety/liveness.yaml")
    budget = thresholds.promotion.chunk_turnaround
    if (block1.chunk_inference.budget_factor, block1.policy_feed.n_action_steps, live.loop_hz) != (
        budget.budget_factor,
        budget.n_action_steps,
        budget.fps,
    ):
        raise ValueError("runtime chunk budget differs from Gate 2 thresholds")
    shadow_bytes = Path(shadow_path).read_bytes()
    record = ShadowRecord.model_validate_json(shadow_bytes)
    packet = _shadow_packet(record, session_dir)
    bench, bench_packet = load_bench(loop_bench)
    for field in ("configs", "usb_map", "calibration_manifest"):
        if bench_packet["hardware_snapshot"].get(field) != packet["hardware_snapshot"].get(field):
            raise ValueError(f"loop-bench and SHADOW {field} snapshots differ")
    for rel in ("configs/bringup/block1.yaml", "configs/safety/liveness.yaml"):
        captured = packet["hardware_snapshot"]["configs"].get(rel, {})
        if captured.get("sha256") != sha256_hex((Path(root) / rel).read_bytes()):
            raise ValueError(f"captured chunk budget config differs or is missing: {rel}")
    for field in ("task", "checkpoint_digest"):
        if bench_packet["authorization"][field] != packet["authorization"][field]:
            raise ValueError(f"loop-bench and SHADOW authorized {field} differ")
    injections, injection_steps = injection_rows(root, session_dir, injection_evidence)
    frames = envelope_rows(record, check)
    bundle_dir = Path(bundle_dir)
    bundle_dir.mkdir(parents=True, exist_ok=False)
    header = {
        "kind": "PROMOTION",
        "checkpoint_digest": record.checkpoint_sha256,
        "gate_thresholds_digest": thresholds.digest(),
    }
    (bundle_dir / "promotion.json").write_bytes(canonical_json_bytes(header) + b"\n")
    _write_jsonl(
        bundle_dir / "ticks.jsonl", [*tick_rows(record, divergence_limit), *bench["ticks"]]
    )
    _write_jsonl(
        bundle_dir / "chunks.jsonl",
        [dict(chunk=i, t_start=c.t_start, t_end=c.t_end) for i, c in enumerate(record.chunks)],
    )
    _write_jsonl(bundle_dir / "envelope.jsonl", frames)
    _write_jsonl(bundle_dir / "injections.jsonl", injections)
    shadow_step = {
        "step": "shadow_record",
        "sha256": sha256_hex(shadow_bytes),
        "ticks": len(record.ticks),
        "chunks": len(record.chunks),
        "divergence_limit": divergence_limit,
        "execution": record.execution.model_dump(mode="json"),
    }
    envelope_step = {
        "step": "envelope_check",
        "frames": len(frames),
        "inputs": dict(envelope_inputs),
    }
    bench_step = {
        "step": "loop_bench_record",
        "sha256sums_digest": sha256sums_digest(loop_bench),
        "ticks": len(bench["ticks"]),
        "execution": bench["execution"],
    }
    return seal_hardware_bundle(
        bundle_dir,
        lambda d: evaluate_promotion(d, thresholds).to_json_dict(),
        [shadow_step, bench_step, envelope_step, *injection_steps],
        {"shadow": packet, "loop_bench": bench_packet},
    )


def envelope_check(args: argparse.Namespace) -> tuple[FrameCheck, dict[str, Any]]:
    """Violation reasons of one predicted frame from G6's replay gate (kedalion cage replay's
    model, cage, joint mapping, calibration ranges and payload; appendix Table 9), and the
    check's inputs by SHA-256 and number for the bundle's envelope step."""
    from kedalion.sim.cage_cli import _calibrations
    from kedalion.sim.replay_setup import build_replay

    setup = build_replay(
        args.arms,
        _calibrations(args.calibration),
        sim_config=args.sim_config,
        mapping=args.mapping,
        base_offset_m=args.base_offset_m,
        right_yaw_rad=args.right_yaw_rad,
        payload_kg=args.payload_kg,
    )
    return setup.violations, setup.inputs


def main(argv: Sequence[str] | None = None) -> int:
    from kedalion.sim.cage_cli import DEFAULT_MAPPING, DEFAULT_SIM_CONFIG

    parser = argparse.ArgumentParser(prog="promotion_bundle")
    parser.add_argument("--shadow", required=True, type=Path)
    parser.add_argument("--loop-bench", required=True, type=Path)
    parser.add_argument("--session-dir", required=True, type=Path)
    parser.add_argument("--injections", action="append", default=[], type=Path)
    parser.add_argument("--bundle-dir", required=True, type=Path)
    parser.add_argument("--arms", choices=("bimanual",), default="bimanual")
    parser.add_argument("--calibration", action="append", default=[], metavar="UNIT=PATH")
    parser.add_argument("--sim-config", default=DEFAULT_SIM_CONFIG)
    parser.add_argument("--mapping", default=DEFAULT_MAPPING)
    parser.add_argument("--base-offset-m", type=float, nargs=3, metavar=("X", "Y", "Z"))
    parser.add_argument("--right-yaw-rad", type=float)
    parser.add_argument("--payload-kg", type=float)
    parser.add_argument("--root", default=".", type=Path)
    args = parser.parse_args(argv)
    try:
        check, inputs = envelope_check(args)
        verdict = write_promotion_bundle(
            args.bundle_dir,
            args.shadow,
            check,
            args.injections,
            loop_bench=args.loop_bench,
            root=args.root,
            session_dir=args.session_dir,
            thresholds=Gate2Thresholds.from_yaml(args.root / DEFAULT_THRESHOLDS_PATH),
            divergence_limit=Block1Config.from_yaml(
                args.root / "configs/bringup/block1.yaml"
            ).shadow.divergence_limit,
            envelope_inputs=inputs,
        )
    except (OSError, ValueError, KeyError) as error:
        print(f"promotion_bundle: {error}")
        return 2
    print(json.dumps({k: verdict[k] for k in ("verdict", "driving_finding")}))
    print(f"sealed {args.bundle_dir / 'verdict.json'}")
    return 0 if verdict["verdict"] in ("PROVEN", "CONDITIONAL") else 1


if __name__ == "__main__":
    raise SystemExit(main())
