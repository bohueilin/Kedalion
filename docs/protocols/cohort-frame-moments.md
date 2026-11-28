# Checking numeric normalization across original sessions

A merged dataset can expose two sources of training error even when all of its
selected episode IDs are correct. Sessions contribute different numbers of
frames, and independently recorded feature arrays can have different motor
orders. A held-out session can also enter the scaler through root-level
statistics before the learner samples a single example.

`kedalion.bringup.cohort_frame_moments.training_moments` is a read-only
study function. It accepts a split by session, a list of original episode IDs
in each session, and an episode reader. The reader supplies feature metadata,
the original global half-open interval and its frame rows. Callers must bind
the exact dataset, route, source files and membership to the study beforehand.

The function checks that each named session belongs to one role, visits only
declared training episodes, checks original global and local frame order, and
reads each motion coordinate by its own feature's declared motor name. For
each of the 12 named state and 12 named action coordinates, the report gives
the original training frame count, minimum, maximum, mean, population variance
and population standard deviation. All selected frames have equal weight.
Finite binary32 coordinates are accumulated as integer multiples of
`2**-149`; sum and sum of squares are exact before the final conversion to
binary64. Arm coordinates use degrees and jaw coordinates use percentage
points. The two units are kept in their own named fields.

In a generated study, two original native recordings contributed four training
frames and one training frame. A third native archive contributed 18 held-out
frames. Independently reading the 5 training rows reproduced all 24
coordinates’ population moments. Weighting the two session means equally
changed all 24 means. Including the held-out session changed all 24 means,
and reading motor columns by numeric position changed all 12 action means.
The left shoulder-pan state mean was 15.6° across the training frames, 9.75°
under equal session weighting, and about 2.719° after pooling the held-out
frames. These values describe generated fixtures.

The [cohort source review](cohort-source-map.md) supplies a separate ledger
and placement audit. The numeric study exercises source naming, partitions
and statistics. It does not check an optimizer update, fit an image normalizer,
establish equivalence across physical setups or write LeRobot processor state.
Changing the single-session eligibility contract requires the owner’s design
decision.
