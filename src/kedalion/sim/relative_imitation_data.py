"""Training-only scaling and paired donor-twin windows for generated relative motion."""

from dataclasses import dataclass

import numpy as np


@dataclass
class ImitationBatch:
    episode: np.ndarray
    label_episode: np.ndarray
    frame: np.ndarray
    raw_state: np.ndarray
    raw_target: np.ndarray
    padding: np.ndarray


@dataclass
class RelativeImitationData:
    features: dict[str, np.ndarray]
    labels: np.ndarray
    group: np.ndarray
    direction: np.ndarray
    train_mask: np.ndarray
    twins: np.ndarray

    @classmethod
    def from_arrays(cls, source):
        group = np.array(source["group"], copy=True)
        direction = np.array(source["direction"], copy=True)
        train = np.array(source["train_mask"], copy=True)
        if (
            group.ndim != 1
            or group.dtype.kind not in "iu"
            or direction.shape != group.shape
            or direction.dtype.kind not in "if"
            or not np.isin(direction, [-1, 1]).all()
            or train.shape != group.shape
            or train.dtype != bool
            or not train.any()
            or train.all()
        ):
            raise ValueError("expected integer groups, signed twin directions and a boolean split")
        twins = np.empty(len(group), dtype=np.int64)
        for g in np.unique(group):
            ids = np.flatnonzero(group == g)
            if (
                len(ids) != 2
                or direction[ids[0]] == direction[ids[1]]
                or train[ids[0]] != train[ids[1]]
            ):
                raise ValueError("each group needs two opposite donor directions in one split")
            twins[ids] = ids[::-1]

        labels = np.array(source["labels"], dtype=np.float32, copy=True)
        if (
            labels.ndim != 3
            or labels.shape[0] != len(group)
            or labels.shape[1] < 1
            or labels.shape[2] != 3
            or not np.isfinite(labels).all()
        ):
            raise ValueError("expected finite three-coordinate labels on every source frame")
        features = {}
        for name in ("paired", "structured", "receiver"):
            x = np.array(source[name], dtype=np.float32, copy=True)
            if x.shape != (*labels.shape[:2], 12) or not np.isfinite(x).all():
                raise ValueError(f"{name} needs twelve finite features per labeled frame")
            features[name] = x
        return cls(features, labels, group, direction, train, twins)

    def scaler(self, feature: str) -> dict:
        """Fit unweighted population statistics once per training source frame."""
        result = {
            "groups": np.unique(self.group[self.train_mask]).tolist(),
            "rows": int(self.train_mask.sum()) * self.labels.shape[1],
            "feature": feature,
        }
        for kind, tensor in (("state", self.features[feature]), ("action", self.labels)):
            values = tensor[self.train_mask].astype(np.float64)
            mean = np.mean(values, axis=(0, 1)).astype(np.float32)
            sd = np.std(values, axis=(0, 1)).astype(np.float32)
            constant = np.all(values == values[0, 0], axis=(0, 1))
            if (
                not np.isfinite(mean).all()
                or not np.isfinite(sd).all()
                or np.any((sd == 0) & ~constant)
            ):
                raise ValueError(
                    "float32 normalization cannot represent a nonconstant source scale"
                )
            result[f"{kind}_mean"] = mean.tolist()
            result[f"{kind}_scale"] = np.where(constant, np.float32(1), sd).tolist()
            result[f"constant_{kind}_coordinates"] = np.flatnonzero(constant).tolist()
        return result

    def training_batch(self, rows: np.ndarray, *, feature: str, swap_twins: bool) -> ImitationBatch:
        episodes = np.flatnonzero(self.train_mask)
        ticks = self.labels.shape[1]
        rows = np.asarray(rows)
        if (
            rows.ndim != 1
            or not rows.size
            or rows.dtype.kind not in "iu"
            or np.any(rows < 0)
            or np.any(rows >= len(episodes) * ticks)
        ):
            raise ValueError("expected nonempty in-range integer training rows")
        ep, time = np.divmod(rows.astype(np.intp, copy=False), ticks)
        source = episodes[ep]
        partner = self.twins[source] if swap_twins else source
        future = time[:, None] + np.arange(3)
        return ImitationBatch(
            source,
            partner,
            time,
            self.features[feature][source, time],
            self.labels[partner[:, None], np.minimum(future, ticks - 1)],
            future >= ticks,
        )
