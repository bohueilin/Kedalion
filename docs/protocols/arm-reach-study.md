# Arm reach study

**Sim-only.** The question is whether two five-joint followers can both hold a handled portafilter replica at once and then complete a six-step handover in the model: carry, come in, close, transfer, release, back out. This page is a public summary. The study's programs, raw records and review stay outside the repository and are bound here by digest.

## Fixed before running

Use the pinned dual SO-101 model and MuJoCo 3.17.0. The left base is the world origin. The right base is at (0, −0.4, 0) m with zero yaw. Use the modeled cage thresholds unchanged.

Enroll 16 arrangements: two handle sides, two grip offsets (90 mm and 115 mm), two grip depths (0 mm and 10 mm) and either arm as donor. An arrangement is eligible only if both jaws touch the handle within a registered contact band and squeeze within 20° of opposite.

For each eligible arrangement, draw 200 solver starts and keep poses in which both hands hold the replica and no modeled part overlaps. Rank them, select 10, and attempt one joint-space route for each. A second program then replays up to two complete candidates per arrangement and must bound the clearance between every pair of recorded positions. The owner recorded three predictions before the search.

## Results

8 of 16 arrangements passed the grip check. All 8 had a pose in which both arms hold the replica at once: 444 distinct poses from 1,600 solver starts. 4 of 80 route attempts produced a complete six-step candidate. The second program replayed 3 of them and confirmed 0.

The 8 excluded arrangements are the 10 mm grip depths. The 4 complete candidates came from 2 arrangements, both at the 115 mm offset. 257 of the 444 poses have an arm joint on its limit. 70 of the 76 incomplete attempts stopped in a straight-line approach or exit segment, before the sampling planner ran.

## Limits

The replay check could not have confirmed any route as designed, so the zero does not show that no route exists. No collision was observed on the replayed routes. No grasp stability, force or load transfer was tested.

An independent review traced every unconfirmed clearance interval to a jaw closing or opening. 247 of 249 concerned the camera mount and the moving jaw of one hand. In the model those two parts sit 0.2 mm apart along the jaw hinge axis at every jaw angle. The second program combined the smallest gap of one pair of shapes with the largest travel of another pair, and it could not add positions between the recorded ones. Near closure it needed steps of about 0.27° or less, and the registered limit of eight halvings stops at 0.371°.

The pose ranking was uninformative: 443 of 444 poses tied on that same 0.2 mm clearance. The study had no known-good route that the second program was required to confirm first.

## Next

A verification-only study on the same three recorded routes is drafted and not approved. It would bound each pair of shapes with its own travel, settle the jaw clearance once, and require the checker to confirm a known-good motion and decline planted failures before any route is opened.

Study inventory SHA-256: `395cb1ebfeb7931750e44f37c2ed36826fb77021872b492451d6035d266d9bca`. Study report SHA-256: `1b94754d9f49169f794bea54aff7e96faa020840ad92334578ed3e32a4cde071`. Independent review SHA-256: `555ecb324a3e34c2a97ec5b69fa65296bf94722656d95a26a06c9a4141b17e12`.
