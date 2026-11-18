# Table 9 free-space replay study

The D-V scorer asks whether the pinned model reproduces recorded follower motion on held-out sessions within the RMS angle error the owner chose for each joint. There are ten scored joints, five per arm. A numerical PASS applies only to the sampled free-space motion under the recorded register profile. The report carries `SIMULATION_ONLY` and `deployment_permission: NONE`. Step 1 remains a separate owner procedure. Synthetic tests exercise the software. A physical comparison still requires identified unit maps and eligible session archives.

## Before the first included session

Use the committed candidate checkout and its verified, locked local Python 3.12 environment. On the Mac, the commands below assume the owner's zsh shell, the archive export from the handoff, and the existing environment selected for this checkout. Keep the study directory outside the source sessions. Use a new study directory name for each study. [Mac environment and storage setup](../plans/IMPLEMENTATION_NOTES.md)

```sh
export HF_HUB_OFFLINE=1 UV_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD/src"
export STUDY="$ARCHIVE/replay-study"
export SESSIONS="$ARCHIVE/sessions"
export SETUP_ROOT="$PWD"
mkdir "$STUDY"
```

If the directory already exists, check which study it contains before continuing. Generate the draft once. The shell's noclobber setting preserves an existing draft.

```sh
(
  set -C
  uv run --offline --locked --no-sync python -m kedalion.sim.replay_prereg template --scorer-rules > "$STUDY/draft.json"
)
```

The option selects the three rules supported by this scorer. The default template keeps the rules blank. Review `session-archive-owner-free-space-v1`, `maximal-contiguous-eligible-v1` and `host-end-causal-grid-300hz-v1` against the definitions below. Fill the owner, mode, register profile, session split, minima and all ten thresholds with their bases and evidence references. Keep development and held-out session IDs disjoint. Freeze before step 25 if any eligible observations from that session could enter, or before the step-30 pilot at the latest. All commissioning sessions are excluded. [Draft and threshold procedure](replay-residual.md)

```sh
uv run --offline --locked --no-sync python -m kedalion.sim.replay_prereg validate "$STUDY/draft.json"
uv run --offline --locked --no-sync python -m kedalion.sim.replay_prereg freeze "$STUDY/draft.json" "$STUDY/frozen.json"
```

Keep the emitted SHA-256 in an independently dated owner record before any included session starts. Recover it from that record for subsequent commands.

```sh
read -r 'PREREG_SHA256?Independently saved freeze SHA-256: '
```

## Retain the archive inputs

At each declared session opening, the owner records its actual `started_at_utc` as a UTC timestamp ending in `Z`. Retain that contemporaneous record. In the session's `session_metadata.json`, retain the matching `session_id`, `started_at_utc`, literal `commissioning: false` for an actual non-commissioning session, and `calibration_hash`. Preserve all other data-card fields. Use the canonical calibration-manifest digest from the setup used for that session. The following command reads the local setup. [Session metadata and calibration](data-card.md)

```sh
uv run --offline --locked --no-sync python -c 'import sys; from pathlib import Path; from kedalion.bringup.eval_bundle import rig_calibration_hash; print(rig_calibration_hash(Path(sys.argv[1])))' "$SETUP_ROOT"
```

The verified freeze must predate every declared start, including development sessions. Each start must be no later than the first accepted ARM in every corresponding connection. The register read-backs and hash-chained transitions must agree with the declared profile and state. Preserve the complete archive for every session. It includes the unedited metadata, matching `registers/` and `transitions/` files, and all saved primary `sidecar/episode_*.jsonl` files for TELEOP_RECORD or SHADOW, or `sidecar/rollout_*.jsonl` for AUTONOMOUS_SUPERVISED. Keep the two follower map PASS records, sealed measurements, calibration mirrors, configuration and pinned model assets accessible from `SETUP_ROOT`.

## Annotate and bind all saved episodes

Use independent observations to identify contiguous intervals of free space without an object. Save the owner's ranges in `$STUDY/annotations.json` before inspecting residuals. Every declared session and every saved primary episode must have an entry. Use the ordinary decimal episode index without leading zeros. Bounds are inclusive observed tick IDs in increasing, nonoverlapping order. An explicit empty list excludes the entire episode. Retain the source observations and the rationale for exclusions.

The following JSON illustrates the file shape with synthetic session names and tick IDs. Replace every example with actual annotations.

```json
{
  "schema_id": "kedalion.replay-annotations.v1",
  "sessions": {
    "s-dev": {"0": []},
    "s-held": {"0": [[0, 1]]}
  }
}
```

