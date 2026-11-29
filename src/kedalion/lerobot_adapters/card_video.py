"""Round-trip ordered synthetic card frames through the native software AV1 video path."""

import hashlib
import inspect
from fractions import Fraction
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from kedalion.bringup.training_view import _publish
from kedalion.evidence.canonical import canonical_json_line

FPS = 30  # configs/data/recording.yaml, appendix Table 5.
TOLERANCE_S = 1e-4  # LeRobot 0.6.1 LeRobotDataset timestamp tolerance.


def _file_sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _pixel_sha(pixels):
    return hashlib.sha256(pixels.tobytes(order="C")).hexdigest()


def _source_rgb(gray):
    padded = np.full((64, 64), gray[0, 0], dtype=np.uint8)
    padded[8:56] = gray
    return np.repeat(padded[:, :, None], 3, axis=2)


def roundtrip_cards(ids, cards, output_dir):
    """Publish one ordered clip, the observed PTS, native decoded tensors and projection.

    An absent observation has no source frame and must be omitted by the caller.
    Each ID names one frame occurrence, including repeated presentations of a card.
    """
    out = Path(output_dir)
    if out.exists() or out.is_symlink():
        raise FileExistsError(out)
    ids = list(ids)
    pixels = np.asarray(cards)
    if (
        not ids
        or any(not isinstance(name, str) or not name for name in ids)
        or len(set(ids)) != len(ids)
        or pixels.dtype != np.uint8
        or pixels.shape != (len(ids), 48, 64)
    ):
        raise ValueError("expected unique frame IDs and aligned 48 by 64 uint8 cards")

    import av
    from lerobot.configs.video import RGBEncoderConfig
    from lerobot.datasets.video_utils import decode_video_frames, encode_video_frames
    from PIL import Image

    out.parent.mkdir(parents=True, exist_ok=True)
    config = RGBEncoderConfig(vcodec="libsvtav1", pix_fmt="yuv420p", g=2, crf=30)
    with TemporaryDirectory(dir=out.parent) as temp:
        scratch = Path(temp)
        source = scratch / "source"
        source.mkdir()
        stage = scratch / "clip"
        stage.mkdir()
        media = stage / "video.mp4"
        rows = []
        for index, (name, gray) in enumerate(zip(ids, pixels, strict=True)):
            raw = _source_rgb(gray)
            Image.fromarray(raw).save(source / f"frame-{index:06d}.png")
            rows.append(
                {
                    "id": name,
                    "index": index,
                    "source_gray_sha256": _pixel_sha(gray),
                    "source_rgb_hwc_sha256": _pixel_sha(raw),
                }
            )
        encode_video_frames(source, media, FPS, config, encoder_threads=1)
        decoded = decode_video_frames(
            media,
            [i / FPS for i in range(len(ids))],
            TOLERANCE_S,
            backend="pyav",
            return_uint8=True,
        ).numpy()
        if decoded.dtype != np.uint8 or decoded.shape != (len(ids), 3, 64, 64):
            raise ValueError("unexpected native decoded frame count, shape or dtype")
        projected = np.ascontiguousarray(decoded[:, 0, 8:56])
        with av.open(str(media)) as container:
            if len(container.streams.video) != 1:
                raise ValueError("expected one encoded video stream")
            stream = container.streams.video[0]
            time_base = stream.time_base
            stream_codec = stream.codec_context.name
            pix_fmt = stream.codec_context.pix_fmt
            if pix_fmt != config.pix_fmt or stream.average_rate != FPS:
                raise ValueError("unexpected video format or frame rate")
            timestamps = []
            for index, (row, frame) in enumerate(zip(rows, container.decode(stream), strict=True)):
                if frame.pts is None or frame.pts * time_base != Fraction(index, FPS):
                    raise ValueError("container presentation timestamp differs from source ordinal")
                observed = frame.to_ndarray(format="rgb24").transpose(2, 0, 1)
                if not np.array_equal(observed, decoded[index]):
                    raise ValueError("native dataset decode differs from container frame")
                timestamps.append(frame.pts)
                row.update(
                    pts=frame.pts,
                    decoded_rgb_sha256=_pixel_sha(observed),
                    decoded_gray_sha256=_pixel_sha(projected[index]),
                )
        np.savez_compressed(
            stage / "pixels.npz",
            frame_ids=np.asarray(ids),
            source_gray=pixels,
            decoded_rgb=decoded,
            decoded_gray=projected,
            pts=np.asarray(timestamps, dtype=np.int64),
        )
        receipt = {
            "scope": "SIMULATED_LOCAL_CARD_VIDEO",
            "versions": {name: version(name) for name in ("lerobot", "av", "torch", "pillow")},
            "av_libraries": {name: list(nums) for name, nums in av.library_versions.items()},
            "codec_module_sha256": _file_sha(Path(inspect.getfile(encode_video_frames))),
            "fps": FPS,
            "vcodec": config.vcodec,
            "pix_fmt": pix_fmt,
            "decoder_codec": stream_codec,
            "encoder_threads": 1,
            "encoder_options": config.get_codec_options(1, as_strings=True),
            "decode_backend": "pyav",
            "return_uint8": True,
            "timestamp_tolerance_s": TOLERANCE_S,
            "time_base": [time_base.numerator, time_base.denominator],
            "projection": "decoded RGB in CHW order, channel R, rows [8,56), all columns",
            "video_sha256": _file_sha(media),
            "pixels_sha256": _file_sha(stage / "pixels.npz"),
            "frames": rows,
        }
        (stage / "receipt.json").write_bytes(canonical_json_line(receipt))
        _publish(stage, out)
    return receipt
