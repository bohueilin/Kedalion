"""Stage A cell membership joins the original training-view selection and observed cell sheet."""

import json
from pathlib import Path

import pytest

from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from tests.unit.bringup.test_training_view import (
    DATA,
    EP,
    native_fake,
    put,
)
from tests.unit.bringup.test_training_view import (
    inputs as inputs,
)

REPO = Path(__file__).resolve().parents[3]


def digest(path):
    return sha256_hex(path.read_bytes())


@pytest.fixture
def archive(inputs, monkeypatch):
    view = native_fake(monkeypatch)
    dataset, ledger, out = inputs
    session = ledger.parent
    cells = [f"recorded-{i}" for i in range(10)]
    plan = session / "study-plan.json"
    plan.write_bytes(
        canonical_json_line(
            {
                "schema_id": "kedalion.task1-cell-plan.v1",
                "session_id": "s-one",
                "cells": cells,
            }
        )
    )
    # One extra quarantined episode. A real mix forces a separate view with original IDs.
    total = 101
    template = json.loads((dataset / EP).read_bytes())[0]
    meta, frames, rows = [], [], []
    for i in range(total):
        meta.append(
            template
            | {
                "episode_index": i,
                "length": 1,
                "dataset_from_index": i,
                "dataset_to_index": i + 1,
                "stats/action/count": [1],
                "stats/observation.state/count": [1],
                "stats/observation.images.wrist/count": [1],
            }
        )
        frames.append(
            {
                "episode_index": i,
                "index": i,
                "frame_index": 0,
                "action": [0.0],
                "observation.state": [0.0],
            }
        )
        sidecar = put(
            session,
            f"sidecar/episode_{i:06d}.jsonl",
            canonical_json_line({"episode_index": i, "tick": 0}),
        )
        rows.append(
            {
                "session_id": "s-one",
                "episode_index": i,
                "verdict": "HOLD" if i == 0 else "PASS",
                "sidecar_sha256": digest(sidecar),
            }
        )
    put(dataset, EP, canonical_json_line(meta))
    put(dataset, DATA, canonical_json_line(frames))
    info = json.loads((dataset / "meta/info.json").read_bytes())
    put(
        dataset,
        "meta/info.json",
        canonical_json_line(info | {"total_episodes": total, "total_frames": total}),
    )
    ledger.write_bytes(
        b"".join(canonical_json_line(row) for row in [rows[0] | {"verdict": "PASS"}, *rows])
    )
    result = view.prepare(dataset, ledger, out)
    metadata = put(
        session,
        "session_metadata.json",
        canonical_json_line(
            {
                "session_id": "s-one",
                "dataset_repo_id": "local/synthetic",
                "episode_cells": {
                    "source": "owner's synthetic sheet",
                    "plan_sha256": digest(plan),
                    "cells": cells,
                    "episodes": {str(i): cells[max(i - 1, 0) // 10] for i in range(total)},
                },
            }
        ),
    )
    return {
        "dataset_root": out / "dataset",
        "session_dir": session,
        "receipt": out / "receipt.json",
        "receipt_sha256": result["receipt_sha256"],
        "cell_plan": plan,
        "cell_plan_sha256": digest(plan),
        "metadata_sha256": digest(metadata),
        "root": REPO,
    }


def changed_metadata(args, mutate, *, repin=True):
    path = args["session_dir"] / "session_metadata.json"
    meta = json.loads(path.read_bytes())
    mutate(meta)
    path.write_bytes(canonical_json_line(meta))
    if repin:
        args["metadata_sha256"] = digest(path)


def cli(args, *flags):
    from kedalion.bringup.stage_a_coverage import main

    return main(
        [s for k, v in args.items() for s in ("--" + k.replace("_", "-"), str(v))] + list(flags)
    )


def test_ten_by_ten_admits_only_current_pass_and_records_source_scope(archive, capsys):
    assert cli(archive) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["meets_coverage"] is True
    assert report["selected_episode_ids"] == list(range(1, 101))
    assert report["saved_episodes"] == 101
    assert list(report["per_cell"]["recorded-0"]["selected_episode_ids"]) == list(range(1, 11))
    assert report["per_cell"]["recorded-0"]["shortfall"] == 0
    assert report["cell_plan_sha256"] == archive["cell_plan_sha256"]
    assert report["training_view"]["receipt_sha256"] == archive["receipt_sha256"]
    assert report["session_metadata_sha256"] == archive["metadata_sha256"]
    assert "owner" in report["assignment_source"] and report["session_id"] == "s-one"
    assert cli(archive, "--print-episodes") == 0
    assert capsys.readouterr().out == ",".join(str(i) for i in range(1, 101)) + "\n"
    assert not (archive["session_dir"] / "exit").exists()


def test_a_hundred_pass_in_one_cell_refuses_and_lists_nine_uncovered(archive, capsys):
    changed_metadata(
        archive,
        lambda m: m["episode_cells"].update(episodes={str(i): "recorded-0" for i in range(101)}),
    )
    assert cli(archive) == 1
    result = json.loads(capsys.readouterr().out)
    assert not result["meets_coverage"]
    assert result["per_cell"]["recorded-0"]["selected_episode_ids"] == list(range(1, 101))
    assert [x["shortfall"] for x in result["per_cell"].values()] == [0, *[10] * 9]
    assert cli(archive, "--print-episodes") == 1
    captured = capsys.readouterr()
    assert captured.out == "" and "recorded-9" in captured.err


@pytest.mark.parametrize(
    "change",
    [
        "unpinned_metadata",
        "unpinned_plan",
        "cross_session",
        "duplicate_plan",
        "nine_planned",
        "extra_cell",
        "missing_assignment",
        "wrong_plan_in_sheet",
        "source_missing",
        "raw_sidecar_tampered",
        "prepared_dataset_changed",
        "receipt_pin_wrong",
    ],
)
def test_requires_independent_plan_and_current_view_sources(archive, capsys, change):
    plan = archive["cell_plan"]
    if change in ("unpinned_plan", "cross_session", "duplicate_plan", "nine_planned"):
        data = json.loads(plan.read_bytes())
        if change == "cross_session":
            data["session_id"] = "different"
        elif change == "duplicate_plan":
            data["cells"][1] = data["cells"][0]
        elif change == "nine_planned":
            data["cells"].pop()
        plan.write_bytes(canonical_json_line(data) + b"\n")
        if change != "unpinned_plan":
            archive["cell_plan_sha256"] = digest(plan)
            changed_metadata(archive, lambda m: m["episode_cells"].update(plan_sha256=digest(plan)))
    elif change == "unpinned_metadata":
        changed_metadata(archive, lambda m: m.update(operator="changed"), repin=False)
    elif change == "missing_assignment":
        changed_metadata(archive, lambda m: m["episode_cells"]["episodes"].pop("100"))
    elif change == "extra_cell":
        changed_metadata(archive, lambda m: m["episode_cells"]["cells"].append("unplanned"))
    elif change == "wrong_plan_in_sheet":
        changed_metadata(archive, lambda m: m["episode_cells"].update(plan_sha256="0" * 64))
    elif change == "source_missing":
        changed_metadata(archive, lambda m: m["episode_cells"].pop("source"))
    elif change == "raw_sidecar_tampered":
        (archive["session_dir"] / "sidecar/episode_000001.jsonl").write_bytes(b"changed")
    elif change == "prepared_dataset_changed":
        (archive["dataset_root"] / DATA).write_bytes(b"changed")
    else:
        archive["receipt_sha256"] = "0" * 64
    assert cli(archive, "--print-episodes") == 2
    captured = capsys.readouterr()
    assert not captured.out and "refused" in captured.err.lower()


@pytest.mark.parametrize("case", ["linked_raw", "non_object_mapping", "empty_cell_id"])
def test_cli_refuses_ambiguous_or_redirected_operator_sources(archive, capsys, case):
    if case == "linked_raw":
        path = archive["session_dir"] / "sidecar/episode_000055.jsonl"
        relocated = archive["session_dir"] / "different-origin.jsonl"
        path.rename(relocated)
        path.symlink_to(relocated)
    elif case == "non_object_mapping":
        changed_metadata(archive, lambda m: m.update(episode_cells=["not an assignment"]))
    else:
        plan = archive["cell_plan"]
        document = json.loads(plan.read_bytes())
        document["cells"][0] = " TBD-measure "
        plan.write_bytes(canonical_json_line(document))
        archive["cell_plan_sha256"] = digest(plan)

        def alter(m):
            assign = m["episode_cells"]
            assign["plan_sha256"] = digest(plan)
            assign["cells"][0] = " TBD-measure "
            assign["episodes"] = {
                index: (" TBD-measure " if cell == "recorded-0" else cell)
                for index, cell in assign["episodes"].items()
            }

        changed_metadata(archive, alter)
    assert cli(archive, "--print-episodes") == 2
    assert not capsys.readouterr().out


def test_stage_a_requires_v2_even_for_an_independently_pinned_v1_receipt(archive, capsys):
    receipt = archive["receipt"]
    historical = json.loads(receipt.read_bytes())
    historical["schema_id"] = "kedalion.selected-training-view.v1"
    historical.pop("dense_validation", None)
    receipt.write_bytes(canonical_json_line(historical))
    archive["receipt_sha256"] = digest(receipt)
    assert cli(archive, "--print-episodes") == 2
    captured = capsys.readouterr()
    assert not captured.out and "re-prepare" in captured.err
