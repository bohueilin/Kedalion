"""The proposed comparison must enroll independent starts and retain the invalid cases."""

import json
from pathlib import Path

import numpy as np

PROTOCOLS = Path(__file__).resolve().parents[2] / "docs" / "protocols"


def test_prospective_rosters_do_not_reuse_a_fitted_or_previously_scored_start():
    study = json.loads((PROTOCOLS / "card-abstention-study.json").read_text())
    prior = json.loads((PROTOCOLS / "equal-ink-spatial-study.json").read_text())["roster"]

    def seeds(bounds, base):
        return set(range(base + bounds[0], base + bounds[1] + 1))

    prior_seeds = set().union(
        *(
            seeds(prior[k], prior["pcg64_seed_base"])
            for k in ("train", "diagnostic", "confirmation", "reserved_own_feedback")
        )
    )
    dev, confirm = (
        seeds(study["groups"][k], study["seed_base"]) for k in ("development", "confirmation")
    )
    assert len(dev) == 16 and len(confirm) == 32
    assert dev.isdisjoint(confirm) and (dev | confirm).isdisjoint(prior_seeds)
    for a, b in ((min(dev), min(confirm)), (max(dev), max(confirm))):
        assert not np.array_equal(
            np.random.default_rng(a).random(6), np.random.default_rng(b).random(6)
        )


def test_confirmation_preserves_development_controls_and_unseen_defects():
    study = json.loads((PROTOCOLS / "card-abstention-study.json").read_text())
    dev, confirm = (set(study["families"][k]) for k in ("development", "confirmation"))
    assert {"clean", "blank", "scramble", "missing"} <= dev <= confirm
    assert {"notch", "off_axis", "multitone"} <= confirm - dev
    assert {"raw", "guarded", "component", "hold"} == set(study["policies"])
