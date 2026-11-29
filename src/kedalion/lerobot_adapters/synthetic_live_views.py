"""Render the native RGB dataset's named virtual cameras at independently evolving model poses."""

import mujoco
import numpy as np

from kedalion.lerobot_adapters.synthetic_relative_dataset import _coordinates
from kedalion.lerobot_adapters.synthetic_relative_frames import VIEWS
from kedalion.sim.bimanual_alignment import _joints
from kedalion.sim.marker_raster import render_cpu


class LiveViews:
    """Own the scratch MjData used to observe a batch without disturbing the simulation plant."""

    def __init__(self, model, views, palette, radius):
        if tuple(views) != VIEWS:
            raise ValueError("expected the original ordered wide-minus, wide-plus and top views")
        self.model = model
        self.data = mujoco.MjData(model)
        left, limits = _joints(model, "left_")
        right, other_limits = _joints(model, "right_")
        if not np.array_equal(limits, other_limits):
            raise ValueError("the native dataset contract requires matching model hinge ranges")
        self.addresses = [*left[:3], *right[:3]]
        self.data.qpos[left] = self.data.qpos[right] = limits.mean(axis=1)
        self.limits = limits
        self.proximal_limits = np.tile(limits[:3], (2, 1))
        self.views = tuple(views.values())
        self.palette = palette
        self.radius = radius

    def observe(self, proximal):
        """Return native float32 state and RGB24 BHWC images with a separate camera axis."""
        values = np.asarray(proximal, dtype=np.float64)
        if (
            values.ndim != 2
            or values.shape[1] != 6
            or not len(values)
            or not np.isfinite(values).all()
            or np.any(values < self.proximal_limits[:, 0])
            or np.any(values > self.proximal_limits[:, 1])
        ):
            raise ValueError("expected finite in-range model radians for both proximal arms")
        states, images = [], []
        for pose in values:
            self.data.qpos[self.addresses] = pose
            mujoco.mj_forward(self.model, self.data)
            markers = [
                (
                    self.data.site(side + "_gripperframe").xpos.copy(),
                    self.radius,
                    self.palette[role],
                )
                for side, role in (("left", "donor"), ("right", "receiver"))
            ]
            images.append(
                [
                    render_cpu(self.model, self.data, view, markers, self.palette["background"])
                    for view in self.views
                ]
            )
            states.append(_coordinates(pose[:3], pose[3:], self.limits))
        return np.stack(states), np.asarray(images)
