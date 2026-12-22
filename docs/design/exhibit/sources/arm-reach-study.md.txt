# Arm reach study

**Sim-only.** The question is whether two five-joint followers can both hold a handled portafilter replica at once and then complete a six-step handover in the model: carry, come in, close, transfer, release, back out. This page is a public summary. The study's programs, raw records and reviews stay outside the repository and are bound here by digest.

## Fixed before running

Use the dual SO-101 model pinned at repository commit `02a2de7` and MuJoCo 3.17.0. The left base is the world origin. The right base is at (0, −0.4, 0) m with zero yaw, an assumed 400 mm spacing. Use the modeled cage thresholds unchanged. The replica's handle end is fixed at 135 mm.

Enroll 16 cases: eight grip arrangements (two handle sides, grip offsets of 90 mm and 115 mm, grip depths of 0 mm and 10 mm), each with either arm as donor. The donor holds the basket and the receiver holds the handle. A case is eligible only if each required jaw contact lies inside the registered band of −0.10 to +0.02 mm and each hold meets the 20° squeeze rule.

For each eligible case, draw 200 solver starts and keep poses in which both hands hold the replica with no forbidden contact and no cage stop. Select up to 10 per case and attempt one joint-space route for each. A second program then replays up to two complete candidates per case. It must bound the clearance between successive recorded positions within each phase and check continuity at each transition. The owner recorded three predictions before the search.

## Results

8 of 16 cases passed the grip check, all at the jaw tips. Across those eight cases, 1,600 solver starts yielded 444 shared poses after removing duplicates within each case. Each case had at least one. Of 80 route attempts, four produced complete six-step candidates. The second program replayed three under the per-case limit and confirmed none.

The 8 excluded cases are the 10 mm grip depths. The four complete candidates came from two cases, both at the 115 mm offset. The fourth candidate was the third in its case, outside the per-case limit, and was never replayed.

Of the 444 poses, 243 were in the cage's SLOW band, which the cage rule permits. 257 had an arm joint within 0.01° of its limit, and 156 of those were exactly on it.

Of the 76 incomplete attempts, 75 stopped in a straight-line approach or exit phase and one in a free approach. 70 of the 75 were recorded as tracking stops. 5 of 80 attempts reached free motion.

## Limits

The replay check could not confirm the required jaw closing on its fixed sample grid. Zero confirmations leave route feasibility open. The three replays showed no forbidden collision at recorded positions. Clearance between positions remained unresolved. No grasp stability, force or load transfer was tested.

Two reviews examined the unresolved intervals. The three replays left 249 separation intervals unresolved, all inside a jaw closing or opening: 247 limited by the camera mount and moving jaw of one hand, and two by the wrist and moving jaw. Six approach tracking intervals on one route were also unresolved.

In the model, the camera mount and the moving jaw are at least 0.2 mm apart along the jaw hinge axis at every jaw angle. The second program grouped the shapes of two bodies, combined the smallest gap in the group with the largest travel in the group, and could not add positions between the recorded ones. On the long closing segment, the registered eight halvings give a smallest step of 0.3711°. At the edge ending 1° above the closed angle, the grouped bound needed a step of about 0.27° or less.

The clearance score rounded to 0.2 mm on 443 of 444 poses, so it barely separated them. The study had no known-good six-step route that the second program was required to confirm first.

These are fixed counts from one construction procedure. They are not success rates.

## Next

A verification-only study on the same three recorded routes is drafted, under revision and not approved. A one-time clearance proof would apply only to pairs whose relative motion permits it. The checker would have to confirm a known-good six-step motion and decline planted failures before any route is opened.

Study inventory SHA-256: `395cb1ebfeb7931750e44f37c2ed36826fb77021872b492451d6035d266d9bca`. Study report SHA-256: `1b94754d9f49169f794bea54aff7e96faa020840ad92334578ed3e32a4cde071`. First review SHA-256: `555ecb324a3e34c2a97ec5b69fa65296bf94722656d95a26a06c9a4141b17e12`. Second review SHA-256: `af90804048acadfcbe1209108aa0f4da9e124abfd72230b4064b574aa973afcb`.
