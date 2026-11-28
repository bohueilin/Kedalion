# What a jaw angle can tell us about the proposed replica width

The approved Task 1 design calls for a hollow replica with a nominal 58 mm form. This offline study places a **virtual sphere of that diameter** between named jaw-tip primitives in the pinned SO-101 model. Its purpose is to interpret a jaw reading. It supplies no evidence about the shape of the handle, friction of the pads, coefficient of the printed object, or its load-bearing behavior.

Run from the candidate root with a prepared locked CPU environment and a fresh output path. The report contains every angle, all nine opposing tip-pair widths, model and configuration digests, and signed distances to every collision geometry on the fixed and moving jaw bodies. It performs no dynamics integration.

```sh
uv run --offline --locked --no-sync python -m kedalion.sim.jaw_gauge_report --diameter-mm 58 --out simulated-width-58.json
```

The scan covers both XML limits and samples the interior at the angular step in Table 1.11. Across 1,253 modeled postures, the three corresponding pairs first span 58 mm at jaw angles of 31.865°, 33.026° and 33.064°. The calculation subtracts both tip radii. At those locations, where a sphere just touches both named tips, another part of the moving jaw already overlaps the sphere by 1.742, 1.208 and 1.192 mm respectively. Moving that same sphere toward one side with the same jaw posture produces unilateral overlap. Removing the sphere produces exactly the same jaw angle and no object observation.

All 11,277 pair spans were independently reconstructed by rotating the original XML coordinates about the jaw hinge. Analytic sphere, box and capsule distances agreed with 153 native queries to within floating-point precision; mesh distances use the native engine. Signed overlap is a geometric quantity. Object retention, transferred load and physical grasp must be measured separately. There is no learned grasp threshold here.
