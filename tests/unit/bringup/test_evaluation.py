from collections import Counter

from kedalion.bringup.evaluation import (
    assign_aliases,
    draw_schedule,
)

ICS = [f"ic-{k:02d}" for k in range(20)]


def test_schedule_is_seeded_balanced_and_abba():
    slots = draw_schedule(ICS, ["alias-a", "alias-b"], 30, seed=7)
    assert slots == draw_schedule(ICS, ["alias-a", "alias-b"], 30, seed=7)
    assert Counter(s.alias for s in slots) == {"alias-a": 30, "alias-b": 30}
    first = slots[0].alias
    seq = [s.alias == first for s in slots[:8]]
    assert seq == [True, False, False, True, False, True, True, False]
    assert all(slots[2 * b].ic_id == slots[2 * b + 1].ic_id for b in range(30))
    assert Counter(s.ic_id for s in slots[::2])["ic-00"] in (1, 2)


def test_assign_aliases_is_a_seeded_permutation():
    mapping = assign_aliases(["d1", "d1"], seed=3)
    assert sorted(mapping) == ["alias-a", "alias-b"] and set(mapping.values()) == {"d1"}
