# What an independent retention response can distinguish

The preceding single-body study gave all four proxy cues to a marked sphere falling onto a plane. This follow-up asks whether a change of relative orientation and axial load adds evidence about **what retained a simulated article**. The result depends on the alternative explanation. Indexing separated the intended shelves from a stationary obstruction in some starting poses. An incidental obstruction attached to the rotating guide had the same accessible shape as the intended shelves and produced **identical complete instrument streams in all 108 matched cases**, including both force levels and both index directions. [Single-body counterexample](continuous-sphere-catch.md)

The table shows the aligned, unit-mass case with clearance of one eighth of a model length. Each cell is an interval for the final axial excursion in generated ruler pixels. The ruler has 16 pixels per model length. Two rounded endpoint readings give ±1 pixel of uncertainty. The loads are normalized simulation inputs. No physical load, motion limit, clearance or procedure follows from them.

| Hidden model | Hold index, moderate pull | Reverse index, moderate pull | Hold index, stronger pull | Reverse index, stronger pull |
| --- | ---: | ---: | ---: | ---: |
| Open guide | [31, 33] | [31, 33] | [95, 97] | [95, 97] |
| Indexed keeper | [1, 3] | [31, 33] | [1, 3] | [95, 97] |
| Incidental coindexed obstacle | [1, 3] | [31, 33] | [1, 3] | [95, 97] |
| Stationary obstruction | [1, 3] | [1, 3] | [1, 3] | [1, 3] |
| Axial stiction | [−1, 1] | [−1, 1] | [31, 33] | [31, 33] |

The whole census crosses five models, three initial index angles, two masses, two clearances, three index programs and three applied loads, including zero. Its 540 trials yielded 180 distinct anonymous packets. The reader received only sampled time, guide angle, applied axial input, quantized article travel and generic axial reaction. A different process joined the observations to the model descriptions afterward. The deterministic identifiers support local replay. The scorer was isolated from model labels by its input contract.

For the keeper, 16 of the 72 within-block index comparisons gave greater excursion, 16 gave less, and 40 had overlapping intervals. Its starting orientation determines whether turning moves the opening toward or away from the lugs. The open guide, stationary obstruction and stiction all gave overlap on 72/72 index comparisons. On 36 stronger-versus-moderate contrasts the open guide and stiction both gave 36 greater responses, while the stationary obstruction gave 36 overlaps. The keeper gave 24 greater and 12 overlaps. The incidental coindexed obstacle duplicated every one of the keeper’s contrasts.

Before indexing, every compared mechanism pair had identical rounded resting-height sequences on 108/108 matched cases. Even with the full later readout the keeper matched the open guide on 84/108 cases and the stationary obstruction on 60/108. These are counts over a fixed factorial design with intentional shared cases, including zero pull; they do not estimate real fixture probabilities. Force values here are ideal solver readings. No local load-cell precision, friction law or camera resolution has been measured.

## Independent readback and scope

Each trial contains 800 native steps in nondimensional units. The study retains all 432,000 states and reconstructs both angular motion and vertical optical readings independently. From the same 540 trials it scores 2,160 readout presentations with intact instruments, an unavailable clock, a missing ruler, or a missing reaction channel. Missing time or height withholds the excursion interval. Removing the reaction channel preserves the height measurement and withholds the force integral. Across those four conditions 2,160 matched comparisons are retained. A rerun of every native trajectory matched position, velocity, acceleration and generic reaction exactly on the pinned engine. The independent scalar force balance had a maximum residual of 2.00 × 10⁻⁸ normalized force units, within the model’s iterative solver tolerance after inertial scaling. [Prospective fixture, contrasts and controls](retention-response-study.json)

From the repository root, set `PARENT_REPORT` to the retained continuous-sphere study’s original `report.json` and choose a fresh local output directory. The locked base dependencies are sufficient.

```sh
uv run --offline --locked --no-sync python -m kedalion.sim.retention_response_study \
  --parent-report "$PARENT_REPORT" --out retention-response-run
```

The archive separates anonymous instrument packets, raw native states, scene definitions, public comparison schedules and labeled model provenance. Check the force/height intervals and the starting pose before interpreting a paired contrast. A rotating obstruction can mimic an intended keeper even under multiple interventions. Identifying the intended interface on the real task still requires a measured replica and dock, a registered mark, independently attributable engagement evidence and owner-frozen grading instructions. The software supplies no physical test sequence and makes no change to the grading or energizing gates. [Task 1 video grading](task1-milestones.md)
