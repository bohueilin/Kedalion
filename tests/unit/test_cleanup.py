import pytest

from kedalion.cleanup import cleanup_steps


@pytest.mark.parametrize("has_primary", [False, True])
def test_body_exception_preserves_prior_error_and_diagnostics(has_primary):
    primary = ValueError("primary") if has_primary else None
    with pytest.raises(ValueError if has_primary else KeyError) as exc:
        with cleanup_steps(primary) as attempt:
            with attempt():
                raise OSError("failed release")
            raise KeyError("body")
    assert "failed release" in str(exc.value.__notes__)
    if has_primary:
        assert exc.value is primary
        assert "body" in str(primary.__notes__)


def test_reraised_primary_receives_only_independent_notes():
    primary = ValueError("primary")
    # Make a self-note fail immediately rather than growing the notes list during iteration.
    original_add_note = primary.add_note

    def add_note(note):
        assert "ValueError: primary" not in note
        original_add_note(note)

    primary.add_note = add_note
    with pytest.raises(ValueError) as exc:
        with cleanup_steps(primary) as attempt:
            with attempt():
                raise OSError("secondary")
            raise primary
    assert exc.value is primary
    assert primary.__notes__ == ["Further cleanup failure: OSError: secondary"]
