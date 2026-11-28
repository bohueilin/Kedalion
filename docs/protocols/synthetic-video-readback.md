# Reading back generated native video

The reader joins each native data row to its pinned original vector column and uncompressed raster anchor. It verifies each episode’s media interval, integer presentation timestamp and native frame index. It decodes each explicit virtual view through PyAV and independently reads it through LeRobot’s uint8 dataset interface. Their RGB24 arrays must agree at every anchor. The report retains the raw and decoded per-view digests, presentation timestamps and original source pointers.

```sh
uv run --offline --locked python -m kedalion.lerobot_adapters.synthetic_video_audit \
  --video "$NATIVE_VIDEO" --video-sha256 "$VIDEO_SHA256" --vector "$VECTOR_EDITION" \
  --raster "$LOSSLESS_RASTER" --out "$FRESH_READBACK"
```

The absolute-error matrix compares each decoded stream to every original raw view across a whole split. Ties are explicit. Colour subsampling and compression can change individual channels significantly. Subsequent optimizer checks reconstruct model inputs from the decoded arrays. This reader supports the fixed-rate, single-data-shard synthetic study and reports no hardware gate.
