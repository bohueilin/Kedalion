"""F-06 diagnostics run on a bundle sealed by the production writer over fake launches."""

import json
from datetime import UTC, datetime, timedelta

import pytest

from kedalion.bringup.eval_bundle import write_eval_bundle
from tests.unit.bringup import test_eval_bundle as builder
from tests.unit.bringup.test_eval_bundle import root as root  # noqa: F401


def stamp(seconds):
    base = datetime(2026, 4, 1, tzinfo=UTC)
    return (base + timedelta(seconds=seconds)).isoformat().replace("+00:00", "Z")


def prepare(root, *, last_end=79, missing_end=False, stage_at=80, frozen=True):
    spec = (
        builder.owner_spec(root) if frozen else builder.frozen_spec(root, builder.drafted_ics(root))
    )
    blocks, _ = builder.evaluated_blocks(root, spec=spec)
    for name, base in [("aa_evidence_dir", 0), ("evidence_dir", stage_at)]:
        paths = sorted((blocks[name] / "rollouts").glob("slot_*.json"))
        for i, path in enumerate(paths):
            record = json.loads(path.read_bytes())
            record["started_at_utc"] = stamp(base + 2 * i)
            record["ended_at_utc"] = stamp(base + 2 * i + 1)
            if name == "aa_evidence_dir" and i == len(paths) - 1:
                if missing_end:
                    del record["ended_at_utc"]
                else:
                    record["ended_at_utc"] = stamp(last_end)
            path.write_text(json.dumps(record))
    bundle = root / "bundle"
    write_eval_bundle(
        bundle, session_id="stage-a-1", spec_path=spec, thresholds=builder.THRESHOLDS, **blocks
    )
    return bundle, blocks["aa_evidence_dir"], blocks["evidence_dir"]


def test_both_archives_report_checkpoint_coverage_and_bound_time(root):
    from kedalion.bringup.block_chronology import chronology_report

    bundle, aa, stage = prepare(root)
    result = chronology_report(bundle, aa, stage)
    assert result["chronology"]["status"] == "AA_ENDED_BEFORE_STAGE"
    assert result["chronology"]["latest_known_aa_end_utc"] == stamp(79)
    assert result["chronology"]["first_stage_start_utc"] == stamp(80)
    assert result["blocks"]["aa"]["condition"] == "ID"
    assert result["blocks"]["aa"]["launcher_ends"] == 40
    assert result["blocks"]["evaluation"]["launcher_ends"] == 30
    assert result["coverage"]["aa_by_alias"]["AA_2"]["matches_frozen_ics"] is True
    assert result["coverage"]["evaluation_by_condition"]["ID"]["matches_frozen_order"] is True
    assert result["checkpoint"]["all_reported_match_spec"] is True
    assert result["checkpoint"]["digest"] == builder.CKPT
    assert "verdict" not in result


@pytest.mark.parametrize(
    "options,status,overlap",
    [
        ({"last_end": 80.5}, "AA_EXTENDS_INTO_OR_PAST_STAGE", 1),
        ({"last_end": 80}, "TIED_AT_RECORDED_RESOLUTION", 0),
        ({"missing_end": True}, "UNKNOWN", 0),
        ({"missing_end": True, "stage_at": 76}, "AA_EXTENDS_INTO_OR_PAST_STAGE", 0),
    ],
)
def test_cross_block_boundary_and_missing_end(root, options, status, overlap):
    from kedalion.bringup.block_chronology import chronology_report

    result = chronology_report(*prepare(root, **options))
    assert result["chronology"]["status"] == status
    if not options.get("missing_end"):
        assert len(result["chronology"]["observed_overlapping_pairs"]) == overlap
    else:
        assert result["blocks"]["aa"]["missing_end_slots"] == [39]


def test_bundle_only_and_unfrozen_aa_extent_are_reported_unknown(root):
    from kedalion.bringup.block_chronology import chronology_report

    bundle, _, _ = prepare(root, frozen=False)
    result = chronology_report(bundle)
    assert result["blocks"]["aa"]["launcher_ends"] == 0
    assert result["blocks"]["aa"]["condition"] is None
    assert result["blocks"]["aa"]["missing_end_slots"] == list(range(40))
    assert result["coverage"]["aa_by_alias"]["AA_1"]["matches_frozen_ics"] is None
    assert result["chronology"]["status"] == "UNKNOWN"
    assert result["chronology"]["observed_overlapping_pairs"] == []
    assert result["chronology"]["unknown_interval_pairs"] == 1200


def test_archive_tamper_and_swapped_archive_are_refused(root):
    from kedalion.bringup.block_chronology import chronology_report

    bundle, aa, stage = prepare(root)
    with pytest.raises(ValueError, match="digest|binding"):
        chronology_report(bundle, stage, aa)
    path = aa / "rollouts/slot_039.json"
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="digest"):
        chronology_report(bundle, aa, stage)


def test_named_criteria_require_the_bound_launch_plans(root):
    from kedalion.bringup.block_chronology import chronology_report

    bundle, aa, stage = prepare(root)
    assert chronology_report(bundle)["identified_as_aa_then_stage_a_blocks"] is None
    report = chronology_report(bundle, aa, stage)
    assert report["identified_as_aa_then_stage_a_blocks"] is True
    assert report["blocks"]["evaluation"]["criterion"] == "block1-08-stage-a-id"


def test_bad_bound_end_does_not_become_an_unknown_end(root):
    from kedalion.bringup.block_chronology import main

    bundle, aa, stage = prepare(root, last_end=77)
    assert (
        main(["--bundle", str(bundle), "--aa-evidence-dir", str(aa), "--evidence-dir", str(stage)])
        == 2
    )
