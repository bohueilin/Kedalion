import json
from types import SimpleNamespace

import pytest

from kedalion.bringup.admission import (
    admit_episode,
    admitted_episodes,
    attempt_path,
    finalize_attempt,
    session_counts,
)


def write(path, ticks):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(t) + "\n" for t in ticks))
    return path


def test_attempt_lifecycle(tmp_path):
    first = write(attempt_path(tmp_path, "episode", 3, 1), [{"tick": 0}])
    assert first.name == "episode_000003.attempt1.jsonl"
    discarded = finalize_attempt(first, saved=False)
    assert discarded == tmp_path / "sidecar/discarded/episode_000003.attempt1.jsonl"
    second = write(attempt_path(tmp_path, "episode", 3, 2), [{"tick": 0}])
    assert finalize_attempt(second, saved=True) == tmp_path / "sidecar/episode_000003.jsonl"


def fake_evaluate(ticks, meta, cfg):
    spiky = any(t.get("flags") for t in ticks)
    finding = SimpleNamespace(id="velocity_spike", severity="ERROR", message="11.3 deg/tick")
    return SimpleNamespace(verdict="HOLD" if spiky else "PASS", findings=[finding] if spiky else [])


def test_ledger_admits_only_pass_and_counts(tmp_path):
    qa = tmp_path / "episode_qa.yaml"
    qa.write_text("version: 1\n")
    ledger = tmp_path / "gate1_ledger.jsonl"
    for k, flags in enumerate([[], ["SPIKE"], []]):
        sidecar = write(tmp_path / f"sidecar/episode_{k:06d}.jsonl", [{"tick": 0, "flags": flags}])
        verdict = admit_episode(sidecar, k, None, None, qa, ledger, fake_evaluate)
        assert verdict == ("HOLD" if flags else "PASS")
    assert admitted_episodes(ledger) == [0, 2]
    assert session_counts(ledger) == {"recorded": 3, "PASS": 2, "HOLD": 1}
    entry = json.loads(ledger.read_text().splitlines()[1])
    assert entry["findings"] == [
        {"id": "velocity_spike", "severity": "ERROR", "message": "11.3 deg/tick"}
    ]
    assert len(entry["qa_config_sha256"]) == 64


def test_finalize_never_overwrites(tmp_path):
    write(tmp_path / "sidecar/episode_000001.jsonl", [])
    attempt = write(attempt_path(tmp_path, "episode", 1, 2), [])
    with pytest.raises(FileExistsError):
        finalize_attempt(attempt, saved=True)
