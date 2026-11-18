"""Ledger digests bind the raw recording and Gate 1 thresholds actually evaluated."""

from types import SimpleNamespace

import pytest

from kedalion.bringup.admission import admit_episode, admitted_episodes
from kedalion.evidence.canonical import sha256_hex, strict_json_loads
from tests.unit.bringup.test_record_driver import driver as driver


def result(verdict):
    return SimpleNamespace(verdict=verdict, findings=[])


def test_raw_and_configuration_hashes_survive_replacement_during_evaluation(tmp_path):
    raw = tmp_path / "raw.jsonl"
    before = b' {"tick":0,"legacy":true} \n'
    after = b'{"tick":0,"replacement":true}\n'
    raw.write_bytes(before)
    qa = tmp_path / "qa.yaml"
    qa.write_bytes(b"a caller-defined legacy config")
    ledger = tmp_path / "ledger.jsonl"

    def evaluate(ticks, meta, cfg):
        assert ticks == [{"tick": 0, "legacy": True}] and cfg == {"from": "external caller"}
        raw.write_bytes(after)
        qa.write_bytes(b"a changed config")
        return result("PASS")

    assert admit_episode(raw, 0, None, {"from": "external caller"}, qa, ledger, evaluate) == "PASS"
    record = strict_json_loads(ledger.read_bytes())
    assert record["sidecar_sha256"] == sha256_hex(before)
    assert record["qa_config_sha256"] == sha256_hex(b"a caller-defined legacy config")
    assert record["qa_config_binding"] == "CALLER_SUPPLIED_CONFIG"
    assert raw.read_bytes() == after


@pytest.mark.parametrize(
    "bad",
    [
        b'{"tick":1,"tick":0}\n',
        b'{"nested":{"phase":"reset","phase":"record"}}\n',
        b'{"x":NaN}\n',
        b'{"x":Infinity}\n',
        b'{"x":1e999}\n',
        b'{"a":"\xff"}\n',
        b'{"tick":0}\n\n',
        b'{"tick":0}\nBROKEN\n',
        b"[]\n",
        b'{"tick":0}\n42\n',
        b"",
    ],
)
def test_invalid_retained_bytes_supersede_a_pass_without_evaluating_a_prefix(tmp_path, bad):
    raw = tmp_path / "raw.jsonl"
    qa = tmp_path / "qa.yaml"
    qa.write_bytes(b"legacy")
    ledger = tmp_path / "ledger.jsonl"
    good = b'{"tick":0}\n'
    raw.write_bytes(good)
    convert_calls = []

    def evaluate(ticks, *_):
        convert_calls.append(ticks)
        return result("PASS")

    assert admit_episode(raw, 3, None, None, qa, ledger, evaluate) == "PASS"
    raw.write_bytes(bad)
    assert admit_episode(raw, 3, None, None, qa, ledger, evaluate) == "INVALID_EVIDENCE"
    assert convert_calls == [[{"tick": 0}]]
    assert raw.read_bytes() == bad and admitted_episodes(ledger) == []
    records = [strict_json_loads(line) for line in ledger.read_bytes().splitlines()]
    assert [r["verdict"] for r in records] == ["PASS", "INVALID_EVIDENCE"]
    assert records[1]["sidecar_sha256"] == sha256_hex(bad)
    assert records[1]["findings"][0]["id"] == "sidecar.parse"
    assert records[1]["findings"][0]["severity"] == "CRITICAL"


def test_recording_driver_pins_config_at_session_start_and_admission_parses_those_bytes(
    tmp_path, driver
):
    from tests.unit.bringup.test_gate1_records import REPO

    path = tmp_path / "configs/gates/episode_qa.yaml"
    path.parent.mkdir(parents=True)
    before = (REPO / "configs/gates/episode_qa.yaml").read_bytes()
    path.write_bytes(before)
    snapshot = driver._gate1(tmp_path)
    later = before.replace(b"gate1-v0.1.0", b"gate1-v0.2.0")
    assert later != before
    path.write_bytes(later)
    raw = tmp_path / "raw.jsonl"
    raw.write_bytes(b'{"tick":0}\n')
    ledger = tmp_path / "ledger.jsonl"
    observed = []

    def compare(_, meta, cfg):
        observed.append(cfg.qa_gate_version)
        return result("HOLD")

    assert admit_episode(raw, 0, None, None, snapshot, ledger, compare) == "HOLD"
    row = strict_json_loads(ledger.read_bytes())
    assert observed == ["gate1-v0.1.0"]
    assert row["qa_config_sha256"] == sha256_hex(before)
    assert row["qa_config_binding"] == "PARSED_FROM_SESSION_SNAPSHOT"


def test_bad_initial_config_still_refuses_before_session_start(tmp_path, driver):
    p = tmp_path / "configs/gates/episode_qa.yaml"
    p.parent.mkdir(parents=True)
    p.write_text("unknown: yes\n")
    with pytest.raises(ValueError):
        driver._gate1(tmp_path)


@pytest.mark.parametrize(
    "bad",
    [
        rb'{"\ud800":1, "\ud800":2}',
        b'{"' + b"k" * 1500 + b'":1,"' + b"k" * 1500 + b'":2}',
        b'{"nested":' + b"[" * 3000 + b"0" + b"]" * 2999 + b"}",
    ],
)
def test_unprintable_or_deeply_nested_invalid_input_can_still_be_logged(tmp_path, bad):
    source, qa, ledger = (tmp_path / name for name in ("raw", "qa", "ledger"))
    source.write_bytes(bad)
    qa.write_bytes(b"legacy")
    assert admit_episode(source, 0, None, None, qa, ledger, lambda *_: pytest.fail()) == (
        "INVALID_EVIDENCE"
    )
    record = strict_json_loads(ledger.read_bytes())
    assert record["sidecar_sha256"] == sha256_hex(bad)
    assert (
        len(record["findings"][0]["message"]) <= 300
    )  # same bounded diagnostic as sidecar.convert


@pytest.mark.parametrize("problem", ["missing_camera_key", "joint_array", "null_loop_time"])
def test_schema_failure_in_production_projection_retains_the_invalid_input_record(
    tmp_path, fake_bimanual, step_clock, driver, problem
):
    from kedalion.evidence.canonical import canonical_json_line
    from tests.unit.bringup.test_gate1_records import QA, REPO, record_episode, session_records

    rows, robot = record_episode(tmp_path, fake_bimanual, step_clock)
    if problem == "missing_camera_key":
        del rows[-1]["cam_wrist_left_hash"]
    elif problem == "joint_array":
        rows[-1]["q_follower"] = []
    else:
        rows[-1]["t_loop_start"] = None
    data = b"".join(canonical_json_line(row) for row in rows)
    raw, result_dir, ledger = (tmp_path / name for name in ("raw", "converted", "ledger"))
    raw.write_bytes(data)
    qa = REPO / "configs/gates/episode_qa.yaml"
    evaluate = driver._evaluate(result_dir, session_records(robot))
    assert admit_episode(raw, 0, None, QA, qa, ledger, evaluate) == "INVALID_EVIDENCE"
    row = strict_json_loads(ledger.read_bytes())
    assert row["findings"][0]["id"] == "sidecar.convert"
    assert row["sidecar_sha256"] == sha256_hex(data)
    assert not result_dir.exists()
