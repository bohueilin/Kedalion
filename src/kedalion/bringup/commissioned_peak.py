"""Measure and freeze the Table 6 follower velocity bound from reviewer-kept pilot sidecars.

The historical field name follower_commissioned_peak_deg_s stores the already-margined
bound under Run 3 P1-10: 1.25 times the observed peak, not the raw peak. Both values and
the original sidecar bytes are sealed; freeze re-derives them before changing Gate 1.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from kedalion.bringup.evidence import record_measurement, seal_measurement
from kedalion.bringup.freeze import RULES, FreezeRefused, bound_record, freeze
from kedalion.bringup.gate1_sidecar import read_raw_ticks
from kedalion.evidence.canonical import sha256_hex
from kedalion.gates.episode_qa import EpisodeQAConfig
from kedalion.gates.qa_metrics import intervals, joint_matches, step_magnitudes, unwrap_deg
from kedalion.safety.config import load_yaml

QA_CONFIG = "configs/gates/episode_qa.yaml"
CRITERION = "block1-17-commissioned-peak"
NS_PER_S = 1_000_000_000  # unit conversion


def peak_report(captures, cfg: EpisodeQAConfig, rules):
    """Peak observed joint speed; each capture has its own time and unwrap origin."""
    factor = float(rules["factor"])
    if not math.isfinite(factor) or factor <= 0:
        raise ValueError("commissioned peak factor must be positive and finite")
    keys = {
        f"{side}_{joint}.pos" for side in ("left", "right") for joint in cfg.spike_joint_suffixes
    }
    peak, count = 0.0, 0
    if not captures:
        raise ValueError("no commissioning teleop captures")
    for ticks in captures:
        if any("COMMISSIONING_FK" in t.get("flags", ()) for t in ticks):
            raise ValueError("COMMISSIONING_FK capture cannot supply the commissioned peak")
        if len(ticks) < 2:
            raise ValueError("each commissioning capture needs consecutive position samples")
        if any(t.get("read_error") or t.get("t_send_end") is None for t in ticks):
            raise ValueError("commissioning capture contains a failed read or missing action")
        if any(
            not isinstance(t.get("q_follower"), dict) or not keys <= t["q_follower"].keys()
            for t in ticks
        ):
            raise ValueError("commissioning capture needs every arm joint of both followers")
        stamps = [float(t["t_loop_start"]) / NS_PER_S for t in ticks]
        dt = intervals(stamps)
        if not all(math.isfinite(t) for t in stamps) or any(t <= 0 for t in dt):
            raise ValueError("commissioning timestamps must be finite and strictly increasing")
        for key in sorted(keys):
            q = [float(t["q_follower"][key]) for t in ticks]
            if not all(math.isfinite(value) for value in q):
                raise ValueError("commissioning joint positions must be finite")
            if joint_matches(key.removesuffix(".pos"), cfg.unwrap_joint_suffixes):
                q = unwrap_deg(q)
            peak = max(
                peak,
                max(step / elapsed for step, elapsed in zip(step_magnitudes(q), dt, strict=True)),
            )
        count += len(ticks)
    threshold = factor * peak
    if not math.isfinite(threshold) or threshold <= 0:
        raise ValueError("commissioning capture has no positive finite follower velocity peak")
    return {
        "qa_gate_version": cfg.qa_gate_version,
        "captures": len(captures),
        "ticks": count,
        "peak_deg_s": peak,
        "threshold_deg_s": threshold,
    }


def pilot_peak_report(captures, review, cfg, rules):
    if not review or any(label not in ("keep", "reject") for label in review.values()):
        raise ValueError("review needs keep or reject for every pilot episode")
    kept = sorted(int(k) for k, label in review.items() if label == "keep")
    minimum = rules["pilot"]["min_kept_episodes"]
    if len(kept) < minimum:
        raise ValueError(f"need {minimum} kept pilot episodes")
    if len(captures) != len(kept) or any(
        not ticks or any(t.get("episode_index") != index for t in ticks)
        for index, ticks in zip(kept, captures, strict=True)
    ):
        raise ValueError("pilot sidecar episode indices must match the kept review")
    return peak_report(captures, cfg, rules["commissioned_peak"]) | {"kept": kept}


def measure(root, session_dir, review_path, evidence_dir, run_id):
    root, evidence_dir = Path(root), Path(evidence_dir)
    review = json.loads(Path(review_path).read_bytes())
    sources = [
        Path(session_dir) / "sidecar" / f"episode_{int(k):06d}.jsonl"
        for k in sorted(review, key=int)
        if review[k] == "keep"
    ]
    report = pilot_peak_report(
        [read_raw_ticks(path) for path in sources],
        review,
        EpisodeQAConfig.from_yaml(root / QA_CONFIG),
        load_yaml(root / RULES),
    )
    files = {f"sidecar_{k:03d}.jsonl": path for k, path in enumerate(sources)}
    files |= {"episode_qa.yaml": root / QA_CONFIG, "freeze_rules.yaml": root / RULES}
    seal_measurement(evidence_dir, {"peak.json": report, "review.json": review}, files)
    record, path = record_measurement(
        root,
        evidence_dir,
        criterion=CRITERION,
        threshold="TBD-measure",
        comparator="record",
        unit="deg/s",
        label="TBD-measure appendix Table 6: commissioned follower velocity bound",
        measured_value=report["threshold_deg_s"],
        run_id=run_id,
    )
    return record, path, report


def freeze_peak(root, evidence_dir, frozen_by):
    root, evidence_dir = Path(root), Path(evidence_dir)
    record = bound_record(root, CRITERION, evidence_dir)
    for current, sealed in ((QA_CONFIG, "episode_qa.yaml"), (RULES, "freeze_rules.yaml")):
        if sha256_hex((root / current).read_bytes()) != sha256_hex(
            (evidence_dir / sealed).read_bytes()
        ):
            raise FreezeRefused(f"{current} changed since commissioning measurement; remeasure")
    report = json.loads((evidence_dir / "peak.json").read_bytes())
    derived = pilot_peak_report(
        [read_raw_ticks(path) for path in sorted(evidence_dir.glob("sidecar_*.jsonl"))],
        json.loads((evidence_dir / "review.json").read_bytes()),
        EpisodeQAConfig.from_yaml(root / QA_CONFIG),
        load_yaml(root / RULES),
    )
    if report != derived:
        raise FreezeRefused("peak.json does not re-derive from the sealed sidecars")
    return freeze(
        root,
        QA_CONFIG,
        "qa_gate_version",
        {("follower_commissioned_peak_deg_s",): report["threshold_deg_s"]},
        {CRITERION: record},
        check=EpisodeQAConfig.from_yaml,
        frozen_by=frozen_by,
    )


def main(argv=None):
    parser = argparse.ArgumentParser(prog="commissioned_peak")
    sub = parser.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("measure")
    m.add_argument("--session-dir", required=True, type=Path)
    m.add_argument("--review", required=True, type=Path)
    m.add_argument("--run-id", required=True)
    sub.add_parser("freeze").add_argument("--frozen-by", required=True)
    for p in sub.choices.values():
        p.add_argument("--root", default=".", type=Path)
        p.add_argument("--evidence-dir", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        if args.cmd == "measure":
            record, path, report = measure(
                args.root, args.session_dir, args.review, args.evidence_dir, args.run_id
            )
            print(json.dumps(report))
            print(f"{record.outcome} {path.as_posix()}")
        else:
            entry = freeze_peak(args.root, args.evidence_dir, args.frozen_by)
            print(f"froze {entry['config']} {entry['version'][0]} -> {entry['version'][1]}")
    except (OSError, ValueError, KeyError, FreezeRefused) as error:
        print(f"commissioned_peak: {error}")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
