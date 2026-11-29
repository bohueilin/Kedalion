# Which independent cues can distinguish custody, seating and a rotation?

A pair of jaw-contact observations and a side-view displacement measurement can show that a simulated receiver slowed a sphere’s fall. In this experiment one such sphere still fell **1.166 m in half a second**. A second experiment found that an article resting on the intended seat and one resting on a separate support at the same height could produce identical overhead and side views throughout a movie. A measurement keyed to the intended contact interface distinguished these cases. These experiments isolate what each cue contributes to the four-stage Task 1 video rubric. The two articles have separate histories. [Milestone definitions and grading authority](task1-milestones.md)

| Subject and observed cue | Result with complete instruments | Denominator |
| --- | ---: | --- |
| Sphere with opposing donor pads and less descent than a free body | 384 witnessed | 480 native traces |
| Receiver with opposing load after donor release and less descent than the matched free trace | 84 witnessed, 300 with no witness | 384 traces with the same pre-withdrawal history. The 96 receiver-from-start traces were ineligible. |
| Dock article with target reaction, compatible image height and an in-sector mark | 512 witnessed | 1,536 complete-instrument movie presentations across three supports, four histories, four clocks and 32 camera layouts |
| Sampled negative-to-positive bracket while the target contact cue was present | 96 witnessed, 672 with no witness, 768 with unavailable timing | The same 1,536 presentations |
| Complete Task 1 trial on one subject | 0 observed trials | Neither proxy contains an independently observed four-stage Task 1 episode. |

## How the source measurements work

The sphere experiment reuses all 480 original 200-step native traces from the fixed-jaw orientation survey. Each of the 96 matched conditions retains all five withdrawal branches. A vertical line sensor rounds sphere-center position to an integer at four pixels per model sphere diameter. Its search line is unbounded. Each difference between two rounded readings carries one pixel of uncertainty. The independent pad channels integrate modeled reaction over time. Each native pad reading concerns the contact solve for the step that ends at the tagged sphere position. This analysis retains 2,016 presentations including dropout, unknown times and 96 artificial borrowed-force cases. Borrowing a legitimate receiver's pad readings for the falling no-support twin produced zero withdrawal witnesses in those 96 cases. The motion comparison needs a matched simulated counterfactual and cannot be applied directly to an ordinary bench video. [Original selected layouts and interventions](paired-jaw-orientation-survey.md)

Within the receiver-only branch, the complete instruments witnessed 24/24 disjoint native-friction cases and 12/24 disjoint zero-setting cases. They also witnessed 24/24 for each friction setting in the intersecting fixtures. Those geometries remain a separate control. The largest witnessed fall was in a disjoint zero-setting fixture with a 150 g sphere. Its pads produced an upward impulse of 0.02193 N·s; the vertical displacement was 1.16613 m after donor removal. The least reduction in descent among the 84 witnessed traces was 0.07244 m. Neither quantity defines accepted custody.

The second subject is a vertical-slide cylinder in a native gravity/contact simulation. A marked collar follows a separately prescribed angular history. The side image gives article-bottom height relative to a visible datum. Its equal-height interval can contain both a target contact and an unrelated support. A keyed ideal load channel gives the normal reaction on the designated plane. The experiment has 7,680 presentations over five instrument conditions, from just three native support histories. Among the 512 complete-instrument three-support movie sets, every overhead movie matched across all three worlds and both views matched for all 512 same-height seat/stand pairs. Mislabeling the general switch as target-specific produced 512 false seating witnesses on the stand and 96 false target-contact rotation brackets. Accurately labeling that switch as general produced zero such witnesses.

Across 32 layouts the stationary and hidden-excursion histories produced identical complete endpoint packets. All 32 full-rate complete-instrument excursion histories on the target had a visible signed bracket, compared with 0/32 using endpoints alone. Absolute time, strictly increasing order, visible mark orientation and observation coverage matter. The bracket describes sampled positions. Continuous motion, locking torque, absence of a hidden event and a physical seat are separate questions. [Preceding image-only experiment](docking-angle-observability.md)

## Reproduce from the retained local inputs

From the repository root, with locked base dependencies installed, set `JAW_ARCHIVE` to the original orientation survey’s `first` directory and choose a fresh output directory. The runner checks the parent report digest and each of its 480 member digests. No optional training libraries enter scoring.

```sh
uv run --offline --locked --no-sync python -m kedalion.sim.custody_seating_study \
  --source "$JAW_ARCHIVE" --out custody-seating-run
```

The output contains model inputs, raw named contact readings, 101 content-addressed PNGs, per-subject observation indices, per-presentation raw and cumulative cues, and sealed member digests. A missing cue remains unavailable; independent evidence on a different subject cannot complete a prefix. Counts over repeated layouts, clocks and control conditions describe presentations rather than independent physical events. The archived independent reader checks all 96,000 original native steps, compares pixel geometry to the camera model, rebuilds the three docking scenes with reversed geometry order, checks normal reaction against the slide constraint, and reconstructs every cue. [Prospective model and observation rules](custody-seating-study.json)

The owner still needs to define observable accepted custody, identify the relevant surfaces on the actual article and fixture, and specify how a grader distinguishes mechanical engagement from incidental contact. The software supplies no physical force, retention, depth or timing threshold. The ordinary grading path and physical handoff retain their existing requirements.
