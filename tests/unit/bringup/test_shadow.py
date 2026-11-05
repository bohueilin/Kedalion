import hashlib
import threading
from types import SimpleNamespace

from kedalion.bringup.shadow import checkpoint_sha256, shadow_divergence, shadow_record
from kedalion.lerobot_adapters.shadow_tap import ShadowTap


def test_divergence_per_horizon():
    human = [{"j": float(t)} for t in range(34)]  # tick 5 + 30 is past the end
    chunks = [(0, [{"j": float(t) + 1.0} for t in range(31)]), (5, [{"j": 5.0}] * 31)]
    report = shadow_divergence(chunks, human, horizons=(0, 10, 30))
    assert report[0]["j"] == {"n": 2, "p50": 0.0, "p99": 1.0}
    assert report[10]["j"]["p99"] == 10.0
    assert report[30]["j"]["n"] == 1


def test_policy_output_never_reaches_send_action(fake_bimanual, step_clock):
    release = threading.Event()

    def predict(obs):
        release.wait(timeout=5)
        return [{"left_shoulder_pan.pos": 99.0}] * 3

    tap = ShadowTap(fake_bimanual, predict, clock=step_clock)
    for k in range(3):
        tap.get_observation()
        tap.send_action({"left_shoulder_pan.pos": float(k), "left_gripper.pos": 10.0})
    release.set()
    tap.join()
    assert [s["left_shoulder_pan.pos"] for s in fake_bimanual.sent] == [0.0, 1.0, 2.0]
    assert [c["tick"] for c in tap.chunks] == [0]
    assert tap.chunks[0]["chunk"][0]["left_shoulder_pan.pos"] == 99.0
    assert len(tap.human) == 3
    assert [t["tick"] for t in tap.ticks] == [0, 1, 2]
    assert all(t["t_send_end"] > t["t_loop_start"] for t in tap.ticks)


def test_shadow_record_binds_the_checkpoint_weights(tmp_path, fake_bimanual):
    (tmp_path / "model.safetensors").write_bytes(b"weights")
    digest = checkpoint_sha256(tmp_path)
    assert digest == hashlib.sha256(b"weights").hexdigest()
    tap = ShadowTap(fake_bimanual, lambda obs: [{"left_shoulder_pan.pos": 0.0}] * 2)
    tap.get_observation()
    tap.send_action({"left_shoulder_pan.pos": 0.0, "left_gripper.pos": 10.0})
    tap.join()
    record = shadow_record(tap, (0, 10), digest)
    assert record["checkpoint_sha256"] == digest and record["horizons"] == [0, 10]
    assert [t["tick"] for t in record["ticks"]] == [0]
    assert record["divergence"]["0"]["left_shoulder_pan.pos"]["p99"] == 0.0


def test_shadow_record_retains_the_execution_binding_captured_before_streaming():
    tap = SimpleNamespace(chunks=[], human=[], ticks=[])
    execution = {
        "session_id": "sess-1",
        "task": "task1-portafilter-replica",
        "captured_at_utc": "2026-01-01T12:00:00Z",
        "provenance_sha256": "a" * 64,
    }
    record = shadow_record(tap, (0, 10), "c" * 64, execution=execution)
    assert record["execution"] == execution
