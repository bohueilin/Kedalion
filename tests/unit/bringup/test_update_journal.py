"""Read-only CPU optimizer witness coverage on a generated two-episode source."""

import copy
import hashlib
import json
import struct

import pytest

from kedalion.evidence.canonical import canonical_json_line, sha256_hex

IDS = ("episode_index", "frame_index", "index")
EVENTS = [
    "preprocessor_returned",
    "update_enter",
    "forward_enter",
    "forward_return",
    "accelerated_step_enter",
    "adamw_step_enter",
    "adamw_step_return",
    "accelerated_step_return",
    "update_return",
]


def context(**extra):
    return {
        "kind": "start",
        "schema_id": "kedalion.optimizer-journal.v1",
        "scope": "SIMULATION_ONLY",
        "attempt_sha256": "a" * 64,
        "selected_view_sha256": "b" * 64,
        "original_parquet_sha256": "c" * 64,
        "process_id": "cpu-generated-1",
        "parent_checkpoint_sha256": None,
        "start_step": 0,
        "end_step": 2,
        "selected_episodes": [1],
        "batch_size": 2,
        "chunk_size": 2,
        **extra,
    }


def source():
    # Global IDs need not be an arithmetic sequence for within-episode lookups.
    return [
        {
            "index": i,
            "episode_index": episode,
            "frame_index": frame,
            "observation.state": [float(i)] * 12,
            "action": [i + 0.5] * 12,
        }
        for episode, frame, i in [(0, 0, 2), (1, 0, 4), (1, 1, 11)]
    ]


def tensor(dtype, shape, data):
    return {"dtype": dtype, "shape": shape, "sha256": hashlib.sha256(data).hexdigest()}


def update(step, events=EVENTS):
    first, last = source()[1:]
    rows = [
        {k: row[k] for k in IDS}
        | {
            "raw_observation_state": row["observation.state"],
            "raw_target_sequence": [row["action"], last["action"]],
            "action_is_pad": [False, row is last],
        }
        for row in (first, last)
    ]
    tensors = {
        "action": tensor("torch.float32", [2, 2, 12], b"normalized action"),
        "observation.state": tensor("torch.float32", [2, 12], b"normalized state"),
        "action_is_pad": tensor("torch.bool", [2, 2], bytes([0, 0, 0, 1])),
        **{
            k: tensor("torch.int64", [2], struct.pack("<2q", *(row[k] for row in rows)))
            for k in ("episode_index", "index")
        },
    }
    witness = {"events": list(events), "rows": rows, "processed_tensors": tensors}
    if "forward_enter" in events:
        witness |= {
            "same_preprocessed_object_at_forward": True,
            "identity_fields_at_forward": {
                "episode_index": [1, 1],
                "frame_index": None,
                "index": [4, 11],
            },
            "forward_tensors": copy.deepcopy(tensors),
        }
    if "accelerated_step_return" in events:
        witness["accelerate_step_was_skipped"] = "adamw_step_return" not in events
    return {"kind": "update", "step": step, "witness": witness}


def finish(step=2, code=0):
    return {"kind": "finish", "step": step, "trainer_exit": code}


def write(tmp_path, rows, trailing=b""):
    path = tmp_path / "journal.jsonl"
    path.write_bytes(b"".join(canonical_json_line(row) for row in rows) + trailing)
    return path


def audit(tmp_path, contents, *, ctx=None, originals=True, trailing=b""):
    from kedalion.bringup.update_journal import audit_journal

    return audit_journal(
        write(tmp_path, contents, trailing),
        context() if ctx is None else ctx,
        source() if originals else None,
    )


def test_complete_repeated_sample_across_updates_preserves_both_denominators(tmp_path):
    journal = [context(), update(1), update(2), finish()]
    report = audit(tmp_path, journal)
    assert report["status"] == "COMPLETE"
    assert (report["requested_updates"], report["completed_updates"]) == (2, 2)
    assert report["source_verified_updates"] == 2
    assert report["missing_step_ranges"] == []
    assert report["context"] == context()
    assert report["journal_sha256"] == sha256_hex((tmp_path / "journal.jsonl").read_bytes())
    for step, row in enumerate(report["updates"], 1):
        assert row["step"] == step
        assert row["status"] == "COMPLETED"
        assert row["rows"][0]["target_global_ids"] == [4, 11]
        assert row["rows"][1] == {
            "episode_index": 1,
            "frame_index": 1,
            "index": 11,
            "action_is_pad": [False, True],
            "target_global_ids": [11, 11],
        }


