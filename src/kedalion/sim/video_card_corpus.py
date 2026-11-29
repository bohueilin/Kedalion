"""Pair simulated instructions with their ordered, timestamped local video observations."""

import hashlib

import numpy as np

from kedalion.sim.card_abstention import classify_card
from kedalion.sim.card_interventions import make_card


def _ordered(group, families, video):
    keys = [(d, t, f) for d in (-1, 1) for t in (1, -1) for f in families]
    if not keys or len(set(keys)) != len(keys):
        raise ValueError("expected distinct observation families")
    order = np.random.default_rng(video["ordering_seed_base"] + group).permutation(len(keys))
    return [keys[i] for i in order]


def _id(group, direction, task, family, repeat):
    return f"g{group}-d{direction}-t{task}-{family}-r{repeat}"


def clip_inputs(group, families, video):
    """Generate the preshuffled sequence of present frames for one original start."""
    ids, pixels = [], []
    for direction, task, family in _ordered(group, families, video):
        source = make_card(group, direction, task, family)
        if source is not None:
            for rep in range(video["repeats"]):
                ids.append(_id(group, direction, task, family, rep))
                pixels.append(source)
    return ids, np.stack(pixels)


def join_clip(group, families, video, payload):
    """Verify original pixels and decoded channel projection, then select the declared repeat."""
    ids, expected = clip_inputs(group, families, video)
    rgb, gray, pts = (payload[k] for k in ("decoded_rgb", "decoded_gray", "pts"))
    if not np.array_equal(payload["frame_ids"], ids):
        raise ValueError("media frame order differs from the registered identities")
    if payload["source_gray"].dtype != np.uint8 or not np.array_equal(
        payload["source_gray"], expected
    ):
        raise ValueError("media input differs from the original generated card")
    if (
        rgb.shape != (len(ids), 3, 64, 64)
        or rgb.dtype != np.uint8
        or gray.dtype != np.uint8
        or not np.array_equal(gray, rgb[:, 0, 8:56, :])
    ):
        raise ValueError("decoded grayscale differs from the actual red-plane crop")
    if pts.dtype.kind not in "iu" or pts.shape != (len(ids),) or np.any(pts[1:] <= pts[:-1]):
        raise ValueError("media timestamps must be distinct and increasing")

    cursor = 0
    rows = []
    for direction, task, family in _ordered(group, families, video):
        row = dict(
            group=group,
            direction=direction,
            task=task,
            family=family,
            primary_index=None,
            primary_pts=None,
            repeats=[],
        )
        if family == "missing":
            rows.append((row, None, None))
            continue
        primary = cursor + video["primary_repeat"]
        row.update(primary_index=primary, primary_pts=int(pts[primary]))
        for index in range(cursor, cursor + video["repeats"]):
            original, decoded = expected[index], gray[index]
            delta = np.abs(decoded.astype(np.int16) - original)
            row["repeats"].append(
                {
                    "frame_id": ids[index],
                    "index": index,
                    "pts": int(pts[index]),
                    "source_decision": classify_card(original),
                    "decoded_decision": classify_card(decoded),
                    "changed_pixels": int(np.count_nonzero(delta)),
                    "max_delta": int(delta.max()),
                    "mean_abs_delta": float(delta.mean()),
                    "levels": int(np.unique(decoded).size),
                    "source_sha256": hashlib.sha256(original.tobytes()).hexdigest(),
                    "decoded_sha256": hashlib.sha256(decoded.tobytes()).hexdigest(),
                }
            )
        rows.append((row, expected[primary], gray[primary]))
        cursor += video["repeats"]
    return rows