```sh
uv run --offline --locked --no-sync python -m kedalion.sim.replay_index \
  --receipt "$STUDY/frozen.json" --sha256 "$PREREG_SHA256" --sessions-dir "$SESSIONS" \
  --annotations "$STUDY/annotations.json" --out "$STUDY/inputs.json"
```

The indexer hashes the discovered files, checks the staged manifest against those sources and publishes a fresh output. Keep the emitted manifest SHA-256 independently before scoring. The digest covers the precise ranges used as well as the source-file digests. People still establish whether the labels describe the scene, whether selection was prospective, and whether the clocks were accurate.

## Score and verify

Recover the inputs digest from the independent record. Choose a positive integer computational budget in 300 Hz model substeps per segment, large enough for the longest selected duration. The scorer refuses an over-budget segment and reports the budget; it never truncates a trajectory to meet a budget.

```sh
read -r 'INPUTS_SHA256?Independently saved input-manifest SHA-256: '
read -r 'MAX_SUBSTEPS?Maximum model substeps allowed per segment: '
```

```sh
uv run --offline --locked --no-sync python -m kedalion.sim.replay_residual score \
  --receipt "$STUDY/frozen.json" --sha256 "$PREREG_SHA256" \
  --inputs "$STUDY/inputs.json" --inputs-sha256 "$INPUTS_SHA256" \
  --sessions-dir "$SESSIONS" --setup-root "$SETUP_ROOT" \
  --max-substeps "$MAX_SUBSTEPS" --report "$STUDY/report.json"
uv run --offline --locked --no-sync python -m kedalion.sim.replay_residual verify \
  --receipt "$STUDY/frozen.json" --sha256 "$PREREG_SHA256" \
  --inputs "$STUDY/inputs.json" --inputs-sha256 "$INPUTS_SHA256" \
  --sessions-dir "$SESSIONS" --setup-root "$SETUP_ROOT" \
  --max-substeps "$MAX_SUBSTEPS" --report "$STUDY/report.json"
```

Score requires a new report path. Verify recomputes the complete canonical report and compares its bytes with the saved report. Preserve the clean scoring revision, pinned Python/MuJoCo environment and platform, setup inputs, both independent digests and the original work budget. The freeze and scoring revisions are recorded separately.

## Interpret the result

- **Source and segments.** A retained observation must lie within an annotated range and the declared recording state, with a completed send/observation and complete per-motor replies. Missing actions, failed reads, bus errors, altered/clamped goals, HOLD, PARK, pinch and commissioning reductions split the data. A gap in tick IDs or an intervening state change restarts the model. Suppressed or short segments and observed exclusions remain visible in the denominators. A recovered retry and a log-only tracking flag can still carry a complete observation. The original sidecar writer can flush a failed camera read immediately and log its subsequent HOLD resend as a second line without a tick ID. The scorer links that line to the failed observation only when its flags, twelve applied goals, clamp list, retry counts, timestamps and recorded HOLD state agree with the previous evidence. The report counts these lines in `linked_timeout_hold_writes`. The failure still splits the segment and supplies no predicted sample. Other anonymous writes and contradictory operation stamps refuse the affected study.
- **Register polls.** Current sidecars retain the actual Status and telemetry periods in `poll_cadence_ticks`. For every scheduled poll, the scorer checks the attempted marker and all motor replies for each due register. It can distinguish a true idle tick from an omitted poll and supports independently configured periods. Older sidecars carry fewer fields. Once both periods are unknown, the legacy attempt marker alone cannot identify which register groups were due. A partial first poll is distinguishable because both positive periods start at tick zero.
- **Prediction.** Each arm starts from its measured six-axis position with zero velocity and holds the initial pose until a new command takes effect. A completed `a_clamped` send takes effect at the next 1/300 s grid boundary at or after host send completion. A read uses the last completed grid step at or before host read completion. The first row initializes the segment. Later readings are targets for comparison only. Host completion stamps can include sequential device reads. The inherited-gain model runs each follower independently with its jaw and table, without an object or the other arm. The jaws contribute to dynamics and remain outside the RMS score.
- **Decision.** Read the per-joint RMS, thresholds and counts of contributing held-out sessions, segments and scored ticks. `INSUFFICIENT_EVIDENCE` means a frozen minimum was missed. Once minima are satisfied, every per-joint bound must hold for `PASS`. A `FAIL` identifies a discrepancy worth investigating under the recorded conditions. The numerical outcome is in the report; a successfully written or verified FAIL report also exits zero. These outcomes confer no robot authority, contact validation or D-G decision.
