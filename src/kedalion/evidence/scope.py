"""The one-sentence evidence boundary carried by every Kedalion output surface.

Payload shape copied by specification from Hephaestus@73b3111 src/hephaestus/scope.py
(scope_json, renamed scope_payload); the sentence itself is Kedalion's own.
"""

from __future__ import annotations

from typing import Any, Final

EVIDENCE_BOUNDARY: Final = (
    "Single-lab evidence from one supervised SO-ARM101 bench or its simulation, "
    "labeled by scope; it is not independently authenticated and grants no "
    "deployment permission."
)


def scope_payload() -> dict[str, Any]:
    """The schema-1 scope payload embedded in env.json and in CLI JSON output."""
    return {"schema_version": 1, "boundary": EVIDENCE_BOUNDARY}
