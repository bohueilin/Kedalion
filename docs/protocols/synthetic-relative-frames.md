# Virtual RGB for generated relative motion

This command renders both arms at each original source-v2 transition in a pinned vector edition. The renderer uses the source's double-precision model angles, the named MJCF joints and the model-range midpoint of each distal joint. On each frame it reproduces the source's signed relative gripperframe displacement before drawing. Each virtual camera sees the two model meshes, table and ideal coloured gripperframe markers. No observation of a real camera enters the edition.

The two wide views retain the archived synthetic pinholes. The top view looks down on their common target from the wide-minus radius, with world +Y up. Intrinsics scale at pixel centres. The study uses 64 × 48 RGB, three explicitly named views and the same original train and held-out groups as the vector edition. The on-disk RGB tensor follows raster index, named view, height, width, channel. Each per-frame receipt binds the source split, original episode and tick, local episode, model pose, site coordinates in metres and each raw RGB digest.

```sh
uv run --offline --locked python -m kedalion.lerobot_adapters.synthetic_relative_frames \
  --design "$DESIGN" --design-sha256 "$DESIGN_SHA256" --vector-plan "$VECTOR_PLAN" \
  --source-dir "$SOURCE" --protocol "$SOURCE_PROTOCOL" --model-xml "$MODEL_XML" \
  --edition-receipt "$VECTOR_EDITION/export.json" --cameras "$CAMERA_ARCHIVE" \
  --marker-design "$MARKER_DESIGN" --out "$FRESH_RASTER"
```

Use the original vendored model directory, including its mesh inventory. A failed source binding leaves the final output path available for a corrected run. Realized donor and receiver poses alone determine these images. Different actions, timestamps and even different poses may generate identical RGB at this resolution. These generated pinholes and ideal markers measure software geometry only.
