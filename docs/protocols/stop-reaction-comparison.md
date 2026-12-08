# Stop-reaction candidate matrix

Prospective sim-only component comparison, deployment permission NONE. Use the existing
moving fake follower, real policy feed, sidecar, supervisor and deterministic slot clock.
Reuse every onset from 24 through 48, 112 ticks, from the registered feed matrix. Pair
each injected fixture with the unmodified dispatch and one diagnostic candidate. No
hardware entry point, default configuration change, measured host-time claim or automatic
resume. Count latch tick, source age, pending actions discarded, state, and position
changes after the latch. Retain the per-tick traces and linked summary separately.

- Policy exit: observe the fake link's alive flag before dispatch. On a dead link latch
  HOLD for both arms and discard all pending queue entries before permitting a write.
  Compare exited and continuously alive policies.
- Expiry: on selection, compare current tick with the oldest contributing observation
  in the selected action (including blended ancestry). Latch and discard if age exceeds
  20 ticks. Compare stalled and normally responding policies. The candidate can reject
  nominal work; explicitly count such cases, including triggers before injection.
- Frozen images: before a proposed write, require at least four identical-frame snapshots
  on each of the three cameras and a proposed change to any arm joint (exclude the jaws)
  of at least 0.01 model degrees relative to the last applied goal. Latch and discard.
  Compare all frozen while moving, all frozen while commanded position is constant,
  only one frozen while moving, and changing images while moving. Also include an
  observationally static scene with changing commands: identical input to the all-frozen
  moving fixture is intentionally indistinguishable. This is a false-positive control.
- Bus loss: test each individual fake bus read failure in the bimanual observation path;
  assert the shared supervisor holds and neither arm receives a new target.

Use exact finite-matrix counts. Repeated deterministic cases provide no field incidence
interval. Restrict post-latch runs to held targets; the fixture tests the immediate
reaction and queue disposition, not later physical parking or release.
