# Comparing affine controllers on the generated relative-motion task

Use the local reference archive from the [reference benchmark](relative-motion-benchmark.md). The commands below run on macOS from the candidate root with the locked base environment installed. Use an empty parent folder for new runs. Keep the reference's seal with the original experiment. A later replay should use the saved value.

```sh
REFERENCE="$PWD/relative-motion-full"
COMPARISON="$PWD/relative-motion-affine-full"
uv run --offline --locked --no-sync python -m kedalion.sim.relative_motion_benchmark generate --profile full --out "$REFERENCE"
SOURCE_SHA=$(shasum -a 256 "$REFERENCE/SHA256SUMS" | awk '{print $1}')
uv run --offline --locked --no-sync python -m kedalion.sim.relative_motion_affine compare --source "$REFERENCE" --source-sha256 "$SOURCE_SHA" --out "$COMPARISON"
uv run --offline --locked --no-sync python -m kedalion.sim.relative_motion_affine verify --source "$REFERENCE" --source-sha256 "$SOURCE_SHA" --run "$COMPARISON"
```

Choose `--profile small` in the reference command for a smoke test. The affine tool inherits the parent profile. It refuses overlapping directories and existing output. A successful verifier prints the independent fit count, parent and affine transition counts, and the report. A refusal exits 2 with the reason on stderr. Both fitting and feedback execute locally with NumPy and the model engine in the base lock.

| Profile | Training groups and teacher frames | Held-out groups and frames per condition | Affine transitions replayed |
| --- | --- | --- | ---: |
| Small | 0, 64 frames | 96, 64 frames | 640 |
| Full | 0–95, 6,144 frames | 96–127, 2,048 frames | 20,480 |

Each group contains two opposing donor motions, each 32 ticks long. The intercept and 12 state columns predict three receiver increments measured in model radians. The receiver model sees current and initial receiver angles. The paired model also sees both donor angles. The structured model sees the current receiver and the change in donor-minus-receiver gripperframe displacement from the initial separation, expressed in model-world metres. Zero padding preserves the original feature width. All three least-squares fits use the training groups' bounded teacher labels. Held-out teacher-state increment errors are reported separately in radians.

Feedback starts the twin pair from its original held-out seed for each condition. Each policy sees its own evolving state. The receiver executes either the full or half bounded increment. The swapped-donor control exchanges current donor angles between twins. The reversed-teacher control negates the task-space correction. The report includes the next-tick XYZ error in millimetres, final error, per-axis errors, clipped-step count, per-group means and denominators. Teacher and hold controls live in the parent archive.

The comparison contains the source identity, three coefficient arrays and ten complete trajectory archives. The verifier checks the original parent, recomputes every candidate array byte for byte, independently fits the controls by SVD, and reconstructs every predicted and applied increment, subsequent state and relative displacement using one arm model. Small checks the implementation on one training group. The full comparison measures the effect of access to synthetic state and structured geometry for contact-free motion of three proximal model joints. The study provides no observation of camera noise, actuator response, grasping or supervised bench performance. Source digest equality records local reproducibility. It cannot establish authorship or grant permission for a hardware run.
