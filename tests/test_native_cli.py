"""Exercise a separately built Blood executable with OPM_CLI=/path/to/opm."""

import json
import os
import struct
import subprocess
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageOps, features

from bp1 import _blood, mp4, payload, watermark

CLI = os.environ.get("OPM_CLI")
pytestmark = pytest.mark.skipif(not CLI, reason="Set OPM_CLI to a built opm executable")
RECORD = dict(
    provider="Étude", system="한글", version="1", model_id="studio/猫",
    action="altered", assistive=True, uid="00000000-0000-4000-8000-000000000001",
    timestamp="2106-02-07T06:28:15Z",
)
LABELS = ("--provider", "Étude", "--system", "Demo", "--version", "1", "--model-id", "studio/猫")


@pytest.fixture(autouse=True)
def portable_reference(monkeypatch):
    # The comparison must be independent of the executable's native kernels.
    monkeypatch.setattr(_blood, "library", lambda: None)


@pytest.fixture
def record(tmp_path):
    path = tmp_path / "record.json"
    path.write_text(json.dumps(RECORD), encoding="utf-8")
    return path


def opm(*args, code=0):
    run = subprocess.run([str(Path(CLI).resolve()), *args], capture_output=True, timeout=30)
    if code is None:  # Syntax or input errors, never a crash or successful write.
        assert run.returncode in (1, 2), (run.stdout, run.stderr)
        assert not run.stdout
        return
    assert run.returncode == code, (run.stdout, run.stderr)
    return json.loads(run.stdout)


