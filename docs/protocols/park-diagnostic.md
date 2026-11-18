# Review sampled geometry during HOLD and PARK cleanup

F-04 asks the owner to review the exposure during the automatic move to rest. The offline command applies the recorded bimanual S9 model to two independent streams: measured joint positions and completed applied goals. This is a retrospective check of the points recorded by the computer. It leaves the operating policy and F-04 decision with the owner.

## Select the archived connection

Use the original session directory, whose basename is the session ID, and choose the cleanup sidecar for the connection. All three supported forms have `phase: shutdown`, `episode_index: null`, and a file-local tick counter.

| Purpose | Cleanup in `sidecar/` | Matching chain in `transitions/` |
| --- | --- | --- |
| End of a rollout slot | `park_000003.jsonl` | `rollout_000003.jsonl` |
| Rollout cleanup after an early exit | `shutdown_000003.jsonl` | `rollout_000003.jsonl` |
| Recording-driver cleanup | `shutdown_20261117T132430.jsonl` | `20261117T132430.jsonl` |

The indices and timestamp above are examples. Obtain independent SHA-256 pins for the exact cleanup file, the complete matching transition log, and the provenance packet from the same connection. Use a previously retained archive receipt or pinned manifest. In an evaluation, the launcher retains the packet in its `logs/slot_*.provenance.json` and the bundle names the digest in `steps.jsonl`. A session-directory `provenance.json` may have been replaced on a subsequent connection. Check the recorded slot/session association and source custody, especially after a refusal. A hash computed solely from today's candidate copy provides no independent evidence that it is the original.

`SETUP_ROOT` is the archived Kedalion layout for that run. Its cage configuration must match the packet and hold both the base translation and yaw. Both unit maps must match the packet and pass the existing sealed-map and calibration verifier. The checker also verifies the pinned Menagerie model and mesh assets. A missing placement, setup packet, map proof or matching calibration prevents reconstruction. Some TELEOP recording sessions never write a provenance packet. Preserve that limitation when reviewing old captures.

From the repository root on the analysis Mac, set the variables from those archives, then run the command. It reads local files, performs FK and writes JSON to standard output. The subshell creates a fresh local destination.

```sh
(
  set -eu
  : "${SETUP_ROOT:?set the recorded setup root}"
  : "${SESSION_DIR:?set the archived session directory}"
  : "${CLEANUP_NAME:?set the sidecar basename}"
  : "${CLEANUP_SHA:?supply the retained cleanup digest}"
  : "${TRANSITIONS_SHA:?supply the retained connection log digest}"
  : "${PROVENANCE:?set the connection provenance packet path}"
  : "${PROVENANCE_SHA:?supply the retained packet digest}"
  mkdir -p sandbox
  out=$(mktemp -d sandbox/park-diagnostic.XXXXXXXX)
  uv run --locked --offline python -m kedalion.sim.park_diagnostic \
    --setup-root "$SETUP_ROOT" --session-dir "$SESSION_DIR" --sidecar "$CLEANUP_NAME" \
    --sidecar-sha256 "$CLEANUP_SHA" --transitions-sha256 "$TRANSITIONS_SHA" \
    --provenance "$PROVENANCE" --provenance-sha256 "$PROVENANCE_SHA" > "$out/report.json"
  printf 'Review %s/report.json\n' "$out"
)
```

## Interpret the report

- Each keyed row reports its read and write intervals separately. Scoring requires twelve finite `.pos` values in the corresponding field, a completed interval, and a successful read for measured geometry. A HOLD resend can have empty `a_raw` and a complete `a_clamped`. The latter records the driver's returned goal. A servo independently measuring that target would require a subsequent observation.
- `coverage` lists incomplete poses, failed reads, writes suppressed through `HOLD_READ_FAIL`, missing send intervals, tick-index gaps, and unkeyed rows. A failed observation can be flushed immediately followed by an anonymous resend. Its completed interval is counted, but it is never assigned to a guessed tick. A read that never reaches a send or explicit flush can leave no durable row. An empty file, as can occur on bus loss, has zero scored samples and unknown temporal coverage. Absence of an output line cannot establish a suppressed write or prove a release.
- Each scored sample reports the overall modeled response plus a distance and response for `table_link`, `table_jaw`, `inter_arm` and `gripper_gripper`. The distance saturates at the largest slow-band query distance, `setup.distance_cap_m`. The code reuses the production thresholds, including its configured gripper-gap fallback. `class_response_counts` gives separate measured and completed-goal counts. Differences can reveal where follow error matters to geometry.
- `transition_events` reports relevant accepted and refused software transitions with their original sequence, reason and monotonic timestamp. Each has a position before, within or after the observed interval, or unknown with no timestamps. `state_at_end` means the most recent accepted transition recorded at a sample's end. Equal clock values are explicitly ambiguous. An endpoint later than the final logged transition is marked. A final PARK-labelled write can complete after the `AT_REST` transition. The subsequent release-only call may generate no row. The diagnostic reports that timing and keeps `observed_physical_release` null.
- Pose geometry between samples, links or hazards absent from the model, contact forces, objects, cables, power and measured release all require other evidence. Preserve the original archive hashes with the analysis. Real representative handover, obstruction and bimanual PARK review remains ready for the owner, not executed.
