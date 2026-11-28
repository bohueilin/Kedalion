# Synthetic ACT optimizer update journal

**Question.** Which original generated frames reached ACT in each observed CPU optimizer update, and which updates finished? One journal describes one single-process run over one complete original Parquet shard. A resumed trainer starts a new journal with its own process identity, absolute first step and parent checkpoint digest.

## Inputs held by the reviewer

Preserve the trainer invocation or attempt receipt, selected-view receipt, original shard and process-segment context. Record their SHA-256 digests independently of the journal. The selected original episode IDs, batch size, ACT chunk size and step interval in the context come from the known fixture or invocation. A step interval runs from `start_step + 1` through `end_step`, inclusive. At a restart, verify the parent checkpoint and the step from which it resumes. V1 supports a single original shard containing the complete selected episodes. When external episode lengths are available, include them as `episode_lengths`, keyed by the episode ID as a decimal string, to check the final frame boundary.

In an offline CPU environment with the locked PyArrow distribution, run the read-only command below. The independent context pin covers the exact bytes of that file, including its framing. The per-shard check covers the same bytes that PyArrow decodes. Omitting the original shard produces an explicit incomplete report. The in-process API `audit_journal(journal, context, source_rows)` labels rows supplied by its caller separately from a pinned Parquet read.

```sh
python -m kedalion.bringup.update_journal \
  --journal journal.jsonl --context context.json \
  --context-sha256 "$CONTEXT_SHA256" --original-parquet original.parquet
```

## Journal framing

Each record is one strict JSON object followed by LF. The first record must match the independently held context. The context contains `kind: start`, `schema_id: kedalion.optimizer-journal.v1`, `scope: SIMULATION_ONLY`, `attempt_sha256`, `selected_view_sha256`, `original_parquet_sha256`, `process_id`, `start_step`, `end_step`, `selected_episodes`, `batch_size`, `chunk_size` and `parent_checkpoint_sha256`. The parent is null for an initial run. A process segment has one ordered record for each observed update with `kind: update`, its absolute `step` and its `witness`. An observer that detaches leaves any subsequent steps uncovered. A partial append after the last LF marks the report incomplete.

The witness preserves the original episode, local frame, global index, raw state, raw target chunk and target padding for every sampled row. Samples may repeat. It includes the preprocessor tensor receipts and the ordered events in the table. The program compares the receipts and forward-visible IDs and checks the standard int64 ID and boolean pad-mask bytes. A wrapper's observed object identity links the preprocessor return to the actual forward. Processing or normalization of motion tensors remains a separate numerical check.

| Stage | Required observation |
| --- | --- |
| Preprocess | The batch returns with its ordered raw rows and processed tensor receipts. |
| Forward | The trainer enters its update, ACT receives the observed processed object, then ACT returns. |
| Optimizer | Accelerate enters, the underlying AdamW enters and returns, Accelerate returns and reports its skip flag, then the trainer update returns. |
| Process | A final `kind: finish` record carries the terminal `step` and actual integer `trainer_exit`. |

## Reading the result

The independent reconstruction resolves each anchor by original episode and local frame and checks its global index and raw state. It reconstructs each target by increasing the local frame within that episode, repeating the final action and marking every out-of-episode target as padded. Only a full update with the nested AdamW return and a false skip flag adds to the completed count. A valid event prefix remains visible as interrupted. A reported skip without an inner optimizer return contributes to a separate skipped count.

The report includes requested, observed, completed, skipped and source-verified update counts, missing step ranges, process result, original IDs, target IDs and pad masks. Every requested step must complete, the original source must be present, and the terminal receipt must report a successful return at the end of the interval for `COMPLETE`. A gap, early or nonzero exit, absent source, missing terminal receipt, or truncated final record yields `INCOMPLETE`. Both incomplete coverage and contradictory evidence return exit code 2. Incomplete coverage emits a JSON report on standard output. Contradictory evidence prints a refusal on standard error.

The report describes the supplied observer and its recorded process segment. An independent receipt for the output checkpoint, processor settings and numerical comparison is still needed to associate those observations with saved weights. Copied or fabricated local records cannot establish an independent process identity, and a planned step count cannot establish an actual optimizer return. The physical commissioning and deployment gates are separate.
