"""Review declared whole-file Task 1 grading presentations and their original first votes."""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import sys
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

from kedalion.bringup.grade_seal import GRADES_DIR, UNBLINDING, _publish_once, parse_grade_rows
from kedalion.bringup.grader_agreement import verified_grading_inputs
from kedalion.bringup.task1_milestones import STAGES, milestone_report
from kedalion.bringup.training_view import _identity, _open
from kedalion.evidence.canonical import (
    canonical_digest,
    canonical_json_line,
    sha256_hex,
    strict_json_loads,
)

FIELD = "task1_presentation"
FORMAT = "ordered-whole-view-exports.v1"
LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
DIGEST = re.compile(r"[0-9a-f]{64}")


def _views(views, sealed):
    if type(views) is not list or not views:
        raise ValueError("declare every presented whole view in order")
    roles, names = set(), set()
    for entry in views:
        keys = {"role", "file", "bytes", "sha256"} if sealed else {"role", "file"}
        if type(entry) is not dict or set(entry) != keys:
            raise ValueError("views require named whole files; export presentation segments first")
        role, name = entry["role"], entry["file"]
        if not isinstance(role, str) or not LABEL.fullmatch(role) or role in roles:
            raise ValueError("view roles must be distinct labels")
        if (
            not isinstance(name, str)
            or not name.endswith(".mp4")
            or "\\" in name
            or any(part in {"", ".", ".."} for part in name.split("/"))
            or name in names
        ):
            raise ValueError("every view needs a distinct relative MP4 file")
        if sealed and not (
            type(entry["bytes"]) is int
            and entry["bytes"] > 0
            and isinstance(entry["sha256"], str)
            and DIGEST.fullmatch(entry["sha256"])
        ):
            raise ValueError("invalid sealed view size or SHA-256")
        roles.add(role)
        names.add(name)


def _file(root, name):
    with _open(root / name) as stream:
        stat = os.fstat(stream.fileno())
        if not stat.st_size:
            raise ValueError("empty whole presentation export")
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if _identity(stat) != _identity(os.fstat(stream.fileno())):
            raise ValueError("presentation export changed during the read")
    return {"sha256": digest, "bytes": stat.st_size}


def _index(rows):
    lookup = {}
    if not isinstance(rows, list):
        raise ValueError("expected a list of scheduled slot records")
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("invalid scheduled slot")
        i = row.get("order")
        if type(i) is not int or i < 0 or i in lookup or not isinstance(row.get("alias"), str):
            raise ValueError("expected distinct integer slot orders with aliases")
        lookup[i] = row
    return lookup


def bind_rows(block, grader, rows, inventory, media_root, rubric):
    """Prepare a copy of an unsealed grader's input. The existing seal operation publishes it."""
    if (block / UNBLINDING).exists():
        raise ValueError("cannot prepare first-grade bindings after unblinding")
    if not LABEL.fullmatch(grader) or (block / GRADES_DIR / f"{grader}.json").exists():
        raise ValueError("invalid grader or grader already sealed")
    schedule = _index(strict_json_loads((block / "schedule.json").read_bytes()))
    grades, slots = _index(rows), _index(inventory)
    if not schedule or not (grades.keys() == slots.keys() == schedule.keys()):
        raise ValueError("inventory and first grades must cover the scheduled slots")
    bound = []
    rubric_sha = sha256_hex(rubric.read_bytes())
    for i, slot in slots.items():
        grade, alias = grades[i], schedule[i]["alias"]
        if (
            set(slot) != {"order", "alias", "views"}
            or alias != grade["alias"]
            or alias != slot["alias"]
        ):
            raise ValueError("grade and presentation must name the scheduled slot and alias")
        if FIELD in grade or grade.get("grader", grader) != grader:
            raise ValueError("refusing an existing declaration or another grader's first vote")
        _views(slot["views"], False)
        views = [view | _file(media_root, view["file"]) for view in slot["views"]]
        bound.append(
            grade
            | {
                FIELD: {
                    "format": FORMAT,
                    "order": i,
                    "alias": alias,
                    "rubric_sha256": rubric_sha,
                    "views": views,
                }
            }
        )
    return bound


