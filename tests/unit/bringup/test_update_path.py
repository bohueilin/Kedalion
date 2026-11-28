"""Cross-process update coverage remains separate from each process completion receipt."""

import copy
import json
import struct

import pytest

from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from tests.unit.bringup.test_update_journal import context, finish, source, update


def put(path, doc):
    raw = canonical_json_line(doc)
    path.write_bytes(raw)
    return sha256_hex(raw)


def digest(path):
    return sha256_hex(path.read_bytes())


def members(number, *, split=False):
    members = {
        key: sha256_hex(f"{key}:step{number}:{split}".encode())
        for key in (
            "pretrained_model/model.safetensors",
            "pretrained_model/train_config.json",
            "training_state/optimizer_state.safetensors",
            "training_state/optimizer_param_groups.json",
            "training_state/rng_state.safetensors",
            "training_state/training_step.json",
        )
    }
    # Exact serialization used by the retained LeRobot 0.6.1 CPU trainer.
    state = f'{{\n    "step": {number},\n    "num_processes": 1,\n    "batch_size": 2\n}}'
    members["training_state/training_step.json"] = sha256_hex(state.encode())
    return members


def ordered(step, *, alternate=False):
    row = update(step)
    if alternate:
        w = row["witness"]
        w["rows"].reverse()
        for key in ("episode_index", "index"):
            vals = [r[key] for r in w["rows"]]
            w["identity_fields_at_forward"][key] = vals
            for t in ("forward_tensors", "processed_tensors"):
                w[t][key]["sha256"] = sha256_hex(struct.pack("<2q", *vals))
        for t in ("forward_tensors", "processed_tensors"):
            w[t]["action_is_pad"]["sha256"] = sha256_hex(bytes([0, 1, 0, 0]))
    return row


def segment(root, name, start=0, *, stopped=False, instrument=True, alternate=False):
    folder = root / name
    folder.mkdir()
    parent = members(start) if start else None
    ppin = put(folder / "parent-members.json", parent) if parent else None
    op = digest(root / "original.parquet")
    view = {
        "schema_id": "kedalion.selected-training-view.v2",
        "session_id": "generated-run",
        "selected_episode_ids": [1],
        "source_files": {"data/chunk-000/file-000.parquet": op},
    }
    vp = put(folder / "selected-view.json", view)
    ap = put(
        folder / "attempt.json",
        {
            "scope": "SIMULATION_ONLY",
            "study": digest(root / "design.json"),
            "process": name,
            "mode": "resume" if start else "fresh",
            "flags": [
                "--resume=true",
                f"--config_path=trained/checkpoints/{start:06d}/pretrained_model/train_config.json",
            ]
            if start
            else ["--steps=2", "--batch_size=2", "--policy.chunk_size=2", "--dataset.episodes=[1]"],
            "selected_view_sha256": vp,
            "generated_backbone_sha256": "9" * 64,
            "parent_checkpoint_sha256": ppin,
            "start_step": start,
            "end_step": 2,
        },
    )
    ctx = context(
        start_step=start,
        end_step=2,
        process_id=name,
        parent_checkpoint_sha256=ppin,
        attempt_sha256=ap,
        original_parquet_sha256=op,
        selected_view_sha256=vp,
    )
    put(folder / "expected-context.json", ctx)
    end = 1 if stopped else 2
    if instrument:
        records = [ctx, *(ordered(i, alternate=alternate) for i in range(start + 1, end + 1))]
        if not stopped:
            records.append(finish())
        (folder / "journal.jsonl").write_bytes(b"".join(canonical_json_line(r) for r in records))
    put(
        folder / "checkpoints.json",
        {f"{i:06d}": members(i, split=alternate and i > start) for i in range(1, end + 1)},
    )
    put(
        folder / "trainer-result.json",
        {
            "scope": "SIMULATION_ONLY",
            "phase": name,
            "stopped_after_publish": stopped,
            "last_numeric_checkpoint": f"{end:06d}",
        },
    )
    return {"folder": name, "pins": {p.name: digest(p) for p in folder.iterdir()}}


