"""Trace the original frames of a synthetic CPU update path through numeric checkpoint receipts."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path, PurePosixPath

from kedalion.bringup.stage_a_lineage import _document
from kedalion.bringup.training_view import SCHEMA as VIEW_SCHEMA
from kedalion.bringup.training_view import _read
from kedalion.bringup.update_journal import (
    _digest,
    _natural,
    _require,
    audit_parquet,
    validate_context,
)
from kedalion.evidence.canonical import canonical_json_bytes, sha256_hex, strict_json_loads

SCHEMA = "kedalion.optimizer-path-review.v1"
WEIGHTS = "pretrained_model/model.safetensors"
RESTART_MEMBERS = {
    WEIGHTS,
    "pretrained_model/train_config.json",
    "training_state/optimizer_state.safetensors",
    "training_state/optimizer_param_groups.json",
    "training_state/rng_state.safetensors",
    "training_state/training_step.json",
}
BASE_FILES = {
    "expected-context.json",
    "selected-view.json",
    "attempt.json",
    "trainer-result.json",
    "checkpoints.json",
}


def _same(left, right):
    return canonical_json_bytes(left) == canonical_json_bytes(right)


def _inventory(doc, context, last):
    result = {}
    for name, members in doc.items():
        _require(re.fullmatch(r"[0-9]+", name), "nonnumeric checkpoint name")
        step = int(name)
        _require(
            0 < step <= context["end_step"] and step not in result,
            "invalid or duplicate numeric checkpoint",
        )
        _require(
            isinstance(members, dict) and RESTART_MEMBERS.issubset(members),
            "incomplete checkpoint member list",
        )
        for member, pin in members.items():
            path = PurePosixPath(member)
            _require(
                member
                and path.parts
                and not path.is_absolute()
                and ".." not in path.parts
                and str(path) == member
                and _digest(pin),
                "invalid checkpoint member or digest",
            )
        # LeRobot 0.6.1 save_training_step and write_json emit this byte representation.
        state = {"step": step, "num_processes": 1, "batch_size": context["batch_size"]}
        expected = sha256_hex(json.dumps(state, indent=4).encode("utf-8"))
        _require(
            members["training_state/training_step.json"] == expected,
            "numeric directory or run dimensions disagree with training step receipt",
        )
        result[step] = members
    _require(last in doc and int(last) == max(result), "last numeric checkpoint disagrees")
    return result


def _flags(attempt, context):
    flags = attempt.get("flags")
    _require(isinstance(flags, list) and all(isinstance(f, str) for f in flags), "missing flags")
    selected = {}
    for flag in flags:
        key, equal, value = flag.partition("=")
        _require(equal and key.startswith("--") and key not in selected, "ambiguous attempt flags")
        selected[key] = value
    if context["start_step"]:
        config = PurePosixPath(selected.get("--config_path", ""))
        parts = config.parts
        _require(
            selected.get("--resume") == "true"
            and not config.is_absolute()
            and ".." not in parts
            and len(parts) >= 4
            and parts[-4] == "checkpoints"
            and re.fullmatch(r"[0-9]+", parts[-3])
            and int(parts[-3]) == context["start_step"]
            and parts[-2:] == ("pretrained_model", "train_config.json"),
            "resume flags identify a different parent checkpoint",
        )
    else:
        _require(selected.get("--resume", "false") == "false", "fresh run flags request resume")
        for key, field in (
            ("--steps", "end_step"),
            ("--batch_size", "batch_size"),
            ("--policy.chunk_size", "chunk_size"),
            ("--dataset.episodes", "selected_episodes"),
        ):
            _require(
                key in selected and _same(strict_json_loads(selected[key]), context[field]),
                f"fresh attempt {key} differs from context",
            )


def _segment(root, spec, original, study_pin, journaled):
    _require(isinstance(spec, dict), "expected process-segment specification")
    name, pins = spec.get("folder"), spec.get("pins")
    _require(
        isinstance(name, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", name),
        "invalid process folder",
    )
    _require(isinstance(pins, dict), "missing independent segment pins")
    folder = root / name

    def doc(file):
        return _document(folder / file, pins.get(file))

    ctx = doc("expected-context.json")
    validate_context(ctx)
    start = ctx["start_step"]
    required = BASE_FILES | ({"journal.jsonl"} if journaled else set())
    if start:
        required.add("parent-members.json")
    _require(pins.keys() == required, "unexpected or missing segment member pin")
    if not journaled:
        _require(not (folder / "journal.jsonl").exists(), "baseline contains a journal")
    attempt, view = doc("attempt.json"), doc("selected-view.json")
    _require(
        ctx["process_id"] == attempt.get("process") == name
        and attempt.get("scope") == ctx["scope"]
        and attempt.get("study") == study_pin
        and _digest(attempt.get("generated_backbone_sha256"))
        and ctx["attempt_sha256"] == pins["attempt.json"]
        and ctx["selected_view_sha256"] == pins["selected-view.json"]
        and all(
            k in attempt and _same(attempt[k], ctx[k])
            for k in ("start_step", "end_step", "selected_view_sha256", "parent_checkpoint_sha256")
        )
        and attempt.get("mode") == ("resume" if start else "fresh"),
        "attempt or selected-view pins disagree with process context",
    )
    _flags(attempt, ctx)
    _require(
        view.get("schema_id") == VIEW_SCHEMA
        and isinstance(view.get("session_id"), str)
        and view["session_id"].strip()
        and _same(view.get("selected_episode_ids"), ctx["selected_episodes"])
        and isinstance(view.get("source_files"), dict),
        "invalid selected-view session or episode membership",
    )
    shard_pins = [
        pin
        for key, pin in view["source_files"].items()
        if key.startswith("data/") and key.endswith(".parquet")
    ]
    _require(shard_pins == [ctx["original_parquet_sha256"]], "single original shard mismatch")
    parent = None
    if start:
        _require(
            pins["parent-members.json"] == ctx["parent_checkpoint_sha256"], "parent pin differs"
        )
        parent = doc("parent-members.json")
    result = doc("trainer-result.json")
    _require(
        result.get("scope") == ctx["scope"]
        and result.get("phase") == name
        and type(result.get("stopped_after_publish")) is bool
        and isinstance(result.get("last_numeric_checkpoint"), str),
        "invalid trainer publication result",
    )
    checkpoints = _inventory(doc("checkpoints.json"), ctx, result["last_numeric_checkpoint"])
    if start:
        _require(
            checkpoints.get(start) == parent, "inherited checkpoint differs from restart parent"
        )
    report = None
    if journaled:
        report = audit_parquet(folder / "journal.jsonl", ctx, original)
        _require(report["journal_sha256"] == pins["journal.jsonl"], "journal pin differs")
        _require(
            not (result["stopped_after_publish"] and report["trainer_exit"] == 0),
            "successful trainer terminal contradicts stopped process result",
        )
    return {
        "context": ctx,
        "attempt": attempt,
        "session_id": view["session_id"],
        "checkpoints": checkpoints,
        "publication": result,
        "journal": report,
        "parent": parent,
    }


def _common(segment):
    ctx = segment["context"]
    return [
        segment["session_id"],
        segment["attempt"]["study"],
        segment["attempt"]["generated_backbone_sha256"],
        *[
            ctx[k]
            for k in (
                "selected_view_sha256",
                "original_parquet_sha256",
                "selected_episodes",
                "batch_size",
                "chunk_size",
                "end_step",
            )
        ],
    ]


def _gaps(steps, end):
    gaps, previous = [], 0
    for step in sorted(steps):
        if previous + 1 < step:
            gaps.append([previous + 1, step - 1])
        previous = step
    if previous < end:
        gaps.append([previous + 1, end])
    return gaps


def _select(segments, specs, end):
    chosen, snapshots, processes = {}, {}, []
    previous, parent_id = 0, None
    for segment, spec in zip(segments, specs, strict=True):
        ctx, report = segment["context"], segment["journal"]
        through = spec.get("through_step")
        _require(
            _natural(through)
            and previous == ctx["start_step"] < through <= end
            and through in segment["checkpoints"],
            "path step intervals or published checkpoint cutpoints disagree",
        )
        if previous:
            _require(
                segment["parent"] == snapshots[previous], "parent checkpoint member map differs"
            )
            for step, members in segment["checkpoints"].items():
                if step <= previous:
                    _require(snapshots.get(step) == members, "contradictory inherited checkpoint")
        for update in report["updates"]:
            if update["status"] == "COMPLETED":
                step = update["step"]
                _require(
                    previous < step <= through and step not in chosen, "overlap past path cutpoint"
                )
                chosen[step] = {
                    "step": step,
                    "process_id": ctx["process_id"],
                    "rows": update["rows"],
                }
        snapshots.update(
            {i: m for i, m in segment["checkpoints"].items() if previous < i <= through}
        )
        processes.append(
            {
                "process_id": ctx["process_id"],
                "parent_process_id": parent_id,
                "attempt_sha256": ctx["attempt_sha256"],
                "parent_checkpoint_sha256": ctx["parent_checkpoint_sha256"],
                "through_step": through,
                "journal_status": report["status"],
                "requested_updates": report["requested_updates"],
                "observed_updates": report["observed_updates"],
                "completed_updates": report["completed_updates"],
                "source_verified_updates": report["source_verified_updates"],
                "missing_step_ranges": report["missing_step_ranges"],
                "trainer_exit": report["trainer_exit"],
                "journal_sha256": report["journal_sha256"],
                "publication": segment["publication"],
            }
        )
        previous, parent_id = through, ctx["process_id"]
    _require(previous == end, "chosen path does not end at requested numeric checkpoint")
    return chosen, snapshots, processes


def _control(segment, snapshots, chosen):
    comparison = []
    for step in sorted(snapshots.keys() | segment["checkpoints"].keys()):
        a, b = snapshots.get(step), segment["checkpoints"].get(step)
        changed = None
        if a is not None and b is not None:
            changed = sorted(k for k in a.keys() | b.keys() if a.get(k) != b.get(k))
        comparison.append(
            {
                "step": step,
                "path_has_checkpoint": a is not None,
                "control_has_checkpoint": b is not None,
                "weights_equal": None if changed is None else WEIGHTS not in changed,
                "changed_members": changed,
            }
        )
    report = segment["journal"]
    out = {
        "process_id": segment["context"]["process_id"],
        "attempt_sha256": segment["context"]["attempt_sha256"],
        "batch_observation": "UNAVAILABLE" if report is None else report["status"],
        "checkpoint_comparison": comparison,
    }
    if report is not None:
        reference = {u["step"]: u["rows"] for u in report["updates"] if u["status"] == "COMPLETED"}
        steps = sorted(chosen.keys() | reference.keys())
        out["compared_steps"] = steps
        out["ordered_original_rows_equal"] = [
            chosen[i]["rows"] == reference[i] if i in chosen and i in reference else None
            for i in steps
        ]
    return out


def audit_path(root, plan, plan_sha256, original_parquet):
    """Recheck the pinned inputs and the published connection between consecutive processes."""
    p = _document(plan, plan_sha256)
    end = p.get("end_step")
    specs = p.get("path")
    _require(
        p.get("schema_id") == SCHEMA
        and p.get("scope") == "SIMULATION_ONLY"
        and _natural(end)
        and end > 0
        and isinstance(specs, list)
        and specs,
        "invalid selected path review plan",
    )
    _require(original_parquet is not None, "original Parquet is required to audit a process path")
    study_pin = sha256_hex(_read(root / "design.json"))
    branch = [_segment(root, s, original_parquet, study_pin, True) for s in specs]
    comparison = {
        name: _segment(root, p[name], original_parquet, study_pin, name == "reference")
        for name in ("reference", "baseline")
        if name in p
    }
    segments = [*branch, *comparison.values()]
    for segment in segments:
        _require(
            _common(segment) == _common(branch[0]), "different session, view or training context"
        )
    _require(branch[0]["context"]["end_step"] == end, "end step differs from process request")
    for field in ("process_id", "attempt_sha256"):
        _require(
            len({s["context"][field] for s in segments}) == len(segments),
            "duplicate process or attempt",
        )
    for c in comparison.values():
        _require(c["context"]["start_step"] == 0, "uninterrupted control must start at step zero")
    chosen, snapshots, processes = _select(branch, specs, end)
    gaps = _gaps(chosen, end)
    return {
        "schema_id": "kedalion.optimizer-path-report.v1",
        "scope": p["scope"],
        "plan_sha256": plan_sha256,
        "study_sha256": study_pin,
        "session_id": branch[0]["session_id"],
        "selected_view_sha256": branch[0]["context"]["selected_view_sha256"],
        "original_parquet_sha256": branch[0]["context"]["original_parquet_sha256"],
        "step_coverage": "INCOMPLETE_SELECTED_PATH" if gaps else "COMPLETE_SELECTED_PATH",
        "requested_updates": end,
        "verified_updates": len(chosen),
        "missing_step_ranges": gaps,
        "path": processes,
        "chosen_steps": [chosen[i] for i in sorted(chosen)],
        **{k: _control(c, snapshots, chosen) for k, c in comparison.items()},
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--plan-sha256", required=True)
    parser.add_argument("--original-parquet", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        result = audit_path(**vars(args))
        print(canonical_json_bytes(result).decode())
        return 0 if result["step_coverage"] == "COMPLETE_SELECTED_PATH" else 2
    except (ValueError, OSError) as exc:
        print(f"update path refused: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
