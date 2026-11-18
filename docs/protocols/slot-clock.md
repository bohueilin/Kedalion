# F-07 · Slot scheduling and session expiry

F-07 remains an owner decision before the first rollout slot. Design §3.5, Table 5 and Table 8d guard 2 govern the actuation thread and session authorization. Current software rechecks HW_SESSION before connect and after the thermal baseline. The policy request runs on the worker, and the callback runs even if that request returns false. On a normal return from the callback, the driver exits 3 for a false result. The launcher resolves the reserved attempt and, if the sidecar/provenance join succeeds, writes the rollout record with exit code 3. Its normal return is 3. The existing bundle join marks a nonzero exit as a fault. That episode cannot count as a success in A/A or Stage A. Each slot keeps its one-attempt reservation.

## Sources to retain

For a future owner-supervised evaluation already approved under the bench protocol, add `--observe-clock` to its existing `eval_cli run` invocation. This option only records observations. It neither requests additional privileges nor changes the OS policy parameters. Physical procedure ready for the owner, not executed.

| Source within the original evaluation block | Observation |
| --- | --- |
| `logs/slot_NNN.attempt.json` | Slot, session, IC, alias, supervising human, local reservation/resolution UTC, RESERVED/INTERRUPTED/RETURNED and actual child exit code when returned. An opt-in attempt records `clock_observation_requested`, a fresh `clock_observation_id`, and at resolution the optional `clock_observation_sha256`. |
| `logs/slot_NNN.armed.json` | The same observation ID when requested, slot and session, selected checkpoint, task, IC, supervisor, and the original HW_SESSION including issue and expiry UTC. |
| `logs/slot_NNN.clock.json` | The worker's `schema_id`, observation ID, SHA-256 of its armed receipt, session, slot, platform, policy name and actual `granted` Boolean. `start` and `end` each carry local `utc` and `perf_counter_ns`. `callback_outcome` is RETURNED, RAISED or NOT_ENTERED. The worker takes its two timestamp pairs in memory. The driver writes the file once after its cleanup, including when cleanup raises. |
| `rollouts/slot_NNN.json` | The original launcher's slot, session, alias, IC, checkpoint, exit code and subprocess start/end UTC. Preserve it if the attempt produced it. |

Keep the attempt, armed and launcher digests independently. For sealed A/A or evaluation blocks use the corresponding source digests from the verified bundle's `steps.jsonl` and retain the original block archive. The clock-file digest comes from the bound attempt. Computing fresh digests from a suspect directory only checks its current internal consistency.

## Read an existing slot locally

From the repository root, set `E` to the original block directory and provide the independently retained digest values. The following command reads files and prints JSON.

```sh
uv run --locked python -m kedalion.bringup.slot_clock \
  --evidence-dir "$E" --slot 0 \
  --attempt-sha256 "$ATTEMPT_SHA256" \
  --armed-sha256 "$ARMED_SHA256" --rollout-sha256 "$ROLLOUT_SHA256"
```

Omit `--rollout-sha256` when the final launcher record is unavailable. Omit both optional hashes for the reservation-only view. The reader checks names, file hashes, session, slot, attempt ID, selected IC, checkpoint, supervising-human scope and exit codes wherever both sources exist. A mismatched supplied source refuses. Unrequested historical records give UNSPECIFIED_LEGACY. A requested observation without a bound receipt stays unknown, even after a child exit of 3. A terminated process may leave only its reservation, and a failed source/provenance join can leave a returned attempt without a final launcher record. These situations do not establish an absence of motion.

## Interpreting the result

Use the nonnegative `perf_counter_ns` difference for the worker callback's elapsed duration. Its interval includes rollout ticks and the callback's PARK cleanup, ending before the driver's final shutdown and dataset save. The outer launcher interval includes startup, the worker and finalization and has second-resolution wall timestamps. Neither interval identifies the powered period. The observer reads host UTC and the monotonic clock consecutively. The UTC clock can adjust. A wall-time reversal is reported separately from a valid monotonic duration.

`authorization.expiry` compares recorded UTC instants using HW_SESSION's exclusive expiry, with AT_OR_BEFORE_START, DURING_OR_AT_END, AFTER_END, UTC_REVERSED, START_UNKNOWN or END_UNKNOWN. Check `issued_by_start` independently. `remaining_s_at_start` is a measured difference, with negative values allowed. A false scheduler result on macOS is DENIED. The same Boolean off macOS is UNAVAILABLE_ON_PLATFORM. The result describes the scheduler request at one instant. Tail latency requires separate timing measurements across slots.

The owner still chooses denial handling, minimum remaining session lifetime, and whether or how to react to expiry during a slot or PARK. This diagnostic sets no thresholds and supplies no release authority.
