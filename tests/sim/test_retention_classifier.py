import numpy as np
import pytest

from kedalion.sim import retention_classifier as clf


def row(case, geometry, values, signature=None):
    return {
        "case": case,
        "geometry": geometry,
        "signature": signature or case,
        "x": np.asarray(values, float),
    }


def test_contradictory_nearest_observations_and_contradictory_complete_signatures_abstain():
    train = [row("a", "a", [3, 7], "s"), row("b", "a", [3, 7], "s"), row("c", "b", [3, 8])]
    out = clf.fit_predict(train, [row("d", "c", [3, 7], "s")], {"a": 1, "b": 0, "c": 0})
    r = out["rows"][0]
    assert r["forced"] == 0 and r["margin"] == 0
    assert r["strict_nearest"] is None and r["exact_support"] is None
    assert r["nearest_intended"] == ["a"] and r["nearest_other"] == ["b"]
    assert out["mean"] == pytest.approx([3, 22 / 3])
    assert out["scale"][0] == 1


def test_case_and_geometry_overlap_and_future_labels_refuse():
    train = [row("a", "g1", [0]), row("b", "g2", [1])]
    labels = {"a": 0, "b": 1}
    for test in ([row("a", "g3", [1])], [row("c", "g2", [1])]):
        with pytest.raises(ValueError, match="overlap"):
            clf.fit_predict(train, test, labels)
    with pytest.raises(ValueError, match="training labels"):
        clf.fit_predict(train, [row("z", "g3", [10])], labels | {"z": 1})
    pass1 = clf.fit_predict(train, [row("z", "g3", [1])], labels)
    pass2 = clf.fit_predict(train, [row("z", "g3", [1000000])], labels)
    assert pass1["mean"] == pass2["mean"] == [0.5] and pass1["scale"] == pass2["scale"] == [0.5]


def test_no_accepts_preserve_true_denominators_and_null_risk():
    truth = [1, 0, 0]
    m = clf.metrics(truth, [None, None, None])
    assert (m["accepted"], m["cases"], m["coverage"], m["errors"], m["selective_error"]) == (
        0,
        3,
        0,
        0,
        None,
    )
    yes = clf.metrics(truth, [1, 1, None])
    assert yes["confusion"] == {"tp": 1, "fp": 1, "tn": 0, "fn": 0}
    assert yes["selective_error"] == 0.5


def test_exact_bound_is_fold_specific_and_groups_all_equal_confidence_scores():
    rows = [
        dict(case=k, fold=f, signature=s, truth=t, margin=c, forced=v)
        for k, f, s, t, c, v in [
            ("a", "g1", "pin", 1, 1.0, 1),
            ("b", "g1", "pin", 0, 1.0, 1),
            ("c", "g2", "pin", 0, 0.2, 0),
        ]
    ]
    q = clf.equivalence_bound(rows)
    assert q["mandatory_errors_full_coverage"] == 1 and q["pure_cases"] == 1
    assert q["ambiguous_by_label"] == {"intended": 1, "other": 1}
    curve = clf.margin_curve(rows)
    assert [r["accepted"] for r in curve] == [0, 2, 3]
    assert curve[0]["selective_error"] is None and curve[-1]["errors"] == 1
