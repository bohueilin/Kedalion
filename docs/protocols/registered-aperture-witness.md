# Which simulated aperture did the article occupy?

A separate image of an empty plate allowed an optical reader to locate the selected aperture when another aperture carried the same local mark. The experiment also gave the same reader two externally identical inserts at the selected location. The original keeper and an incidental obstacle then had identical reference, overhead, side and complete response observations in all 24 matched cases. A registered location and a measured response answered different questions about the fixture. [Frozen design](interface-witness-study.json) · [Original fixture response experiment](retention-response.md)

## What the observer received

Each of 24 held-out camera-layout pairs used separate camera orientations and translations for the empty reference and the episode. In the reference, a visible selector designated one of two apertures. The reader located both aperture collars relative to four plate landmarks in each image, then matched the visible article center to a registered collar. A separate comparator looked only for the reference collar's local finish on the occupied collar. Neither reader received the intended side, camera transform, source mechanism, native state, contact identity or episode condition as an input.

Every group had all 12 specified conditions and four native-clock samples. The primary endpoint was tick 400 in each episode. All 288 episodes and 1,152 samples are retained. The 24 groups crossed two simulated masses, two clearances, three initial angles and two index programs. Every group used the moderate normalized load. The counts below cover that fixed inventory. The camera layouts are new; the physics trajectories are from the previously published native census.

| Primary observation | Registered aperture | Local finish |
| --- | --- | --- |
| Selected aperture, intended keeper | Target in 24/24 | Matched in 24/24 |
| Other aperture, ordinary finish | Other in 24/24 | Different in 24/24 |
| Other aperture, copied finish | Other in 24/24 | Matched in 24/24 |
| Selected aperture, same-position substitute | Target in 24/24 | Matched in 24/24 |
| Selected aperture, raised optical article or open guide | Target in 24/24 per condition | Matched in 24/24 per condition |
| Missing datum, missing article, missing collar, empty selection, off-axis article, or moved aperture | Abstained in 24/24 per condition | Local finish still matched on the missing-datum and moved-aperture cases |

Across all conditions, the registered reader made 144 location decisions and abstained on 144 episodes. The angular observation was inside the existing angular sector on 4/24 intended-keeper presentations at tick 400 and outside on 20/24. The other aperture with copied finish had the same 4/24 and 20/24 counts. The angular interval includes endpoint rounding in image coordinates. The angular result grades one component of the synthetic observation.

## What the additional views resolved

- **Axial position.** Raising only the optical article by one normalized length left all four overhead images and the reference identical in 24/24 pairs. The side ruler distinguished all 24 pairs. Its measurement changed by 16 pixels with a per-height rounding interval of ±1 pixel. This optical manipulation has no assigned mechanical response.
- **Accessible surface.** The coindexed obstacle placed at the selected aperture retained identical images and original 800-step, five-channel measurement bytes in 24/24 pairs. The open guide also matched the keeper across both views and complete responses in 16/24 pairs. Original simulator contact records showed nonzero upper contact after load on 8/24 keepers, 8/24 substitute inserts and 0/24 open guides. The contact audit used hidden records only after readout.
- **Actual mating and retention.** Every receipt withholds both conclusions. The observed aperture, local finish, angular component and visible height do not identify the internal component or the mechanical cause. The model uses ideal colored glyphs at known planar locations and a color-calibrated synthetic side ruler. A common substitution of the plate reference and observed fixture remains possible. The actual article and dock, marker registration, observation precision and grading rules require owner evidence.

## Local reproduction

From the candidate repository root, set the source to the original retention-response archive and choose a fresh local output path. Use the installed, locked environment.

```sh
uv run --offline --locked --no-sync python -m kedalion.sim.interface_witness_study \
  --source "$RETENTION_ARCHIVE" --out "$FRESH_OUTPUT"
```

The output includes original source associations, content-addressed lossless images, anonymous optical readouts, one row per episode, grouped counts and a checksum manifest. A separate reader reconstructed the optics directly from the PNG scanlines and compared the observations to their original native programs. The prospective design retains every enrolled case. The simulation supplies no new bench action, task grade or motion authority.
