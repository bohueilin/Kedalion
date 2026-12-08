"""Table 6 snapshot and returned-observation ages retain separate source evidence."""

import json

import pytest

from kedalion.bringup.gate1_sidecar import NS_PER_S, gate1_episode, gate1_ticks
from kedalion.gates.episode_qa import evaluate_episode_dir, load_sidecar, sidecar_line
from kedalion.gates.verdicts import Gate1Verdict
from tests.unit.bringup.test_gate1_records import FPS, QA, gate1, record_episode, session_records
from tests.unit.bringup.test_gate1_sidecar import QA as LEGACY_QA

CAM = "wrist_left"


def returned_episode(tmp_path, fake_bimanual, step_clock, states):
    camera = fake_bimanual.cameras[CAM]
    original = fake_bimanual.get_observation
    sequence = iter(states)

    def observe():
        returned = camera.latest_frame
        state = next(sequence)
        if state == "unmatched":
            # Equal pixels in a different array published before SidecarRobot's inspection.
            camera.latest_frame = returned.copy()
            camera.latest_timestamp = step_clock.now / NS_PER_S
        result = original()
        if state != "unknown":
            result[CAM] = returned
        return result

    fake_bimanual.get_observation = observe
    raw, robot = record_episode(tmp_path, fake_bimanual, step_clock, ticks=len(states))
    return raw, session_records(robot)


def test_all_99_returned_frames_can_differ_while_snapshot_gate_passes(
    tmp_path, fake_bimanual, step_clock
):
    raw, fields = returned_episode(tmp_path, fake_bimanual, step_clock, ["unmatched"] * 99)
    assert all(row["returned_frame_matches_snapshot"] == {CAM: False} for row in raw)
    result = gate1(raw, fields, tmp_path / "gate")
    assert result.verdict is Gate1Verdict.PASS
    assert result.metrics[f"camera_identity_total_ticks.{CAM}"] == 99
    assert result.metrics[f"camera_identity_unmatched_ticks.{CAM}"] == 99
    assert result.metrics[f"camera_identity_matched_ticks.{CAM}"] == 0
    assert result.metrics[f"camera_identity_unknown_ticks.{CAM}"] == 0
    assert f"camera_return_age_p99_s.{CAM}" not in result.metrics
    assert (
        result.metrics[f"camera_snapshot_age_p99_s.{CAM}"]
        == result.metrics[f"camera_age_p99_s.{CAM}"]
    )


def test_mixed_exact_return_ages_have_their_own_tick_denominator_and_survive_reloading(
    tmp_path, fake_bimanual, step_clock
):
    states = ["matched", "unmatched", "unknown", "matched"] * 15
    raw, fields = returned_episode(tmp_path, fake_bimanual, step_clock, states)
    del raw[3]["returned_frame_matches_snapshot"]  # one legacy unknown
    path = tmp_path / "gate"
    result = gate1(raw, fields, path)
    ticks, _ = load_sidecar(path)
    samples = []
    for row, tick in zip(raw, ticks, strict=True):
        cam = tick.cameras[CAM]
        if row.get("returned_frame_matches_snapshot", {}).get(CAM) is True:
            age = row["t_bus_read_end"] - row[f"t_cam_{CAM}"]
            assert cam.returned_frame.return_age_ns == age
            assert age < row["t_cam_snapshot"] - row[f"t_cam_{CAM}"]
            samples.append(age / NS_PER_S)
        elif cam.returned_frame is not None:
            assert cam.returned_frame.return_age_ns is None
    assert result.metrics[f"camera_identity_total_ticks.{CAM}"] == 60
    assert result.metrics[f"camera_identity_matched_ticks.{CAM}"] == 29
    assert result.metrics[f"camera_identity_unmatched_ticks.{CAM}"] == 15
    assert result.metrics[f"camera_identity_unknown_ticks.{CAM}"] == 16
    assert result.metrics[f"camera_return_age_max_s.{CAM}"] == max(samples)
    assert result.metrics[f"camera_return_age_p99_s.{CAM}"] == max(samples)
    assert evaluate_episode_dir(path, QA).metrics[f"camera_identity_matched_ticks.{CAM}"] == 29
    assert result.verdict is Gate1Verdict.PASS


@pytest.mark.parametrize(
    "damage",
    ["keys", "new_camera", "type", "null_map", "future", "end", "error", "digest", "float_stamp"],
)
def test_malformed_or_contradictory_identity_proof_refuses_before_writing(
    tmp_path, fake_bimanual, step_clock, damage
):
    raw, fields = returned_episode(tmp_path, fake_bimanual, step_clock, ["matched"] * 60)
    row = raw[8]
    if damage == "keys":
        row["returned_frame_matches_snapshot"] = {}
    elif damage == "new_camera":
        row["returned_frame_matches_snapshot"]["foreign"] = False
    elif damage == "type":
        row["returned_frame_matches_snapshot"][CAM] = 1
    elif damage == "null_map":
        row["returned_frame_matches_snapshot"] = None
    elif damage == "future":
        row[f"t_cam_{CAM}"] = row["t_bus_read_end"] + 1
    elif damage == "end":
        row["t_bus_read_end"] = row["t_cam_snapshot"] + 1
    elif damage == "error":
        row["read_error"] = "TimeoutError"
    elif damage == "digest":
        row[f"cam_{CAM}_hash"] = "unverified"
    else:
        row[f"t_cam_{CAM}"] = float(row[f"t_cam_{CAM}"])
    path = tmp_path / "gate"
    result = gate1_episode(raw, path, QA, **fields)
    assert result.verdict is Gate1Verdict.INVALID_EVIDENCE
    assert [f.id for f in result.findings] == ["sidecar.convert"]
    assert not path.exists()


