"""Selected raw motion moments across source sessions with distinct feature orders."""

import math
from copy import deepcopy

import pytest

from kedalion.bringup.episode_labels import MOTORS


def spec():
    return [
        {"session_id": "alpha", "role": "TRAIN", "episodes": [1]},
        {"session_id": "beta", "role": "TRAIN", "episodes": [0]},
        {"session_id": "held", "role": "HELD_OUT", "episodes": [0, 1]},
    ]


def block(session, episode, values):
    names = {"action": list(reversed(MOTORS)) if session == "alpha" else list(MOTORS)}
    names["observation.state"] = list(MOTORS)
    info = {
        "features": {
            feature: {"dtype": "float32", "shape": [len(MOTORS)], "names": order}
            for feature, order in names.items()
        }
    }
    first = 9 if session == "alpha" else 0
    rows = []
    for frame, v in enumerate(values):
        numeric = {m: float(v + i) for i, m in enumerate(MOTORS)}
        rows.append(
            {
                "index": first + frame,
                "frame_index": frame,
                "episode_index": episode,
                "action": [numeric[k] for k in names["action"]],
                "observation.state": [2 * numeric[k] for k in names["observation.state"]],
            }
        )
    return info, first, first + len(values), rows


def test_population_denominator_named_coordinates_and_held_out_nonconsumption():
    from kedalion.bringup.cohort_frame_moments import training_moments

    calls = []

    def read(session, ep):
        calls.append((session, ep))
        assert session != "held"
        return block(session, ep, [1, 2, 3] if session == "alpha" else [10])

    result = training_moments(spec(), read)
    assert calls == [("alpha", 1), ("beta", 0)]
    assert result["frame_count"] == 4
    assert result["source_episodes"] == [
        {"session_id": "alpha", "episode_index": 1, "start": 9, "stop": 12},
        {"session_id": "beta", "episode_index": 0, "start": 0, "stop": 1},
    ]
    for i, motor in enumerate(MOTORS):
        for feature, scale in [("action", 1), ("observation.state", 2)]:
            actual = result["population"][feature][motor]
            assert actual == {
                "min": (1 + i) * scale,
                "max": (10 + i) * scale,
                "mean": (4 + i) * scale,
                "variance": 12.5 * scale**2,
                "std": math.sqrt(12.5) * scale,
            }


@pytest.mark.parametrize("case", ["train_held_overlap", "empty_training", "duplicated_id", "bool"])
def test_invalid_partition_rejected_before_any_read(case):
    from kedalion.bringup.cohort_frame_moments import training_moments

    roles = spec()
    if case == "train_held_overlap":
        roles[-1]["session_id"] = roles[0]["session_id"]
    elif case == "empty_training":
        roles = [roles[-1]]
    elif case == "duplicated_id":
        roles[0]["episodes"] = [0, 0]
    else:
        roles[0]["episodes"] = [True]
    with pytest.raises(ValueError):
        training_moments(roles, lambda *_: pytest.fail("invalid partition read a source"))


@pytest.mark.parametrize(
    "case",
    ["same_column", "first", "local_frame", "wrong_episode", "duplicate", "truncated", "nan"],
)
def test_wrong_source_coordinate_or_frame_refuses(case):
    from kedalion.bringup.cohort_frame_moments import training_moments

    def read(session, episode):
        info, first, stop, rows = block(session, episode, [0, 1])
        if case == "same_column":
            info["features"]["action"]["names"][-1] = info["features"]["action"]["names"][0]
        elif case == "first":
            first += 1
            stop += 1
        elif case == "local_frame":
            rows[0]["frame_index"] = False
        elif case == "wrong_episode":
            rows[1]["episode_index"] = episode + 1
        elif case == "duplicate":
            rows[1] = deepcopy(rows[0])
        elif case == "truncated":
            rows.pop()
        else:
            rows[1]["observation.state"][0] = float("nan")
        return info, first, stop, rows

    with pytest.raises(ValueError):
        training_moments(spec(), read)


def test_duplicate_global_interval_across_two_selected_episodes_refuses():
    from kedalion.bringup.cohort_frame_moments import training_moments

    roles = spec()
    roles[0]["episodes"] = [0, 1]
    with pytest.raises(ValueError, match="overlap|order"):
        training_moments(roles, lambda sid, ep: block(sid, ep, [1]))