def _check(source, vote, origin, media_root):
    if FIELD not in source:
        return {"status": "legacy_unbound"}
    entry = source[FIELD]
    if not isinstance(entry, dict) or set(entry) != {
        "format",
        "order",
        "alias",
        "rubric_sha256",
        "views",
    }:
        return {"status": "invalid_declaration"}
    if (
        entry["format"] != FORMAT
        or type(entry["order"]) is not int
        or any(entry[k] != v for k, v in origin.items())
    ):
        return {"status": "invalid_declaration"}
    try:
        _views(entry["views"], True)
    except ValueError:
        return {"status": "invalid_declaration"}
    for v in entry["views"]:
        try:
            observed = _file(media_root, v["file"])
        except FileNotFoundError:
            return {"status": "media_missing", "role": v["role"]}
        except (OSError, ValueError):
            return {"status": "media_unreadable", "role": v["role"]}
        if any(v[k] != value for k, value in observed.items()):
            return {"status": "media_changed", "role": v["role"]}
    identity = [{k: v[k] for k in ("role", "sha256", "bytes")} for v in entry["views"]]
    return {
        "status": "declared_and_verified",
        "presentation_sha256": canonical_digest({"format": FORMAT, "views": identity}),
        "views": identity,
        "score_0_to_4": vote["score_0_to_4"],
        "milestone_reason": vote["reason"],
    }


def _pairs(candidates):
    possible = 0
    pairs = []
    for a, b in candidates:
        possible += 1
        if (
            a.get("score_0_to_4") is None
            or b.get("score_0_to_4") is None
            or a["presentation_sha256"] != b["presentation_sha256"]
        ):
            continue
        scores = [a["score_0_to_4"], b["score_0_to_4"]]
        pair = {
            "orders": [a["order"], b["order"]],
            "presentation_sha256": a["presentation_sha256"],
            "scores_0_to_4": scores,
            "differing_stages": list(STAGES[min(scores) : max(scores)]),
        }
        if a["grader"] == b["grader"]:
            pair["grader"] = a["grader"]
        else:
            pair["graders"] = [a["grader"], b["grader"]]
        pairs.append(pair)
    return {
        "possible_pairs": possible,
        "comparable_pairs": len(pairs),
        "disagreements": sum(bool(p["differing_stages"]) for p in pairs),
        "pairs": pairs,
    }


def _declared_media_agreement(votes):
    """Finite-block compatibility of each grader's scores with their declared inputs."""
    groups = defaultdict(list)
    for vote in votes:
        if vote.get("score_0_to_4") is not None:
            groups[vote["grader"], vote["presentation_sha256"]].append(vote["score_0_to_4"])
    totals = []
    for grader in sorted({vote["grader"] for vote in votes}):
        groups_for_grader = [scores for (g, _), scores in groups.items() if g == grader]
        eligible = sum(map(len, groups_for_grader))
        stage_mismatch = {}
        for i, stage in enumerate(STAGES, 1):
            mismatches = 0
            for scores in groups_for_grader:
                positive = sum(score >= i for score in scores)
                mismatches += min(positive, len(scores) - positive)
            stage_mismatch[stage] = mismatches if eligible else None
        totals.append(
            {
                "grader": grader,
                "eligible_first_votes": eligible,
                "minimum_score_mismatches": sum(
                    len(scores) - max(Counter(scores).values()) for scores in groups_for_grader
                )
                if eligible
                else None,
                "minimum_stage_mismatches": stage_mismatch,
            }
        )
    available = sum(count["eligible_first_votes"] for count in totals)
    return {
        "sealed_first_votes": len(votes),
        "eligible_first_votes": available,
        "grader_stimulus_groups": len(groups),
        "mixed_score_groups": sum(len(set(scores)) > 1 for scores in groups.values()),
        "votes_in_mixed_groups": sum(
            len(scores) for scores in groups.values() if len(set(scores)) > 1
        ),
        "minimum_score_mismatches": sum(t["minimum_score_mismatches"] or 0 for t in totals)
        if available
        else None,
        "minimum_stage_mismatches": {
            s: sum(t["minimum_stage_mismatches"][s] or 0 for t in totals) if available else None
            for s in STAGES
        },
        "graders": totals,
    }


