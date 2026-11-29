# Learning to identify an intended keeper from fixture responses

An active-response classifier identified 8 of 12 intended keeper cases on held-out geometries. The same classifier also labeled 8 of 12 previously unseen incidental obstacles as intended keepers. Each false positive had **exactly the same nine instrument streams** as a correct positive. This experiment quantifies what the original simulated measurements can support when the next fixture admits a different explanation for the same observations. [Mechanical response experiment](retention-response.md)

## Results with the incidental obstacle withheld from training

Each test case contains all nine index/load programs from one simulated mechanism, mass, clearance and starting orientation. Each of six folds holds out one initial angle and clearance, both masses and all five mechanisms. Training uses the other five geometries. The original input equivalences were already known when the learner was preregistered. These are out-of-fold results on a previously published simulation census. [Frozen classifier design](retention-learning-study.json)

| Decision rule | Known mechanisms, accepted / total | Known errors / accepted | Including unseen obstacle, accepted / total | All errors / accepted | Intended keepers accepted, correct / accepted |
| --- | ---: | ---: | ---: | ---: | ---: |
| Always predict the training majority, OTHER | 48/48 | 12/48 | 60/60 | 12/60 | 0/12 |
| Nearest neighbor using active travel and generic reaction | 48/48 | 4/48 | 60/60 | 12/60 | 8/12 |
| Abstain when the nearest positive and negative are tied | 32/48 | 0/32 | 40/60 | 8/40 | 8/8 |
| Accept an exact nine-packet match only if all its training labels agree | 20/48 | 0/20 | 20/60 | 0/20 | 0 accepted |

For the strict nearest-distance rule, the 40 accepted cases consisted of 8 keepers, 8 incidental coindexed obstacles, 12 stationary obstructions, 12 stiction cases and zero open guides. All eight accepted incidental obstacles were incorrectly labeled intended. When the training folds **included** the nuisance from other geometries, this rule accepted 24/60 with zero errors. Those 24 were stationary obstructions and stiction cases; its keeper coverage fell to 0/12. The passive height-only learner tied on all 60 cases. Its strict rule abstained on every case and its selective error is unavailable. Aggregate accuracy or accuracy among accepted cases alone conceals which positive decisions remain possible.

The complete preregistered confidence sweep preserves tied scores. With the active model and the nuisance omitted from training, the highest margin admitted 24/60 with zero errors and zero keepers. The next score admitted two more cases, one correctly identified keeper and its incorrectly identified obstacle twin. The study selected no operating cutoff.

## A limit for any deterministic learner using these inputs

Within each held-out geometry, a deterministic full-coverage classifier must return the same label for every case with the same nine original input packets. A group with `p` intended and `n` other cases therefore causes at least `min(p, n)` errors. Summing over the groups gives **at least 12 errors in 60 cases**, or at most 80% forced accuracy in this fixed inventory. The always-OTHER baseline reaches that accuracy. Omitting the unseen nuisance reduces the bound to 4 errors in 48, all on the 45° initial geometries.

All 12 keepers share a complete input signature with at least one negative. An offline oracle with the entire test inventory and its labels could accept only pure-signature groups to achieve zero error; that covers at most 32/60 cases and zero keepers. Such an oracle requires held-out labels unavailable to an operational evaluator. Thirty-two test cases had full packet signatures that also occurred in other, genuinely distinct training geometries in the nuisance-withheld regime. Exact source-case and geometry leakage were refused; independently simulated cases that produced the same observations stayed in the denominator.

## Reproduction and decision scope

The blind extractor reads the public program schedule and anonymous sensor files. Case IDs and true mechanism, mass and clearance never enter the feature vectors. The study separately fits 48 combinations of exposure, geometry fold and representation, retaining train-only moments, tied neighbor identities, margins, complete packet signatures and 480 out-of-fold predictions. Measurements cover passive height, passive height plus generic reaction, active travel, and active travel plus generic reaction. The archive records per-mechanism coverage at every fixed rule and every point of the risk–coverage sweep. Source digests bind the original experimental history. An independent refit reconstructed the features and confirmed the full roster, decisions, abstentions and equivalence groups.

From the repository root with the locked base environment installed, point `RETENTION_ARCHIVE` at the original retention-response run and choose a fresh destination.

```sh
uv run --offline --locked --no-sync python -m kedalion.sim.retention_learning_study generate \
  --source "$RETENTION_ARCHIVE" --out retention-learning-run
```

The binary label denotes the assigned origin of a surface in a normalized model. A real claim of intended engagement requires independent evidence that identifies the actual mating interface and links it to the observed episode, together with the owner’s grading rules and measurement uncertainty. Learning from these same indistinguishable streams cannot supply that evidence. The software adds no physical threshold, training policy or release authority.
