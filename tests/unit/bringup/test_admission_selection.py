"""A training launch and episode counts must interpret each original ledger row identically."""

import json

import pytest

from kedalion.bringup import table4c_cli
from kedalion.bringup.admission import admitted_episodes, session_counts
from tests.unit.bringup.test_table4c_cli import args
from tests.unit.bringup.test_table4c_cli import root as root


@pytest.mark.parametrize("reader", [admitted_episodes, session_counts])
@pytest.mark.parametrize(
    "bad",
    [
        '{"episode_index":1,"verdict":"HOLD","verdict":"PASS"}',
        '{"episode_index":true,"verdict":"PASS"}',
        '{"episode_index":1.0,"verdict":"PASS"}',
        '{"episode_index":-1,"verdict":"PASS"}',
        '{"episode_index":1,"verdict":"unknown"}',
        '{"episode_index":1,"verdict":"PASS","measurement":1e500}',
        '{"episode_index":1,"verdict":"PASS","session_id":"other"}',
        '{"episode_index":1,"verdict":"PASS","session_id":null}',
        "[]",
    ],
)
def test_reject_ambiguous_rows_even_if_superseded(root, bad, reader):
    ledger = root / "gate1_ledger.jsonl"
    valid = b'{"episode_index":1,"verdict":"HOLD","session_id":"first"}\n'
    ledger.write_bytes(valid + bad.encode() + b"\n" + valid)
    with pytest.raises(ValueError, match="ledger line 2"):
        reader(ledger)


def test_malformed_ledger_never_launches_training_or_writes_a_measurement(root, capsys):
    ledger = root / "gate1_ledger.jsonl"
    with ledger.open("a") as out:
        out.write('{"episode_index":5,"verdict":"HOLD","verdict":"PASS"}\n')
    assert table4c_cli.run(args(root), runner=lambda *_: pytest.fail("training was launched")) == 2
    assert "ledger line 8" in capsys.readouterr().out
    assert not (root / "runs").exists() and not (root / "archive").exists()


def test_historical_and_new_rows_coexist_and_only_latest_verdict_selects(root):
    ledger = root / "gate1_ledger.jsonl"
    with ledger.open("a") as out:
        out.write(
            json.dumps({"episode_index": 1, "session_id": "current", "verdict": "HOLD"}) + "\n"
        )
        out.write(
            json.dumps({"episode_index": 5, "session_id": "current", "verdict": "CONDITIONAL"})
            + "\n"
        )
    assert admitted_episodes(ledger) == [0, 2, 3, 4, 6]
    assert admitted_episodes(ledger, accept=["CONDITIONAL"]) == [5]
    assert session_counts(ledger) == {"recorded": 7, "HOLD": 1, "CONDITIONAL": 1, "PASS": 5}


def test_recorder_ledger_carries_session_id_and_refuses_invalid_writer_keys(root):
    from kedalion.bringup.admission import admit_episode
    from tests.unit.bringup.test_admission import fake_evaluate

    path = root / "raw.jsonl"
    path.write_bytes(b'{"tick":0}\n')
    published = root / "output.jsonl"
    cfg = root / "configs/bringup/table4c.yaml"

    def admit(index, session):
        return admit_episode(
            path, index, None, None, cfg, published, fake_evaluate, session_id=session
        )

    assert admit(1, "first") == "PASS"
    before = published.read_bytes()
    assert json.loads(before)["session_id"] == "first"
    for index, session in ((True, "first"), (-1, "first"), (1, " ")):
        with pytest.raises(ValueError):
            admit(index, session)
    assert published.read_bytes() == before