def clip_report(block, repo, commit, rubric, media_root, grades=None):
    """Compare first grades within one prospectively frozen block and rubric."""
    milestones = milestone_report(block, repo, commit, rubric, grades)
    sources = milestones["sources_sha256"]
    files, proof = verified_grading_inputs(block, grades)
    grades_sources = {
        k: v
        for k, v in sources.items()
        if k in {"schedule.json", UNBLINDING, "grades.jsonl"} or k.startswith(f"{GRADES_DIR}/")
    }
    if grades_sources != {k: sha256_hex(data) for k, data in files.items()}:
        raise ValueError("grade sources changed while reviewing the block")
    slots = milestones["slots"]
    votes = []
    for grader in proof.graders:
        rows = _index(strict_json_loads(files[f"{GRADES_DIR}/{grader}.json"])["rows"])
        for slot in slots:
            order, alias = slot["order"], slot["alias"]
            origin = {"order": order, "alias": alias, "rubric_sha256": sources["rubric"]}
            check = _check(rows[order], slot["votes"][grader], origin, media_root)
            votes.append({"order": order, "alias": alias, "grader": grader, **check})
    by_grader = (
        v for g in proof.graders for v in combinations([v for v in votes if v["grader"] == g], 2)
    )
    by_slot = (
        v for s in slots for v in combinations([v for v in votes if v["order"] == s["order"]], 2)
    )
    return {
        "schema_id": "kedalion.task1-presentation-review.v1",
        "scope": "declared ordered whole-file graded stimuli in one block",
        "scheduled_slots": len(slots),
        "sealed_graders": proof.graders,
        "seal_status": proof.status,
        "slots_without_any_first_vote": [s["order"] for s in slots if not proof.graders],
        "first_votes": dict(Counter(v["status"] for v in votes)),
        "votes": votes,
        "agreement_with_declared_media": _declared_media_agreement(votes),
        "distinct_slots_same_grader": _pairs(by_grader),
        "same_slot_different_graders": _pairs(by_slot),
        "prospectivity": milestones["prospectivity"],
        "sources_sha256": sources,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    bind = sub.add_parser("bind", help="prepare existing first-grade rows before sealing")
    review = sub.add_parser("report", help="review a block after sealed unblinding")
    for arg in (bind, review):
        for name in ("block", "media-root", "rubric", "out"):
            arg.add_argument("--" + name, type=Path, required=True)
    bind.add_argument("--grades", type=Path, required=True)
    bind.add_argument("--inventory", type=Path, required=True)
    bind.add_argument("--grader", required=True)
    review.add_argument("--repo", type=Path, required=True)
    review.add_argument("--freeze-commit", required=True)
    review.add_argument("--grades", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "bind":
            rows = bind_rows(
                args.block,
                args.grader,
                parse_grade_rows(args.grades.read_bytes()),
                strict_json_loads(args.inventory.read_bytes()),
                args.media_root,
                args.rubric,
            )
            content = b"".join(canonical_json_line(row) for row in rows)
        else:
            result = clip_report(
                args.block, args.repo, args.freeze_commit, args.rubric, args.media_root, args.grades
            )
            content = canonical_json_line(result)
        _publish_once(args.out, content)
    except (OSError, ValueError) as error:
        print(f"REFUSED {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
