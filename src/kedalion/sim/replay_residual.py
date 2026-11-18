"""Score or reproduce the held-out Table 9 free-space replay, offline."""

import argparse
import sys
from pathlib import Path

from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from kedalion.sim import replay_prereg_freeze
from kedalion.sim.replay_index import publish_new
from kedalion.sim.replay_plant import predict_segment
from kedalion.sim.replay_residual_score import ResidualScores
from kedalion.sim.replay_residual_setup import prepare_model
from kedalion.sim.replay_segments import segment_episode
from kedalion.sim.replay_study_inputs import load_study


def _report(args):
    if args.max_substeps < 1:
        raise ValueError("max-substeps must be a positive computational budget per segment")
    source = replay_prereg_freeze._source_commit()
    study = load_study(args.receipt, args.sha256, args.inputs, args.sessions_dir)
    if study.manifest_sha256 != args.inputs_sha256:
        raise ValueError("study inputs differ from the independently retained manifest digest")
    model, units, setup = prepare_model(
        args.setup_root, {session.calibration_hash for session in study.sessions}
    )
    scores = ResidualScores(study.spec)
    sessions = []
    for session in study.sessions:
        episodes = []
        for ep in session.episodes:
            partition = segment_episode(
                ep.rows,
                study.spec.recording_mode,
                ep.free_space_ticks,
                study.spec.min_segment_ticks,
            )
            scored = 0
            initialized = 0
            for segment in partition.segments:
                if session.split == "development":
                    continue
                initialized += 1
                if len(segment) == 1:
                    continue
                predictions = predict_segment(model, units, segment, max_substeps=args.max_substeps)
                scores.add_segment(session.session_id, ep.episode_index, segment, predictions)
                scored += len(segment) - 1
            episodes.append(
                {
                    "episode_index": ep.episode_index,
                    "sidecar_sha256": ep.sidecar_sha256,
                    "observed_ticks": len(ep.rows),
                    "linked_timeout_hold_writes": sum(
                        "replay_followup_hold_write" in row for row in ep.rows
                    ),
                    "missing_tick_ids": partition.missing_ticks,
                    "excluded_by_reason": partition.excluded,
                    "eligible_ticks": sum(map(len, partition.segments)),
                    "initialization_ticks": initialized,
                    "scored_ticks": scored,
                }
            )
        sessions.append(
            {
                "session_id": session.session_id,
                "split": session.split,
                "started_at_utc": session.started_at_utc,
                "metadata_sha256": session.metadata_sha256,
                "registers_sha256": session.registers_sha256,
                "transitions_sha256": session.transitions_sha256,
                "episodes": episodes,
            }
        )
    return {
        "schema_id": "kedalion.replay-residual-report.v1",
        "scope": "SIMULATION_ONLY",
        "deployment_permission": "NONE",
        "scoring_commit": source,
        "receipt_sha256": args.sha256,
        "inputs_sha256": study.manifest_sha256,
        "spec_id": study.spec.spec_id,
        "spec_commit": study.receipt["source_commit"],
        "frozen_at_utc": study.receipt["frozen_at_utc"],
        "recording_mode": study.spec.recording_mode,
        "register_profile": study.spec.register_profile,
        "register_readback": study.sessions[0].register_profile,
        "source_rule": study.spec.source_rule,
        "segment_rule": study.spec.segment_rule,
        "alignment_rule": study.spec.alignment_rule,
        "max_substeps_per_segment": args.max_substeps,
        "plant": "two independent single-arm scenes, inherited actuators and table, no object",
        "evidence_limit": (
            "Owner attests free space and session starts. "
            "Physical contact and permission are outside this comparison."
        ),
        "setup": setup,
        "sessions": sessions,
        "score": scores.report(),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["score", "verify"])
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--sha256", required=True, help="independently retained receipt digest")
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--inputs-sha256", required=True, help="digest retained before scoring")
    parser.add_argument("--sessions-dir", type=Path, required=True)
    parser.add_argument("--setup-root", type=Path, default=Path.cwd())
    parser.add_argument("--max-substeps", type=int, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.action == "score":
            if args.report.exists() or args.report.is_symlink():
                raise ValueError("report destination already exists")
            if args.report.resolve().is_relative_to(args.sessions_dir.resolve()):
                raise ValueError("choose a report destination outside the source session archive")
        report = _report(args)
        raw = canonical_json_line(report)
        if args.action == "score":
            publish_new(args.report, raw)
        elif args.report.read_bytes() != raw:
            raise ValueError("stored report differs from replay of these inputs")
    except (ValueError, OSError, KeyError, OverflowError) as error:
        print(f"REFUSED: {error}", file=sys.stderr)
        return 2
    verb = "WROTE" if args.action == "score" else "VERIFIED"
    counts = report["score"]["counts"]
    print(
        f"{verb} {report['score']['outcome']}  {counts['scored_ticks']} predicted ticks "
        f"over {counts['segments']} held-out segments  sha256={sha256_hex(raw)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
