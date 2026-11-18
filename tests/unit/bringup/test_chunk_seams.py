"""Table 7d boundary and within-chunk differences on synthetic policy sidecars."""

import json

import pytest

from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from kedalion.sim.model import MOTORS


def archive(tmp_path, session, seqs, values, *, slot=0, hold=None):
    root = tmp_path / "sessions" / session / "sidecar"
    root.mkdir(parents=True)
    rows = []
    for tick, (seq, value) in enumerate(zip(seqs, values, strict=True)):
        frame = {f"{s}_{m}.pos": float(value) for s in ("left", "right") for m in MOTORS}
        row = dict(
            tick=tick,
            phase="rollout",
            episode_index=slot,
            flags=[],
            t_send_end=100 + tick,
            a_raw=frame,
            a_clamped={**frame, "left_elbow_flex.pos": value / 2},
        )
        if seq != "legacy":
            row["policy_chunk_seq"] = seq
        if hold == tick:
            row["flags"] = ["HOLD_CAGE_HIT"]
        rows.append(row)
    data = b"".join(canonical_json_line(row) for row in rows)
    path = root / f"rollout_{slot:06d}.jsonl"
    path.write_bytes(data)
    rec = tmp_path / f"slot-{session}.json"
    rec.write_bytes(
        canonical_json_line(
            dict(
                order=slot,
                checkpoint_sha256="b" * 64,
                sidecar=path.name,
                sidecar_sha256=sha256_hex(data),
                session_id=session,
                timing_source="OBSERVED",
            )
        )
    )
    return rec, sha256_hex(rec.read_bytes()), path


def report(tmp_path, records):
    from kedalion.bringup.chunk_seams import chunk_seams

    return chunk_seams(records, tmp_path / "sessions", "fixture async")


def test_differences_are_by_selected_plan_and_never_mix_jaw_units(tmp_path):
    rec, digest, _ = archive(tmp_path, "s-a", [1, 1, 1, 2, 2, 2], [0, 1, 2, 12, 13, 15])
    result = report(tmp_path, [(rec, digest)])
    group = result["checkpoints"]["b" * 64]
    assert result["backend_label_source"] == "analyst_supplied"
    assert group["coverage"]["streaming_ticks_with_marker"] == 6
    first = group["a_raw"]["left_elbow_flex.pos"]
    assert first["unit"] == "deg"
    assert first["delta"]["boundary_max"] == 10
    assert first["delta"]["within_p99"] == 2
    assert first["delta"]["boundary_n"] == 1 and first["delta"]["within_n"] == 4
    assert first["delta2"] == {
        "boundary_max": 9.0,
        "boundary_n": 1,
        "within_p99": 1.0,
        "within_n": 2,
    }
    assert group["a_clamped"]["left_elbow_flex.pos"]["delta"]["boundary_max"] == 5
    assert group["a_raw"]["right_gripper.pos"]["unit"] == "percent"
    assert group["coverage"]["delta2_after_boundary_excluded"] == 1


def test_hold_first_new_plan_and_legacy_lines_never_bridge_a_gap(tmp_path):
    rec, digest, _ = archive(
        tmp_path, "s-a", [1, 1, 2, 2, "legacy", 3, 3], [0, 1, 200, 100, 0, 70, 72], hold=2
    )
    group = report(tmp_path, [(rec, digest)])["checkpoints"]["b" * 64]
    assert group["coverage"]["unknown_source_ticks"] == 1
    assert group["coverage"]["nonstreaming_ticks"] == 1
    assert group["a_raw"]["left_wrist_roll.pos"]["delta"] == {
        "boundary_n": 0,
        "boundary_max": None,
        "within_n": 2,
        "within_p99": 2.0,
    }


def test_legacy_events_leave_denominators_empty_and_are_reported(tmp_path):
    rec, digest, _ = archive(tmp_path, "s-a", ["legacy"] * 3, [1, 100, 1])
    result = report(tmp_path, [(rec, digest)])
    assert result["checkpoints"]["b" * 64]["coverage"]["unknown_source_ticks"] == 3
    assert (
        result["checkpoints"]["b" * 64]["a_raw"]["left_elbow_flex.pos"]["delta2"]["within_p99"]
        is None
    )


@pytest.mark.parametrize(
    "bad",
    [
        "digest",
        "sidecar",
        "same_file",
        "copy",
        "negative_seq",
        "backwards_seq",
        "duplicate_tick",
        "foreign_phase",
        "bool_action",
        "missing_joint",
    ],
)
def test_rejects_false_source_bindings_and_malformed_markers(tmp_path, bad):
    rec, digest, side = archive(tmp_path, "s-a", [1, 1, 2], [0, 1, 2])
    records = [(rec, digest)]
    if bad == "digest":
        records = [(rec, "0" * 64)]
    elif bad == "sidecar":
        side.write_bytes(side.read_bytes() + b" ")
    elif bad == "same_file":
        records += records[:]
    elif bad == "copy":
        other, odigest, _ = archive(tmp_path, "s-b", [1, 1, 2], [0, 1, 2])
        records.append((other, odigest))
    else:
        rows = [json.loads(x) for x in side.read_bytes().splitlines()]
        if bad == "negative_seq":
            rows[1]["policy_chunk_seq"] = -1
        if bad == "backwards_seq":
            rows[0]["policy_chunk_seq"] = 3
        if bad == "duplicate_tick":
            rows[1]["tick"] = 0
        if bad == "foreign_phase":
            rows[2]["phase"] = "record"
        if bad == "bool_action":
            rows[1]["a_raw"]["left_elbow_flex.pos"] = True
        if bad == "missing_joint":
            del rows[1]["a_raw"]["left_elbow_flex.pos"]
        side.write_bytes(b"".join(canonical_json_line(row) for row in rows))
        launch = json.loads(rec.read_bytes()) | {"sidecar_sha256": sha256_hex(side.read_bytes())}
        rec.write_bytes(canonical_json_line(launch))
        records = [(rec, sha256_hex(rec.read_bytes()))]
    with pytest.raises(ValueError):
        report(tmp_path, records)


def test_cli_pools_independent_slots_without_crossing_their_boundaries(tmp_path, capsys):
    from kedalion.bringup.chunk_seams import main

    a, ad, _ = archive(tmp_path, "s-a", [1, 1, 2], [0, 1, 4])
    b, bd, _ = archive(tmp_path, "s-b", [1, 1, 2], [20, 21, 80], slot=1)
    args = [
        "--sessions-dir",
        str(tmp_path / "sessions"),
        "--backend-label",
        "fixture",
        "--launcher",
        str(a),
        ad,
        "--launcher",
        str(b),
        bd,
    ]
    assert main(args) == 0
    result = json.loads(capsys.readouterr().out)
    first = result["checkpoints"]["b" * 64]["a_raw"]["left_shoulder_pan.pos"]["delta"]
    assert first["boundary_n"] == 2 and first["boundary_max"] == 59
    assert first["within_n"] == 2 and len(result["sources"]) == 2
