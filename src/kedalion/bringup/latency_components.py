"""Read the four Table 7d latency sources for one selected evaluation slot, offline."""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter
from dataclasses import asdict
from pathlib import Path

from kedalion.bringup import camera_latency
from kedalion.bringup.intervention_report import _read_bound, _rows, _slot_sources, _source_digests
from kedalion.bringup.rollout_journal import normalize
from kedalion.bringup.timing import ACT_FORWARD_SCOPE, NS_PER_MS, summarize
from kedalion.evidence.bundle import verify_bundle
from kedalion.evidence.canonical import sha256_hex, strict_json_loads
from kedalion.exit_criteria import load_exit_record, sha256sums_digest
from kedalion.gates.post_session import RolloutRecord, SessionHeader
from kedalion.safety.config import load_yaml

HEX = re.compile(r"[0-9a-f]{64}")
INFER = "block1-05-act-chunk-inference"


def _summary(ms):
    stats = summarize(ms) if ms else None
    return {
        "n": len(ms),
        "p50_ms": stats.p50 if stats else None,
        "p99_ms": stats.p99 if stats else None,
        "max_ms": stats.max if stats else None,
    }


def _regular_time(value):
    if value is not None and (type(value) is not int or value < 0):
        raise ValueError("timestamp must be a nonnegative integer or null")
    return value


def _camera_names(tick):
    return {
        k.removeprefix("t_cam_") for k in tick if k.startswith("t_cam_") and k != "t_cam_snapshot"
    }


def _returned_matches(tick):
    if "returned_frame_matches_snapshot" not in tick:
        return None
    matches = tick["returned_frame_matches_snapshot"]
    if (
        not isinstance(matches, dict)
        or matches.keys() != _camera_names(tick)
        or any(value is not None and type(value) is not bool for value in matches.values())
    ):
        raise ValueError("returned-frame identity flags must cover this tick's camera streams")
    return matches


def _slot_windows(ticks, index):
    cameras = sorted({name for tick in ticks for name in _camera_names(tick)})
    loop, ages = [], {name: [] for name in cameras}
    loop_missing = Counter()
    missed = {name: Counter() for name in cameras}
    returned_ages = {name: [] for name in cameras}
    returned_missing = {name: Counter() for name in cameras}
    previous = None
    for n, tick in enumerate(ticks):
        if (
            type(tick.get("tick")) is not int
            or tick["tick"] != n
            or tick.get("phase") != "rollout"
            or type(tick.get("episode_index")) is not int
            or tick["episode_index"] != index
        ):
            raise ValueError("source is not the selected contiguous rollout episode")
        start, read, snapshot, send, end = (
            _regular_time(tick.get(key))
            for key in (
                "t_loop_start",
                "t_bus_read_end",
                "t_cam_snapshot",
                "t_send_start",
                "t_send_end",
            )
        )
        known = [t for t in (start, read, snapshot, send, end) if t is not None]
        if known != sorted(known) or (known and previous is not None and known[0] < previous):
            raise ValueError("noncausal or overlapping rollout timestamps")
        if known:
            previous = known[-1]
        if end is None:
            loop_missing["no_completed_write"] += 1
        elif (
            start is None
            or send is None
            or not isinstance(tick.get("a_clamped"), dict)
            or not tick["a_clamped"]
        ):
            loop_missing["incomplete_write_evidence"] += 1
        else:
            loop.append((end - start) / NS_PER_MS)
        matches = _returned_matches(tick)
        for name in cameras:
            stamp = _regular_time(tick.get("t_cam_" + name))
            if stamp is not None and snapshot is not None and stamp > snapshot:
                raise ValueError(f"{name}: arrival stamp follows its snapshot")
            failed = tick.get("read_error") is not None
            frame_proof = (
                stamp is not None
                and snapshot is not None
                and HEX.fullmatch(str(tick.get(f"cam_{name}_hash", "")))
            )
            if failed:
                missed[name]["failed_observation"] += 1
            elif frame_proof:
                ages[name].append((snapshot - stamp) / NS_PER_MS)
            else:
                missed[name]["missing_frame_or_stamp"] += 1

            if matches is None:
                returned_missing[name]["legacy_no_identity"] += 1
            elif matches.get(name) is True:
                if failed or not frame_proof or read is None or stamp > read:
                    raise ValueError(
                        f"{name}: matched returned frame conflicts with observation timing"
                    )
                returned_ages[name].append((read - stamp) / NS_PER_MS)
            elif failed:
                returned_missing[name]["failed_observation"] += 1
            elif matches.get(name) is False:
                returned_missing[name]["different_returned_array"] += 1
            else:
                returned_missing[name]["frame_identity_unavailable"] += 1
    return (
        {
            **_summary(loop),
            "ticks": len(ticks),
            "excluded": dict(loop_missing),
            "source": "evaluation rollout host tick start to successful send_action return",
        },
        {
            "consumed_frame_identity": "unavailable",
            "scope": "host returned observation and later latest-frame snapshot",
            "returned_observation_window": "matched host arrival to wrapped observation return",
            "policy_consumption_age_ms": None,
            "returned_observation_age_by_camera": {
                name: {
                    **_summary(values),
                    "ticks": len(ticks),
                    "excluded": dict(returned_missing[name]),
                }
                for name, values in returned_ages.items()
            },
            "camera_inventory": "names observed in the selected sidecar",
            "snapshot_age_by_camera": {
                name: {**_summary(values), "ticks": len(ticks), "excluded": dict(missed[name])}
                for name, values in ages.items()
            },
        },
    )


