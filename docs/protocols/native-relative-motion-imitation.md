# Can a state-only ACT imitate a generated bimanual tracking controller?

When the receiving arm could observe the current gripperframe displacement
error, the trained ACT tracked a moving donor more closely across 32 held-out
start groups. With paired joint angles as input, the same training recipe
averaged more error than holding still. A linear controller using the
structured error had lower average error than the learned policies under both
synthetic plant responses. These are sim-only results.

## What the benchmark teaches

The donor follows a generated joint-space sinusoid. The task is to preserve
the initial world-space vector between the two gripperframe origins. An
analytic damped least-squares controller uses the current relative displacement
error and the receiving arm's MuJoCo site Jacobian to propose increments to
its three proximal joints. Wrist and jaw angles remain fixed. A second
trajectory for each group uses the same starts and the opposite sinusoid.
Both twins always share a partition. [Relative-motion plant](../../src/kedalion/sim/relative_motion.py)

Training used 96 groups, 192 episodes and 6,144 original frames. Test groups
96–127 supplied 64 unseen trajectories of 32 updates each. The paired
representation has the current and initial angles of the donor and receiver.
The structured representation has the current receiving-arm angles, current
three-coordinate displacement error and six zero pads. Each uses twelve inputs
and the same constant environment feature. Population normalization uses original
training frames only. A constant coordinate has scale one. A chunk at an
episode boundary repeats its last target and masks the extra slots.
[Window and split implementation](../../src/kedalion/sim/relative_imitation_data.py)

For each of three seeds, the experiment kept the initial ACT and fitted three
copies of it. One used paired inputs and the correct labels. The second used
paired inputs and the opposite-direction twin's labels at the same frame.
The third used structured inputs and the correct labels. The three fits
shared 160 batches of 32 source rows sampled with replacement. They used the
native LeRobot 0.6.1 ACT loss, masked three-action targets and AdamW in a
single-threaded CPU loop. Fresh inference applied horizon zero every tick.
Every terminal checkpoint was evaluated. The explicit synthetic loop does
not exercise the Stage A dataset loader, Accelerate trainer, MPS execution
or a physical session.

## Results

Each entry lists seeds 1904, 1905 and 1906 in that order. The open-loop column
compares current joint increments on the teacher's trajectories. The remaining
columns give mean Euclidean error in the next relative position when the
policy controls the receiving arm on its own trajectories. Each mean has 2,048
observations from 32 held-out groups with two related directions per group.

| ACT condition | Open-loop joint L2 (rad) | Full response (mm) | Half response (mm) |
| --- | --- | --- | --- |
| Paired | 0.02226 / 0.02227 / 0.02249 | 23.62 / 23.92 / 24.43 | 22.89 / 22.99 / 23.19 |
| Paired, twin labels swapped | 0.02242 / 0.02234 / 0.02247 | 23.96 / 23.41 / 24.06 | 22.97 / 22.80 / 23.01 |
| Structured | 0.00741 / 0.00729 / 0.00736 | 7.02 / 6.76 / 6.76 | 15.42 / 14.33 / 14.49 |
| Untrained paired | 0.02722 / 0.02716 / 0.03928 | 78.73 / 51.70 / 156.55 | 46.30 / 33.42 / 82.70 |

The matching hold controller produced 22.47 mm under either response.
Structured affine regression produced 5.26 mm at full response and 9.62 mm
at half response. The analytic teacher produced 4.85 and 8.67 mm, respectively.
The donor advances after each current-state command, so even the teacher has
nonzero next-step error. The training recipe produced little separation
between correct and twin-swapped labels with paired-angle inputs. These results
support preserving the displacements and matched baselines in further
simulations. The physical bench would need an identified and validated way to
observe those signals.

The independent check reconstructed 46,080 training draws across 1,440 optimizer
updates. It checked the source frames, twin label assignments, all four forward
input tensors and padding against the source archive. A separate process
reloaded twelve checkpoints, reproduced 221,184 open-loop float32 predictions
exactly, and drove the same synthetic plant online. The independent score reader
checked all 49,152 next-step errors, applied increments and per-group reports.
All twelve learned or initial conditions had zero clipped proposals at both
response fractions. There was no object, contact or transfer attempt.
