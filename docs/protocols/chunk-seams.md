# Action changes at chunk boundaries

Table 7d asks how much a command changes when the policy starts a new action chunk. The control clock records the revision of its selected action queue in `policy_chunk_seq`. The first proposed action using a new revision marks a boundary within a contiguous run of sent actions. With temporal blending this is the boundary of the combined plan. A delivered chunk can be refused, and a HOLD can suppress a queued action.

Run the report once per inference backend with the supplied slots' launcher records and independently retained digests. Give each additional slot its own `--launcher RECORD SHA256` pair. The backend label comes from the analyst. Verify it against the launch configuration. The tool groups the supplied slots by the recorded checkpoint. To describe a whole block, reconcile the supplied slots against the frozen schedule and preserve that inventory.

```sh
uv run --offline --locked python -m kedalion.bringup.chunk_seams \
  --sessions-dir "$ARCHIVE/sessions" --backend-label "$BACKEND" \
  --launcher "$EVALUATION_DIR/rollouts/slot_000.json" "$LAUNCHER_SHA256"
```

The original rollout sidecar must match its launcher digest. For each joint the report compares the maximum absolute first and second discrete differences at a boundary with the nearest-rank p99 inside a chunk. It gives each statistic's sample count. A second difference ending one tick after a boundary still touches the previous plan, so the tool leaves it out of the within-chunk comparison.

Columns are separate for proposed goals (`a_raw`) and sent goals (`a_clamped`). For a body joint the difference is in degrees per sample step or per two-step difference. Gripper values use percentage points. These are command differences on the tick index. Mechanical acceleration would require measured positions and elapsed time.

Inspect coverage before comparing the groups. Legacy ticks without the queue marker cannot identify boundaries. HOLD, PARK, gaps and slot ends interrupt either difference. Empty populations yield null statistics. The report makes no promotion or release decision.
