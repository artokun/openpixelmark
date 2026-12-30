"""Compare two local checkouts of the public BP1 SDK on identical synthetic media.

Run with a Python environment containing NumPy, Pillow and reedsolo. Both
checkouts must have working native libraries for the current platform.
"""

import argparse
import csv
from hashlib import sha256
from importlib import import_module, util
from pathlib import Path
import platform
from statistics import median
import sys
from time import perf_counter_ns

import numpy as np


def load(root, alias):
    init = root.resolve() / "bp1" / "__init__.py"
    spec = util.spec_from_file_location(alias, init)
    package = util.module_from_spec(spec)
    sys.modules[alias] = package
    spec.loader.exec_module(package)
    return import_module(alias + ".watermark")


def native(root):
    system = "windows" if sys.platform == "win32" else sys.platform
    ext = {"darwin": "dylib", "windows": "dll", "linux": "so"}[system]
    arch = platform.machine().lower().replace("amd64", "x86_64")
    return root.resolve() / "bp1" / "native" / f"{system}-{arch}" / ("pixelmark." + ext)


def fingerprint(root):
    code = sha256()
    for path in sorted((root / "bp1").glob("*.py")):
        code.update(path.name.encode("utf-8") + b"\x00" + sha256(path.read_bytes()).digest())
    return code.hexdigest(), sha256(native(root).read_bytes()).hexdigest()


def source(height, width, seed):
    """Broad smooth gradients, structured edges, then fine texture on the bottom."""
    y, x = np.indices((height, width), dtype=np.int32)
    ramp = 36 + x * 113 // width + y * 47 // height
    ramp += ((3 * x + y) // 133 % 2) * 17
    image = np.stack((ramp + 13, ramp, ramp - 18), axis=-1)
    rough = image[height // 3:]
    rough += np.random.Generator(np.random.PCG64(seed)).integers(-16, 17, rough.shape, dtype=np.int32)
    return image.astype(np.uint8)


def fixtures(baseline):
    claim = dict(provider="Example", system="Generator", version="1",
                 model_id="example/demo", assistive=False, action="created",
                 uid="a9b0df3b-a5cf-45f5-8101-0334bcb91699",
                 timestamp="2026-12-29T12:00:00Z")
    image = source(1024, 1024, 47)
    marked = baseline.embed(image, claim)
    cropped = marked[197:697, 75:575].copy()
    flipped = cropped[:, ::-1].copy()
    textured = source(720, 1280, 48)
    frames = np.stack([np.roll(textured, (i, 3 * i), (0, 1)) for i in range(12)])

    def write_video(sdk):
        return np.stack([sdk.embed(frame, claim, frame_index=i, frame_count=len(frames))
                         for i, frame in enumerate(frames)])

    video = write_video(baseline)
    for data in (image, marked, cropped, flipped, frames, video):
        data.setflags(write=False)
    return [
        ("embed", image, lambda sdk: sdk.embed(image, claim), marked),
        ("extract", marked, lambda sdk: sdk.extract(marked), claim),
        ("embed_then_extract", image, lambda sdk: sdk.extract(sdk.embed(image, claim)), claim),
        ("extract_crop", cropped, lambda sdk: sdk.extract(cropped), claim),
        ("extract_mirror_crop", flipped, lambda sdk: sdk.extract(flipped, orientations=True), claim),
        ("extract_negative", image, lambda sdk: sdk.extract(image), None),
        ("embed_video", frames, write_video, video),
        ("extract_video", video, lambda sdk: sdk.extract_video(iter(video)), claim),
        ("extract_video_negative", frames, lambda sdk: sdk.extract_video(iter(frames)), None),
        ("recover_negative", image, lambda sdk: sdk.recover(image), (None, None)),
    ]


def checked_call(operation, sdk, expected):
    start = perf_counter_ns()
    result = operation(sdk)
    ns = perf_counter_ns() - start
    if isinstance(expected, np.ndarray):
        matches = result.dtype == expected.dtype and np.array_equal(result, expected)
    else:
        matches = result == expected
    if not matches:
        raise RuntimeError("Unexpected output or disagreement between the two implementations")
    return ns / 1e6


def benchmark(before, after, rounds, output, skip_recovery):
    roots = (before, after)
    hashes = tuple(map(fingerprint, roots))
    loaded = set()

    def observe(event, args):
        if event == "ctypes.dlopen" and args[0]:
            file = Path(args[0])
            if file.stem == "pixelmark":
                loaded.add(file.resolve())

    sys.addaudithook(observe)
    sdks = (load(before, "bp1_previous"), load(after, "bp1_candidate"))
    operations = fixtures(sdks[0])
    if skip_recovery:
        operations = operations[:-1]
    print("Python", platform.python_version(), "NumPy", np.__version__, platform.machine())
    for name, (code_hash, lib_hash) in zip(("previous", "candidate"), hashes):
        print(name, "SDK Python SHA256", code_hash, "native SHA256", lib_hash)
    # One full untimed pass warms both libraries and validates all fixtures.
    for name, _, operation, expected in operations:
        for sdk in sdks:
            try:
                checked_call(operation, sdk, expected)
            except Exception as error:
                raise RuntimeError(f"Warm-up failed for {name} in {sdk.__name__}") from error
    if not all(native(root) in loaded for root in roots):
        raise RuntimeError("Both pinned native libraries must load")
    rows = []
    for idx, (name, data, operation, expected) in enumerate(operations):
        height, width = data.shape[-3:-1]
        count = len(data) if data.ndim == 4 else 1
        data_hash = sha256(data).hexdigest()
        if isinstance(expected, np.ndarray):
            result = "identical_bytes"
        else:
            result = "exact_record" if isinstance(expected, dict) else "no_record"
        old, new = [], []
        for trial in range(rounds):
            first = (idx + trial) % 2
            times = [0, 0]
            for side in (first, 1 - first):
                times[side] = checked_call(operation, sdks[side], expected)
            old.append(times[0])
            new.append(times[1])
            rows.append(dict(operation=name, width=width, height=height, frames=count,
                             input_sha256=data_hash, result=result, pair=trial + 1,
                             first=("previous", "candidate")[first],
                             previous_ms=round(times[0], 6), candidate_ms=round(times[1], 6)))
        if sha256(data).hexdigest() != data_hash:
            raise RuntimeError(f"Input changed during {name}")
        print(f"{name:24s} {median(old):10.3f} {median(new):10.3f} {median(old)/median(new):6.2f}x",
              flush=True)
    if tuple(map(fingerprint, roots)) != hashes:
        raise RuntimeError("Source or binaries changed during the benchmark")
    with output.open("x", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--rounds", type=int, default=8)
    parser.add_argument("--out", type=Path, default=Path("sdk-timing.csv"))
    parser.add_argument("--skip-recovery", action="store_true")
    args = parser.parse_args()
    if args.rounds < 2 or args.rounds % 2:
        parser.error("Use a positive even number of rounds to balance run order")
    if args.out.exists():
        parser.error("Choose a new output filename")
    benchmark(args.previous, args.candidate, args.rounds, args.out, args.skip_recovery)
