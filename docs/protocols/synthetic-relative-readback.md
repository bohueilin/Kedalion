# Audit a native synthetic relative-motion edition

The [exporter](synthetic-relative-dataset.md) serializes a bounded subset of a generated model study. This independent Arrow reader compares the persisted native training and held-out partitions against the original teacher archive in model units. It opens the supplied local edition and original inputs read-only.

```sh
HF_HUB_OFFLINE=1 python -m kedalion.bringup.synthetic_relative_readback \
  --plan design.json --plan-sha256 "$PLAN_SHA256" --source-dir source-v2 \
  --protocol protocol.json --model-xml so101.xml --edition vector-edition \
  --receipt-sha256 "$EXPORT_RECEIPT_SHA256"
```

Keep the plan and export receipt digests independently of the inputs being checked. The plan pins the original NPZ, source receipt, study protocol and XML. The edition receipt pins each native data and metadata shard. The reader opens the Parquet directly and verifies native episode boundaries, partition-local row and frame IDs, the synthetic FPS clock, original group, direction, episode and frame pointers, and the split's statistics count. It checks that each recorded donor target comes from the adjacent archived donor state, and each receiving-arm applied target agrees with the full-response state at that next recorded anchor. The final archived frame supplies the endpoint for the last exported command.

The reader derives the six named model hinge ranges from the original XML. For each of the three stored vectors it independently computes all twelve expected values and compares the exact binary32 encoding. It also converts the persisted native degrees and jaw percentages back to model radians and reports the largest absolute round-trip difference for every motor and column. That difference describes serialization precision. It is independent of any physical tracking tolerance.

The report breaks out clipped source frames and native rows whose proposed and applied targets differ after float32 conversion. An unexcited coordinate or a cohort with no clipped rows cannot discriminate the two target definitions by observing those rows alone. A generated clamp fixture and a deliberately edited Parquet target exercise the distinction. This report is a simulation data integrity check and supplies no physical enrollment or rollout result.
