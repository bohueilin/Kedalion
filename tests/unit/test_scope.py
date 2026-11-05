from kedalion.evidence.canonical import canonical_json_bytes
from kedalion.evidence.scope import EVIDENCE_BOUNDARY, scope_payload


def test_boundary_sentence_is_byte_for_byte_constant():
    assert EVIDENCE_BOUNDARY == (
        "Single-lab evidence from one supervised SO-ARM101 bench or its simulation, "
        "labeled by scope; it is not independently authenticated and grants no "
        "deployment permission."
    )


def test_boundary_is_one_sentence():
    assert EVIDENCE_BOUNDARY.endswith(".")
    assert EVIDENCE_BOUNDARY.count(".") == 1
    assert "\n" not in EVIDENCE_BOUNDARY


def test_scope_payload_has_the_hephaestus_schema_1_shape():
    assert scope_payload() == {"schema_version": 1, "boundary": EVIDENCE_BOUNDARY}
    assert canonical_json_bytes(scope_payload()).startswith(b'{"boundary":"Single-lab')
