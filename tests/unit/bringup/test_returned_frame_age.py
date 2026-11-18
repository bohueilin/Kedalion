"""Bind host timestamps to returned frame identities under concurrent publication."""

from contextlib import contextmanager
from itertools import count
from types import SimpleNamespace

import numpy as np
import pytest

from kedalion.bringup.latency_components import _slot_windows
from kedalion.lerobot_adapters import sidecar_robot


@pytest.mark.parametrize(
    "publication",
    ["same", "new_identical_pixels", "copy", "missing", "unstamped", "failed_observation"],
)
def test_sidecar_uses_existing_snapshot_to_identify_wrapped_return(publication, monkeypatch):
    class ObservedArray(np.ndarray):
        def copy(self, *args, **kwargs):
            raise AssertionError("the sidecar must not copy frames to identify them")

    original = np.zeros((4, 4, 3), dtype=np.uint8).view(ObservedArray)
    replacement = np.zeros_like(original)
    snapshots = []

    @contextmanager
    def existing_lock():
        snapshots.append("lock")
        yield

    cam = SimpleNamespace(latest_frame=original, latest_timestamp=0.5, frame_lock=existing_lock())
    reads = []

    def observe():
        reads.append("wrapped read")
        if publication == "failed_observation":
            raise TimeoutError("no return")
        returned = original
        if publication == "new_identical_pixels":
            # Camera at the beginning of the bimanual read returned original. While the
            # right arm was read, the camera published an equal-looking new object.
            cam.latest_frame, cam.latest_timestamp = replacement, 0.7
        if publication == "unstamped":
            cam.latest_timestamp = None
        if publication == "copy":
            returned = replacement
        return {} if publication == "missing" else {"wrist": returned}

    hashed = []
    hash_frame = sidecar_robot.frame_hash

    def existing_hash(frame, stride):
        hashed.append(id(frame))
        return hash_frame(frame, stride)

    monkeypatch.setattr(sidecar_robot, "frame_hash", existing_hash)
    inner = SimpleNamespace(get_observation=observe, cameras={"wrist": cam})
    recorder = sidecar_robot.SidecarRobot(inner, 30, 30, [], clock=count(1_000_000_000).__next__)
    if publication == "failed_observation":
        with pytest.raises(TimeoutError):
            recorder.get_observation()
        row = recorder.last_tick
    else:
        returned = recorder.get_observation()
        if publication == "same":
            assert returned["wrist"] is original
        row = recorder.pending_tick
    expected = {
        "same": True,
        "new_identical_pixels": False,
        "copy": False,
        "missing": None,
        "unstamped": None,
        "failed_observation": None,
    }
    assert row["returned_frame_matches_snapshot"] == {"wrist": expected[publication]}
    assert reads == ["wrapped read"] and snapshots == ["lock"] and hashed == [id(cam.latest_frame)]
    assert row["t_cam_wrist"] == (
        int(cam.latest_timestamp * 1e9) if cam.latest_timestamp is not None else None
    )


def tick(index, match):
    start = (index + 1) * 1_000_000_000
    return {
        "tick": index,
        "episode_index": 5,
        "phase": "rollout",
        "read_error": None,
        "t_loop_start": start,
        "t_bus_read_end": start + 2_000_000,
        "t_cam_snapshot": start + 5_000_000,
        "t_cam_wrist": start - 3_000_000,
        "cam_wrist_hash": "a" * 64,
        "returned_frame_matches_snapshot": {"wrist": match},
    }


def test_exact_return_age_and_snapshot_age_have_separate_moments_and_coverage():
    rows = [tick(0, True), tick(1, False), tick(2, None), tick(3, True)]
    del rows[3]["returned_frame_matches_snapshot"]
    _, frame = _slot_windows(rows, 5)
    returned = frame["returned_observation_age_by_camera"]["wrist"]
    assert (returned["n"], returned["ticks"], returned["p50_ms"], returned["max_ms"]) == (
        1,
        4,
        5.0,
        5.0,
    )
    assert returned["excluded"] == {
        "different_returned_array": 1,
        "frame_identity_unavailable": 1,
        "legacy_no_identity": 1,
    }
    snap = frame["snapshot_age_by_camera"]["wrist"]
    assert snap["n"] == 4 and snap["p50_ms"] == 8.0
    assert frame["policy_consumption_age_ms"] is None


@pytest.mark.parametrize(
    "change", ["future", "unkeyed", "malformed", "foreign", "error", "no_stamp", "no_frame"]
)
def test_contradictory_returned_frame_proof_refuses(change):
    row = tick(0, True)
    if change == "future":
        row["t_cam_wrist"] = row["t_bus_read_end"] + 1
    elif change == "unkeyed":
        row["returned_frame_matches_snapshot"] = {}
    elif change == "malformed":
        row["returned_frame_matches_snapshot"]["wrist"] = 1
    elif change == "foreign":
        row["returned_frame_matches_snapshot"]["left"] = True
    elif change == "error":
        row["read_error"] = "TimeoutError"
    elif change == "no_stamp":
        row["t_cam_wrist"] = None
    else:
        row["cam_wrist_hash"] = None
    with pytest.raises(ValueError):
        _slot_windows([row], 5)