def setup(tmp_path):
    put(tmp_path / "original.parquet", source())
    put(tmp_path / "design.json", {"scope": "SIMULATION_ONLY", "study": "generated CPU example"})
    parent = segment(tmp_path, "interrupted", stopped=True)
    resumed = segment(tmp_path, "resumed", start=1, alternate=True)
    reference = segment(tmp_path, "observed")
    baseline = segment(tmp_path, "baseline", instrument=False)
    return {
        "schema_id": "kedalion.optimizer-path-review.v1",
        "scope": "SIMULATION_ONLY",
        "end_step": 2,
        "path": [parent | {"through_step": 1}, resumed | {"through_step": 2}],
        "reference": reference,
        "baseline": baseline,
    }


def invoke(root, plan, monkeypatch):
    from kedalion.bringup import update_path
    from kedalion.bringup.update_journal import audit_journal

    def generated_source(journal, ctx, shard):
        assert digest(shard) == ctx["original_parquet_sha256"]
        return audit_journal(journal, ctx, json.loads(shard.read_bytes()))

    monkeypatch.setattr(update_path, "audit_parquet", generated_source)
    p = root / "review.json"
    pin = put(p, plan)
    return update_path.audit_path(root, p, pin, root / "original.parquet")


def replace(root, segment, name, change):
    path = root / segment["folder"] / name
    obj = json.loads(path.read_bytes())
    change(obj)
    segment["pins"][name] = put(path, obj)


def rebind(root, seg):
    folder = root / seg["folder"]
    parent = seg["pins"].get("parent-members.json")
    vp = seg["pins"]["selected-view.json"]
    replace(
        root,
        seg,
        "attempt.json",
        lambda a: a.update(parent_checkpoint_sha256=parent, selected_view_sha256=vp),
    )
    replace(
        root,
        seg,
        "expected-context.json",
        lambda c: c.update(
            parent_checkpoint_sha256=parent,
            selected_view_sha256=vp,
            attempt_sha256=seg["pins"]["attempt.json"],
        ),
    )
    path = folder / "journal.jsonl"
    if path.exists():
        old = path.read_bytes().splitlines(keepends=True)
        path.write_bytes((folder / "expected-context.json").read_bytes() + b"".join(old[1:]))
        seg["pins"][path.name] = digest(path)


def test_complete_checkpoint_path_preserves_incomplete_parent_and_distinct_control(
    tmp_path, monkeypatch
):
    plan = setup(tmp_path)
    report = invoke(tmp_path, plan, monkeypatch)
    assert report["scope"] == "SIMULATION_ONLY"
    assert report["step_coverage"] == "COMPLETE_SELECTED_PATH"
    assert report["session_id"] == "generated-run"
    assert report["verified_updates"] == report["requested_updates"] == 2
    parent, child = report["path"]
    assert parent["journal_status"] == "INCOMPLETE"
    assert parent["missing_step_ranges"] == [[2, 2]]
    assert parent["trainer_exit"] is None
    assert child["journal_status"] == "COMPLETE"
    assert child["parent_process_id"] == "interrupted"
    assert [r["process_id"] for r in report["chosen_steps"]] == ["interrupted", "resumed"]
    assert report["reference"]["ordered_original_rows_equal"] == [True, False]
    assert report["reference"]["process_id"] == "observed"
    assert report["baseline"]["batch_observation"] == "UNAVAILABLE"
    assert report["baseline"]["checkpoint_comparison"][0]["weights_equal"] is True
    assert report["baseline"]["checkpoint_comparison"][1]["weights_equal"] is False
    assert (
        "training_state/rng_state.safetensors"
        in (report["baseline"]["checkpoint_comparison"][1]["changed_members"])
    )


