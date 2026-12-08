# Trust boundary

What a Kedalion evidence bundle can show, and what it cannot.

## Integrity, not authenticity

A sealed bundle carries a manifest, a `SHA256SUMS` file and hash-chained JSONL logs.
`kedalion verify` and the independent stdlib `tools/verify_bundle.py` recompute every
digest from stored bytes. A clean report means the bundle is internally consistent.
The limitation, in the words copied from Hermes:

> Local SHA-256 chaining is tamper-evident, not independently authenticated; a party able to rewrite the complete bundle can recompute every local digest.

These digests are unsigned tool-layer provenance. They catch accidental corruption,
partial edits and mixed-up files. They are not cryptographic identity, attestation, or
protection against a local party able to rewrite the evidence and recompute every
manifest. Authenticity therefore stays `NOT_AUTHENTICATED` until signing exists.

Two verifier implementations that agree are a check against writer bugs, not against
an adversary.

## Authority

- A gate verdict never issues authorization, and authorization never upgrades a verdict.
- `authorization` is `NOT_ISSUED` unless a named human issued an `HW_SESSION` for one
  supervised session; hardware-scope evidence (`HW_LAB_SUPERVISED`) requires one.
- `deployment_permission` is the literal `NONE` in every record the lab can emit; a
  supervised lab trial is not a deployment.
- `authoritative_status` is `NOT_DEFINED`: the lab defines no authoritative status.

## Scope sentence

Every output surface carries this boundary sentence verbatim:

> Single-lab evidence from one supervised SO-ARM101 bench or its simulation, labeled by scope; it is not independently authenticated and grants no deployment permission.