@pytest.mark.parametrize("length", range(1, len(EVENTS)))
def test_interrupted_update_keeps_the_completed_update_and_exact_last_event(tmp_path, length):
    report = audit(tmp_path, [context(), update(1), update(2, EVENTS[:length])])
    assert report["status"] == "INCOMPLETE"
    assert report["completed_updates"] == 1
    assert report["source_verified_updates"] == 1
    assert report["updates"][1]["status"] == "INTERRUPTED"
    assert report["updates"][1]["last_event"] == EVENTS[length - 1]
    assert report["trainer_exit"] is None


def test_missing_update_and_terminal_and_torn_final_record_are_independently_visible(tmp_path):
    ctx = context(end_step=4)
    report = audit(tmp_path, [ctx, update(1), update(3)], ctx=ctx, trailing=b'{"kind":"upd')
    assert report["status"] == "INCOMPLETE"
    assert report["missing_step_ranges"] == [[2, 2], [4, 4]]
    assert report["torn_last_line"] is True
    assert report["trainer_exit"] is None
    assert report["completed_updates"] == 2


def test_withheld_original_and_missing_terminal_never_yield_complete(tmp_path):
    rows = [context(), update(1), update(2)]
    missing = audit(tmp_path, rows)
    assert missing["status"] == "INCOMPLETE"
    assert missing["trainer_exit"] is None
    report = audit(tmp_path, [*rows, finish()], originals=False)
    assert report["status"] == "INCOMPLETE"
    assert report["source_verified_updates"] == 0
    assert report["completed_updates"] == 2
    assert report["updates"][0]["rows"][0]["target_global_ids"] is None


def test_outer_return_without_inner_when_skipped_has_its_own_count(tmp_path):
    skipped = [*EVENTS[:5], *EVENTS[7:]]
    report = audit(tmp_path, [context(), update(1, skipped), update(2), finish()])
    assert report["status"] == "INCOMPLETE"
    assert report["skipped_updates"] == 1
    assert report["completed_updates"] == 1
    assert report["updates"][0]["status"] == "SKIPPED"


@pytest.mark.parametrize(
    "plant",
    [
        lambda w: w["rows"][1].update(index=12),
        lambda w: w["rows"][1].update(frame_index=0),
        lambda w: w["rows"][1].update(episode_index=0),
        lambda w: w["rows"][1].update(raw_observation_state=[3.0] * 12),
        lambda w: w["rows"][1]["raw_target_sequence"][1].__setitem__(5, 9.9),
        lambda w: w["rows"][1]["action_is_pad"].__setitem__(1, False),
        lambda w: w["rows"][1]["action_is_pad"].__setitem__(1, 1),
        lambda w: w["rows"][0].update(frame_index=False),
        lambda w: w.update(same_preprocessed_object_at_forward=False),
        lambda w: w["forward_tensors"]["action"].update(sha256="f" * 64),
        lambda w: w["identity_fields_at_forward"].update(index=[11, 4]),
        lambda w: w.update(processed_tensors={}, forward_tensors={}),
        lambda w: w.update(accelerate_step_was_skipped=True),
        lambda w: w.update(original_parquet_sha256="d" * 64),
        lambda w: w["events"].pop(6),
    ],
)
def test_contradictory_evidence_refuses(tmp_path, plant):
    row = update(1)
    plant(row["witness"])
    with pytest.raises(ValueError):
        audit(tmp_path, [context(), row, update(2), finish()])