def _reference(args, criterion):
    path, directory = args
    record = load_exit_record(path)
    if (
        record.criterion != criterion
        or record.verifier_exit_code != 0
        or record.sha256sums_digest != sha256sums_digest(directory)
    ):
        raise ValueError(f"{criterion}: supplied exit record does not bind this measurement")
    problems = verify_bundle(directory)
    if problems:
        raise ValueError(f"{criterion}: {problems[0]}")
    return (
        record,
        directory,
        {
            "criterion": criterion,
            "run_id": record.run_id,
            "outcome": record.outcome,
            "exit_record_sha256": sha256_hex(path.read_bytes()),
            "sha256sums_digest": record.sha256sums_digest,
        },
    )


def forward_summary_method(values, stored, method):
    """Reproduce the archived summary before attributing the underlying samples."""
    exact_method = "exact-decimal-nearest-rank"
    if method not in (None, exact_method):
        raise ValueError("unknown archived forward timing percentile method")
    if asdict(summarize(values)) == stored:
        return exact_method if method else "unversioned-agrees-with-exact-rank"
    if method is None:
        # Pre-method v2 used the binary-float order of operations shown here.
        ordered = sorted(values)
        historical = {"n": len(values), "max": ordered[-1]}
        for key, percent in (("p50", 50), ("p99", 99), ("p999", 99.9)):
            historical[key] = ordered[math.ceil(percent / 100 * len(ordered)) - 1]
        if historical == stored:
            return "historical-float-nearest-rank"
    raise ValueError("forward summary differs from the recorded durations and rank method")


