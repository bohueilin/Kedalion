"""Bind each primary observation to the preregistered clip, PTS and actual decoded crop."""

import numpy as np
import pytest

from kedalion.sim.card_interventions import make_card

VIDEO = {"repeats": 3, "primary_repeat": 1, "ordering_seed_base": 91400}


def fixture():
    from kedalion.sim.video_card_corpus import clip_inputs

    ids, source = clip_inputs(35, ["clean", "missing"], VIDEO)
    padded = np.pad(source, ((0, 0), (8, 8), (0, 0)), mode="edge")
    rgb = np.repeat(padded[:, None], 3, axis=1)
    rgb[1::3, 0, 22, 10] ^= 1
    return dict(
        frame_ids=ids,
        source_gray=source,
        decoded_rgb=rgb,
        decoded_gray=rgb[:, 0, 8:56].copy(),
        pts=np.arange(len(ids)) * 512,
    )


def test_central_crop_used_with_missing_outside_media_and_all_repeats_retained():
    from kedalion.sim.video_card_corpus import join_clip

    payload = fixture()
    rows = join_clip(35, ["clean", "missing"], VIDEO, payload)
    assert len(rows) == 8
    for meta, source, decoded in rows:
        if meta["family"] == "missing":
            assert meta["primary_index"] is None and meta["repeats"] == []
            assert source is decoded is None
        else:
            pos = meta["primary_index"]
            assert pos % 3 == 1 and meta["primary_pts"] == pos * 512
            assert len(meta["repeats"]) == 3
            assert [x["changed_pixels"] for x in meta["repeats"]] == [0, 1, 0]
            assert np.array_equal(decoded, payload["decoded_rgb"][pos, 0, 8:56])
            assert np.array_equal(source, make_card(35, meta["direction"], meta["task"], "clean"))


@pytest.mark.parametrize("bad", ["index", "source", "pts", "projection"])
def test_changed_media_identity_or_derived_pixels_refuse_the_join(bad):
    from kedalion.sim.video_card_corpus import join_clip

    payload = fixture()
    if bad == "index":
        payload["frame_ids"] = np.roll(payload["frame_ids"], 1)
    elif bad == "source":
        payload["source_gray"][0, 0, 0] ^= 1
    elif bad == "pts":
        payload["pts"][1] = payload["pts"][0]
    else:
        payload["decoded_gray"][1, 0, 0] ^= 1
    with pytest.raises(ValueError):
        join_clip(35, ["clean", "missing"], VIDEO, payload)
