"""Exception-preserving cleanup for independent session resources."""

from contextlib import contextmanager

# Host scheduling allowance after signaling a worker, separate from any I/O timeout.
WORKER_JOIN_GRACE_S = 2.0


@contextmanager
def cleanup_steps(primary=None):
    """Attempt independent cleanup and retain the first error with all subsequent diagnostics."""
    errors = []

    @contextmanager
    def attempt():
        try:
            yield
        except BaseException as error:
            errors.append(error)

    try:
        yield attempt
    except BaseException as body_error:
        if primary is not None:
            errors.append(body_error)
        first = body_error if primary is None else primary
        propagate = True
    else:
        if not errors:
            return
        first = primary if primary is not None else errors.pop(0)
        propagate = primary is None
    for error in errors:
        if error is first:
            continue
        first.add_note(f"Further cleanup failure: {type(error).__name__}: {error}")
        for note in getattr(error, "__notes__", ()):
            first.add_note(note)
    if propagate:
        raise first
