# Recording a generated CPU optimizer run

`record_cpu_training(path, context, train)` in `kedalion.lerobot_adapters.native_update_recorder` wraps one trainer invocation. Use a dedicated Python process, a new journal file, an independently retained segment context and the original generated Parquet. The recorder installs observation hooks for LeRobot 0.6.1, ACT, the data pipeline, Accelerate and PyTorch AdamW, and restores each hook on exit. The default Stage A training command is separate.

The absolute update number is checked against the native metric tracker's step at update entry. The recorder checks that ACT sees the same processed batch object and tensor bytes, that the optimizer instance belongs to this update, and that the actual accelerator is a single CPU process with a zero-worker loader. It retains ordered original row IDs, unnormalized state and action chunks, padding, processed tensor digests, the scalar forward loss and each nested return. The independently pinned original data reconciles those records. [Journal and verifier](synthetic-optimizer-journal.md)

A clean return appends the observed final step and trainer result. During exception unwinding the current event prefix is flushed and the original exception propagates. Each recorded line is flushed to the file and synced. Abrupt termination can lose an in-flight update. Missing coverage stays explicit in the verifier. Give each restart a new file and pin the exact numeric parent checkpoint and selection before entering the trainer.

## Native control

Two updates on the retained generated three-camera fixture produced the same two model-file digests as a fresh uninstrumented run. The original episode was 1 and the batch size was two. The ordered source global indices were 7 and 17, then 16 and 15. Forward losses were 1.2694932222366333 and 1.3344203233718872. The earlier, separately captured control reproduced both losses and ordered batches. A deliberately interrupted process reached the first numeric save with observed coverage 1/2. A new process reproduced step 2 from that checkpoint with coverage 1/1 for its own interval.

This is a generated CPU control with two optimizer updates, no loader workers, VAE off and dropout zero. Hashing model inputs adds overhead. Runtime with physical recordings, MPS, multiple workers and the Stage A configuration remains unmeasured. [Training reproducibility](native-training-reproducibility.md)
