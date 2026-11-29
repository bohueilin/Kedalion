import numpy as np
import pytest


def crop(ink, background=10, foreground=60):
    row = np.full((48, 64), background, np.uint8)
    row[3, 1 : 1 + ink] = foreground
    return b"P5\n64 48\n255\n" + row.tobytes()


def test_contrast_mass_refuses_truncated_and_counts_no_components():
    from kedalion.sim.cue_motion_regression import contrast_mass

    assert contrast_mass(crop(0)) == 0
    assert contrast_mass(crop(6, 240, 15)) == contrast_mass(crop(6)) == 6
    same = np.full((48, 64), 10, np.uint8)
    same[7, ::4][:6] = 60
    assert contrast_mass(b"P5\n64 48\n255\n" + same.tobytes()) == 6
    with pytest.raises(ValueError, match="PGM"):
        contrast_mass(crop(3)[:-1])


def test_clean_matched_fit_state_ties_pixel_controls_reversals_and_units():
    from kedalion.sim.cue_motion_regression import CueMotionFit

    h = np.zeros((8, 2, 6))
    h[:, 1, 0] = np.deg2rad(np.tile([1.0, 1.0, 2.0, 2.0], 2))
    sign = np.tile([1, -1], 4)
    labels = sign[:, None] * np.rad2deg(h[:, 1, :3])
    pictures = [crop(4 if s == 1 else 8) for s in sign]
    model = CueMotionFit.fit(h, pictures, labels)
    plain, visual = model.predict(h, pictures)
    np.testing.assert_allclose(plain, 0, atol=1e-12)
    np.testing.assert_allclose(visual, labels, atol=1e-12)
    _, swapped = model.predict(h, pictures[::-1])
    np.testing.assert_allclose(swapped, -labels, atol=1e-12)
    _, blank = model.predict(h, [crop(0)] * len(h))
    assert np.isfinite(blank).all()
    np.testing.assert_equal(model.scale, np.ones(6))
    with pytest.raises(ValueError, match="aligned"):
        model.predict(h, pictures[:-1])
