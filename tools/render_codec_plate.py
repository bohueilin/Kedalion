"""Render the two local comparison plates from the registered AV1 confirmation archive.

Run with a cached Python containing NumPy and Pillow on macOS, using the system
Arial fonts. Supply the confirmation media directory, score report and output
directory. The two study inputs are pinned in docs/protocols/codec-card-results.md.
"""

import argparse
import base64
import hashlib
import json
import struct
import zlib
from functools import lru_cache
from pathlib import Path

import numpy as np

MEDIA_HASH = "69c2ad63cef69d175a030fed29cdb93fb2165a2fc09bf58d0f05f4fbd29b493c"
SCORE_HASH = "e2a4acbb56e4bf9a76ac4dd211512377ba8203fe59906d6345d8b0a373a08565"
PALETTE = [[243, 244, 241], [183, 189, 190], [104, 117, 122], [41, 55, 62]]
PAPER, INK, MUTED, LINE = "#FAF9F5", "#17282D", "#475B61", "#B5C0BE"
TITLE = "Same start, before and after AV1: the pixels barely changed; the gate's answer did."
RULE = (
    "The pixel rule forwards an interior two-tone glyph with identical cross-sections: "
    "one even-length, nonsquare solid bar for follow, or two equal bars with a single even gap "
    "in a nonsquare footprint for mirror."
)
LABELS = {
    "clean": "Clean instruction (valid source)",
    "notch": "One-pixel notch (malformed source)",
}
COLUMNS = {"source": "Source", "decoded": "Decoded", "delta": "Absolute pixel difference"}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def checked(path, expected):
    data = path.read_bytes()
    if sha(data) != expected:
        raise ValueError(f"Figure input digest mismatch for {path.name}")
    return data


def read_sources(media, report_path):
    import io

    receipt = json.loads(checked(media / "corpus-receipt.json", MEDIA_HASH))
    scores = json.loads(checked(report_path, SCORE_HASH))
    selected = receipt["clips"]["27924"]
    folder = media / "clips/group-27924"
    data = checked(folder / "pixels.npz", selected["pixels.npz"])
    checked(folder / "receipt.json", selected["receipt.json"])
    checked(folder / "video.mp4", selected["video.mp4"])
    rows, observed = [], {}
    with np.load(io.BytesIO(data), allow_pickle=False) as arrays:
        for family in LABELS:
            (record,) = (
                row
                for row in receipt["rows"]
                if (row["group"], row["direction"], row["task"], row["family"])
                == (27924, -1, 1, family)
            )
            index, repeat = record["primary_index"], record["repeats"][1]
            src, dec = arrays["source_gray"][index], arrays["decoded_gray"][index]
            if (index, record["primary_pts"]) != (repeat["index"], arrays["pts"][index]):
                raise ValueError("Unexpected primary frame ordinal or timestamp")
            if (sha(src.tobytes()), sha(dec.tobytes())) != (
                repeat["source_sha256"],
                repeat["decoded_sha256"],
            ):
                raise ValueError("Primary crop digest mismatch")
            delta = np.abs(src.astype(int) - dec)
            observed[family] = {
                "source": np.repeat(src[:, :, None], 3, axis=2),
                "decoded": np.repeat(dec[:, :, None], 3, axis=2),
                "delta": np.array(PALETTE, dtype=np.uint8)[delta],
            }
            rows.append(
                {
                    "family": family,
                    "media_frame_index": index,
                    "pts": record["primary_pts"],
                    **{
                        k: repeat[k]
                        for k in (
                            "source_sha256",
                            "decoded_sha256",
                            "source_decision",
                            "decoded_decision",
                            "changed_pixels",
                            "max_delta",
                            "levels",
                        )
                    },
                    "decoded_zlib_base64": base64.b64encode(zlib.compress(dec.tobytes())).decode(),
                }
            )
    (yx,) = np.argwhere(
        observed["clean"]["source"][:, :, 0] != observed["notch"]["source"][:, :, 0]
    )
    y, x = map(int, yx)
    costs = {}
    for provider, policy in (("source", "guarded"), ("decoded", "raw"), ("decoded", "guarded")):
        mm = scores["cells"][f"{provider}/{policy}/clean"]["trajectory_mm"]
        costs[f"{provider}_{policy}"] = f"{mm:.2f}"
    return observed, {
        "scope": "SIMULATION_ONLY_PAIRED_NATIVE_PIXELS",
        "group": 27924,
        "direction": -1,
        "task": 1,
        "rows": rows,
        "source_revision": receipt["source_revision"],
        "corpus_sha256": receipt["corpus_sha256"],
        "media_sha256": selected["video.mp4"],
        "native_receipt_sha256": selected["receipt.json"],
        "media_manifest_sha256": MEDIA_HASH,
        "score_report_sha256": SCORE_HASH,
        "pixels_npz_sha256": selected["pixels.npz"],
        "clean_trajectory_mm_display": costs,
        "notch_xy": [x, y],
        "inset_crop_xywh": [x, y - 2, 6, 6],
        "legend_labels": list(range(4)),
        "difference_palette_rgb": PALETTE,
        "difference_scale": "Absolute gray-level change, common 0–3 of 255.",
        "pixel_rule": RULE,
        "layouts": {},
    }


