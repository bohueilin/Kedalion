# Anchor-relative action targets in generated RGB studies

The study compares two native ACT fits on the same finite population of generated two-arm trajectories. Within each training breadth and seed, both fits receive the same source rows, pixels, initialization, optimizer, action scales and padding masks. The paired fits consume the same number of examples at every update.

The reference predicts absolute action coordinates. Its partner subtracts the twelve-coordinate observed posture at the issuance tick from each target in the chunk, then divides by the saved action standard deviation plus native epsilon in float32. Coordinates retain the original joint degree or jaw percentage units. Decoding adds the same issuance posture to each scaled output. A zero output gives the current posture. A later observation cannot replace the issuance posture when consuming a queued target.

The residual checkpoint requires its own interpretation receipt binding the scale, processor, checkpoint inventory, source and training attempt. The study compares forecasts in original coordinates and keeps both directions from a starting posture together in group estimates. The separate kinematic feedback study executes three receiver coordinates with a predetermined donor trajectory. Results describe only these generated populations. The supervised bench has independent evidence and operator gates.
