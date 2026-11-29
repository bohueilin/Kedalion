"""Generate and compare the registered synthetic MP4 variants in a fresh local archive."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from kedalion.bringup.training_view import _open, _publish
from kedalion.evidence.bundle import write_manifest, write_sha256sums
from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from kedalion.sim.decoded_presentation import compare, describe

DESIGN = Path("docs/protocols/decoded-presentation-study.json")
PIN = "ba244e7c54d8db6756451a16b074932e516b99ad3c7434f89a959cc78d40a9a4"
PINS = (
    "e40085faf5cf3404b0b7c529efc800067d520a6f4a16d21c7536320d6da039ae",
    "e40085faf5cf3404b0b7c529efc800067d520a6f4a16d21c7536320d6da039ae",
    "8333cf0ce355a5292fa5c9860fccfb0311bb61edffb1660751f3d7a0fb8911be",
)
VERSION = "9.0.1"
VARIANTS = (
    "original",
    "faststart_layout",
    "rational_timescale",
    "intra_lossless",
    "slower_clock",
    "irregular_clock",
    "reversed_frames",
    "repeated_frame",
    "aspect_changed",
    "color_declared",
    "rotation_metadata",
    "audio_added",
    "chapter_added",
)


def load_originals(folder):
    data = []
    for i, pin in enumerate(PINS):
        with _open(folder / f"stimulus-{i}.mp4") as stream:
            payload = stream.read()
        if sha256_hex(payload) != pin:
            raise ValueError(f"registered movie digest differs for slot {i}")
        data.append(payload)
    return data


def _tool(name):
    exe = shutil.which(name)
    if not exe:
        raise ValueError(f"missing {name} for this local media study")
    first = subprocess.check_output([exe, "-version"]).decode().splitlines()[0]
    if first.split()[2] != VERSION:
        raise ValueError(f"this registered study requires {name} {VERSION}")
    with Path(exe).open("rb") as file:
        identity = hashlib.file_digest(file, "sha256").hexdigest()
    return exe, {"name": name, "version": first, "executable_sha256": identity}


def _variant(tool, src, target, name, chapter):
    if name == "original":
        shutil.copyfile(src, target)
        return
    base = [tool, "-hide_banner", "-v", "error", "-nostdin", "-n"]
    # Reading only the registered regular file or local synthetic lavfi/metadata inputs.
    prefix = ["-protocol_whitelist", "file"]
    if name == "slower_clock":
        prefix += ["-itsscale", "2"]
    if name == "rotation_metadata":
        prefix += ["-display_rotation", "90"]
    base += prefix + ["-i", str(src)]
    output = ["-map", "0:v:0", "-c:v", "copy"]
    if name == "faststart_layout":
        output += ["-movflags", "+faststart"]
    elif name == "rational_timescale":
        output += ["-movflags", "+faststart", "-video_track_timescale", "1000"]
    elif name in {"intra_lossless", "irregular_clock", "reversed_frames", "repeated_frame"}:
        output = [
            "-map",
            "0:v:0",
            "-c:v",
            "libx264",
            "-threads",
            "1",
            "-qp",
            "0",
            "-g",
            "1",
            "-pix_fmt",
            "yuv444p",
            "-fps_mode",
            "passthrough",
        ]
        if name == "irregular_clock":
            output += [
                "-vf",
                "settb=expr=1/10,setpts='if(eq(N,1),5,10*N)'",
                "-enc_time_base",
                "1:10",
            ]
        elif name == "reversed_frames":
            output += ["-vf", "reverse"]
        elif name == "repeated_frame":
            output += [
                "-vf",
                "select='eq(n,0)',loop=loop=2:size=1:start=0,setpts=N/TB",
                "-frames:v",
                "3",
            ]
    elif name == "aspect_changed":
        output += ["-aspect", "2:1"]
    elif name == "color_declared":
        output += [
            "-bsf:v",
            "h264_metadata=video_full_range_flag=0:colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1",
            "-colorspace",
            "bt709",
            "-color_primaries",
            "bt709",
            "-color_trc",
            "bt709",
            "-color_range",
            "tv",
        ]
    elif name == "audio_added":
        base += ["-f", "lavfi", "-i", "anullsrc=r=8000:cl=mono"]
        output += ["-map", "1:a:0", "-c:a", "aac", "-shortest"]
    elif name == "chapter_added":
        base += ["-protocol_whitelist", "file", "-f", "ffmetadata", "-i", str(chapter)]
        output += ["-map_chapters", "1"]
    elif name not in {"slower_clock", "rotation_metadata"}:
        raise ValueError("unknown registered transformation")
    subprocess.run(
        [*base, *output, "-fflags", "+bitexact", "-flags:v", "+bitexact", str(target)], check=True
    )


def read_clip(tool, probe_tool, path):
    cmd = [
        probe_tool,
        "-v",
        "error",
        "-protocol_whitelist",
        "file",
        "-show_streams",
        "-show_format",
        "-show_frames",
        "-show_chapters",
        "-print_format",
        "json",
        str(path),
    ]
    probe = json.loads(subprocess.check_output(cmd))
    probe["format"]["filename"] = path.name
    stream = next(s for s in probe["streams"] if s["codec_type"] == "video")
    frames = [f for f in probe["frames"] if f["media_type"] == "video"]
    raw = subprocess.check_output(
        [
            tool,
            "-v",
            "error",
            "-nostdin",
            "-noautorotate",
            "-copyts",
            "-protocol_whitelist",
            "file",
            "-i",
            str(path),
            "-map",
            "0:v:0",
            "-fps_mode",
            "passthrough",
            "-pix_fmt",
            "rgb24",
            "-threads",
            "1",
            "-f",
            "rawvideo",
            "pipe:1",
        ]
    )
    width = stream["width"] * stream["height"] * 3
    if len(raw) != len(frames) * width:
        raise ValueError("registered file has unexpected RGB decode extent")
    hashes = [sha256_hex(raw[i : i + width]) for i in range(0, len(raw), width)]
    return {
        "sha256": sha256_hex(path.read_bytes()),
        "rgb24_frames": hashes,
        "descriptor": describe(probe, hashes),
    }, probe


def generate(media, out, design=DESIGN):
    raw = design.read_bytes()
    if sha256_hex(raw) != PIN or tuple(json.loads(raw)["roster"]) != VARIANTS:
        raise ValueError("decoded presentation protocol differs")
    if out.exists() or out.is_symlink():
        raise FileExistsError(out)
    originals = load_originals(media)
    tool, ffmpeg = _tool("ffmpeg")
    probe_tool, ffprobe = _tool("ffprobe")
    with TemporaryDirectory(dir=out.parent) as dirname:
        tmp = Path(dirname)
        archive = tmp / "result"
        archive.mkdir()
        chapter = tmp / "chapter.ffmeta"
        chapter.write_text(
            ";FFMETADATA1\n[CHAPTER]\nTIMEBASE=1/1000\nSTART=0\nEND=1000\n"
            "title=generated review cue\n"
        )
        rows = []
        original_records = []
        for i, payload in enumerate(originals):
            source = tmp / f"source-{i}.mp4"
            source.write_bytes(payload)
            folder = archive / f"slot-{i}"
            folder.mkdir()
            for name in VARIANTS:
                movie = folder / f"{name}.mp4"
                _variant(tool, source, movie, name, chapter)
                observed, probe = read_clip(tool, probe_tool, movie)
                (folder / f"{name}.probe.json").write_bytes(canonical_json_line(probe))
                if name == "original":
                    base = observed
                    original_records.append(observed)
                rows.append(
                    {
                        "slot": i,
                        "variant": name,
                        "movie": movie.relative_to(archive).as_posix(),
                        **observed,
                        "same_bytes": base["sha256"] == observed["sha256"],
                        "same_rgb": base["rgb24_frames"] == observed["rgb24_frames"],
                        "comparison": compare(base["descriptor"], observed["descriptor"]),
                    }
                )
        (archive / "rows.jsonl").write_bytes(b"".join(canonical_json_line(row) for row in rows))
        totals = {
            n: dict(Counter(row["comparison"]["status"] for row in rows if row["variant"] == n))
            for n in VARIANTS
        }
        report = {
            "schema_id": "kedalion.decoded-presentation-study.v1",
            "design_sha256": PIN,
            "registered_source_sha256": list(PINS),
            "tools": [ffmpeg, ffprobe],
            "comparisons": len(rows),
            "by_variant": totals,
            "overall": dict(Counter(r["comparison"]["status"] for r in rows)),
            "whole_file_equal": sum(r["same_bytes"] for r in rows),
            "raw_rgb_equal": sum(r["same_rgb"] for r in rows),
            "original_twins": compare(
                original_records[0]["descriptor"], original_records[1]["descriptor"]
            ),
            "physical_clips": 0,
        }
        (archive / "report.json").write_bytes(canonical_json_line(report))
        write_manifest(archive)
        write_sha256sums(archive)
        _publish(archive, out)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--media", type=Path, required=True, help="three registered synthetic exports"
    )
    parser.add_argument("--out", type=Path, required=True, help="new local archive")
    args = parser.parse_args(argv)
    try:
        generate(args.media, args.out)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"REFUSED {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
