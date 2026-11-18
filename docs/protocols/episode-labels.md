# What action did the recorded episode store?

LeRobot 0.6.1's `lerobot_record.record_loop` passes the processed teleoperator action to `build_dataset_frame`. It obtains a separate return value from `robot.send_action`. These values can differ when Kedalion limits a command. The local observer compares the actual stored float32 action and joint-state vectors with all twelve fields in the session sidecar. It can reveal a training label that differed from the goal the follower driver returned. [Training subset](training-membership.md) · [Gate 1 ledger](gate1-admission-ledger.md)

## Required archive inputs

Use a closed LeRobot v3.0 dataset in its original episode numbering and the original session folder. Pick one episode. Identify the episode-metadata shard that contains its row and the data shard that row actually selects. Keep the following manifest with the archive. Replace every placeholder with the original file's SHA-256 and retain the digest of the finished manifest separately. Hashes taken retrospectively establish byte identity for a repeat analysis. Archive custody and collection time require additional evidence.

```json
{
  "schema_id": "kedalion.episode-label-inputs.v1",
  "session_id": "<recorded session>",
  "episode_index": 4,
  "metadata_chunk": 0,
  "metadata_file": 3,
  "sha256": {
    "info": "<dataset meta/info.json>",
    "episode_metadata": "<dataset meta/episodes/chunk-000/file-003.parquet>",
    "data": "<dataset data shard named by the episode metadata>",
    "sidecar": "<session sidecar/episode_000004.jsonl>",
    "ledger": "<session gate1_ledger.jsonl>",
    "photometric_lock": "<identical session and dataset copy of photometric_lock.json>"
  }
}
```

The numeric indices are examples. The metadata shard and data shard use independent indices. Run from the repository root in the already-installed LeRobot dataset environment, which provides PyArrow. For a recording stored in a different layout or with remapped episode numbers, retain that mapping before attempting a comparison.

```sh
uv run --offline --locked --no-sync python -m kedalion.bringup.episode_labels \
  --dataset-dir "$DATASET" --session-dir "$SESSION_DIR" \
  --inputs "$LABEL_INPUTS" --sha256 "$LABEL_INPUTS_SHA256"
```

## Read the result

The auditor verifies the pinned files, latest ledger row and shared photometric record. It checks the metadata pointer and half-open global index interval, followed by every recorded episode, frame and tick index, read/write interval and vector length. A historical ledger without a session ID retains `LEGACY_SESSION_UNRECORDED`. The numerical comparison can also be run on a quarantined episode. The report names the latest verdict.

When the latest amendment omits its session ID, any explicit identity elsewhere
in the pinned ledger must still agree with both photometric locks and the input
manifest. This includes superseded entries and other episode IDs. A matching
older row leaves the latest row's identity labelled `LEGACY_SESSION_UNRECORDED`.
Both report versions refuse a motor coordinate that overflows to infinity
during the writer's float32 conversion, even if the original JSON value is finite.

LeRobot stores each vector in its own feature-name order. Each expected value is rounded once to float32, as in the pinned writer. Whole-frame and per-motor categories distinguish a match to the proposed goal only, the returned goal only, both or neither. A frame that mixes the two representations can be neither at the whole-frame level. When both match, the data cannot identify which field supplied the label. Joint-state matches are counted independently. Unequal finite values are findings in a successfully computed report. Inconsistent sources cause exit 2. Video content, encoder counts at the servo, physical goal attainment, and which samples the optimizer consumed are outside this measurement.

## How far did the saved label differ from the follower return?

Add `--magnitudes` to the invocation above to request the v2 report. The default
output retains the v1 schema. Both use the same pinned source files, named motor
orders, read/write completeness checks and latest ledger verdict.

For each of twelve named coordinates, v2 compares the stored label and the
sidecar proposal separately with the follower-interface return. All three are
expressed in the dataset's float32 action representation. The report includes
the number of nonzero differences, RMS over **every verified frame** including
zeros, maximum absolute gap, and the original global index of its first
occurrence. An all-zero series has no peak index. Each body coordinate is in
degrees and each gripper is in percent of its calibrated range. The output keeps
these coordinates separate. A 100-frame episode with one large disagreement and
a 100-frame episode with many small ones can have the same RMS; inspect both the
frame count and the peak.

In a file-only run of the pinned native record loop, the default processors passed
a synthetic shoulder proposal of 24 through to the saved label. The limiter sent
5 to an in-memory follower, whose deliberately different return was 2.5. With a
distinct teleoperator processor the saved coordinate was 21. Read the pilot's
original episodes to learn how often and how far these signals differ on the
bench. The follower return is a software observation; perception of actual
position and task outcome requires separate evidence. D-G remains an owner choice.

To report these gaps across the reviewer-kept Task 7.39 pilot, use the
[pilot action-gap report](pilot-label-gaps.md). It preserves original episode
identity and separately reports the subset still admitted by the latest ledger.
