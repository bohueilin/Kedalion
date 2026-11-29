import numpy as np
import pytest

from kedalion.sim import retention_observer as read


def packet(turn=0, load=2, last=8):
    angles = np.zeros(800)
    angles[200:400] = np.linspace(0, np.deg2rad(turn), 200)
    angles[400:] = angles[399]
    return dict(
        time_ticks=np.arange(1, 801),
        angle_rad=angles,
        load=np.r_[np.zeros(400), np.full(400, load)],
        ruler_px=np.r_[np.zeros(799, dtype=int), last],
        reaction=np.r_[np.zeros(400), np.full(400, -1.0)],
    )


def test_excursion_uncertainty_and_signed_axial_reaction():
    r = read.readout(packet(), "complete")
    assert r["excursion_px_interval"] == [7, 9]
    assert r["motion"] == "UP"
    assert r["signed_reaction_impulse"] == pytest.approx(-2.0)
    assert r["peak_abs_reaction"] == 1
    assert read.readout(packet(last=1), "complete")["motion"] == "OVERLAPS_ZERO"


def test_missing_optional_channel_or_clock_has_independent_denominator():
    assert read.readout(packet(), "missing_ruler")["signed_reaction_impulse"] == pytest.approx(-2.0)
    assert read.readout(packet(), "missing_ruler")["excursion_px_interval"] is None
    assert read.readout(packet(), "missing_reaction")["excursion_px_interval"] == [7, 9]
    assert read.readout(packet(), "missing_reaction")["signed_reaction_impulse"] is None
    assert read.readout(packet(), "unknown_time")["excursion_px_interval"] is None
    v = packet()
    v["time_ticks"][410] = v["time_ticks"][408]
    assert read.readout(v, "complete")["motion"] == "TIMING_UNAVAILABLE"


def test_comparisons_require_fixed_subject_and_matched_verified_program():
    def member(token, turn, load, last):
        return token, read.readout(packet(turn, load, last), "complete")

    a = member("x", 0, 2, 4)
    b = member("x", -90, 2, 6)
    assert read.contrast(a, b, "index")["status"] == "OVERLAP"
    assert read.contrast(a, member("x", -90, 2, 7), "index")["status"] == "GREATER"
    for bad, reason in [(member("y", -90, 2, 6), "block"), (member("x", -90, 4, 6), "load")]:
        with pytest.raises(ValueError, match=reason):
            read.contrast(a, bad, "index")
    with pytest.raises(ValueError, match="index"):
        read.contrast(a, member("x", 90, 4, 7), "load")


def test_privileged_or_duplicate_channels_are_refused():
    with pytest.raises(ValueError, match="channel"):
        read.readout(packet() | {"mechanism": "indexed"}, "complete")


@pytest.mark.parametrize(
    "field,control",
    [
        ("ruler_px", "missing_ruler"),
        ("reaction", "missing_reaction"),
        ("time_ticks", "unknown_time"),
    ],
)
def test_dropout_reader_operates_without_access_to_withheld_samples(field, control):
    v = packet()
    expected = read.readout(v, control)
    del v[field]
    assert read.readout(v, control) == expected
    with pytest.raises(ValueError, match="channel"):
        read.readout(v, "complete")


def test_anonymous_worker_rejects_a_duplicate_array_name(tmp_path):
    import hashlib
    import io
    import zipfile

    v = packet()
    payload = io.BytesIO()
    np.savez_compressed(payload, **v)
    with zipfile.ZipFile(payload, "a") as z:
        with pytest.warns(UserWarning, match="Duplicate name"):
            z.writestr("load.npy", z.read("load.npy"))
    b = payload.getvalue()
    (tmp_path / (hashlib.sha256(b).hexdigest() + ".npz")).write_bytes(b)
    with pytest.raises(ValueError, match="duplicate"):
        read.blind_read(tmp_path)
