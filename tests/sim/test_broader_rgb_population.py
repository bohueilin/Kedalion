"""A new generated tail keeps all original source IDs, partitions and raw rows."""

import numpy as np
import pytest


def sources():
    def rows(start, stop):
        pairs = np.arange(2 * start, 2 * stop)
        return {
            "group": pairs // 2,
            "direction": np.tile([-1, 1], stop - start),
            "paired": np.broadcast_to(pairs[:, None, None], (len(pairs), 4, 12)).astype(np.float64),
            "applied": np.broadcast_to(pairs[:, None, None], (len(pairs), 4, 3)).astype(np.float64),
        }

    base = rows(0, 3)
    base["train_mask"] = base["group"] < 2
    return base, rows(3, 7)


def test_original_bytes_and_dense_identity_survive_new_holdout_tail():
    from kedalion.sim.broader_rgb_population import extend_source

    base, tail = sources()
    result = extend_source(base, tail, training_groups=2)
    assert list(result["group"]) == np.repeat(np.arange(7), 2).tolist()
    for name, value in base.items():
        assert result[name][:6].tobytes() == value.tobytes()
    assert not result["train_mask"][6:].any()
    assert result["paired"][12, 0, 0] == 12
    assert result["direction"][13] == 1


@pytest.mark.parametrize(
    "change",
    ["overlap", "gap", "direction", "order", "dtype", "shape", "field", "split", "tail_labels"],
)
def test_unaligned_or_repartitioned_source_cannot_be_appended(change):
    from kedalion.sim.broader_rgb_population import extend_source

    b, t = sources()
    if change == "overlap":
        t["group"] -= 1
    if change == "gap":
        t["group"] += 1
    if change == "direction":
        t["direction"][0] = 1
    if change == "order":
        b["group"][0] = 3
    if change == "dtype":
        t["paired"] = t["paired"].astype(np.float32)
    if change == "shape":
        t["paired"] = t["paired"][:, :3]
    if change == "field":
        del t["applied"]
    if change == "split":
        b["train_mask"][-1] = True
    if change == "tail_labels":
        t["train_mask"] = np.ones(len(t["group"]), bool)
    with pytest.raises(ValueError):
        extend_source(b, t, training_groups=2)
