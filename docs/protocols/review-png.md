# Offline review PNGs on macOS

The optional §2.3 review command draws figures from sealed local results. Start at the Kedalion repository root on a Mac. Obtain the expected SHA-256 of the source directory's `SHA256SUMS` from a separately retained exit record or seal receipt. For joint mapping, `exit/block1-17-joint-map-left.json` or its right-arm counterpart carries `sha256sums_digest`. For cage replay, retain the digest printed by `kedalion exit seal` separately from the bundle. A person who controls both the source and the purported reference can replace both.

## Joint map

Set `MAP_BUNDLE` to the original sealed directory containing `joint_map.json`, and `MAP_PIN` to the independently retained digest. Choose a fresh output basename each time.

```sh
uv run --offline --locked python -m kedalion.sim.review_png joint-map \
  --bundle "$MAP_BUNDLE" --sha256sums "$MAP_PIN" --name joint-map-overview.png
open sandbox/joint-map-overview.png
```

The three orthographic projections show measured and predicted gripperframe positions in arm-base millimetres on equal scales. A held-out pose also shows model predictions for six jaw-tip points and sixteen camera mount corners. The measured residual applies only to the gripperframe. Projected points may overlap. To isolate one pose, supply its exact name from `pose_reports`.

```sh
uv run --offline --locked python -m kedalion.sim.review_png joint-map \
  --bundle "$MAP_BUNDLE" --sha256sums "$MAP_PIN" \
  --pose "$POSE_NAME" --name joint-map-one-pose.png
```

## Cage replay

If a sealed replay already contains `cage_replay.json`, go directly to rendering. Otherwise the existing `kedalion cage replay` writes JSON to standard output. Here is the single-left-arm example for an existing local episode of unprefixed joint `.pos` rows in `EPISODE_JSONL`. The inputs must already satisfy the replay command's calibrated mapping, payload and cage-configuration requirements. Set `REPLAY_BUNDLE` to a **new** local archive directory outside `sandbox/`. This sequence runs simulation and file operations only. A replay with at least one violating frame returns 1 and still produces a report. Check the command status before sealing.

```sh
(
  set -eu
  : "${EPISODE_JSONL:?set the archived left-arm joint-series file}"
  : "${REPLAY_BUNDLE:?set a fresh archive directory}"
  mkdir -p sandbox
  scratch=$(mktemp -d sandbox/replay-report.XXXXXXXX)
  code=0
  uv run --offline --locked kedalion cage replay "$EPISODE_JSONL" --arms left \
    --calibration left=calibration/kd_follower_left.json \
    > "$scratch/cage_replay.json" || code=$?
  case "$code" in 0|1) ;; *) exit "$code" ;; esac
  uv run --offline --locked kedalion exit seal --evidence-dir "$REPLAY_BUNDLE" \
    --attach "$scratch/cage_replay.json"
)
```

Save the printed digest with the original run receipt. When reviewing, set `REPLAY_PIN` from that separate copy.

```sh
uv run --offline --locked python -m kedalion.sim.review_png cage-replay \
  --bundle "$REPLAY_BUNDLE" --sha256sums "$REPLAY_PIN" --name replay-families.png
open sandbox/replay-families.png
```

Each bar counts distinct frames in one family over all replayed frames. A single frame can violate several families. The headline totals use the recorded per-episode counts for frames and episodes with any violation. The renderer checks the replay summary against these counts and reads the fixed attachment name. Episode path strings in the report are display-independent metadata.

Both views require a verified bundle and an independent digest. macOS `sips` rasterizes locally, and the completed PNG is published under a fresh basename in the repository's ignored `sandbox/`. Every figure is labelled **NOT EVIDENCE**. The seal, original measurements, gate verdicts and physical procedures retain their existing roles. Synthetic inputs exercised both views; a review of real evidence is ready for the owner, not executed.
