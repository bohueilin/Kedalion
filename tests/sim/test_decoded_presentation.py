"""Generated clip equivalence retains ordered pixels, clocks and display declarations."""

import pytest


def observation():
    stream = {
        "index": 0,
        "codec_type": "video",
        "width": 2,
        "height": 2,
        "pix_fmt": "yuv444p",
        "time_base": "1/10",
        "start_pts": 0,
        "duration_ts": 30,
        "field_order": "progressive",
        "disposition": {"default": 1},
        "chroma_location": "left",
    }
    frames = [
        dict(
            media_type="video",
            stream_index=0,
            pts=n * 10,
            duration=10,
            width=2,
            height=2,
            pix_fmt="yuv444p",
            interlaced_frame=0,
            repeat_pict=0,
        )
        for n in range(3)
    ]
    return {
        "format": {"nb_streams": 1, "start_time": "0.000000", "duration": "3.000000"},
        "streams": [stream],
        "chapters": [],
        "frames": frames,
    }


def observation_features(probe=None, frames=None):
    from kedalion.sim.decoded_presentation import describe

    return describe(
        observation() if probe is None else probe,
        ["a" * 64, "b" * 64, "c" * 64] if frames is None else frames,
    )


def test_rescaling_integer_timebase_keeps_exact_sample_times_and_separate_durations():
    from kedalion.sim.decoded_presentation import compare

    a = observation_features()
    p = observation()
    p["streams"][0].update(time_base="1/1000", duration_ts=3000)
    for f in p["frames"]:
        f["pts"] *= 100
        f["duration"] *= 100
    b = observation_features(p)
    assert compare(a, b) == {"status": "SCOPED_EQUAL", "differences": []}
    assert a["timeline"]["frames"] == [["0", "1"], ["1", "1"], ["2", "1"]]


def test_same_ordered_pixels_with_different_pacing_remain_distinct():
    from kedalion.sim.decoded_presentation import compare

    p = observation()
    p["frames"][1].update(pts=5, duration=15)
    p["frames"][0]["duration"] = 5
    result = compare(observation_features(), observation_features(p))
    assert result == {"status": "SCOPED_DIFFERENT", "differences": ["timeline"]}


@pytest.mark.parametrize(
    "key,value",
    [
        ("sample_aspect_ratio", "2:1"),
        ("color_range", "tv"),
        ("color_primaries", "bt709"),
        ("color_transfer", "bt709"),
        ("color_space", "bt709"),
    ],
)
def test_unreported_display_metadata_is_not_silently_filled(key, value):
    from kedalion.sim.decoded_presentation import compare

    p = observation()
    p["streams"][0][key] = value
    a, b = observation_features(), observation_features(p)
    assert a["declarations"]["stream"][key] is None
    assert compare(a, b)["differences"] == ["declarations"]


def test_reversal_including_constant_occluded_movies():
    from kedalion.sim.decoded_presentation import compare

    a = ["a" * 64, "b" * 64, "c" * 64]
    constant = [a[0]] * 3
    assert compare(observation_features(frames=a), observation_features(frames=list(reversed(a))))[
        "differences"
    ] == ["rgb24_frames"]
    assert (
        compare(
            observation_features(frames=constant),
            observation_features(frames=list(reversed(constant))),
        )["status"]
        == "SCOPED_EQUAL"
    )


@pytest.mark.parametrize(
    "defect,reason",
    [
        ("audio", "extra_streams"),
        ("chapter", "chapters"),
        ("rotate", "orientation"),
        ("frame-side", "unsupported_side_data"),
        ("crop", "crop"),
        ("interlace", "interlaced"),
        ("repeat", "repeated_field"),
        ("overlap", "noncontiguous_timeline"),
        ("gap", "noncontiguous_timeline"),
        ("last", "stream_extent"),
        ("missing", "missing_time"),
        ("start", "stream_extent"),
        ("count", "decoded_roster"),
        ("dimensions", "changing_frame_geometry"),
        ("tags", "presentation_tags"),
        ("track-group", "stream_groups"),
        ("timestamp_round", "missing_time"),
    ],
)
def test_ambiguous_or_unsupported_presentations_are_excluded(defect, reason):
    from kedalion.sim.decoded_presentation import compare

    p = observation()
    frames = ["a" * 64, "b" * 64, "c" * 64]
    s = p["streams"][0]
    f = p["frames"][0]
    if defect == "audio":
        p["streams"].append({"codec_type": "audio"})
    if defect == "chapter":
        p["chapters"] = [{"title": "hidden cue"}]
    if defect == "rotate":
        s["side_data_list"] = [{"side_data_type": "Display Matrix", "rotation": 90}]
    if defect == "frame-side":
        f["side_data_list"] = [{"side_data_type": "Mastering display metadata"}]
    if defect == "crop":
        f["crop_right"] = 1
    if defect == "interlace":
        f["interlaced_frame"] = 1
    if defect == "repeat":
        f["repeat_pict"] = 1
    if defect == "overlap":
        p["frames"][1]["pts"] = 9
    if defect == "gap":
        p["frames"][1]["pts"] = 11
    if defect == "last":
        s["duration_ts"] = 31
    if defect == "missing":
        del f["pts"]
    if defect == "timestamp_round":
        f["pts"] = 0.0
    if defect == "start":
        s["start_pts"] = 1
    if defect == "count":
        frames.pop()
    if defect == "dimensions":
        f["width"] = 3
    if defect == "tags":
        s["tags"] = {"title": "Look left at second 3"}
    if defect == "track-group":
        p["format"]["nb_stream_groups"] = 1
    result = observation_features(p, frames)
    assert result == {"status": "EXCLUDED", "reason": reason}
    assert compare(result, result)["status"] == "INELIGIBLE"


def test_an_unknown_per_frame_color_change_is_preserved():
    from kedalion.sim.decoded_presentation import compare

    p = observation()
    p["frames"][1]["color_space"] = "bt2020nc"
    assert compare(observation_features(), observation_features(p))["differences"] == [
        "declarations"
    ]


def test_source_bytes_cannot_be_swapped_under_the_registered_slot(tmp_path):
    from kedalion.sim.decoded_presentation_study import load_originals

    for i in range(3):
        (tmp_path / f"stimulus-{i}.mp4").write_bytes(b"fake")
    with pytest.raises(ValueError, match="registered"):
        load_originals(tmp_path)
