"""A consumed slot and its unattempted successors cannot receive a grade."""

import json

import pytest

from kedalion.bringup import eval_cli
from kedalion.bringup.grade_seal import GRADES_DIR, UNBLINDING
from tests.unit.bringup.test_eval_bundle import (
    CKPT,
    CKPT_PATH,
    fake_rollout,
    grades,
    root,  # noqa: F401
    schedule,
    slot_args,
)


@pytest.mark.parametrize("operation", ["seal-grades", "summarize"])
def test_consumed_slot_and_29_missing_slots_refuse_grading(root, capsys, operation):  # noqa: F811
    evidence, slots = schedule(root, "consumed", [{"path": CKPT_PATH, "sha256": CKPT}], 30)
    session = root / "sessions/sess-1"

    def damaged_rollout(command, log):
        code = fake_rollout(session)(command, log)
        sidecars = eval_cli.next_rollout_sidecar(session).parent
        next(sidecars.glob("rollout*.jsonl")).write_bytes(b"{")
        return code

    assert eval_cli.run_slot(slot_args(root, evidence, 0, session), damaged_rollout) == 2
    attempts = list((evidence / "logs").glob("*.attempt.json"))
    assert len(attempts) == 1
    assert json.loads(attempts[0].read_bytes())["status"] == "EVIDENCE_INVALID"
    grade_file = grades(root, "consumed", slots, set(range(27)))
    args = (
        ["--grader-id", "g1"]
        if operation == "seal-grades"
        else ["--root", str(root), "--run-id", "consumed"]
    )
    capsys.readouterr()
    status = eval_cli.main(
        [operation, "--evidence-dir", str(evidence), "--grades", str(grade_file), *args]
    )
    assert status != 0
    assert "PASS" not in capsys.readouterr().out
    assert not (root / "exit/block1-08-stage-a-id.json").exists()
    assert not (evidence / GRADES_DIR / "g1.json").exists()
    assert not (evidence / UNBLINDING).exists()


@pytest.mark.parametrize(
    "damage", ["missing_launcher", "missing_attempt", "slot", "status", "exit_code", "receipt"]
)
def test_last_slot_requires_matching_returned_execution(root, capsys, damage):  # noqa: F811
    from tests.unit.bringup.test_eval_bundle import run_all

    evidence, slots = schedule(root, "completed", [{"path": CKPT_PATH, "sha256": CKPT}], 30)
    run_all(root, evidence, slots, root / "sessions/sess-1")
    attempt = evidence / "logs/slot_029.attempt.json"
    launcher = evidence / eval_cli.ROLLOUTS / "slot_029.json"
    if damage == "missing_launcher":
        launcher.unlink()
    elif damage == "missing_attempt":
        attempt.unlink()
    else:
        row = json.loads(attempt.read_bytes())
        key, value = {
            "slot": ("slot", 28),
            "status": ("status", "RESERVED"),
            "exit_code": ("exit_code", 1),
            "receipt": ("execution_receipt_sha256", "f" * 64),
        }[damage]
        row[key] = value
        attempt.write_text(json.dumps(row))
    grade_file = grades(root, "completed", slots, set(range(27)))
    capsys.readouterr()
    assert (
        eval_cli.main(
            [
                "seal-grades",
                "--evidence-dir",
                str(evidence),
                "--grades",
                str(grade_file),
                "--grader-id",
                "g1",
            ]
        )
        == 2
    )
    assert "029" in capsys.readouterr().out
    assert not (evidence / GRADES_DIR / "g1.json").exists()


def test_returned_fake_rollouts_support_sealing_and_summary(root):  # noqa: F811
    evidence, slots = schedule(root, "returned", [{"path": CKPT_PATH, "sha256": CKPT}], 30)
    session = root / "sessions/sess-1"

    def completed_with_fault(command, log):
        fake_rollout(session)(command, log)
        return 1

    for slot in slots:
        index = slot["order"]
        launch = completed_with_fault if index == 29 else fake_rollout(session)
        expected_exit = 1 if index == 29 else 0
        assert eval_cli.run_slot(slot_args(root, evidence, index, session), launch) == expected_exit
    grade_file = grades(root, "returned", slots, set(range(27)))
    rows = [json.loads(line) for line in grade_file.read_text().splitlines()]
    rows[-1]["fault"] = True
    grade_file.write_text("".join(json.dumps(row) + "\n" for row in rows))
    args = ["--evidence-dir", str(evidence), "--grades", str(grade_file)]
    assert eval_cli.main(["seal-grades", *args, "--grader-id", "g1"]) == 0
    assert eval_cli.main(["summarize", *args, "--root", str(root), "--run-id", "complete"]) == 0
    assert (root / "exit/block1-08-stage-a-id.json").is_file()
