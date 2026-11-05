"""Hardware provenance with only filesystem fixtures; no adapter imports."""

import json

import pytest

from kedalion.evidence.canonical import sha256_hex

AUTH = {
    "kind": "HW_SESSION",
    "issued_by": "Owner",
    "operator": "Operator",
    "supervising_human": "Supervisor",
    "issued_at": "2026-01-01T00:00:00Z",
    "expires_at": "2026-01-02T00:00:00Z",
    "task": "fixture",
    "ic_set": ["ic-00"],
    "checkpoint_digest": "c" * 64,
}


def test_capture_carries_records_configs_and_human_issued_scope(tmp_path):
    from kedalion.evidence.provenance import capture

    root, session = tmp_path / "repo", tmp_path / "session"
    for path, payload in {
        root / "configs/example.yaml": "config_version: 4\nvalue: TBD-measure\n",
        root / "calibration/manifest.json": '{"left": "digest"}',
        root / "configs/robots/ports.yaml": "config_version: 1\nports: {}\n",
        session / "photometric_lock.json": '{"top": {"locked": true}}',
        session / "registers/session.json": '{"mode": "TELEOP", "buses": {}}',
        session / "exit/S2-01-estop-session.json": '{"run_id": "s1"}',
    }.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(payload)
    packet = capture(root, session, "s1", AUTH, {"lerobot": "0.6.1", "torch": "fixture"})
    assert packet["authorization"] == AUTH
    assert packet["env"]["lerobot"] == "0.6.1"
    assert packet["env"]["python"] and packet["env"]["platform"]
    snap = packet["hardware_snapshot"]
    assert snap["operator"] == "Operator" and snap["supervising_human"] == "Supervisor"
    config = snap["configs"]["configs/example.yaml"]
    assert config["config_version"] == 4
    assert config["sha256"] == sha256_hex((root / "configs/example.yaml").read_bytes())
    assert snap["records"]["S2-01-estop-session"]["value"]["run_id"] == "s1"
    assert snap["register_readback"]["session.json"]["value"]["mode"] == "TELEOP"
    assert snap["photometric_lock"]["value"]["top"]["locked"]
    assert snap["calibration_manifest"]["sha256"]
    assert str(tmp_path) not in json.dumps(packet)
    with pytest.raises(ValueError):
        capture(root, session, "s1", {"kind": "NOT_ISSUED"}, {})


def test_sealed_trust_preserves_each_session_and_digests(tmp_path):
    from kedalion.evidence.bundle import verify_bundle
    from kedalion.evidence.provenance import seal_hardware_bundle
    from kedalion.evidence.trust import TrustState

    packet = {
        "session_id": "s1",
        "authorization": AUTH,
        "env": {"python": "fixture"},
        "hardware_snapshot": {"configs": {}},
    }
    packet2 = packet | {"session_id": "s2", "authorization": AUTH | {"operator": "Second"}}
    verdict = {"verdict": "PROVEN", "driving_finding": "fixture"}
    result = seal_hardware_bundle(
        tmp_path, lambda _: verdict, [], {"slot_0": packet, "slot_1": packet2}
    )
    assert result == verdict and verify_bundle(tmp_path) == []
    trust = json.loads((tmp_path / "trust.json").read_bytes())
    for key in ("slot_0", "slot_1"):
        state = TrustState.model_validate_json(json.dumps(trust[key]["trust"]))
        assert state.evidence_integrity == "INTERNALLY_CONSISTENT"
        assert state.scope == "HW_LAB_SUPERVISED"
        assert state.deployment_permission == "NONE" and state.authoritative_status == "NOT_DEFINED"
    assert trust["slot_1"]["trust"]["authorization"]["operator"] == "Second"
    steps = [json.loads(line) for line in (tmp_path / "steps.jsonl").read_text().splitlines()]
    for name in ("env.json", "hardware_snapshot.json", "trust.json"):
        assert any(
            s["file"] == name and s["sha256"] == sha256_hex((tmp_path / name).read_bytes())
            for s in steps
        )
    (tmp_path / "trust.json").write_text("{}")
    assert verify_bundle(tmp_path)


@pytest.mark.parametrize(
    "key,value",
    [
        ("qa_gate_version", "qa-v1"),
        ("gate_thresholds_version", 2),
        ("schema_version", 1),
        ("config_version", "limits-v1"),
    ],
)
def test_config_provenance_keeps_the_actual_version_keys(tmp_path, key, value):
    from kedalion.evidence.provenance import capture

    root = tmp_path / "repo"
    config = root / "configs/fixture.json"
    config.parent.mkdir(parents=True)
    config.write_text(json.dumps({key: value}))
    packet = capture(root, tmp_path / "session", "s1", AUTH, {})
    actual = packet["hardware_snapshot"]["configs"]["configs/fixture.json"]
    assert actual["config_version"] == value
    assert actual["version_fields"] == {key: value}
