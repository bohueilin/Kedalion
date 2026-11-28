# Does relative-motion imitation transfer to different donor paths?

The original [affine comparison](relative-motion-affine.md) uses a synchronized sinusoid for every training and held-out donor trajectory. This study kept the three original coefficient matrices, the two original receiving responses and the same 32 held-out twin groups. The intervention changed the donor's path during evaluation. Each episode retained its start, joint-specific amplitude, duration and return pose. The triangle and dwell paths changed speed and reversal timing. The harmonic path assigned one, two and three cycles to the proximal joints, changing both coordination and speed. All receiving policies acted on their own current state.

| Donor waveform | Teacher | Receiver only | Both arms | Structured | Wrong donor |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original sine | 4.85 / 8.67 | 22.52 / 22.50 | 13.28 / 16.50 | 5.26 / 9.62 | 41.22 / 37.61 |
| Triangle | 4.76 / 7.93 | 17.76 / 17.74 | 11.08 / 13.74 | 5.17 / 8.77 | 32.65 / 29.89 |
| Dwell and reversal | 4.97 / 9.05 | 26.60 / 26.58 | 15.40 / 18.92 | 5.66 / 10.15 | 48.55 / 44.19 |
| Joint-specific harmonics | 9.77 / 15.40 | 24.66 / 24.64 | 17.67 / 21.50 | 11.01 / 17.28 | 43.47 / 37.07 |

Numbers are mean next-tick Euclidean gripperframe error in millimetres, full / half joint response. Each cell includes 2,048 ticks, two trajectories per group and 32 ticks per trajectory. The structured controller receives its current proximal angles and the true model-space relative displacement error. With half response and joint-specific harmonics, its mean difference from the paired-state controller was −4.22 mm (paired group bootstrap 95% interval −4.93 to −3.52 mm). It had lower error in 31 of 32 groups. Group 111 had 0.08 mm higher error. On the other seven waveform/response combinations it had lower error in all 32 groups. The fastest elbow step increased from 0.0200 to 0.0593 model radians per tick, even though the maximum excursion stayed at 0.1026 radians.

The preregistered design SHA-256 is `ee477be2db1c2a46070811586ce163574d13f851e1b34af0b25914771d14ddc3`. Four waveforms, seven controllers including the stationary and reversed-teacher controls, and two joint responses yielded 56 complete conditions. Two independent runs produced identical archives. Separate single-arm FK, waveform formulas and teacher reconstruction replayed all 114,688 transitions. All 14 original sine-control files and 168 constituent arrays matched. The intervals summarize variation across this fixed set of generated groups. The question concerns temporal path transfer at already evaluated starts with exact state, prescribed response and free-space kinematics. Physical tracking performance and the effect of vision errors require different evidence.
