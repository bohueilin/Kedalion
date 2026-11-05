"""EEM acceptance records and payload capture scoring, using planted measurements."""

from pathlib import Path

import pytest

from kedalion.exit_criteria import ExitRecord, write_exit_record


def accepted(criterion, measured=0.0):
    return ExitRecord(
        criterion=criterion,
        threshold=0.0,
        comparator="==",
        unit="failed checks",
        label="doc-stated design 3.11 fixture",
        measured_value=measured,
        run_id="acceptance",
        sha256sums_digest="a" * 64,
        verifier_exit_code=0,
        supervising_human="R. Roe",
    )


def test_eem_freeze_requires_both_acceptance_records(tmp_path):
    eem = accepted("block1-00-eem-freeze")
    with pytest.raises(ValueError, match="pose-source-bench"):
        write_exit_record(tmp_path, eem)
    write_exit_record(tmp_path, accepted("block1-00a-pose-source-bench"))
    with pytest.raises(ValueError, match="payload-gate"):
        write_exit_record(tmp_path, eem)
    write_exit_record(tmp_path, accepted("block1-00b-payload-gate", 1.0))
    with pytest.raises(ValueError, match="payload-gate"):
        write_exit_record(tmp_path, eem)
    write_exit_record(tmp_path, accepted("block1-00b-payload-gate"))
    assert write_exit_record(tmp_path, eem).is_file()


@pytest.mark.parametrize(
    "duration,load,passed", [(60.0, 600, True), (59.99, 600, False), (60.0, 601, False)]
)
def test_payload_gate_duration_and_shoulder_load(duration, load, passed):
    from kedalion.bringup.eem import payload_report
    from kedalion.safety.config import load_yaml

    root = Path(__file__).resolve().parents[3]
    rules = load_yaml(root / "configs/bringup/freeze_rules.yaml")["eem"]
    captures = {
        arm: {"hold_elapsed_s": duration, "load": [{"shoulder_lift": load}] * 1800}
        for arm in ("follower_left", "follower_right")
    }
    report = payload_report(captures, rules, 30)
    assert (report["failed_checks"] == 0) is passed
    assert report["peak_shoulder_load_percent"] == load / 10
    with pytest.raises(ValueError, match="both followers"):
        payload_report({"follower_left": captures["follower_left"]}, rules, 30)
