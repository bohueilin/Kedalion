"""Exception-preserving cleanup for independent session resources."""

from contextlib import contextmanager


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

    yield attempt
    if errors:
        first = primary if primary is not None else errors.pop(0)
        for error in errors:
            first.add_note(f"Further cleanup failure: {type(error).__name__}: {error}")
            for note in getattr(error, "__notes__", ()):
                first.add_note(note)
        if primary is None:
            raise first
