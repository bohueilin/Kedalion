# Task 7.52 — dataset data card

Design 3.7 requires the dataset's placement/yaw ranges, lighting measurements, locked
exposure/WB, distractors, operator, session and calibration identities. Produce the card
before handoff step 44. This is an offline producer: it does not connect any device and
does not authorize motion, promotion, deployment or an upload. The underlying physical
observations remain ready for the owner, not executed by the implementation run.

Use the handoff's ARCHIVE and SESSION exports. Each session directory supplies these exact
inputs, retained byte-for-byte with SHA-256 bindings in the card:

- `session_metadata.json`: owner-recorded facts described below.
- `gate1_ledger.jsonl`: the record driver's saved-episode admission ledger.
- `photometric_lock.json`: the record driver's session id, written controls, read-back
  controls and grey-card step measurements. Do not recreate it from nominal settings.

Prepare `session_metadata.json` from the actual overhead observations, lighting instrument
readings and calibration records. This shape lists fields without supplying invented values:

```json
{
  "session_id": "TBD-measure",
  "dataset_repo_id": "TBD-measure",
  "placement_box": {
    "frame": "TBD-measure",
    "x_m": ["TBD-measure", "TBD-measure"],
    "y_m": ["TBD-measure", "TBD-measure"],
    "source": "TBD-measure"
  },
  "yaw_range_deg": ["TBD-measure", "TBD-measure"],
  "lighting": [
    {"id": "TBD-measure", "lux": "TBD-measure", "instrument": "TBD-measure"}
  ],
  "distractors": "TBD-measure",
  "operator": "TBD-measure",
  "calibration_hash": "TBD-measure",
  "camera_calibration_ids": {
    "wrist_left": "TBD-measure",
    "wrist_right": "TBD-measure",
    "overhead": "TBD-measure"
  }
}
```

Use the actual session and dataset ids. `placement_box` uses measured minimum/maximum
coordinates in metres in the named frame; `source` names the overhead observation. Yaw
bounds are measured degrees. Lighting entries include the actual light id, numeric lux and
instrument identity. `distractors` is the observed list; use an empty list only when none
were present. Locked exposure and WB values come directly from the photometric read-back,
not from this metadata file. Auto-mode flags alone do not supply measured exposure/WB values.

For `calibration_hash`, use the existing `rig_calibration_hash` over the calibration manifest:

```sh
uv run python -c 'from pathlib import Path; from kedalion.bringup.eval_bundle import rig_calibration_hash; print(rig_calibration_hash(Path(".")))'
```

Each camera-calibration id must name its actual record. Phase-2 calibration may still be
unavailable: retain `TBD-measure` or omit the missing field. The producer preserves the
input as supplied and lists missing or incomplete facts as `unverified`; it never fills
in sample values or invents a calibration. Missing/TBD metadata session identity is likewise
unverified; two known, conflicting session identities refuse assembly.

Run from the repository root with a new evidence directory:

```sh
uv run python -m kedalion.bringup.data_card --session-dir "$ARCHIVE/sessions/$SESSION" --evidence-dir "$ARCHIVE/data-cards/$SESSION" --run-id "$SESSION"
```

The producer uses each episode's **latest verdict** in the ledger. `saved` counts distinct
saved episode indices; `admitted` counts latest PASS verdicts; `quarantined` is saved minus
admitted. Earlier verdicts are retained in the sealed ledger. A malformed source, invalid
ledger verdict, empty ledger or conflicting session identity refuses rather than inventing
counts. Missing files must be recovered from their actual source.

**Per-cell counts (F-08).** No record driver output names a cell, so per-cell counts need an
owner-recorded `episode_cells` object in `session_metadata.json`. Replace the angle-bracket
placeholders with your source description and planned cell identifiers. The decimal keys
identify saved episodes. List the complete set from your ledger.

```json
{
  "episode_cells": {
    "source": "<operator observation log>",
    "cells": ["<cell A>", "<cell B>", "<cell C>"],
    "episodes": {"0": "<cell A>", "1": "<cell B>"}
  }
}
```

`source` names the actual record of which cell each saved episode used; `cells` lists every
planned cell, so a planned cell with no saved episode reports a real zero. `episodes` must
assign exactly the ledger's saved indices. The card then reports, per cell, `saved`, `kept`
(latest PASS), `excluded`, `exclusion_reasons` (latest verdict) and `findings` (finding ids of
that latest row; `UNAVAILABLE` where the row has none). Without `episode_cells` the section reads
`UNAVAILABLE` and completeness is unchanged; a supplied but malformed, unsourced or
non-matching record is `UNAVAILABLE` and lists `metadata.episode_cells` as unverified;
duplicate JSON keys refuse. The source description is an owner attestation. An explicit
`UNAVAILABLE` marker (with or without a reason after a colon) marks that attestation as
missing. The record driver's ledger binds each latest verdict to a digest of its local
saved episode sidecar. A missing sidecar or mismatched digest refuses card assembly.
Older ledgers without this field remain readable. Explicit session identifiers in the
ledger must match the photometric record. Findings, when present on the latest row, must
be a list of objects with non-empty ids. Attempts per cell (re-recorded, discarded sidecars carry no cell)
and reviewer exclusions (no reviewer-selection record is a card source) are always labelled
`UNAVAILABLE`, never zero.

Outputs are sealed `data_card.json`, readable `data_card.md` and the three original inputs,
plus RECORDED `block1-21-data-card`. JSON holds source digests, counts, admitted indices,
original metadata/photometric fields, `completeness` and `unverified`. The Markdown displays
COMPLETE or **INCOMPLETE** prominently. A produced INCOMPLETE card is still a recorded artifact;
it does not assert that missing observations exist and it does not authorize a later gate.
Retain its stated limitations in the step-44 report. No dataset or card is uploaded.

The card embeds the exact metadata, photometric and ledger bytes from which it
computed its counts and source digests. Later amendments remain in the live
session and can be reviewed separately. The three original files are read in
sequence, so attributing them to one physical instant requires a closed session
and independent archive custody.
