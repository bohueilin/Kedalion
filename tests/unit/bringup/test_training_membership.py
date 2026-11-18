"""Checkpoint declarations compared with one sealed session and its original episode IDs."""

import json

import pytest

from kedalion.bringup import data_card
from kedalion.experiments.spec import freeze
from tests.unit.bringup.test_checkpoint_selection import digest, plant, write
from tests.unit.bringup.test_collection_selection import archive as archive
from tests.unit.bringup.test_collection_selection import root as root


@pytest.fixture
def run_files(root, archive):
    rule, run, ck, _, spec = plant(root)
    write(rule, json.loads(rule.read_bytes()) | {"dataset_repo_id": "fixture/task1"})
    path = ck / "pretrained_model/train_config.json"
    train = json.loads(path.read_bytes())
    train["dataset"].update(repo_id="fixture/task1", episodes=[8, 2, 1, 0, 73])
    write(path, train)
    spec = spec.model_copy(update={"checkpoint_rule": "fixed_training_step sha256:" + digest(rule)})
    frozen = root / "joined-spec.json"
    freeze(spec, frozen)
    return (rule, run, ck, path, frozen, spec, archive)


def run(root, files, capsys, *rest, mapped=True, expected_session="s-fixture", pilot=False):
    from kedalion.bringup.training_membership import main

    rule, training, _, _, frozen, spec, session = files
    args = [
        "--root",
        root,
        "--session-dir",
        session,
        "--expected-session-id",
        expected_session,
        "--card-evidence",
        root / "card",
        "--rule",
        rule,
        "--expected-rule-sha256",
        digest(rule),
        "--run-dir",
        training,
        "--spec",
        frozen,
        "--expected-spec-digest",
        spec.digest(),
    ]
    if mapped:
        args.append("--original-session-indices")
    if pilot:
        args.extend(["--pilot-evidence", root / "pilot"])
    rc = main([str(x) for x in [*args, *rest]])
    captured = capsys.readouterr()
    return rc, json.loads(captured.out) if rc == 0 else captured.err


def test_session_membership_reconciles_latest_gate_rows_and_optional_human_review(
    root, run_files, capsys
):
    rule, _, ck, train, spec, frozen, session = run_files
    rc, report = run(root, run_files, capsys, pilot=True)
    assert rc == 0
    assert report["session_id"] == "s-fixture" and report["dataset_repo_id"] == "fixture/task1"
    assert report["declared_episode_selection"] == [8, 2, 1, 0, 73]
    rows = {e["episode_index"]: e for e in report["session_episodes"]}
    assert len(rows) == 12  # rerecorded/discarded attempts are not training episodes
    assert rows[0]["declared_in_checkpoint"] and rows[0]["gate1_verdict"] == "PASS"
    assert rows[1]["gate1_verdict"] == "HOLD" and rows[1]["review_label"] == "keep"
    assert rows[2]["sidecar_sha256"] == digest(session / "sidecar/episode_000002.jsonl")
    assert rows[5]["declared_in_checkpoint"] is False and rows[11]["review_label"] is None
    d = report["comparison"]
    assert d["selected_gate1_pass"] == [0, 2, 8]
    assert d["selected_quarantined"] == {"HOLD": [1], "INVALID_EVIDENCE": []}
    assert d["selected_conditional"] == []
    assert d["declared_ids_absent_from_session_ledger"] == [73]
    assert d["excluded_gate1_pass"] == [3, 4, 5, 6, 7, 9, 10]
    assert d["pilot"]["selected_reviewer_rejects"] == [0]
    assert d["pilot"]["omitted_reviewer_keeps"] == [3, 4, 5, 6, 7, 9, 10]
    assert report["checkpoint"]["directory"] == ck.name
    assert report["checkpoint"]["weights_sha256"] == frozen.checkpoint_digest
    assert report["checkpoint"]["train_config_sha256"] == digest(train)
    assert report["rule_sha256"] == digest(rule) and report["spec_digest"] == frozen.digest()
    assert report["session_source_digests"]["ledger_sha256"] == digest(
        session / "gate1_ledger.jsonl"
    )
    assert report["actual_training_consumption"] == "UNVERIFIED"
    assert str(root) not in json.dumps(report) and "private/" not in json.dumps(report)