def _inference(pair, checkpoint):
    if pair is None:
        return {
            **_summary([]),
            "status": "UNAVAILABLE",
            "reason": "no timed checkpoint record supplied",
        }
    record, directory, source = _reference(pair, INFER)
    payload = strict_json_loads((directory / "inference_timing.json").read_bytes())
    ms = payload["ms"]
    keys = ("p50", "p99", "p999", "max")
    if (
        type(ms.get("n")) is not int
        or ms["n"] <= 0
        or any(
            not isinstance(ms.get(k), (int, float))
            or isinstance(ms[k], bool)
            or not math.isfinite(ms[k])
            or ms[k] < 0
            for k in keys
        )
        or sorted(ms[k] for k in keys) != [ms[k] for k in keys]
        or record.comparator != "<="
        or record.measured_value != ms["p99"]
        or record.threshold != payload["budget_ms"]
        or record.unit != "ms"
    ):
        raise ValueError("inference summary conflicts with measured record")
    if "schema_id" not in payload and not any(
        k in payload for k in ("checkpoint_sha256", "warmup_calls", "forward_ms", "scope")
    ):
        return {
            **_summary([]),
            "status": "UNATTRIBUTED_SUMMARY",
            "source": source,
            "reason": "legacy record omits checkpoint digest, actual warmups and forward samples",
            "legacy_unattributed": ms,
            "legacy_condition": payload.get("condition"),
        }
    if (
        payload.get("schema_id") != "kedalion.act-forward-timing.v2"
        or payload.get("checkpoint_sha256") != checkpoint
        or payload.get("scope") != ACT_FORWARD_SCOPE
        or type(payload.get("warmup_calls")) is not int
        or payload["warmup_calls"] < 100
    ):
        raise ValueError("forward timing scope, checkpoint or warmup count differs from Table 7d")
    values = payload["forward_ms"]
    if (
        not isinstance(values, list)
        or len(values) < 1000
        or any(
            isinstance(v, bool) or not isinstance(v, (float, int)) or not math.isfinite(v) or v < 0
            for v in values
        )
    ):
        raise ValueError("Table 7d needs at least 1,000 forward calls and an exact derived summary")
    method = forward_summary_method(values, ms, payload.get("percentile_method"))
    return {
        **_summary(values),
        "archive_percentile_method": method,
        "status": "MEASURED_OFFLINE",
        "source": source,
        "checkpoint_sha256": checkpoint,
        "scope": payload["scope"],
        "warmup_calls": payload["warmup_calls"],
        "torch": payload["torch"],
    }


def _camera(pair, observers):
    if pair is None:
        if observers:
            raise ValueError("render-delay evidence needs an accompanying QR record")
        return {"status": "UNAVAILABLE", "cameras": {}, "reason": "no rolling-QR record supplied"}
    record, directory, source = _reference(pair, camera_latency.CRITERION)
    cap = strict_json_loads((directory / "capture.json").read_bytes())
    limit = load_yaml(directory / "camera_latency.yaml")["min_frames"]
    # Table 6 one-time commissioning requires at least 120 decodes from each camera.
    if (
        type(limit) is not int
        or limit < 120
        or record.threshold != limit
        or record.comparator != "record"
        or record.unit != "decoded frames per camera"
    ):
        raise ValueError("invalid Table 6 camera timing protocol")
    rebuilt = camera_latency.report(directory, cap, limit)
    if rebuilt != strict_json_loads(
        (directory / "camera_latency.json").read_bytes()
    ) or record.measured_value != min(v["frames"] for v in rebuilt["cameras"].values()):
        raise ValueError("QR source does not reproduce its retained summary")
    seen = set()
    available = {sha256_hex(path.read_bytes()) for path in observers}
    cams = {}
    for name, v in rebuilt["cameras"].items():
        stamp = v["identity"]["render_delay_evidence_sha256"]
        seen.add(stamp)
        cams[name] = {
            **_summary(v["render_corrected_ms"]),
            "mean_ms": v["mean_ms"],
            "mean_ms_label": v["mean_ms_label"],
            "sd_ms": v["sd_ms"],
            "identity": v["identity"],
            "observer_bytes_verified": stamp in available,
            "same_physical_unit_as_slot_verified": False,
        }
    if available - seen:
        raise ValueError(
            "render-delay observer file has no matching digest in the supplied QR source"
        )
    return {
        "status": "OFFLINE_CAMERA_REFERENCE",
        "source": source,
        "method": rebuilt["method"],
        "captured_at_utc": rebuilt["captured_at_utc"],
        "cameras": cams,
    }


