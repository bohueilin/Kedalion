# Did the A/A pilot finish before Stage A began?

Design §3.7, appendix Table 7b and the evaluation protocol put the same-checkpoint A/A pilot before the Stage A ID evaluation. Run this report **after unblinding**, on the completed EVAL_ROLLOUT bundle and the two source archives. The archives contain the assignment and the report exposes the checkpoint digest. Run from the repository root. Replace the three directory arguments with the local paths used by `eval_bundle`.

```sh
uv run --locked python -m kedalion.bringup.block_chronology \
  --bundle "$BUNDLE" \
  --aa-evidence-dir "$AA_EVIDENCE" \
  --evidence-dir "$STAGE_A_EVIDENCE"
```

The command writes JSON to standard output. It verifies the bundle manifest and trace chain, joins each supplied plan, alias assignment, seeded schedule and launcher record to the block-specific digest in `steps.jsonl`, and compares each record with the corresponding portable row. It prints the bundle manifest and experiment-spec digests for the reviewer to compare with their independently retained copies. Omit either source directory to read that block from portable rows alone. An inaccessible, swapped or changed supplied source causes exit 2. A completed diagnostic exits 0 for every reported ordering. G3 owns the post-session verdict.

## Reading the results

- `identified_as_aa_then_stage_a_blocks` checks that the two source plans name the A/A floor and Stage A ID criteria, and the latter names condition ID. Without both archives it is `null`. The portable evaluation rows name their own conditions. Portable A/A rows carry aliases and ICs but omit the condition.
- `chronology` compares the latest recorded A/A end against the earliest evaluation start. `AA_ENDED_BEFORE_STAGE` needs an end for every observed A/A slot and a strictly later first evaluation start. `TIED_AT_RECORDED_RESOLUTION` covers equal boundary timestamps. `AA_EXTENDS_INTO_OR_PAST_STAGE` means a known A/A start or end occurred after the first evaluation start. A wholly reversed order can produce that status with zero overlapping pairs. `UNKNOWN` means the available endpoints cannot establish the order. Always inspect `coverage` before extending the result to the planned pilot.
- `observed_overlapping_pairs` lists positive-duration intersections between two complete recorded intervals by zero-based slot index in each block. `unknown_interval_pairs` counts pairs missing any endpoint. Each block lists its slots with missing ends. The launcher writes its end after the driver returns. The grader's episode duration measures a different interval. Wall-clock adjustments, timestamp resolution and missing files limit inference about real motion.
- `coverage` compares each evaluation condition's IC order to its frozen schedule, counting repeated ICs. It compares each A/A alias's IC counts with the frozen `aa_schedule` when present, and reports `null` for that comparison in older specs. The operator must account for omitted or unrelated sessions and retain all intended attempts.
- `checkpoint` compares the per-slot recorded digests with the frozen checkpoint digest when both A/A aliases and at least one evaluation row are present. Supplied source records are checked against the alias assignment as well. Rechecking checkpoint file bytes, establishing who graded, and confirming clock accuracy require separate evidence. The diagnostic describes locally retained inputs and provides no arming or deployment authority.

The code was exercised with the production bundle writer and synthetic launcher records. Real A/A and Stage A evaluation remains ready for the owner, not executed.
