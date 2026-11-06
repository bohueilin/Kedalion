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

Outputs are sealed `data_card.json`, readable `data_card.md` and the three original inputs,
plus RECORDED `block1-21-data-card`. JSON holds source digests, counts, admitted indices,
original metadata/photometric fields, `completeness` and `unverified`. The Markdown displays
COMPLETE or **INCOMPLETE** prominently. A produced INCOMPLETE card is still a recorded artifact;
it does not assert that missing observations exist and it does not authorize a later gate.
Retain its stated limitations in the step-44 report. No dataset or card is uploaded.
