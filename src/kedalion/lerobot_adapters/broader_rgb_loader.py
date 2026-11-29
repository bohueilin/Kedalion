"""Complete batches for paired generated RGB training, across differently sized cohorts."""

import sys
from contextlib import contextmanager
from functools import wraps
from unittest.mock import patch


@contextmanager
def matched_batches(loader_class, frame_count, batch_size, *, caller_module=None):
    """Set the training loader's drop_last while retaining its native sampler and arguments."""
    if (
        type(batch_size) is not int
        or type(frame_count) is not int
        or not 0 < batch_size <= frame_count
    ):
        raise ValueError("invalid expected native dataset or batch size")
    original = loader_class.__init__
    evidence = []

    @wraps(original)
    def construct(instance, dataset, *args, **kwargs):
        if caller_module is not None and sys._getframe(1).f_globals["__name__"] != caller_module:
            return original(instance, dataset, *args, **kwargs)
        if (
            evidence
            or len(dataset) != frame_count
            or kwargs.get("batch_size") != batch_size
            or kwargs.get("drop_last") is not False
        ):
            raise ValueError("unexpected second native loader or changed full-batch contract")
        result = original(instance, dataset, *args, **(kwargs | {"drop_last": True}))
        evidence.append(
            {
                "source_frames": frame_count,
                "batch_size": batch_size,
                "native_drop_last": False,
                "effective_drop_last": True,
                "unused_each_full_epoch": frame_count % batch_size,
            }
        )
        return result

    with patch.object(loader_class, "__init__", construct):
        yield evidence
    if not evidence:
        raise ValueError("expected native training loader was never constructed")