def latency_report(
    bundle: Path,
    evaluation_dir: Path,
    sessions_dir: Path,
    *,
    slot: int,
    session: str,
    checkpoint: str,
    inference=None,
    qr=None,
    observers=(),
):
    if (
        type(slot) is not int
        or slot < 0
        or not re.fullmatch("[a-z0-9][a-z0-9-]{0,63}", session)
        or not HEX.fullmatch(checkpoint)
    ):
        raise ValueError(
            "supply an evaluation slot, a local session ID and the full checkpoint SHA-256"
        )
    problems = verify_bundle(bundle)
    if problems:
        raise ValueError(f"evaluation bundle: {problems[0]}")
    SessionHeader.model_validate(strict_json_loads((bundle / "session.json").read_bytes()))
    rollouts = [
        RolloutRecord.model_validate(r) for r in _rows((bundle / "rollouts.jsonl").read_bytes())
    ]
    if [r.episode_ix for r in rollouts] != list(range(len(rollouts))) or slot >= len(rollouts):
        raise ValueError("requested slot is outside the ordered evaluation block")
    expected = rollouts[slot]
    launcher_file = f"rollouts/slot_{slot:03d}.json"
    digests, transition_steps = _source_digests(bundle)
    if launcher_file not in digests:
        raise ValueError("missing evaluation launcher source binding")
    launcher = strict_json_loads(
        _read_bound(evaluation_dir.resolve(), launcher_file, digests[launcher_file])
    )
    if (
        type(launcher["order"]) is not int
        or launcher["order"] != slot
        or launcher.get("session_id") != session
        or launcher["checkpoint_sha256"] != checkpoint
        or expected.checkpoint_digest != checkpoint
        or launcher["alias"] != expected.alias
        or launcher["ic_id"] != expected.ic_id
        or launcher["started_at_utc"] != expected.started_at_utc
    ):
        raise ValueError(
            "requested scope conflicts with the original launcher or evaluated episode"
        )
    digest = launcher.get("sidecar_sha256")
    sidecar, edge_bytes, index = _slot_sources(
        launcher, sessions_dir.resolve(), transition_steps, slot, set()
    )
    ticks, journal = normalize(
        _rows(sidecar) if sidecar is not None else [], edge_bytes, expected_episode=index
    )
    loop, age = _slot_windows(ticks, index)
    return {
        "schema_id": "kedalion.slot-latency-components.v1",
        "slot": slot,
        "session_id": session,
        "condition": expected.condition,
        "alias": expected.alias,
        "ic_id": expected.ic_id,
        "checkpoint_sha256": checkpoint,
        "sources": {
            "evaluation_sha256sums_digest": sha256sums_digest(bundle),
            "launcher_sha256": digests[launcher_file],
            "sidecar_sha256": digest,
            **({"transitions_sha256": launcher.get("transitions_sha256")} if journal else {}),
        },
        "quantile_method": "nearest rank",
        **({"rollout_journal": journal} if journal else {}),
        "L_loop": loop,
        "L_frame_age": age,
        "L_infer": _inference(inference, checkpoint),
        "L_cam": _camera(qr, observers),
        "sensor_to_actuation_total_ms": None,
        "servo_latency_ms": None,
    }


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("bundle", "evaluation-dir", "sessions-dir"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--slot", type=int, required=True)
    p.add_argument("--session-id", required=True)
    p.add_argument("--checkpoint-sha256", required=True)
    for ref in ("inference", "qr"):
        p.add_argument("--" + ref, nargs=2, type=Path, metavar=("EXIT_RECORD", "SEALED_DIR"))
    p.add_argument("--render-observer", action="append", type=Path, default=[])
    args = p.parse_args(argv)
    try:
        result = latency_report(
            args.bundle,
            args.evaluation_dir,
            args.sessions_dir,
            slot=args.slot,
            session=args.session_id,
            checkpoint=args.checkpoint_sha256,
            inference=args.inference,
            qr=args.qr,
            observers=args.render_observer,
        )
    except (KeyError, ValueError, TypeError, OSError, AttributeError) as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