@pytest.mark.parametrize("selection", ["omitted", "null", "empty", "unmapped"])
def test_unknown_membership_does_not_assign_false_to_saved_episodes(
    root, run_files, capsys, selection
):
    train = run_files[3]
    data = json.loads(train.read_bytes())
    if selection == "omitted":
        del data["dataset"]["episodes"]
    elif selection == "null":
        data["dataset"]["episodes"] = None
    elif selection == "empty":
        data["dataset"]["episodes"] = []
    write(train, data)
    rc, report = run(root, run_files, capsys, mapped=selection != "unmapped")
    assert rc == 0 and report["comparison"] is None
    assert all(e["declared_in_checkpoint"] is None for e in report["session_episodes"])
    assert report["comparison_status"] in {
        "NO_EXPLICIT_EPISODE_LIST",
        "EMPTY_CONFIG_LIST",
        "INDEX_MAPPING_UNVERIFIED",
    }
    if selection == "unmapped":
        assert report["declared_episode_selection"] == [8, 2, 1, 0, 73]


def test_sealed_conditional_is_separate_from_quarantine_and_review_is_optional(
    root, run_files, capsys
):
    session = run_files[-1]
    ledger = session / "gate1_ledger.jsonl"
    rows = [json.loads(x) for x in ledger.read_bytes().splitlines()]
    changed = next(r for r in rows if r["episode_index"] == 2)
    from kedalion.evidence.canonical import canonical_json_line

    with ledger.open("ab") as output:
        output.write(canonical_json_line(changed | {"verdict": "CONDITIONAL"}))
    data_card.build(root, session, root / "card-2", "card-2")
    rc, report = run(root, run_files, capsys, "--card-evidence", root / "card-2")
    assert rc == 0
    assert report["comparison"]["selected_conditional"] == [2]
    assert report["comparison"]["selected_gate1_pass"] == [0, 8]
    assert report["comparison"]["pilot"] is None


@pytest.mark.parametrize(
    ("damage", "reason"),
    [
        ("foreign_session", "session"),
        ("foreign_card_dataset", "dataset"),
        ("changed_raw", "sidecar"),
        ("changed_pilot", "evidence"),
        ("weights", "weights"),
        ("spec_pin", "spec"),
        ("duplicated", "episode"),
    ],
)
def test_refuses_cross_archive_or_contradictory_membership_inputs(
    root, run_files, capsys, damage, reason
):
    _, _, ck, train, _, _, session = run_files
    extra = []
    if damage == "foreign_session":
        extra = ["--expected-session-id", "other"]
    elif damage == "foreign_card_dataset":
        path = session / "session_metadata.json"
        write(path, json.loads(path.read_bytes()) | {"dataset_repo_id": "other/dataset"})
        data_card.build(root, session, root / "card-2", "card-2")
        extra = ["--card-evidence", root / "card-2"]
    elif damage == "changed_raw":
        path = session / "sidecar/episode_000000.jsonl"
        path.write_bytes(path.read_bytes() + b"\n")
    elif damage == "changed_pilot":
        path = root / "pilot/review.json"
        path.write_bytes(path.read_bytes() + b"\n")
    elif damage == "weights":
        (ck / "pretrained_model/model.safetensors").write_bytes(b"other")
    elif damage == "spec_pin":
        extra = ["--expected-spec-digest", "0" * 64]
    else:
        data = json.loads(train.read_bytes())
        data["dataset"]["episodes"] = [1, True, 1]
        write(train, data)
    rc, diagnostic = run(root, run_files, capsys, *extra, pilot=True)
    assert rc == 2 and reason in diagnostic.lower()


@pytest.mark.parametrize("field", ["session_id", "dataset_repo_id"])
def test_equal_placeholders_cannot_bind_two_unidentified_sources(root, run_files, capsys, field):
    rule, run_dir, ck, train, _, spec, session = run_files
    meta = session / "session_metadata.json"
    write(meta, json.loads(meta.read_bytes()) | {field: "TBD-measure"})
    expected_session = "s-fixture"
    if field == "session_id":
        expected_session = "TBD-measure"
        locks = session / "photometric_lock.json"
        write(locks, json.loads(locks.read_bytes()) | {"session_id": expected_session})
    else:
        write(rule, json.loads(rule.read_bytes()) | {"dataset_repo_id": "TBD-measure"})
        config = json.loads(train.read_bytes())
        config["dataset"]["repo_id"] = "TBD-measure"
        write(train, config)
        spec = spec.model_copy(
            update={"checkpoint_rule": "fixed_training_step sha256:" + digest(rule)}
        )
        new_spec = root / "placeholder-spec.json"
        freeze(spec, new_spec)
        run_files = (rule, run_dir, ck, train, new_spec, spec, session)
    data_card.build(root, session, root / "card-2", "card-2")
    rc, diagnostic = run(
        root,
        run_files,
        capsys,
        "--card-evidence",
        root / "card-2",
        expected_session=expected_session,
    )
    assert rc == 2 and field in diagnostic