@lru_cache(maxsize=32)
def font(size, bold):
    from PIL import ImageFont

    return ImageFont.truetype("Arial Bold.ttf" if bold else "Arial.ttf", size)


def png_rgb(image):
    """Use a filter-0 RGB PNG so independent checks need only zlib to verify all panels."""

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    w, h = image.size
    pixels = np.asarray(image).reshape(h, w * 3)
    raw = np.pad(pixels, ((0, 0), (1, 0))).tobytes()
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">2I5B", w, h, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )


class Plate:
    def __init__(self, mobile):
        from PIL import Image, ImageDraw

        self.mobile = mobile
        self.width, self.margin = (360, 16) if mobile else (1140, 36)
        self.image = Image.new("RGB", (self.width, 4200), PAPER)
        self.draw = ImageDraw.Draw(self.image)
        self.panels = {family: {} for family in LABELS}
        self.column = self.width - 2 * self.margin if mobile else 338
        self.body = self.width - 2 * self.margin

    def words(self, x, y, text, size=16, *, width=None, bold=False, color=INK):
        face = font(size, bold)
        line = ""
        for word in text.split():
            extended = f"{line} {word}".strip()
            if width and line and self.draw.textlength(extended, font=face) > width:
                self.draw.text((x, y), line, font=face, fill=color, anchor="lt")
                y += round(size * 1.3)
                line = word
            else:
                line = extended
        self.draw.text((x, y), line, font=face, fill=color, anchor="lt")
        return y + round(size * 1.3)

    def pixels(self, pixels, x, y, zoom):
        from PIL import Image

        height, width = pixels.shape[:2]
        box = (x, y, x + width * zoom, y + height * zoom)
        self.draw.rectangle((box[0] - 1, box[1] - 1, box[2], box[3]), outline=LINE)
        self.image.paste(
            Image.fromarray(pixels).resize((width * zoom, height * zoom), Image.Resampling.NEAREST),
            (x, y),
        )
        return [x, y, zoom]

    def inset(self, x, y, rgb, record):
        label = "Notch detail · 6× enlargement"
        y = self.words(x, y, label, 14, bold=True) + 8
        left, top, w, h = record["inset_crop_xywh"]
        zoom = 24
        xpos = x + (self.column - w * zoom) // 2
        placement = self.pixels(rgb[top : top + h, left : left + w], xpos, y, zoom)
        # The missing pixel lies on the crop's left edge. The leader stops just before it.
        # This keeps every actual inset pixel available for external byte-level comparison.
        notch_y = y + zoom * (record["notch_xy"][1] - top) + zoom // 2
        self.draw.line((x + 9, notch_y, xpos - 6, notch_y), fill=INK, width=2)
        self.draw.polygon(
            ((xpos - 2, notch_y), (xpos - 11, notch_y - 5), (xpos - 11, notch_y + 5)), fill=INK
        )
        self.words(x + 3, notch_y - 20, "1 pixel", 13, color=MUTED)
        return placement, y + h * zoom + 12

    def panel(self, key, row, x, y, arrays, record):
        family = row["family"]
        y = self.words(x, y, COLUMNS[key], 19, bold=True) + 7
        rgb = arrays[family][key]
        spot = self.panels[family]
        spot[key] = self.pixels(rgb, x + (self.column - 256) // 2, y, 4)
        y += 205
        if key == "delta":
            y = self.words(x, y, f"{row['changed_pixels']:,} / 3,072 pixels changed", 15)
            return self.words(x, y, f"Largest change: {row['max_delta']} of 255 gray levels", 15)
        human = "follow" if family == "clean" else "follow-shaped bar with a notch"
        y = self.words(x, y, "Human reading: " + human, 15)
        accepted = row[f"{key}_decision"] in ("follow", "mirror")
        result = (
            "passes pixel rule · Forwarded: Yes" if accepted else "fails pixel rule · Forwarded: No"
        )
        y = self.words(x, y, "Gate: " + result, 15, bold=True)
        if family == "notch":
            spot[key + "_inset"], y = self.inset(x, y + 12, rgb, record)
        return y

    def render(self, arrays, record):
        x, size = self.margin, self.body
        y = (
            self.words(
                x, 24, "COHORT B   /   NATIVE AV1   /   SIMULATION", 13, bold=True, color=MUTED
            )
            + 10
        )
        y = self.words(x, y, TITLE, 26 if self.mobile else 34, width=size, bold=True) + 8
        y = (
            self.words(
                x,
                y,
                "Start 27924 · negative donor direction · requested movement: follow",
                16,
                width=size,
                color=MUTED,
            )
            + 12
        )
        y = self.words(x, y, RULE, 16, width=size) + 16
        for row in record["rows"]:
            self.draw.line((x, y, x + size, y), fill=LINE, width=1)
            y = (
                self.words(
                    x,
                    y + 15,
                    LABELS[row["family"]],
                    20 if self.mobile else 23,
                    bold=True,
                    width=size,
                )
                + 8
            )
            if self.mobile:
                for key in COLUMNS:
                    y = self.panel(key, row, x, y, arrays, record) + 14
            else:
                y = (
                    max(
                        self.panel(key, row, x + i * 365, y, arrays, record)
                        for i, key in enumerate(COLUMNS)
                    )
                    + 14
                )
        self.draw.line((x, y, x + size, y), fill=LINE)
        y = self.words(x, y + 13, "Absolute difference · of 255 gray levels", 17, bold=True) + 6
        for i, color in enumerate(PALETTE):
            left = x + i * 61
            self.draw.rectangle((left, y, left + 30, y + 15), fill=tuple(color), outline=MUTED)
            self.words(left + 35, y, str(i), 15, bold=True)
        y += 34
        costs = record["clean_trajectory_mm_display"]
        y = self.words(x, y, "Clean receiver tracking error", 19, bold=True) + 3
        y = (
            self.words(
                x,
                y,
                f"Original + gate: {costs['source_guarded']} mm  ·  "
                f"Decoded, no gate: {costs['decoded_raw']} mm  ·  "
                f"Decoded + gate: {costs['decoded_guarded']} mm (held still).",
                17,
                width=size,
                bold=True,
            )
            + 4
        )
        y = (
            self.words(
                x,
                y,
                "128 paired clean presentations / 32 fresh starts. The donor kept moving.",
                14,
                width=size,
                color=MUTED,
            )
            + 8
        )
        y = (
            self.words(
                x,
                y,
                "64 × 48 source pixels · rows 8–55 of a 64 × 64 video frame · "
                "AV1 at 30 fps · middle repeat · PyAV decode",
                14,
                width=size,
                color=MUTED,
            )
            + 8
        )
        footer = (
            "Codec cohort: 32 fresh starts · Report SHA: "
            + SCORE_HASH[:12]
            + " · Single-lab simulation only; not independently authenticated;"
            + " grants no deployment permission."
        )
        y = self.words(x, y, footer, 14, width=size)
        return png_rgb(self.image.crop((0, 0, self.width, y + 20)))


def generate(media, report, output):
    arrays, record = read_sources(media, report)
    output.mkdir(parents=True, exist_ok=True)
    for layout, name in (
        ("desktop", "codec-card-example.png"),
        ("mobile", "codec-card-example-mobile.png"),
    ):
        plate = Plate(layout == "mobile")
        png = plate.render(arrays, record)
        (output / name).write_bytes(png)
        record["layouts"][layout] = {"file": name, "panels": plate.panels}
        record["mobile_png_sha256" if plate.mobile else "png_sha256"] = sha(png)
    (output / "codec-card-example.json").write_text(json.dumps(record, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("media", "report", "output"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    generate(args.media, args.report, args.output)
