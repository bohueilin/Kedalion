"""Compute train-only population moments on selected original motion frames for offline study."""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

from kedalion.bringup.episode_labels import MOTORS, _feature
from kedalion.bringup.motion_mean_replay import UNIT, _word32
from kedalion.bringup.training_view import _index_field

FEATURES = ("observation.state", "action")


@dataclass
class _Moments:
    n: int = 0
    total: int = 0
    squares: int = 0
    smallest: int = 0
    largest: int = 0

    def add(self, value: float) -> None:
        # A finite binary32 is an integer multiple of UNIT**-1. Sums remain exact
        # even when neighboring samples have a large common offset.
        word = _word32(value)
        self.smallest = min(self.smallest, word) if self.n else word
        self.largest = max(self.largest, word) if self.n else word
        self.total += word
        self.squares += word * word
        self.n += 1

    def report(self) -> dict:
        n = self.n
        variance = Fraction(n * self.squares - self.total**2, (n * UNIT) ** 2)
        return {
            "min": self.smallest / UNIT,
            "max": self.largest / UNIT,
            "mean": self.total / (n * UNIT),
            "variance": float(variance),
            "std": math.sqrt(variance),
        }


def _training_split(partition):
    train = {}
    seen = set()
    for source in partition:
        sid, role, ids = source["session_id"], source["role"], source["episodes"]
        if not isinstance(sid, str) or not sid.strip() or sid in seen:
            raise ValueError("each source session must be named exactly once across partitions")
        if (
            role not in ("TRAIN", "HELD_OUT")
            or not isinstance(ids, list)
            or not ids
            or any(type(i) is not int or i < 0 for i in ids)
            or len(set(ids)) != len(ids)
        ):
            raise ValueError("expected a role and distinct nonnegative original episode indices")
        seen.add(sid)
        if role == "TRAIN":
            train[sid] = sorted(ids)
    if not train or len(train) == len(seen):
        raise ValueError("the study requires disjoint training and held-out sessions")
    return train


def training_moments(partition, read_episode) -> dict:
    """Read only declared training episodes, in original session and episode order.

    read_episode(session_id, original_episode_index) supplies verified feature metadata,
    the original global [start, stop) interval and original frame rows in order. The
    caller is responsible for archive identity, input pins and source membership.
    """
    training = _training_split(partition)
    accum = {f: {m: _Moments() for m in MOTORS} for f in FEATURES}
    sources = []
    for sid, ids in sorted(training.items()):
        prior_stop = 0
        for index in ids:
            info, start, stop, rows = read_episode(sid, index)
            if type(start) is not int or type(stop) is not int or not 0 <= start < stop:
                raise ValueError("expected a nonempty original global frame interval")
            if start < prior_stop:
                raise ValueError("overlapping or unordered source episode intervals")
            order = {f: _feature(info, f) for f in FEATURES}
            count = 0
            for row in rows:
                if (
                    _index_field(row, "episode_index") != index
                    or _index_field(row, "frame_index") != count
                    or _index_field(row, "index") != start + count
                    or start + count >= stop
                ):
                    raise ValueError("original frame identity or extent differs from the episode")
                for feature, names in order.items():
                    vector = row[feature]
                    if not isinstance(vector, list) or len(vector) != len(names):
                        raise ValueError(f"incomplete original {feature} frame")
                    for name, value in zip(names, vector, strict=True):
                        accum[feature][name].add(value)
                count += 1
            if count != stop - start:
                raise ValueError("incomplete original frame interval")
            sources.append(
                {"session_id": sid, "episode_index": index, "start": start, "stop": stop}
            )
            prior_stop = stop
    return {
        "scope": "SELECTED_SOURCE_FRAME_MOMENTS_ONLY",
        "frame_count": sum(s["stop"] - s["start"] for s in sources),
        "source_episodes": sources,
        "population": {
            f: {m: stats.report() for m, stats in by_motor.items()} for f, by_motor in accum.items()
        },
    }
