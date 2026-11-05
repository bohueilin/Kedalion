from pathlib import Path

import pytest

from kedalion.bringup.trainlog import (
    Table4cConfig,
    aa_relative_difference,
    parse_train_log,
    step_time_report,
)

HERE = Path(__file__).resolve()
CFG = Table4cConfig.from_yaml(HERE.parents[3] / "configs/bringup/table4c.yaml")
SAMPLE = (HERE.parents[2] / "fixtures/bringup/train_log_sample.txt").read_text()


def test_parse_uses_ordinal_steps_and_v061_meter_names():
    windows = parse_train_log(SAMPLE, CFG.log_freq)
    assert [w.step for w in windows] == [50, 100, 150, 200, 250, 300, 350, 400, 450]
    assert windows[0].update_s == 1.402
    assert windows[0].data_s == 0.611
    assert windows[0].step_s == pytest.approx(2.013)


def test_report_discards_warmup_and_flags_dataloader_bound():
    report = step_time_report(parse_train_log(SAMPLE, CFG.log_freq), CFG)
    assert (report["windows"], report["first_step"], report["last_step"]) == (3, 350, 450)
    assert report["median_update_s"] == 0.812
    assert report["median_data_s"] == 0.030
    assert report["median_step_s"] == pytest.approx(0.842)
    assert report["dataloader_bound"] is False


def test_resumed_log_is_rejected():
    with pytest.raises(ValueError, match="resumed or filtered"):
        parse_train_log(SAMPLE.replace("step:50 ", "step:1050 "), CFG.log_freq)


def test_aa_relative_difference():
    assert aa_relative_difference(0.84, 0.86) == pytest.approx(0.02 / 0.85)
