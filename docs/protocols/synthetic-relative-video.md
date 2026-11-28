# Native video edition of generated relative motion

The encoder takes one pinned vector edition and its pinned lossless raster edition. Both retain the original split, episode, signed twin group and integer tick. It verifies the raw RGB digests and joins these coordinates to each local native vector before calling LeRobot’s add-frame and save-episode entry points. Each split becomes its own local dataset. The recorded action is the next realized donor pose and the receiver's applied absolute target.

```sh
uv run --offline --locked python -m kedalion.lerobot_adapters.synthetic_relative_video \
  --plan "$CODEC_PLAN" --plan-sha256 "$CODEC_PLAN_SHA256" \
  --vector-edition "$VECTOR_EDITION" --raster "$LOSSLESS_RASTER" --out "$FRESH_VIDEO"
```

The media settings are explicit software AV1, 4:2:0 chroma, one encoder thread and serial episode saves. The code stores all three virtual observations and all three named motion vectors. The edition records each native member digest and both parent receipts. The compressed decoded pixels can differ from the raw model raster. The images use idealized generated geometry for local experiments.
