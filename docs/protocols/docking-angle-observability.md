# What the Task 1 mark can reveal in an image

Task 1 has four cumulative milestones. The approved rubric includes a seated-angle component within ±15° of a mark and a later rotation past the mark. This experiment isolates how much a few marked, top-down images can say about those angular components. Its abstract dial has a center patch, a fixture reference patch and an object direction patch. It has no jaw, contact, replica, mounting tolerance or model of mechanical seating. [Task 1 milestone contract](task1-milestones.md)

Run these two commands from the repository root with the locked base environment installed. Choose a fresh output directory. All calculation occurs locally.

```sh
uv run --offline --locked --no-sync python -m kedalion.sim.docking_observability generate --out dock-angle-study
uv run --offline --locked --no-sync python -m kedalion.sim.docking_observability verify --run dock-angle-study
```

The renderer saves content-addressed PNGs. A separate process receives only anonymous PNG bytes and the fixed color legend. The resulting archive contains per-image receipts, a still-image truth index, ordered sample times and outcomes. Verification reads the original PNGs, recomputes color centroids and conservative circular angle bounds using a separate method, and checks image, temporal and source identities against the frozen design. [Preregistered experiment](docking-observability-study.json)

The classification allows each rounded point to differ from its subpixel truth by half a pixel in each coordinate. It calls an angle inside only if the entire resulting interval is within ±15°. An interval touching both sides of the boundary remains indeterminate. Missing markers and multiple equal candidates have their own outcomes. Near the angular wrap, the calculation uses signed circular differences. A visible positive crossing requires a definite negative angle followed by a definite positive angle inside the sector, with known strictly increasing timestamps and continuous angular support across the observed samples.

Neither an in-sector orientation nor a visible crossing establishes the four cumulative Task 1 milestones. Two different modeled heights produced identical top-down observations. A trajectory that crossed and returned between samples produced the same complete sampled movie as a stationary trajectory. The grading evidence still requires the owner-frozen instructions and observable prior milestones.

## Results on the frozen layouts

The 32 nuisance layouts generated 829 distinct PNGs for 2,496 still presentations and 256 ordered histories. Of 832 directed-marker presentations, 192 were inside, 256 outside and 384 indeterminate. The angle interval contained truth on all 832. All 384 presentations at ±15° or one nominal tip pixel to either side remained indeterminate. All 832 antipodal-marker presentations were ambiguous; all 832 absent-marker presentations were missing. Across the complete still set, the decoder made 448 decisive classifications with zero incorrect and left 2,048 unresolved.

All 32 ordered forward histories had a visible signed bracket. None of the 32 reverse histories or 32 wraparound histories did. All 64 histories with missing or non-increasing times had unavailable timing. A forward and an always-positive history shared the same final PNG in all 32 layouts. The complete stationary movie and the movie that crossed and returned between samples also matched byte for byte in all 32. All 1,248 orthographic height pairs were pixel-identical.
