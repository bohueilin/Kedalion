# Task 1 milestone reporting

For the portafilter replica, Table 7d defines four cumulative video milestones. The grader records grasp, accepted handover, seating within ±15° of the mark, and rotation past the mark. Each completed stage requires every earlier stage. Design §3.7 and the Task 1 success definition require all four within the time limit for binary success. A video can show partial progress even when the episode ends in a fault or timeout. Stage counts are reported separately from the primary binary result.

## Before the first A/A rollout

From the repository root, select a fresh rubric path under the local evidence archive and save the template. `SPEC_DRAFT` is the owner's complete ExperimentSpec draft. `FROZEN` is the new repository-relative path in the A/A and Stage A plans, under `experiments/`.

```sh
RUBRIC="$ARCHIVE/task1-video-rubric.json"
test ! -e "$RUBRIC" && uv run --offline --locked python -m kedalion.bringup.task1_milestones template > "$RUBRIC"
```

Edit `grading_instructions` to describe the video cues and how graders locate the mark, identify the completed handover and apply the spec's timeout. Retain the four stage names and the seated-angle criterion. Preserve the file verbatim after freezing. The following commands copy the SHA-256 of its **raw bytes** into the draft, freeze a new spec, and record its local Git witness. These commands write files. Run them only on a new experiment's draft, before data collection.

```sh
/usr/bin/python3 - "$RUBRIC" "$SPEC_DRAFT" <<'PY'
import hashlib, json, pathlib, sys
rubric, draft = map(pathlib.Path, sys.argv[1:])
spec = json.loads(draft.read_bytes())
spec["rubric_sha256"] = hashlib.sha256(rubric.read_bytes()).hexdigest()
draft.write_text(json.dumps(spec, indent=2) + "\n")
PY
uv run --offline --locked kedalion prereg freeze "$SPEC_DRAFT" "$FROZEN"
git add -- "$FROZEN"
git commit --only -m "Freeze Task 1 evaluation spec and rubric reference" -- "$FROZEN"
git rev-parse HEAD
shasum -a 256 "$FROZEN"
```

Retain the full commit id in the local study log as `FREEZE_COMMIT`. Use the last command's file digest for `experiment_spec_sha256` in each launch plan. The freeze command also prints the semantic digest, which excludes the frozen file's final newline. Complete the schedule and authorization steps in the evaluation protocol. No grade labels or outcomes form part of the rubric template. [Evaluation protocol](evaluation.md)

## First grades and adjudication

Before opening the assignments, each grader reviews all scheduled clips independently. Add the following field to each standard grader row in their own local JSONL file. This example means both grasp and handover were observed.

```json
{"grasp": true, "handover_accepted": true, "seated": false, "rotated_past_mark": false}
```

Put that object under **`task1_milestones`** alongside `order`, `alias`, `success`, `intervened`, `fault`, `timed_out`, `duration_s` and `grader`. Use four literal JSON booleans. An all-false tuple records an observed zero. Leave the field absent when the stages could not be scored. Keep each grader's label consistent with their seal. For each grader, set `BLOCK`, `GRADER_ID` and `FIRST_GRADES` to the correct local values and run:

```sh
uv run --offline --locked python -m kedalion.bringup.eval_cli seal-grades \
  --evidence-dir "$BLOCK" --grader-id "$GRADER_ID" --grades "$FIRST_GRADES"
```

The adjudicator selects a complete first grade per slot or leaves the milestones unresolved. Write the resulting standard grades to `RECONCILED`. Copy all four outcomes, the duration and the whole milestone tuple together. Name the chosen grader when recording a selection. Summarize through the normal launcher after adjudication. This binds the reconciled file's raw bytes and the first-grade seals before opening the assignments.

```sh
uv run --offline --locked python -m kedalion.bringup.eval_cli summarize \
  --evidence-dir "$BLOCK" --grades "$RECONCILED" --run-id "$RUN_ID"
```

## Report one completed block

Run this on each original A/A or evaluation launcher directory with its own captured slot records. Keep each report under a fresh name in the local archive. Portable grading-only subdirectories omit the launcher records needed to check chronology.

```sh
uv run --offline --locked python -m kedalion.bringup.task1_milestones report \
  --repo . --freeze-commit "$FREEZE_COMMIT" --rubric "$RUBRIC" \
  --evidence-dir "$BLOCK" --grades "$RECONCILED"
```

For every alias in the block's condition, the report gives each grader's numerator at each stage, the number of valid four-stage grades, the number scheduled, and the same fields for adjudication. A numerator of zero with a positive graded denominator is an observed result. Null with zero graded means unavailable. Each slot also reports its cumulative score from 0 through 4, or the reason the score is unavailable. Check `PARTIAL`, `UNAVAILABLE`, `solo_fallback` and the slot reasons before interpreting counts. Missing stage scores in older binary grades remain missing. A final tuple gains credit only when the reconciled bytes were bound at unblinding and its full grade matches a first seal. A named grader must support that exact grade. The software assigns no majority or tie-breaking rule. Human independence and visibility of the assignments require separate evidence. [Grader agreement](grader-agreement.md)

The report checks the local Git witness, spec declaration and earliest launcher timestamp **for the supplied block**. A later Stage A report alone cannot establish that the rubric was fixed before A/A. Compare both blocks against the same prospective witness. The clocks and Git identity are local and owner-controlled. The report preserves its source digests and indicates whether the A/A extent was itself preregistered. Older prose-only rubrics have no machine-readable milestone contract here. Their existing binary evaluation remains available.