def test_pre_identity_sources_have_identical_canonical_camera_bytes_and_unknown_coverage(
    tmp_path, fake_bimanual, step_clock
):
    raw, fields = returned_episode(tmp_path, fake_bimanual, step_clock, ["matched"] * 60)
    for row in raw:
        del row["returned_frame_matches_snapshot"]
    ticks = gate1_ticks(raw, FPS, [CAM])
    for row, tick in zip(raw, ticks, strict=True):
        cam = json.loads(sidecar_line(tick))["cameras"][CAM]
        assert cam == {
            "t_frame_s": row[f"t_cam_{CAM}"] / NS_PER_S,
            "seq": row[f"cam_{CAM}_seq"],
            "frame_hash": row[f"cam_{CAM}_hash"],
            "arrivals_s": [row[f"t_cam_{CAM}"] / NS_PER_S],
        }
    result = gate1(raw, fields, tmp_path / "gate")
    assert result.verdict is Gate1Verdict.PASS
    assert result.metrics[f"camera_identity_unknown_ticks.{CAM}"] == len(ticks)


@pytest.mark.parametrize("change", ["historical", "partial_erasure", "changed_hash", "current"])
def test_review_join_accepts_only_the_exact_historical_or_current_projection(
    tmp_path, fake_bimanual, step_clock, change
):
    from types import SimpleNamespace

    from kedalion.bringup.collection_selection import _review_join
    from kedalion.evidence.canonical import canonical_json_line

    raw, fields = returned_episode(tmp_path, fake_bimanual, step_clock, ["matched"] * 60)
    local = tmp_path / "gate1/episode_000000"
    cfg = LEGACY_QA if change == "historical" else QA
    result = gate1_episode(raw, local, cfg, **fields)
    assert result.admitted
    archive = {}
    rows = [json.loads(line) for line in (local / "ticks.jsonl").read_bytes().splitlines()]
    if change != "current":
        for row in rows[: 1 if change == "partial_erasure" else len(rows)]:
            row["cameras"][CAM].pop("returned_frame", None)
    if change == "changed_hash":
        rows[0]["cameras"][CAM]["frame_hash"] = "d" * 64
    archive["episode_000000.ticks.jsonl"] = b"".join(map(canonical_json_line, rows))
    archive["episode_000000.meta.json"] = (local / "meta.json").read_bytes()
    (local / "ticks.jsonl").write_bytes(archive["episode_000000.ticks.jsonl"])
    args = (SimpleNamespace(read=archive.__getitem__), tmp_path, fields["session_id"], 0, raw)
    if change in ("historical", "current"):
        report = _review_join(*args, slot_timing=cfg.slot_timing is not None)
        assert report["pilot_returned_frame_evidence"] == (
            "unavailable_in_archived_projection"
            if change == "historical"
            else "recorded_in_projection"
        )
        saved = evaluate_episode_dir(local, cfg)
        assert saved.metrics[f"camera_identity_matched_ticks.{CAM}"] == (
            0 if change == "historical" else 60
        )
    else:
        with pytest.raises(ValueError, match="conversion differs"):
            _review_join(*args, slot_timing=cfg.slot_timing is not None)


@pytest.mark.parametrize("damage", ["read_end", "arrival", "hash", "unmatched_with_age"])
def test_manually_inconsistent_converted_identity_is_invalid_on_reload(
    tmp_path, fake_bimanual, step_clock, damage
):
    from kedalion.evidence.canonical import canonical_json_line

    raw, fields = returned_episode(tmp_path, fake_bimanual, step_clock, ["matched"] * 60)
    path = tmp_path / "gate"
    assert gate1(raw, fields, path).verdict is Gate1Verdict.PASS
    rows = [json.loads(line) for line in (path / "ticks.jsonl").read_bytes().splitlines()]
    cam = rows[10]["cameras"][CAM]
    proof = cam["returned_frame"]
    if damage == "read_end":
        proof["observation_return_ns"] += 1
    elif damage == "arrival":
        proof["arrival_ns"] -= 1
    elif damage == "hash":
        cam["frame_hash"] = "unproved"
    else:
        proof["matches_snapshot"] = False
    (path / "ticks.jsonl").write_bytes(b"".join(map(canonical_json_line, rows)))
    result = evaluate_episode_dir(path, QA)
    assert result.verdict is Gate1Verdict.INVALID_EVIDENCE
    assert not result.metrics
