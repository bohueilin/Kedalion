from pathlib import Path

from kedalion.bringup.config import Block1Config
from kedalion.bringup.policy_feed import ChunkQueue, screen_chunk
from kedalion.safety.limiter import LimitsConfig
from kedalion.safety.liveness import LivenessConfig

REPO = Path(__file__).resolve().parents[3]
LIMITS = LimitsConfig.from_yaml(REPO / "configs/safety/limits.yaml")
LIVENESS = LivenessConfig.from_yaml(REPO / "configs/safety/liveness.yaml")
SLOT = 1_000_000_000 // LIVENESS.loop_hz
HOLD_STILL = {"left_shoulder_pan.pos": 0.0, "left_gripper.pos": 10.0}  # the fake's pose
RANGES = {"left_shoulder_pan.pos": (-90.0, 90.0), "left_gripper.pos": (0.0, 100.0)}
CAPS = {"left_shoulder_pan.pos": 5.0, "left_gripper.pos": 5.0}  # TELEOP caps (Table 8a S6)


def test_shipped_policy_feed_settings():
    cfg = Block1Config.from_yaml(REPO / "configs/bringup/block1.yaml")
    feed = cfg.policy_feed
    assert feed.n_action_steps == 25  # Table 4a lab value
    assert (feed.computation_s, feed.constraint_s, feed.switch_interval_s) == (0.002, 0.005, 5e-4)
    assert int(cfg.chunk_inference.budget_factor * feed.n_action_steps) == 12  # refill at 12


def test_queue_commits_by_tick_and_a_newer_chunk_replaces_the_rest():
    queue = ChunkQueue()
    assert queue.commit(10, [{"a": float(j)} for j in range(25)], now=13) == 22
    assert queue.pop(12) is None and queue.pop(13) == {"a": 3.0}
    assert queue.remaining(13) == 21
    queue.commit(20, [{"a": 100.0 + j} for j in range(5)], now=21)
    assert queue.pop(21) == {"a": 101.0} and queue.remaining(21) == 3
    assert queue.pop(30) is None and queue.remaining(30) == 0


def chunk(values):
    return [{"left_shoulder_pan.pos": v, "left_gripper.pos": 10.0} for v in values]


def screen(actions, cage=None):
    window = LIMITS.ticks(LIMITS.clamp_monitor.saturation_window_s)
    return screen_chunk(actions, HOLD_STILL, CAPS, RANGES, LIMITS.clamp_monitor, window, cage)


def test_screen_accepts_chunks_inside_the_limits():
    assert screen(chunk([2.0 * j for j in range(25)])) == []  # within the 5 deg/tick cap
    assert screen(chunk([40.0] * 25)) == []  # clamped 7 ticks while |a - q| decreases


def test_screen_refuses_bad_keys_values_ranges_and_cage_holds():
    assert screen([{"left_shoulder_pan.pos": 1.0}])[0].startswith("CHUNK_INVALID:action 0")
    assert screen(chunk([float("nan")]))[0].startswith("CHUNK_INVALID:action 0")
    out_of_range = "CAGE_HIT:chunk action 1 left_shoulder_pan.pos=95.0 range"
    assert screen(chunk([0.0, 95.0])) == [out_of_range]

    def cage(target):
        return "HOLD" if target["left_shoulder_pan.pos"] == 3.0 else "OK"

    assert screen(chunk([1.0, 2.0, 3.0]), cage) == ["CAGE_HIT:chunk action 2"]


def test_screen_refuses_a_chunk_that_saturates_the_clamp():
    runaway = chunk([8.0 * (j + 1) for j in range(11)])  # |a - q| grows on every clamped tick
    assert screen(runaway) == ["CLAMP_SATURATED:chunk action 9 run 10"]
    far = chunk([85.0] * 25)  # converging, but clamped on 16 of the ticks of 1 s
    assert screen(far) == ["CLAMP_SATURATED:chunk action 15 16 clamped in 1 s"]
