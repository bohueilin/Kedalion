"""Causal virtual stereo observations for a generated two-arm feedback experiment."""

from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np

from kedalion.sim.temporal_pixels import FrameStamp, apply_support, support
from kedalion.sim.virtual_stereo import VirtualCamera, triangulate


def project_named(camera: VirtualCamera, points, *, rounded=False):
    """Project the two known site correspondences per episode; retain missing exposures."""
    points = np.asarray(points, dtype=float)
    if points.ndim != 3 or points.shape[1:] != (2, 3) or not np.isfinite(points).all():
        raise ValueError("expected finite donor and receiver world triples per episode")
    optical = (points - camera.center) @ camera.world_to_camera.T
    depth = optical[..., 2:3]
    image = np.full(optical[..., :2].shape, np.nan)
    np.divide(optical[..., :2], depth, out=image, where=depth > 0)
    pixel = camera.principal + camera.focal * image
    return np.rint(pixel) if rounded else pixel


@dataclass
class StereoEstimate:
    error: np.ndarray
    valid: np.ndarray
    reasons: list[str]
    supports: list[dict] = field(default_factory=list)


class StereoSequence:
    def __init__(self, cameras, episodes: int):
        if len(cameras) != 2 or type(episodes) is not int or episodes < 1:
            raise ValueError("expected two virtual cameras and a positive population")
        self.cameras = tuple(cameras)
        self.episodes = episodes
        self.stamps: list[list[FrameStamp]] = [[], []]
        self.pixels: list[dict[str, np.ndarray]] = [{}, {}]
        self.anchor: StereoEstimate | None = None

    def _pixels(self, p):
        array = np.asarray(p, dtype=float)
        if array.shape != (self.episodes, 2, 2):
            raise ValueError("expected ordered donor and receiver pixels in each episode")
        return array

    def _reconstruct(self, views, valid, supports):
        displacement = np.full((self.episodes, 3), np.nan)
        reasons = ["PIXEL_UNAVAILABLE"] * self.episodes
        for i in np.flatnonzero(valid):
            points = []
            for marker in (0, 1):
                result = triangulate(self.cameras, [v[i, marker] for v in views])
                if result["status"] != "RECONSTRUCTED":
                    reasons[i] = result["status"]
                    break
                points.append(np.asarray(result["position_m"]))
            if len(points) == 2:
                displacement[i] = points[0] - points[1]
                reasons[i] = "AVAILABLE"
        return StereoEstimate(
            displacement, np.isfinite(displacement).all(axis=1), reasons, supports
        )

    def _in_frame(self, view, camera):
        return np.all(np.isfinite(view) & (view >= 0) & (view < camera.size), axis=(1, 2))

    def setup(self, views):
        if self.anchor is not None:
            raise ValueError("setup anchor already recorded")
        if len(views) != 2:
            raise ValueError("expected two setup exposures")
        views = [self._pixels(p) for p in views]
        ok = self._in_frame(views[0], self.cameras[0]) & self._in_frame(views[1], self.cameras[1])
        self.anchor = self._reconstruct(views, ok, [])
        return self.anchor

    def record(self, view: int, stamp: FrameStamp, pixels):
        if type(view) is not int or view not in (0, 1):
            raise ValueError("unknown virtual camera")
        image = self._pixels(pixels)
        history = self.pixels[view]
        if stamp.frame_id in history:
            if not np.array_equal(image, history[stamp.frame_id], equal_nan=True):
                raise ValueError("a previously recorded frame has different pixels")
        else:
            history[stamp.frame_id] = image.copy()
        self.stamps[view].append(stamp)

    def read(self, query_h: int, mode: str):
        if self.anchor is None:
            raise ValueError("setup anchor missing")
        if mode not in ("online_latest", "online_linear"):
            raise ValueError("only online support may inform a control decision")
        supports = [support(s, query_h, mode) for s in self.stamps]
        for record in supports:
            if record["status"] != "AVAILABLE":
                return StereoEstimate(
                    np.full((self.episodes, 3), np.nan),
                    np.zeros(self.episodes, dtype=bool),
                    [record["status"]] * self.episodes,
                    supports,
                )
        ok = np.ones(self.episodes, dtype=bool)
        views = []
        for cam, history, record in zip(self.cameras, self.pixels, supports, strict=True):
            images = {}
            for frame in record["ids"]:
                source = history[frame]
                inside = self._in_frame(source, cam)
                ok &= inside
                # Rejected episodes stay out of reconstruction even if extrapolation
                # would move an off-image source pixel back into frame.
                images[frame] = np.where(inside[:, None, None], source, 0)
            views.append(apply_support(record, images))
        current = self._reconstruct(views, ok, supports)
        for i in np.flatnonzero(~self.anchor.valid):
            current.reasons[i] = "ANCHOR_UNAVAILABLE"
        current.valid &= self.anchor.valid
        current.error -= self.anchor.error
        return current


def structured_action(receiver, estimate: StereoEstimate, predict: Callable):
    """Query only observed episodes. Apply a zero increment everywhere else."""
    receiver = np.asarray(receiver)
    if (
        receiver.shape != estimate.error.shape
        or receiver.ndim != 2
        or receiver.shape[1] != 3
        or estimate.valid.shape != (len(receiver),)
        or estimate.valid.dtype != bool
        or not np.isfinite(receiver).all()
    ):
        raise ValueError("expected matching receiver and stereo episode rows")
    command = np.zeros(receiver.shape, dtype=float)
    if estimate.valid.any():
        measured = estimate.error[estimate.valid]
        if not np.isfinite(measured).all():
            raise ValueError("eligible episode lacks a finite optical observation")
        rows = np.column_stack((receiver[estimate.valid], measured, np.zeros((len(measured), 6))))
        applied = np.asarray(predict(rows))
        if applied.shape != measured.shape or not np.isfinite(applied).all():
            raise ValueError("policy must return one finite three-joint increment per query")
        command[estimate.valid] = applied
    return command


def availability_counts(valid, stamps, *, last_query_h: int) -> dict:
    """Count delivered exposures and distinguish first acquisition from later recovery."""
    valid = np.asarray(valid)
    if valid.dtype != bool or valid.ndim != 2 or not all(valid.shape):
        raise ValueError("expected nonempty episode-by-query validity flags")
    if type(last_query_h) is not int or last_query_h < 0:
        raise ValueError("expected a nonnegative final query time")
    arrivals = [stamp.arrival_h for stamp in stamps]
    if any(type(t) is not int or t < 0 for t in arrivals):
        raise ValueError("expected nonnegative frame arrival times")
    arrived = sum(t <= last_query_h for t in arrivals)
    first = [int(np.flatnonzero(row)[0]) if row.any() else None for row in valid]
    early = sum(t is not None and t > 0 for t in first)
    transitions = int(np.count_nonzero(~valid[:, :-1] & valid[:, 1:]))
    return {
        "generated_exposures": len(arrivals),
        "arrived_by_last_query": arrived,
        "arrivals_after_last_query": len(arrivals) - arrived,
        "first_available_ticks": first,
        "episodes_without_estimate": first.count(None),
        "initial_acquisitions_after_t0": early,
        "reacquisitions_after_prior_availability": transitions - early,
    }
