"""Replay the public BP1 H.264 measurements. Run from the repo with FFmpeg on PATH."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess

import numpy as np

from bp1 import payload, watermark


def ffmpeg(*args, data=None):
    return subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", *args],
        input=data, stdout=subprocess.PIPE, check=True,
    ).stdout


def check(frames, expected):
    out = {}
    for name, selected in (("all", frames), ("even", frames[::2]), ("odd", frames[1::2])):
        decoded = watermark.extract_video(iter(selected), try_recovery=True)
        out[name] = "none" if decoded is None else "exact" if decoded == expected else "other"
    return out


def trial(frames, record, directory, label):
    if record:
        payload.validate(record)
        frames = np.stack([
            watermark.embed(frame, record, frame_index=i, frame_count=len(frames))
            for i, frame in enumerate(frames)
        ])
        if watermark.extract_video(iter(frames), try_recovery=True) != record:
            raise RuntimeError(f"Uncompressed read failed for {label}")
    results = {}
    for crf in ("23", "28"):
        dest = str(directory / f"{label}-crf{crf}.mp4")
        ffmpeg("-n", "-f", "rawvideo", "-vcodec", "rawvideo", "-s", "1280x720",
               "-pix_fmt", "rgb24", "-r", "24", "-i", "pipe:0", "-an", "-map_metadata", "-1",
               "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", crf, "-movflags", "+faststart",
               dest, data=frames.tobytes())
        encoded = Path(dest).read_bytes()
        raw = ffmpeg("-i", dest, "-vf", "format=rgb24", "-f", "rawvideo", "pipe:1")
        result = check(np.frombuffer(raw, np.uint8).reshape(frames.shape), record)
        results[crf] = dict(bytes=len(encoded), sha256=sha256(encoded).hexdigest(), **result)
        print(label, crf, result, flush=True)
    return {"payload": record, "exports": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="A new output directory")
    args = parser.parse_args()
    rows = json.loads(Path(__file__).with_name("video-sdk.json").read_text())
    args.output.mkdir(parents=True, exist_ok=False)
    raw = ffmpeg("-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=24:duration=1",
                 "-vf", "format=rgb24", "-f", "rawvideo", "pipe:1")
    frames = np.frombuffer(raw, np.uint8).reshape(24, 720, 1280, 3)
    results = []
    for index, row in enumerate(rows):
        results.append(trial(frames, row["payload"], args.output, f"sample-{index}"))
        (args.output / "results.json").write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
