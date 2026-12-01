# Native CPU ACT feed smoke

This sim-only check asks whether a locally saved ACT checkpoint can produce an action chunk in a spawned policy process, pass the production feed's screening, and leave enough evidence to replay the proposal at each guarded fake-device tick.

The fixture starts from seed 20261201 with random weights and a ResNet-18 backbone initialized locally. It uses one encoder layer, one decoder layer and a 32-wide transformer. One forward pass produces 50 action positions, and the adapter returns the first 25. A 12-coordinate reference pose and unit scales define the output processor. It uses zero degrees for each arm joint and 10 percent for each gripper. The fake follower supplies its twelve coordinates and three generated 8 × 8 RGB arrays to the rollout observation packer. This fixture uses zero training examples.

The supervisor requests on ticks 0 and 12. The harness waits for each CPU reply **between** logical control periods. On ticks 1 and 13, the real feed takes the reply from the pipe and screens it. The control session ends after 14 ticks. The worker reports the devices of its loaded model parameters. The reader checks the checkpoint, saved processors, packed input layout, action names, delivery and guard records, and the overlap on tick 13. Camera publication, sidecar operations and child inference use the shared host monotonic clock. The guard deadline monitor uses logical control periods. The between-tick waits exclude this run from 30 Hz deadline and native turnaround qualification.

## Observed result

On the locked CPU environment, LeRobot 0.6.1, PyTorch 2.11.0 and torchvision 0.26.0 produced two accepted 25-action chunks. The archive verifies all 14 recorded ticks, including the initial no-action tick and the two-source blend at tick 13. The worker reported CPU parameters. Both inference intervals fell between their source observation read and the supervisor's receipt of the reply. The archived fixture weights have SHA-256 `d406737031c027fb493dd0a3e1979181157afd985d84573b4a6fd925f2a0ec71`. The retained run receipt has SHA-256 `e62852fc0099ac6a4a4d4697739ca7b5781a8c6aa1226c0aa552969df87be7d7`.

## Reproduction

From the repository root, use the local CPU LeRobot environment with the locked dependencies and a fresh output directory.

```sh
OUTPUT=../native-feed-capture
HF_HUB_OFFLINE=1 HF_DATASETS_OFFLINE=1 python -m kedalion.sim.native_feed_smoke --out "$OUTPUT"
python -m kedalion.sim.native_feed_smoke --verify "$OUTPUT"
```

The output contains the fixture checkpoint, guard sidecar, chunk archive and a receipt with SHA-256 digests. Verification can run in the core environment after the native run. The command reads local artifacts. The output directory is reserved on entry so an interrupted run retains its partial evidence.