def sample():
    y, x = np.indices((352, 448))
    return Image.fromarray(np.stack([
        80 + 80 * (x >= 224), 80 + 80 * (y >= 176), 100 + (x // 8 + y // 8) % 50,
        30 + x % 220,
    ], axis=2).astype(np.uint8))


@pytest.mark.parametrize("orientation", range(1, 9))
def test_png_matches_portable_after_orientation(tmp_path, record, orientation):
    source, dest = tmp_path / "in.png", tmp_path / "marked.png"
    img = sample()
    exif = img.getexif()
    exif[274] = orientation
    img.save(source, exif=exif)
    original = source.read_bytes()
    assert opm("embed", source, dest, "--record", record) == RECORD
    assert source.read_bytes() == original
    with Image.open(source) as before, Image.open(dest) as after:
        expected = watermark.embed(np.asarray(ImageOps.exif_transpose(before)), RECORD)
        assert after.mode == "RGBA" and 274 not in after.getexif()
        np.testing.assert_array_equal(np.asarray(after), expected)
    assert opm("read", dest) == RECORD


@pytest.mark.parametrize("ext", ["jpg", "webp"])
def test_new_record_and_cross_read(tmp_path, ext):
    if ext == "webp" and not features.check("webp"):
        pytest.skip("Pillow has no WebP encoder")
    source, dest = tmp_path / f"still image.{ext}", tmp_path / "marked.png"
    img = sample().convert("RGB")
    exif = img.getexif()
    exif[274] = 6
    img.save(source, exif=exif, quality=92)
    assert opm("read", source) is None
    flags = ("--action", "altered", "--assistive") if ext == "jpg" else ()
    claim = opm("embed", source, dest, *LABELS, *flags)
    payload.validate(claim)
    assert claim["provider"] == "Étude" and claim["model_id"] == "studio/猫"
    assert claim["action"] == ("altered" if flags else "created")
    assert claim["assistive"] is bool(flags)
    with Image.open(dest) as after, Image.open(source) as before:
        pixels = np.asarray(after.convert("RGB"))
        reference = np.asarray(ImageOps.exif_transpose(before))
        assert pixels.shape == reference.shape == (448, 352, 3)
        # JPEG and WebP decoders can round colors differently.
        assert np.abs(pixels.astype(float) - reference).mean() < 5
        assert watermark.extract(pixels) == claim
    assert opm("read", dest, "--recover") == claim


def test_read_python_mark_and_preserve_existing_files(tmp_path, record):
    src, dst = tmp_path / "original.png", tmp_path / "output.png"
    sample().save(src)
    assert opm("read", src) is None
    Image.fromarray(watermark.embed(np.asarray(sample()), RECORD)).save(dst)
    assert opm("read", dst) == RECORD
    before = dst.read_bytes()
    opm("embed", src, dst, "--record", record, code=None)
    assert dst.read_bytes() == before
    wrong = dst.with_suffix(".jpg")
    opm("embed", src, wrong, "--record", record, code=None)
    assert not wrong.exists()


def test_reject_animated_still(tmp_path, record):
    src, dst = tmp_path / "animated.png", tmp_path / "mark.png"
    img = sample()
    img.save(src, save_all=True, append_images=[ImageOps.mirror(img)], duration=100)
    opm("embed", src, dst, "--record", record, code=None)
    assert not dst.exists()


@pytest.mark.parametrize("change", [
    {"provider": "E\u0301tude"}, {"system": "a@b"}, {"model_id": "owner/.hidden"},
    {"timestamp": "2106-02-07T06:28:16Z"}, {"assistive": 1}, {"extra": True},
    {"uid": "00000000-0000-1000-8000-000000000001"}, {"version": "v" * 112},
    {"provider": "\ud800"}, None,
])
def test_invalid_record_cannot_publish(tmp_path, record, change):
    src, dst = tmp_path / "source.png", tmp_path / "marked.png"
    sample().save(src)
    if change is None:
        text = json.dumps(RECORD)[:-1] + ', "assistive":true}'
    else:
        text = json.dumps({**RECORD, **change})
    record.write_text(text, encoding="utf-8")
    opm("embed", src, dst, "--record", record, code=None)
    assert not dst.exists()


def box(kind, data):
    return struct.pack(">I4s", len(data) + 8, kind) + data


# Only the top-level box layout is needed. No video decoder is involved.
FTYP = box(b"ftyp", b"isom\0\0\0\0iso2")
MOVIE = box(b"moov", box(b"udta", b"preserve me")) + box(b"mdat", b"media")


@pytest.mark.parametrize("front", [False, True])
def test_mp4_bytes_and_comparison(tmp_path, record, front):
    src, dst, ref = (tmp_path / name for name in ("source.mp4", "out.mp4", "ref.mp4"))
    data = FTYP + (box(b"free", bytes(232)) if front else b"") + MOVIE
    src.write_bytes(data)
    expected = mp4.write(src, ref, RECORD, require_front=front)
    args = ("--require-front",) if front else ()
    assert opm("mp4", "add", src, dst, record, *args) == expected
    assert src.read_bytes() == data and dst.read_bytes() == ref.read_bytes()
    assert mp4.read(dst) == RECORD
    base = {"metadata": RECORD, "authenticated": False}
    assert opm("mp4", "read", ref) == base
    assert opm("mp4", "read", ref, "--pixels", record) == dict(base, comparison="agree")
    record.write_text(json.dumps(dict(RECORD, action="created")), encoding="utf-8")
    assert opm("mp4", "read", ref, "--pixels", record, code=2) == dict(base, comparison="conflict")
    opm("mp4", "add", src, dst, record, code=None)
    assert dst.read_bytes() == ref.read_bytes()


def test_mp4_missing_space_and_damaged_metadata(tmp_path, record):
    src, dst = tmp_path / "source.mp4", tmp_path / "out.mp4"
    src.write_bytes(FTYP + MOVIE)
    assert opm("mp4", "read", src) == {"metadata": None, "authenticated": False}
    opm("mp4", "add", src, dst, record, "--require-front", code=None)
    assert not dst.exists()
    mp4.write(src, dst, RECORD)
    marked = dst.read_bytes()
    for data in (marked + marked[-mp4.SIZE:], marked[:-1] + bytes([marked[-1] ^ 1]), marked[:-1]):
        src.write_bytes(data)
        opm("mp4", "read", src, code=None)


def test_record_source_must_be_unambiguous(tmp_path, record):
    src, dst = tmp_path / "source.png", tmp_path / "out.png"
    sample().save(src)
    for args in (
        ("--record", record, "--assistive"), ("--record", record, *LABELS),
        (*LABELS, "--system", "Other"), (*LABELS, "--action", "edited"),
        (*LABELS[:-1], "../model"),
    ):
        opm("embed", src, dst, *args, code=None)
        assert not dst.exists()
    record.write_text(json.dumps(RECORD).ljust(8193), encoding="utf-8")
    opm("embed", src, dst, "--record", record, code=None)
    assert not dst.exists()


def test_mp4_independent_missing_channels(tmp_path, record):
    src, dst = tmp_path / "source.mp4", tmp_path / "marked.mp4"
    src.write_bytes(FTYP + MOVIE)
    mp4.write(src, dst, RECORD)
    empty = tmp_path / "unmarked.json"
    empty.write_text("null\n", encoding="utf-8")
    for path, pixels, metadata, comparison in (
        (src, empty, None, "no_record"),
        (src, record, None, "pixels_only"),
        (dst, empty, RECORD, "metadata_only"),
    ):
        assert opm("mp4", "read", path, "--pixels", pixels) == {
            "metadata": metadata, "authenticated": False, "comparison": comparison,
        }
