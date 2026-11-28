# Run the causal relative-motion reference from a clean checkout

This CPU benchmark asks whether a receiving arm follows a moving donor closely
enough to preserve the initial vector between their two modeled gripperframe
sites. It stores every proposed and applied receiver increment, subsequent
state, and next-tick spatial error. The teacher uses the current frame’s
Jacobian. The hold control leaves the receiver stationary. This developer
benchmark compares those two controls under full and half response.

From the Kedalion repository root, use the locked local Python 3.12 environment
with its base dependencies available offline. Select a fresh output directory
whose parent already exists. A second invocation at the same name refuses.

```sh
HF_HUB_OFFLINE=1 uv run --offline --locked python -m kedalion.sim.relative_motion_benchmark generate --profile small --out relative-motion-small
HF_HUB_OFFLINE=1 uv run --offline --locked python -m kedalion.sim.relative_motion_benchmark verify --run relative-motion-small
```

Each command prints one JSON result on success. A detected integrity or replay
problem returns status 2 and prints its cause on standard error. Verification
opens the benchmark directory read-only. Successful verification reports
`independent_transitions` and the verified `report`. It issues no gate
verdict, robot session, training authorization or deployment permission.

| Profile | Original training / held-out groups | Source transitions | Held-out transitions per control | Total independently replayed |
| --- | --- | ---: | ---: | ---: |
| `small` | Group 0 / group 96 | 128 | 64 | 384 |
| `full` | Groups 0–95 / groups 96–127 | 8,192 | 2,048 | 16,384 |

For the original population, substitute `--profile full --out relative-motion-full`
in the generate command and `--run relative-motion-full` in the verify command.
Each group contributes both donor-direction twins in the same split and 32
ordered ticks. Small is a reproduction smoke test using original group IDs.
Neither profile fits a policy. The design’s learned baselines, image sensing,
contact, physical calibration and native training need their own evidence.
The [research protocol](relative-motion-study-v1.json) supplies the original
input settings. [Relative-motion experiment](relative-motion-imitation.md)

## Reading and checking the output

- `source.npz` contains the full-response teacher series, original group IDs,
  twin directions and a Boolean training split. Raw joint angles are model
  radians and spatial errors are metres. Even the hold control retains the
  teacher labels it could have applied.
- Four other NPZ files retain the actual held-out transitions for each policy
  and plant response. The JSON report gives mean, RMS, per-axis and final
  next-tick errors in millimetres, proposed-increment MAE in model radians,
  clipping counts and per-group results. Inspect the group, episode and step
  denominators alongside each metric.
- `report.json` identifies the checked-in protocol digest, model XML, complete
  vendored model asset manifest, engine, NumPy version and implementing
  source-module hashes. The synthetic right-base offset and yaw are common
  study inputs. Model compilation uses a private copy of the verified assets.
- `manifest.json` and `SHA256SUMS` cover the published payload. Generation
  publishes the finished directory exclusively. A failed generation leaves
  no final output directory. During verification, the checker reconstructs
  the numerical arrays on the current pinned implementation and compares
  every field’s shape, dtype and bytes. A separate single-arm FK and
  singular-value solver reconstructs every input, action, label, receiver
  response and task-space outcome from its original seed and scene. It also
  checks the order of both twins. Recomputing local file digests after
  deleting, reordering or altering transitions cannot satisfy these checks.

Exact replays bind the producing software and recorded host environment.
Keep the matching checkout and lock when rechecking a retained run. A
different runtime can generate its own local reports, subject to the model
and engine pins. Store research outputs outside the owner’s hardware archive.