@pytest.mark.parametrize(
    "change",
    [
        lambda rows: rows[0].update(selected_view_sha256="e" * 64),
        lambda rows: rows[1].update(step=True),
        lambda rows: rows.insert(2, update(1)),
        lambda rows: rows.append(update(2)),
        lambda rows: rows[-1].update(step=1),
        lambda rows: rows[-1].update(trainer_exit=False),
    ],
)
def test_disagreeing_identity_sequence_or_terminal_refuses(tmp_path, change):
    rows = [context(), update(1), update(2), finish()]
    change(rows)
    with pytest.raises(ValueError):
        audit(tmp_path, rows)


def test_resumed_process_uses_absolute_step_and_parent_checkpoint(tmp_path):
    ctx = context(start_step=3, end_step=5, process_id="restart", parent_checkpoint_sha256="e" * 64)
    report = audit(tmp_path, [ctx, update(4), update(5), finish(5)], ctx=ctx)
    assert report["status"] == "COMPLETE"
    assert report["requested_updates"] == 2
    ctx["parent_checkpoint_sha256"] = None
    with pytest.raises(ValueError, match="parent"):
        audit(tmp_path, [ctx, update(4), update(5), finish(5)], ctx=ctx)


def test_cli_authenticates_context_and_parquet_before_inspecting(tmp_path, capsys):
    from kedalion.bringup.update_journal import main

    ctxfile = tmp_path / "context.json"
    ctxfile.write_bytes(canonical_json_line(context()))
    journal = write(tmp_path, [context(), update(1), update(2), finish()])
    base = [
        "--journal",
        str(journal),
        "--context",
        str(ctxfile),
        "--context-sha256",
        sha256_hex(ctxfile.read_bytes()),
    ]
    assert main([*base, "--original-parquet", str(ctxfile)]) == 2
    assert "Parquet" in capsys.readouterr().err
    assert main(base) == 2
    assert json.loads(capsys.readouterr().out)["status"] == "INCOMPLETE"
    assert main([*base[:-1], "f" * 64]) == 2
    assert "context" in capsys.readouterr().err


def test_successful_process_exit_with_observer_detached_early_remains_incomplete(tmp_path):
    report = audit(tmp_path, [context(), update(1), finish(1)])
    assert report["status"] == "INCOMPLETE"
    assert report["terminal_step"] == 1
    assert report["trainer_exit"] == 0
    assert report["completed_updates"] == 1
    assert report["missing_step_ranges"] == [[2, 2]]


def test_nonzero_exit_preserves_even_a_fully_observed_interval(tmp_path):
    report = audit(tmp_path, [context(), update(1), update(2), finish(code=1)])
    assert report["status"] == "INCOMPLETE"
    assert report["completed_updates"] == 2
    assert report["source_verified_updates"] == 2
    assert report["trainer_exit"] == 1


def test_forward_receipt_shape_types_cannot_change(tmp_path):
    row = update(1)
    row["witness"]["forward_tensors"]["action"]["shape"][0] = 2.0
    with pytest.raises(ValueError, match="forward"):
        audit(tmp_path, [context(), row, update(2), finish()])


@pytest.mark.parametrize("plant", ["duplicate", "missing", "number", "length"])
def test_original_source_must_resolve_complete_typed_frame_sequences(tmp_path, plant):
    from kedalion.bringup.update_journal import audit_journal

    ctx = context(episode_lengths={"1": 2})
    originals = source()
    if plant == "duplicate":
        originals.append(originals[-1])
    elif plant == "missing":
        originals[-1]["frame_index"] = 3
    elif plant == "number":
        originals[-1]["action"][0] = float("nan")
    else:
        ctx["episode_lengths"]["1"] = 3
    journal = write(tmp_path, [ctx, update(1), update(2), finish()])
    with pytest.raises(ValueError):
        audit_journal(journal, ctx, originals)


def test_declared_original_ids_and_selected_view_digests_cannot_relabel_payload(tmp_path):
    row = update(1)
    w = row["witness"]
    # Both copies agree with each other, but the int64 tensor is from a different row ordering.
    for key in ("forward_tensors", "processed_tensors"):
        w[key]["index"]["sha256"] = sha256_hex(struct.pack("<2q", 11, 4))
    with pytest.raises(ValueError, match="ordered"):
        audit(tmp_path, [context(), row, update(2), finish()])
