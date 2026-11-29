"""Account for original anchors drawn by the paired generated RGB training treatment."""

from __future__ import annotations


def epoch_exposure(batches, *, source_frames, batch_size, updates):
    """Check full-size, without-replacement batches and count each epoch's omitted anchors."""
    if (
        any(type(x) is not int or x < 1 for x in (source_frames, batch_size, updates))
        or batch_size > source_frames
        or len(batches) != updates
    ):
        raise ValueError("unmatched update, batch or source-frame budget")
    per_epoch = source_frames // batch_size
    population = set(range(source_frames))
    seen = set()
    epochs = []
    for start in range(0, updates, per_epoch):
        block = batches[start : start + per_epoch]
        indices = [i for batch in block for i in batch]
        if (
            any(len(batch) != batch_size for batch in block)
            or any(type(i) is not int or i not in population for i in indices)
            or len(set(indices)) != len(indices)
        ):
            raise ValueError(
                "partial, repeated or out-of-population anchor in native shuffled epoch"
            )
        seen.update(indices)
        epochs.append(
            {
                "epoch": len(epochs),
                "complete": len(block) == per_epoch,
                "first_update": start + 1,
                "last_update": start + len(block),
                "observed_anchors": len(indices),
                "unseen_original_indices": sorted(population.difference(indices)),
            }
        )
    return {
        "sampled_anchors": updates * batch_size,
        "unique_anchors": len(seen),
        "epochs": epochs,
        "complete_epoch_omissions": sum(
            len(r["unseen_original_indices"]) for r in epochs if r["complete"]
        ),
        "unfinished_epoch_unseen": sum(
            len(r["unseen_original_indices"]) for r in epochs if not r["complete"]
        ),
    }
