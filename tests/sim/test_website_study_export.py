"""The offline exhibit publishes a narrow, hash-bound view of two simulated starts."""

import hashlib
import importlib.util
import json
import re
from pathlib import Path

import numpy as np
import pytest

from kedalion.public_text import scan_text
from kedalion.stats import wilson_interval

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "docs/design/prototype/study.json"
FAMILIES = {
    "clean",
    "style",
    "swap",
    "blank",
    "scramble",
    "notch",
    "off_axis",
    "multitone",
    "missing",
}


def exporter():
    spec = importlib.util.spec_from_file_location(
        "website_export", ROOT / "tools/export_website_study.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_digest_checked_reader_rejects_changed_report_before_use(tmp_path):
    sample = tmp_path / "report.json"
    sample.write_bytes(b'{"a":1}')
    expected = hashlib.sha256(sample.read_bytes()).hexdigest()
    read = exporter().read_verified
    assert read(sample, expected) == b'{"a":1}'
    sample.write_bytes(b'{"a":2}')
    with pytest.raises(ValueError, match="digest"):
        read(sample, expected)


def test_committed_extract_names_only_public_fields_and_enrolled_starts():
    extract = json.loads(OUTPUT.read_bytes())
    assert set(extract) == {"schema", "cohorts", "paired", "clean_costs_mm"}
    assert set(extract["cohorts"]) == {"A", "B"}
    assert [extract["cohorts"][key]["start"] for key in ("A", "B")] == [27884, 27924]
    for item in extract["cohorts"].values():
        assert set(item) == {"start", "source_sha256", "acceptance", "conditions"}
        assert set(item["conditions"]) == FAMILIES
        for condition in item["conditions"].values():
            assert set(condition) == {
                "observation_state",
                "human_reading",
                "gate_reading",
                "forwarded",
                "pixels",
                "source_sha256",
                "policies",
            }
            for slots in condition["policies"].values():
                assert len(slots) == 32
                assert all(
                    set(slot)
                    == {
                        "proposed",
                        "issued",
                        "executed",
                        "clipped",
                        "receiver",
                        "donor",
                        "gap",
                        "first_mae_deg",
                    }
                    for slot in slots
                )
    # Only fixed exhibit vocabulary and hashes may leave as strings, even inside nested structures.
    allowed = (
        set(FAMILIES)
        | set(exporter().HUMAN.values())
        | {
            "present",
            "blank",
            "missing",
            "follow",
            "mirror",
            "malformed",
        }
    )

    def verify_values(x):
        if isinstance(x, str):
            assert x in allowed or re.fullmatch(r"[a-f0-9]{64}", x), x
        elif isinstance(x, dict):
            assert not {k.lower() for k in x} & {"operator", "grader", "owner", "user", "path"}
            for child in x.values():
                verify_values(child)
        elif isinstance(x, list):
            for child in x:
                verify_values(child)

    verify_values(extract)
    text = OUTPUT.read_text()
    assert not scan_text("study.json", text)
    assert "/" not in text and "\\" not in text and "@" not in text


def test_absent_observation_is_null_and_actual_blank_values_are_retained():
    cohorts = json.loads(OUTPUT.read_bytes())["cohorts"]
    for key, gray in (("A", 20), ("B", 18)):
        blank = cohorts[key]["conditions"]["blank"]
        assert blank["observation_state"] == "blank"
        assert blank["pixels"] == {"width": 64, "height": 48, "runs": [[gray, 3072]]}
        missing = cohorts[key]["conditions"]["missing"]
        assert missing["observation_state"] == "missing" and missing["pixels"] is None
        for role in ("raw", "guarded"):
            assert all(s["proposed"] is None for s in missing["policies"][role])
            assert blank["policies"][role][1]["proposed"] is not None


def test_slot_one_reproduces_selected_trace_and_both_denominators():
    result = json.loads(OUTPUT.read_bytes())
    a, b = [result["cohorts"][i] for i in ("A", "B")]
    case = a["conditions"]["scramble"]
    assert (
        case["source_sha256"]["raw"]
        == "5102664a07138ad359d7b3797de1f21b25cec41daba2a9b52eacaaafa0fd6d9f"
    )
    s, g = (case["policies"][key][1] for key in ("raw", "guarded"))
    np.testing.assert_allclose(s["executed"], [5.58505074, 12.36506321, -0.38129024], atol=1e-6)
    assert s["clipped"] == [False] * 3 and s["proposed"] == g["proposed"]
    assert g["executed"] == [0, 0, 0]
    assert np.linalg.norm(s["receiver"]) == pytest.approx(78.5854721, abs=1e-5)
    assert np.linalg.norm(g["gap"]) == pytest.approx(10.0, abs=0.02)
    np.testing.assert_allclose(np.subtract(s["donor"], s["receiver"]), s["gap"], atol=2e-6)
    rows = {r["family"]: r for r in b["acceptance"]}
    assert set(rows) == FAMILIES
    for name, k, n in (("clean", 0, 0), ("style", 6, 5), ("scramble", 0, 0)):
        row = rows[name]
        assert (
            row["forwarded"],
            row["presentations"],
            row["any_forwarded_starts"],
            row["starts"],
        ) == (k, 128, n, 32)
        assert row["presentation_wilson95"] == pytest.approx(wilson_interval(k, 128))
        assert row["any_start_wilson95"] == pytest.approx(wilson_interval(n, 32))
    assert all(
        rows[f]["all_held_starts"] == 32 for f in ("scramble", "multitone", "off_axis", "notch")
    )
    assert len(result["paired"]["values"]) == 32
    assert result["paired"]["mean"] == pytest.approx(12.5340842)
    assert result["paired"]["interval"] == pytest.approx([10.7079102, 14.4668270])
    assert {k: round(v, 2) for k, v in result["clean_costs_mm"].items()} == {
        "source_guarded": 5.95,
        "decoded_raw": 6.18,
        "decoded_guarded": 19.57,
    }
