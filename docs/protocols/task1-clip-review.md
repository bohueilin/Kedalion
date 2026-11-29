# Task 1 grading presentation review

Use this optional report to find first grades that disagree on a declared, byte-identical presentation. It operates on one block whose Task 1 rubric, launch records, grade seals and unblinding pass the existing milestone report's provenance checks. The review keeps each scheduled slot, each grader’s original cumulative vote and every unresolved media binding. It writes separate files and has no authority over Gate 3. [Task 1 rubric and milestone report](task1-milestones.md)

## Before sealing each grader’s first votes

1. Retain the exact whole MP4 files that the grader is given, including all relevant views, overlays, temporal context and audio. If the displayed segment came from a LeRobot shard, export that complete segment first. When views were shown simultaneously, export the actual synchronized composite as one file. When clips were shown sequentially, list them in presentation order. Use stable role names and document the presentation protocol in the frozen grading instructions. A trim range on a larger file is refused.
2. Make an inventory covering every order and alias in the sealed schedule, with a nonempty ordered list of views. Each relative filename is rooted at the local export directory. An example for a one-slot block follows.

```json
[
  {
    "order": 0,
    "alias": "alias-a",
    "views": [
      {"role": "overhead", "file": "slot-000/overhead.mp4"},
      {"role": "wrist", "file": "slot-000/wrist.mp4"}
    ]
  }
]
```

3. Prepare a new copy of that grader's first-grade rows and feed it to the existing seal command. Run from the candidate checkout. The block, export directory, grader pseudonym, first grades, rubric and committed freeze ID come from the grading session. Use new filenames for the output.

```sh
uv run --offline --locked --no-sync python -m kedalion.bringup.task1_clip_review bind \
  --block "$BLOCK" --grader "$GRADER" --grades "$FIRST_GRADES" --rubric "$RUBRIC" \
  --media-root "$EXPORTS" --inventory "$INVENTORY" --out "$PREPARED_GRADES"
uv run --offline --locked --no-sync python -m kedalion.bringup.eval_cli seal-grades \
  --evidence-dir "$BLOCK" --grader-id "$GRADER" --grades "$PREPARED_GRADES"
```

The prepared declaration identifies the slot, rubric digest and the role, byte length and SHA-256 of each ordered view. The existing grade seal captures it inside the original first-grade row. A historical seal without the declaration remains `legacy_unbound`. A file found next to the dataset after unblinding cannot supply that missing declaration. The presenter is responsible for completeness, correspondence with the actual slot, and the representation of timing and synchronization. The review authenticates bytes relative to the seal. It does not observe what a person watched or prove capture provenance, timing, human independence, physical outcome or interface engagement.

## After ordinary grading and unblinding

```sh
uv run --offline --locked --no-sync python -m kedalion.bringup.task1_clip_review report \
  --block "$BLOCK" --repo . --freeze-commit "$FREEZE_COMMIT" --rubric "$RUBRIC" \
  --media-root "$EXPORTS" --out "$REVIEW"
```

A renamed duplicate can share one presentation identity when the original role and ordered content digests match. Changed or unavailable content, invalid declarations, unresolved votes and completely unsealed slots stay visible in the denominator. Equivalent images with different encodings, a different role sequence or extra files yield different identities in this exact-byte analysis. The report enumerates two comparisons.

- Distinct slots scored by the same grader on the same complete declared presentation.
- Different graders on the same slot and the same complete declared presentation.

`possible_pairs` includes all scheduled pairs for each relevant grader or slot. `comparable_pairs` requires two recoverable matching presentations and two valid first votes. Each listed disagreement names the affected cumulative milestones. Reconciled grades cannot replace a missing first vote. With no sealed graders, the report lists all scheduled slots as lacking first votes.

For each grader and unique presentation the report counts the minimum number of recorded scores that any deterministic media-to-score rule would miss on those exact observations. Subtract the largest score count from the number of votes in each group, then sum across groups. The analogous binary count takes the smaller of the positive and negative vote counts for each milestone. An empty eligible set has a null count. These are in-sample disagreements with recorded human labels. A disagreement warrants reviewing the original material, grader instructions and possible additional cues. It cannot identify a physical success or assign an error to a particular grader.
