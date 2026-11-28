# Does the structured input still need the correct training labels?

The structured ACT's performance depended on matching the receiving-arm
command to the right donor trajectory. Giving the same model the opposite
twin's command at the same frame increased full-response mean tracking error
from about 7 mm to 119–134 mm across three seeds. The initial models using the
same structured inputs averaged 36–101 mm. This post-hoc sim-only comparison
uses the same held-out groups as the original experiment. [Primary study](native-relative-motion-imitation.md)

Each group contains two trajectories with the same initial joint positions
and opposite donor motion. Three fitted conditions started from the archived
primary weights for seeds 1904, 1905 and 1906. The label-swap control retains
every structured observation, its normalization, batch position, horizon
padding and time index. Its action labels come from the opposite-direction
training episode in that group. The second control runs the same initial
weights on structured observations without optimizer updates. Retraining
the three original correctly labeled models reproduced their named tensor
digests and open-loop predictions exactly.

| Structured ACT condition | Full response, seeds 1904 / 1905 / 1906 (mm) | Half response, same seeds (mm) |
| --- | --- | --- |
| Aligned labels | 7.02 / 6.76 / 6.76 | 15.42 / 14.33 / 14.49 |
| Twin labels swapped | 119.16 / 126.42 / 134.16 | 62.97 / 67.16 / 70.41 |
| Untrained initialization | 45.40 / 36.25 / 100.91 | 31.85 / 26.22 / 64.80 |

Each mean includes 2,048 next-step observations from 32 original twin groups.
For each seed, response and control, the control's group-mean error exceeded
that of aligned training in all 32 groups. The comparison matched original
group IDs before subtracting errors and retains every signed difference.
Seeds, response conditions and the two twins reuse information. The table
describes this fixed cohort. [Group comparison](../../src/kedalion/sim/imitation_group_contrast.py)

An independent reader checked the observation and label digests of all
960 optimizer returns in the six trained runs and the source membership of
their 30,720 sampled rows. It rescored 53,568 valid open-loop forecast rows
and 36,864 closed-loop updates. A fresh process exactly reproduced 165,888
open-loop prediction floats across the nine retained checkpoints, including
the three positive replays. The comparison was specified after the primary
results were known. Cameras, forces and contact remain unmeasured.