def test_missing_observed_update_with_published_checkpoint_reports_path_gap(tmp_path, monkeypatch):
    plan = setup(tmp_path)
    seg = plan["path"][0]
    journal = tmp_path / seg["folder"] / "journal.jsonl"
    journal.write_bytes(journal.read_bytes().splitlines(keepends=True)[0])
    seg["pins"][journal.name] = digest(journal)
    report = invoke(tmp_path, plan, monkeypatch)
    assert report["step_coverage"] == "INCOMPLETE_SELECTED_PATH"
    assert report["verified_updates"] == 1
    assert report["missing_step_ranges"] == [[1, 1]]
    assert report["reference"]["ordered_original_rows_equal"] == [None, False]


@pytest.mark.parametrize(
    "plant", ["parent", "view", "session", "study", "inherited", "member", "resume_path"]
)
def test_resealed_but_different_restart_receipts_refuse(tmp_path, monkeypatch, plant):
    plan = setup(tmp_path)
    child = plan["path"][1]
    if plant == "parent":
        replace(
            tmp_path,
            child,
            "parent-members.json",
            lambda m: m.update({"training_state/rng_state.safetensors": "3" * 64}),
        )
    elif plant == "view":
        replace(tmp_path, child, "selected-view.json", lambda v: v.update(stats_sha256="3" * 64))
    elif plant == "session":
        replace(tmp_path, child, "selected-view.json", lambda v: v.update(session_id="other"))
    elif plant == "study":
        replace(tmp_path, child, "attempt.json", lambda a: a.update(study="3" * 64))
    elif plant == "inherited":
        replace(
            tmp_path,
            child,
            "checkpoints.json",
            lambda c: c["000001"].update({"training_state/rng_state.safetensors": "3" * 64}),
        )
    elif plant == "resume_path":
        replace(
            tmp_path,
            child,
            "attempt.json",
            lambda a: a["flags"].__setitem__(
                1, "--config_path=trained/checkpoints/000002/pretrained_model/train_config.json"
            ),
        )
    else:
        replace(
            tmp_path,
            child,
            "checkpoints.json",
            lambda c: c["000002"].pop("training_state/training_step.json"),
        )
    rebind(tmp_path, child)
    with pytest.raises(ValueError):
        invoke(tmp_path, plan, monkeypatch)


def test_parent_and_child_claim_same_successful_step_refuses(tmp_path, monkeypatch):
    plan = setup(tmp_path)
    parent = plan["path"][0]
    path = tmp_path / parent["folder"] / "journal.jsonl"
    path.write_bytes(path.read_bytes() + canonical_json_line(ordered(2)))
    parent["pins"][path.name] = digest(path)
    with pytest.raises(ValueError, match="overlap|past.*cut"):
        invoke(tmp_path, plan, monkeypatch)


def test_numeric_directory_must_contain_digest_of_its_own_training_step(tmp_path, monkeypatch):
    plan = setup(tmp_path)
    child = plan["path"][1]
    key = "training_state/training_step.json"
    replace(
        tmp_path, child, "checkpoints.json", lambda c: c["000002"].update({key: c["000001"][key]})
    )
    with pytest.raises(ValueError, match="training.step|step receipt"):
        invoke(tmp_path, plan, monkeypatch)


@pytest.mark.parametrize(
    "plant", ["alias", "upper", "cut", "end", "order", "process", "pin", "escape"]
)
def test_numeric_paths_and_archive_members_are_unambiguous(tmp_path, monkeypatch, plant):
    plan = setup(tmp_path)
    parent, child = plan["path"]
    if plant == "alias":
        replace(tmp_path, parent, "checkpoints.json", lambda c: c.update({"1": c["000001"]}))
    elif plant == "upper":
        replace(tmp_path, child, "checkpoints.json", lambda c: c.update({"000003": c["000002"]}))
    elif plant == "cut":
        parent["through_step"] = 2
    elif plant == "end":
        plan["end_step"] = True
    elif plant == "order":
        plan["path"].reverse()
    elif plant == "process":
        plan["reference"] = copy.deepcopy(parent)
    elif plant == "pin":
        child["pins"]["journal.jsonl"] = "e" * 64
    else:
        parent["folder"] = "../interrupted"
    with pytest.raises(ValueError):
        invoke(tmp_path, plan, monkeypatch)
