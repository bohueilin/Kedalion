import numpy as np
import pytest

from kedalion.sim.visible_motion_task import read_cue


def pixels(card):
    return np.frombuffer(card.split(b"\n", 3)[3], np.uint8).reshape(48, 64)


@pytest.mark.parametrize("held_out", [False, True])
def test_opposing_tasks_share_histogram_centroid_and_context(held_out):
    from kedalion.sim.equal_ink_cards import card_family, render_card

    areas = set()
    for g in range(7):
        for direction in (-1, 1):
            args = card_family(g, direction, held_out=held_out)
            plus, minus = [render_card(task, "clean", **args) for task in (1, -1)]
            assert plus != minus
            assert (read_cue(plus), read_cue(minus)) == (1, -1)
            a, b = [pixels(raw) != args["background"] for raw in (plus, minus)]
            assert a.sum() == b.sum() == args["length"] * args["thickness"]
            np.testing.assert_array_equal(np.argwhere(a).sum(0), np.argwhere(b).sum(0))
            np.testing.assert_array_equal(
                np.sort(pixels(plus).ravel()), np.sort(pixels(minus).ravel())
            )
            areas.add(int(a.sum()))
    assert len(areas) > 1


def test_interventions_reuse_pixels_and_keep_scramble_area():
    from kedalion.sim.equal_ink_cards import card_family, render_card

    params = card_family(2, -1, held_out=True)
    positive = render_card(1, "clean", **params)
    assert render_card(-1, "swap", **params) == positive
    blank = render_card(-1, "blank", **params)
    assert blank == render_card(1, "blank", **params)
    assert np.all(pixels(blank) == params["background"])
    shuffle = render_card(1, "scramble", **params)
    assert shuffle == render_card(-1, "scramble", **params)
    assert read_cue(shuffle) is None
    np.testing.assert_array_equal(
        np.sort(pixels(positive).ravel()), np.sort(pixels(shuffle).ravel())
    )


def test_renderer_refuses_wrong_instruction_or_out_of_frame():
    from kedalion.sim.equal_ink_cards import card_family, render_card

    params = card_family(2, 1, held_out=False)
    for task, treatment, changes in [
        (0, "clean", {}),
        (-1, "rotate", {}),
        (1, "swap", {"center_x": -90}),
    ]:
        with pytest.raises(ValueError):
            render_card(task, treatment, **(params | changes))
