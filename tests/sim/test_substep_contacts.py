import numpy as np
import pytest


def test_counts_substep_only_events_separately_by_kind_and_episode():
    from kedalion.sim.substep_contacts import summarize_contacts

    x = np.zeros((4, 3, 10, 3), dtype=int)
    x[0, 0, 3, 1] = 2
    x[0, 0, 9, 2] = 3
    x[1, 2, 9, 0] = 1
    x[2, 0, 1, 1] = x[2, 0, 2, 1] = 1
    x[2, 2, 3, 1] = 1
    r = summarize_contacts(x, x[:, :, -1])
    assert r["decision_intervals"] == 12 and r["post_integration_samples"] == 120
    assert r["any_interval"] == 4 and r["boundary_interval"] == 2
    assert r["substep_only_interval"] == 2 and r["episodes_with_substep_only_interval"] == 1
    assert r["substep_only_interval_by_class"] == [0, 3, 0]
    assert r["episodes_with_substep_only_class"] == [0, 2, 0]


@pytest.mark.parametrize("bad", ["interval", "endpoint", "negative", "dtype", "empty"])
def test_contact_sampling_refuses_incomplete_or_substituted_tapes(bad):
    from kedalion.sim.substep_contacts import summarize_contacts

    x = np.zeros((4, 3, 10, 3), dtype=int)
    end = x[:, :, -1].copy()
    if bad == "interval":
        x = x[:, :, :-1]
    elif bad == "endpoint":
        end[1, 2, 0] = 1
    elif bad == "negative":
        x[0, 1, 2, 2] = -1
    elif bad == "dtype":
        x = x.astype(float)
    else:
        x = x[:, :0]
    with pytest.raises(ValueError, match="contact"):
        summarize_contacts(x, end)
