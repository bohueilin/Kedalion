# Exact decoded-presentation feasibility study

Can two different MP4 files carry the same ordered visual evidence under a specified local decoder? This software-only study starts from three registered simulated clips. A hidden movement occurs between samples in one of the clips. Its three exported images are identical to those from a stationary case. The third original contains visible motion. Each original is compared with 13 versions, including itself. The preregistration specifies the complete roster, inputs and comparisons. [Preregistration](decoded-presentation-study.json)

The decoder inspects every stream, chapter and frame. Eligible inputs have one progressive silent video track, contiguous rational presentation timestamps and durations, known frame geometry, and the registered supported metadata. Each eligible observation stores every RGB24 frame digest in order. The timing record retains container and stream endpoints, each sample’s rational start and dwell, and reported display properties such as aspect ratio, chroma and color declarations. An absent declaration remains visible in the descriptor. The decoder excludes oriented movies, extra tracks, chapters, cropping, unhandled side data and unresolved timelines. The report keeps each exclusion and its reason.

With FFmpeg and FFprobe 9.0.1 already installed, the locked base environment and the retained three registered exports, run this command from the checkout. Name a fresh destination.

```sh
uv run --offline --locked --no-sync python -m kedalion.sim.decoded_presentation_study \
  --media "$GENERATED_CLIPS" --out decoded-review
```

The directory contains the 39 generated MP4 files, their full FFprobe readbacks, the ordered per-file descriptors in `rows.jsonl`, the comparison counts, both executable digests and the archive checksums. The source and result contain generated observations only. Full-file matches, raw-frame-sequence matches, scoped presentation matches and exclusions each have their own count.

| Measurement | Count among 39 pairings |
| --- | ---: |
| Identical complete file | 3 |
| Identical ordered RGB24 frames | 34 |
| Equal scoped presentation | 16 |
| Different eligible presentation | 14 |
| Ineligible comparison | 9 |

All nine fast-start, timebase-rescaling and lossless all-intra variants preserved scoped equality despite different bytes. A constant movie also survived frame reversal and repetition. The forward-motion case changed under both. Eighteen pairs shared all RGB hashes while the timing, display declarations or exclusion check prevented a scoped match. A timestamp-only difference can change which interval a movie supports even when every frame has the same digest.

The defined stimulus uses plain decoded frames, the retained metadata and the specified software rendering path. Player overlays, external cues, device color reproduction and the behavior of a real grader require separate evidence. A scoped match between the original hidden-excursion and stationary sample sequences says nothing about the latent path between those samples. The ordinary grading records keep their original full-file bindings and procedures. [First-grade evidence contract](task1-clip-review.md)
