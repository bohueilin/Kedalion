# Export native datasets from generated relative motion

This adapter turns a preselected set of whole twin groups from the generated relative-motion teacher into two local, vector-only LeRobot v3 datasets. It preserves the source split. Each partition has its own dataset root, local row indices and native statistics. The common simulation session, source archive, preregistered group list and preserved source indices identify related rows across the two roots.

Use the locked CPU dataset environment. The export plan pins the generated source receipt, NPZ, original study protocol and exact SO-101 MJCF XML. The source receipt records the generating NumPy and MuJoCo versions and array digests. Both the native writer and dataset reader operate on local files.

```sh
HF_HUB_OFFLINE=1 python -m kedalion.lerobot_adapters.synthetic_relative_dataset \
  --plan design.json --plan-sha256 "$PLAN_SHA256" --source-dir source-v2 \
  --protocol protocol.json --model-xml so101.xml --out vector-edition
```

Each observation uses current absolute donor and receiver angles. The left donor follows the original scripted trajectory. Its target is its realized position at the next archived frame. On the right, the teacher proposes an increment, the model's named joint range clips the absolute target, and the full-response plant applies the resulting increment. The `action` feature records that absolute applied target. `simulation.proposed_action` separately records the absolute proposed target. The final source donor position provides an endpoint; the archive lacks its next donor observation. A 32-frame source episode therefore supplies 31 labeled native transitions.

The coordinate order is left then right. Each arm has shoulder_pan, shoulder_lift, elbow_flex, wrist_flex, wrist_roll and gripper. The first five entries use model degrees. The jaw uses 0–100 percent across the XML hinge interval. Both wrists and the jaw remain at the exact model range midpoint from the upstream simulation. The two gripper entries consequently read 50 percent. These are model-space conventions specific to this study. Physical motor signs, offsets and jaw calibration require different evidence.

Every frame carries original source episode, original frame, group and signed direction. The export receipt records both partition-local episode indices and half-open global row ranges, each source endpoint, its group seed, all native member digests and the model hinge ranges. Native timestamps use the plan's serialization frame rate. The source dynamics use integer simulation ticks.

The source decision for this pilot selects train groups 0 and 1 and held-out group 96. Both directions stay together. This yields four training episodes with 124 rows, and two held-out episodes with 62 rows. The receipt and generated examples belong to simulation analysis only; the physical enrollment and Gate 1 ledger are separate.
