"""Check the v5 source cut or a local set of renders for CI packaging."""

import argparse
import json
import math
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
CUT = "teaser-cut-v5-harbor.json"
CAPTIONS = "stars-die-v5.en.vtt"
LOCAL_HARBOR = "release-v2/harbor-street-after-fry.png"
DURATION = 301.2667
ARTIFACTS = {
    "teaser-v5-harbor.mp4": (1920, 1080, DURATION),
    "mobile/teaser-portrait.mp4": (1080, 1920, DURATION),
    "mobile/vertical-short.mp4": (1080, 1920, 29.1),
}


def validate_sources():
    cut = json.loads((ROOT / CUT).read_text(encoding="utf-8"))
    times = [shot["at"] for shot in cut]
    if not times or times[0] != 0 or times != sorted(set(times)):
        raise ValueError("Shot starts must increase from zero.")
    if not all(math.isfinite(time) and 0 <= time < DURATION for time in times):
        raise ValueError("Shot starts must fit the release duration.")
    for shot in cut:
        keys = [key for key in ("image", "video") if key in shot]
        if len(keys) != 1:
            raise ValueError(f"Expected one source at {shot['at']}s.")
        source = shot[keys[0]]
        path = (ROOT / source).resolve()
        if ROOT not in path.parents:
            raise ValueError(f"Source escapes the checkout: {source}")
        if source != LOCAL_HARBOR and not path.is_file():
            raise ValueError(f"Missing tracked source: {source}")
    captions = (ROOT / CAPTIONS).read_text(encoding="utf-8")
    cues = re.findall(r"(?m)^(\d+:\d{2}\.\d{3}) --> (\d+:\d{2}\.\d{3})$", captions)
    if not captions.startswith("WEBVTT") or not cues:
        raise ValueError("Missing WebVTT cues.")
    for pair in cues:
        start, end = [int(t.split(":")[0]) * 60 + float(t.split(":")[1]) for t in pair]
        if not 0 <= start < end <= DURATION:
            raise ValueError(f"Caption outside the release cut: {pair}")
    print(f"Validated {len(cut)} shots and {len(cues)} cues.")


def validate_renders(directory):
    for artifact, source in ((CUT, CUT), ("captions.en.vtt", CAPTIONS)):
        if (directory / artifact).read_bytes() != (ROOT / source).read_bytes():
            raise ValueError(f"{artifact} disagrees with the checked-out source.")
    for name in ("transcript.html", "mobile/cover.jpg"):
        if not (directory / name).stat().st_size:
            raise ValueError(f"Empty artifact: {name}")
    for name, (width, height, duration) in ARTIFACTS.items():
        streams = json.loads(subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(directory / name)]
        ))["streams"]
        video = next(stream for stream in streams if stream["codec_type"] == "video")
        audio = next(stream for stream in streams if stream["codec_type"] == "audio")
        if (video["width"], video["height"], video["avg_frame_rate"]) != (width, height, "30/1"):
            raise ValueError(f"Wrong frame size or rate: {name}")
        if any(abs(float(stream["duration"]) - duration) > 0.1 for stream in (video, audio)):
            raise ValueError(f"Wrong stream duration: {name}")
    print("Validated the three local MP4s and their associated artifacts.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--render-dir", type=Path)
    args = parser.parse_args()
    validate_sources()
    if args.render_dir:
        validate_renders(args.render_dir)
