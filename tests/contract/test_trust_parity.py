"""Hermes trust-record parity (docs/contracts/CONTRACT_PARITY.md, rule C5).

Hermes@5c44823 src/hermes/review/models.py:905-944 freezes five (dimension, value,
category) records in this order. Kedalion keeps the order and the categories; only the
three unchanged (value, category) pairs are locked here. authorization and scope are
recorded departures, not parity items.
"""

from kedalion.evidence.trust import TRUST_CATEGORIES, TrustState

HERMES_ORDER = [
    "authenticity",
    "authorization",
    "deployment_permission",
    "scope",
    "authoritative_status",
]
HERMES_UNCHANGED = {
    "authenticity": ("NOT_AUTHENTICATED", "AUTHENTICITY"),
    "deployment_permission": ("NONE", "RESIDUAL_RISK"),
    "authoritative_status": ("NOT_DEFINED", "ASSUMPTION"),
}


def test_hermes_dimensions_keep_hermes_order_and_categories():
    assert list(TrustState.model_fields)[2:] == HERMES_ORDER
    assert list(TRUST_CATEGORIES) == HERMES_ORDER
    assert TRUST_CATEGORIES["authorization"] == "ASSUMPTION"
    assert TRUST_CATEGORIES["scope"] == "ASSUMPTION"


def test_unchanged_value_category_pairs_match_hermes():
    for dimension, (value, category) in HERMES_UNCHANGED.items():
        assert TrustState.model_fields[dimension].default == value
        assert TRUST_CATEGORIES[dimension] == category
