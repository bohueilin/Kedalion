# Follow a generated ACT training path across a restart

This report answers whether each nominal update leading to a chosen published checkpoint has a source-reconciled optimizer witness. A parent process can publish step 1 and then stop, leaving its own two-step request incomplete. If a different process starts from precisely that checkpoint and completes step 2, the two processes together can cover both nominal steps.

Use the single-process CPU study receipts alongside the [per-process journal protocol](synthetic-optimizer-journal.md). The study root contains the original Parquet shard, the pinned study design, and one folder per distinct process. The path reviewer keeps a separate, hashed JSON plan with `schema_id: kedalion.optimizer-path-review.v1`, `scope: SIMULATION_ONLY`, positive `end_step` and an ordered `path` array. Each path entry names its `folder`, independently retained `pins` mapping filenames to SHA-256 and inclusive `through_step`. The first segment starts at zero and the last chosen checkpoint must equal the planned end step.

Each process's pins cover `expected-context.json`, `attempt.json`, `selected-view.json`, `checkpoints.json` and `trainer-result.json`. Include the `journal.jsonl` pin for every observed process. Each resumed process also needs `parent-members.json`. The optional `reference` object describes a separate uninterrupted, journaled control, and the optional `baseline` object describes the ordinary uninstrumented control. They carry separate folder names and pin maps. Keep the complete review plan and its digest with the generated study.

```sh
python -m kedalion.bringup.update_path --root generated-run \
  --plan review-plan.json --plan-sha256 "$PLAN_SHA256" \
  --original-parquet generated-run/original.parquet
```

The reader checks the pinned attempt, view, source-shard identity and fresh or resume invocation. It independently replays each journal against the source Parquet. At each restart, the resumed context, actual parent-members receipt, preceding segment's published member map and resumed inventory must agree. Each member map includes weight, optimizer, RNG, configuration and step digests. The hash of the exact LeRobot 0.6.1 CPU training-step JSON must encode the numeric directory, batch size and a single process. The review refuses a contradictory inherited checkpoint, an ambiguous step number, or overlapping completed updates along the chosen path.

Read `step_coverage`, the chosen update count, missing ranges and the process ID on every chosen step together. The report preserves each segment's original status, requested duration, saved checkpoint, terminal receipt and observed denominator. A published step without an observed completed optimizer update leaves a gap. Process completion, nominal path coverage and weight equality answer different questions.

The comparison against an optional journaled reference shows, step by step, whether the observed ordered original rows, targets and padding matched. A missing observation on either side is reported as null. The baseline compares checkpoint member digests only and reports batch observation as unavailable. Byte equality at two observed steps describes that fixture, seed, loader and update interval. It cannot establish sampler reproduction for another restart or show that future updates will agree.

Only checkpoint receipts are required by this retrospective protocol. The numeric-step member digest has an independent expected value. Comparing the remaining checkpoint member digests establishes agreement between retained inventories. Verification of the actual files requires retaining those bytes. This report does not issue a training gate result or change a physical procedure.
