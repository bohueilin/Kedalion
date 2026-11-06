# Task 7.51 — rolling-QR camera latency

Appendix Table 5's glass-to-host row and Table 6's one-time synchronisation procedure require
at least 120 decoded frames per camera, with mean and SD. Run this after handoff step 6 and
before the step-30 pilot when a render-delay method is available. Repeat after a USB, camera or driver change. Physical observations
are **ready for the owner, not executed**; the current software tests use fake devices.

RECORDED `block1-20-camera-latency` gates nothing. The physical measurement is
deferred until a render-delay method exists and its measured evidence is retained;
this deferral does not block the pilot or any later gate. The commands below describe
that future procedure, not a completed timing observation.

This is a USB-camera procedure. Keep servo supplies disconnected; it uses no servo bus,
serial adapter or MCU. Use Terminal.app with camera permission. The two wrist cameras and
the overhead recording camera must have completed receipt, with their actual indices and
recording modes in `configs/robots/rig.yaml`. Index stability and the separately observed
negotiated format remain physical observations. The adapter opens each configured camera
in turn, so this capture does not measure concurrent three-camera USB/CPU contention.

The screen presents host `time.time()` as a rolling QR, decoded with OpenCV. The receive
stamp is taken immediately after the camera read, before decoding and disk writes. Retained
frames and timestamps let the offline report compute an upper bound. The QR is refreshed
once per capture loop, so `mean_ms` includes up to one capture iteration of display dwell,
even after subtracting measured render delay. It is not a camera-only transport latency:


```text
latency_ms = (t_receive_ns - t_qr_ns) / 1000000 - render_delay_ms
```

The measured render delay must cover this implementation's entire **encode/display-to-photons**
path. An independently observed render-delay value and its evidence digest are prerequisites;
a guessed monitor specification or the camera delay itself is not a substitute. Keep the
original render-delay observation in the archive. If that measurement is absent, leave it
`TBD-measure`: the camera producer refuses to emit the render-corrected upper bound. No such observation
has been made by this implementation run.

From the repository root, with the handoff's ARCHIVE export set, prepare
`$ARCHIVE/camera-latency-setup.json`. Its keys must exactly cover the rig's configured camera
names. Replace the placeholders with actual identities and observations; `render_delay_ms`
must be a nonnegative JSON number, and its evidence digest must be 64 lowercase hex characters:

```json
{
  "wrist_left": {
    "usb_serial": "TBD-measure",
    "model": "TBD-measure",
    "firmware": "TBD-measure",
    "driver": "TBD-measure",
    "render_delay_ms": "TBD-measure",
    "render_delay_evidence_sha256": "TBD-measure"
  },
  "wrist_right": {
    "usb_serial": "TBD-measure",
    "model": "TBD-measure",
    "firmware": "TBD-measure",
    "driver": "TBD-measure",
    "render_delay_ms": "TBD-measure",
    "render_delay_evidence_sha256": "TBD-measure"
  },
  "overhead": {
    "usb_serial": "TBD-measure",
    "model": "TBD-measure",
    "firmware": "TBD-measure",
    "driver": "TBD-measure",
    "render_delay_ms": "TBD-measure",
    "render_delay_evidence_sha256": "TBD-measure"
  }
}
```

Record the actual OpenCV version and AVFoundation/backend identity in `driver`. Obtain the
SHA-256 of the retained render-delay observation with `shasum`, then place that digest in
its corresponding setup entry:

```sh
shasum -a 256 "$RENDER_DELAY_EVIDENCE"
uv run python -m kedalion.lerobot_adapters.camera_latency --setup "$ARCHIVE/camera-latency-setup.json" --work-dir "$ARCHIVE/camera-latency-work"
```

The work directory must be new. At each prompt, arrange the named camera to see the rolling
QR window; it appears when the read loop begins. No frame counts until OpenCV decodes its
QR. ESC or Ctrl-C aborts; device/window cleanup runs, and an incomplete set cannot produce
an all-camera report. Retain the raw capture even when repeating into a new directory.
Do not change the host clock during this wall-clock measurement.

Then run the offline producer, with a new evidence directory and the actual run id:

```sh
uv run python -m kedalion.bringup.camera_latency --work-dir "$ARCHIVE/camera-latency-work" --evidence-dir "$ARCHIVE/camera-latency" --run-id camera-latency-1
```

It checks the configured camera set, minimum sample count, increasing receive timestamps,
finite measured render delay and PNG SHA-256 values. Short, partial, altered or inconsistent
captures refuse. The sealed directory contains `capture.json`, all retained PNGs,
`camera_latency.yaml`, and `camera_latency.json` with the UTC capture date, identities,
corrected observations, per-camera counts, mean and **population SD (`ddof=0`)**. The exit
record is RECORDED `block1-20-camera-latency`; it records measured constants, without a new
latency pass/fail threshold or automatic stream-offset freeze.

The Table 6 **host-clock LED** variant is **documented only**: it removes monitor delay from
the camera observation, but this CLI does not implement it. Proprioception/actuation
**sinusoid** capture and cross-correlation remain **deferred**, with their own measured
constants required before any compensation is claimed.
