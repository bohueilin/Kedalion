"""A selected training view must contain its claimed dense observations and targets."""

import json

import pytest

from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from tests.unit.bringup.test_training_view import DATA, EP, native_fake, put
from tests.unit.bringup.test_training_view import inputs as inputs

FIELDS = ("action", "observation.state")
LEGACY = "kedalion.selected-training-view.v1"


@pytest.mark.parametrize("field", FIELDS)
@pytest.mark.parametrize(
    "fault",
    ["wrong count", "fractional", "missing column", "null state", "wrong width", "null component"],
)
def test_defective_selected_dense_motion_refuses_before_publication(
    inputs, monkeypatch, field, fault
):
    view = native_fake(monkeypatch)
    src, ledger, out = inputs
    if fault in ("wrong count", "fractional"):
        items = json.loads((src / EP).read_bytes())
        items[1]["stats/" + field + "/count"] = [10 if fault == "wrong count" else 1.5]
        put(src, EP, canonical_json_line(items))
    else:
        rows = json.loads((src / DATA).read_bytes())
        if fault == "missing column":
            for row in rows:
                del row[field]
        else:
            rows[-1][field] = {"null state": None, "wrong width": [], "null component": [None]}[
                fault
            ]
        put(src, DATA, canonical_json_line(rows))
    with pytest.raises(ValueError, match=field):
        view.prepare(src, ledger, out)
    assert not out.exists()


def test_sampled_camera_counts_and_excluded_frame_values_have_distinct_rules(inputs, monkeypatch):
    view = native_fake(monkeypatch)
    src, ledger, out = inputs
    ledger.write_bytes(
        b"".join(
            canonical_json_line({"session_id": "s-one", "episode_index": i, "verdict": v})
            for i, v in enumerate(["PASS", "HOLD"])
        )
    )
    eps = json.loads((src / EP).read_bytes())
    eps[0]["stats/observation.images.wrist/count"] = [1]
    put(src, EP, canonical_json_line(eps))
    rows = json.loads((src / DATA).read_bytes())
    rows[-1]["action"] = None
    put(src, DATA, canonical_json_line(rows))
    assert view.prepare(src, ledger, out)["schema_id"] == "kedalion.selected-training-view.v2"


def test_old_pinned_receipt_can_be_audited_and_is_refused_for_new_training(inputs, monkeypatch):
    view = native_fake(monkeypatch)
    src, ledger, out = inputs
    result = view.prepare(src, ledger, out)
    receipt = out / "receipt.json"
    old = json.loads(receipt.read_bytes())
    old["schema_id"] = LEGACY
    old.pop("dense_validation", None)
    original = canonical_json_line(old)
    historical = out / "historical.json"
    historical.write_bytes(original)
    args = (out / "dataset", ledger, historical, sha256_hex(original))
    assert view.verify_view(*args)["selected_episode_ids"] == [1]
    with pytest.raises(ValueError, match="re-prepare"):
        view.verify_view(*args, require_dense=True)
    assert (
        view.verify_view(
            out / "dataset", ledger, receipt, result["receipt_sha256"], require_dense=True
        )
        == result
    )
    assert historical.read_bytes() == original
