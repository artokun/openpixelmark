"""Flat MP4 box tests, plus an optional independent media round trip."""

import json
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import UUID

from bp1 import mp4, payload


def box(kind, data=b""):
    return struct.pack(">I4s", 8 + len(data), kind) + data


# Only the top-level layout matters here. The integration test supplies actual media.
FTYP = box(b"ftyp", b"isom\0\0\0\0iso2")
MOVIE = box(b"moov", box(b"udta", b"existing metadata"))
MEDIA = box(b"mdat", b"example media")
PLAIN = FTYP + MOVIE + MEDIA
NAMESPACE = UUID("52e07825-5a56-448c-a9dc-75891385c0f4").bytes
RECORD = payload.new_record("Example", "Studio", "1", "sample/model", "created")
TAG = box(b"uuid", NAMESPACE + payload.encode(RECORD))


class TestMP4(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.src = Path(temp.name) / "source.mp4"
        self.out = self.src.with_name("result.mp4")
        self.src.write_bytes(PLAIN)

    def test_append_preserves_existing_bytes(self):
        self.assertIsNone(mp4.read(self.src))
        info = mp4.write(self.src, self.out, RECORD)
        self.assertEqual(info, {"placement": "tail", "offset": len(PLAIN), "added_bytes": 208})
        self.assertEqual(self.src.read_bytes(), PLAIN)
        self.assertEqual(self.out.read_bytes(), PLAIN + TAG)
        self.assertEqual(mp4.read(self.out), RECORD)

    def test_header_exact_fit_and_remainder(self):
        for extra in (0, 8, 128):
            with self.subTest(extra=extra):
                pad = box(b"free", bytes(len(TAG) - 8 + extra))
                remainder = box(b"free", bytes(extra - 8)) if extra else b""
                self.src.write_bytes(FTYP + MOVIE + pad + MEDIA)
                result = mp4.write(self.src, self.out, RECORD, require_front=True)
                self.assertEqual(
                    result, {"placement": "header", "offset": len(FTYP + MOVIE), "added_bytes": 0}
                )
                self.assertEqual(self.out.read_bytes(), FTYP + MOVIE + TAG + remainder + MEDIA)
                self.assertEqual(mp4.read(self.out), RECORD)
                self.out.unlink()

    def test_no_usable_header(self):
        for f in (
            PLAIN,
            FTYP + box(b"free", bytes(199)) + MOVIE + MEDIA,
            FTYP + box(b"free", bytes(207)) + MOVIE + MEDIA,
            FTYP + box(b"free", b"x" + bytes(300)) + MOVIE + MEDIA,
            PLAIN + box(b"free", bytes(300)),
        ):
            self.src.write_bytes(f)
            with self.assertRaisesRegex(ValueError, "header"):
                mp4.write(self.src, self.out, RECORD, require_front=True)
            self.assertFalse(self.out.exists())
            mp4.write(self.src, self.out, RECORD)
            self.assertEqual(self.out.read_bytes(), f + TAG)
            self.out.unlink()

    def test_other_uuid_and_extended_sizes(self):
        unknown = box(b"uuid", bytes(16) + NAMESPACE + TAG)
        extended = struct.pack(">I4sQ", 1, b"mdat", 19) + b"abc"
        data = FTYP + unknown + MOVIE + extended
        self.src.write_bytes(data)
        self.assertIsNone(mp4.read(self.src))
        mp4.write(self.src, self.out, RECORD)
        self.assertEqual(self.out.read_bytes(), data + TAG)

    def test_refuse_overwrite(self):
        self.out.write_bytes(b"keep")
        for dest in (self.src, self.out):
            with self.assertRaises(FileExistsError):
                mp4.write(self.src, dest, RECORD)
        self.assertEqual(self.src.read_bytes(), PLAIN)
        self.assertEqual(self.out.read_bytes(), b"keep")

    def test_publication_failure_leaves_no_partial_copy(self):
        with patch.object(mp4.os, "link", side_effect=OSError("unsupported")):
            with self.assertRaisesRegex(OSError, "unsupported"):
                mp4.write(self.src, self.out, RECORD)
        self.assertEqual(list(self.src.parent.iterdir()), [self.src])
        self.assertEqual(self.src.read_bytes(), PLAIN)

    def test_quicktime_brand(self):
        src = self.src.with_suffix(".mov")
        out = self.out.with_suffix(".mov")
        original = PLAIN.replace(b"isom", b"qt  ")
        src.write_bytes(original)
        mp4.write(src, out, RECORD)
        self.assertEqual(mp4.read(out), RECORD)
        self.assertEqual(out.read_bytes(), original + TAG)

    def test_reject_duplicate_or_conflicting_records(self):
        self.src.write_bytes(PLAIN + TAG)
        with self.assertRaises(ValueError):
            mp4.write(self.src, self.out, RECORD)
        self.assertFalse(self.out.exists())
        for rec in (RECORD, dict(RECORD, action="altered")):
            self.src.write_bytes(PLAIN + TAG + box(b"uuid", NAMESPACE + payload.encode(rec)))
            with self.assertRaises(ValueError):
                mp4.read(self.src)

    def test_canonical_even_when_repairable(self):
        damaged = bytearray(TAG)
        damaged[-1] ^= 1
        self.assertEqual(payload.decode(bytes(damaged[24:])), RECORD)
        self.src.write_bytes(PLAIN + damaged)
        with self.assertRaises(ValueError):
            mp4.read(self.src)

    def test_reject_malformed_layouts(self):
        for data in (
            b"",
            PLAIN[:-1],
            PLAIN + b"x",
            PLAIN + TAG[:-1],
            PLAIN + FTYP,
            MOVIE + MEDIA,
            FTYP + MOVIE,
            FTYP + MEDIA,
            PLAIN + MOVIE,
            PLAIN.replace(b"isom", b"xxxx"),
            PLAIN + box(b"moof"),
            PLAIN + box(b"sidx"),
            PLAIN + box(b"uuid", bytes(15)),
            PLAIN + box(b"uuid", NAMESPACE + bytes(183)),
            PLAIN + bytes(4) + b"free",
            PLAIN + struct.pack(">I4sQ", 1, b"free", 2**63),
        ):
            with self.subTest(length=len(data)):
                self.src.write_bytes(data)
                with self.assertRaises(ValueError):
                    mp4.read(self.src)
                with self.assertRaises(ValueError):
                    mp4.write(self.src, self.out, RECORD)
                self.assertFalse(self.out.exists())

    def test_compare(self):
        self.assertEqual(mp4.compare(None, None), "no_record")
        self.assertEqual(mp4.compare(None, RECORD), "pixels_only")
        self.assertEqual(mp4.compare(RECORD, None), "metadata_only")
        self.assertEqual(mp4.compare(RECORD, RECORD), "agree")
        self.assertEqual(mp4.compare(RECORD, dict(RECORD, assistive=True)), "conflict")
        with self.assertRaises(ValueError):
            mp4.compare(RECORD, {"uid": RECORD["uid"]})

    def cli(self, *args, code=0):
        result = subprocess.run(
            [sys.executable, "-B", "-m", "bp1.mp4", *args],
            capture_output=True,
            text=True,
            timeout=20,
        )
        self.assertEqual(result.returncode, code, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        if code == 1:
            self.assertFalse(result.stdout)
            return None
        return json.loads(result.stdout)

    def test_cli_conflict(self):
        path = self.src.with_suffix(".json")
        path.write_text(json.dumps(RECORD))
        self.assertEqual(self.cli("add", self.src, self.out, path)["added_bytes"], 208)
        self.assertEqual(self.cli("read", self.out), {"metadata": RECORD, "authenticated": False})
        path.write_text(json.dumps(dict(RECORD, action="altered")))
        report = self.cli("read", self.out, "--pixels", path, code=2)
        self.assertEqual(report["comparison"], "conflict")
        self.assertEqual(report["metadata"], RECORD)

    def test_cli_reject_ambiguous_or_oversized_json(self):
        path = self.src.with_suffix(".json")
        for data in (
            '{"action":"created",' + json.dumps(RECORD)[1:],
            " " * 8193 + json.dumps(RECORD),
        ):
            path.write_text(data)
            self.cli("add", self.src, self.out, path, code=1)
            self.assertFalse(self.out.exists())

    @unittest.skipUnless(
        shutil.which("ffmpeg") and shutil.which("ffprobe"), "Needs FFmpeg and ffprobe"
    )
    def test_video_audio_and_tags(self):
        def run(*args):
            return subprocess.run(args, check=True, capture_output=True, timeout=30).stdout

        def probe(path):
            return json.loads(
                run(
                    "ffprobe",
                    "-v",
                    "error",
                    "-show_packets",
                    "-show_data_hash",
                    "sha256",
                    "-show_entries",
                    "packet=stream_index,pts,dts,duration,size,pos,data_hash:stream=index,codec_name:format_tags",
                    "-of",
                    "json",
                    path,
                )
            )

        encoders = run("ffmpeg", "-hide_banner", "-encoders")
        if b" libx264 " not in encoders or b" aac " not in encoders:
            self.skipTest("Needs libx264 and AAC")
        for front in (False, True):
            with self.subTest(front=front):
                run(
                    "ffmpeg",
                    "-v",
                    "error",
                    "-nostdin",
                    "-y",
                    "-f",
                    "lavfi",
                    "-i",
                    "testsrc2=s=320x240:r=12:d=1",
                    "-f",
                    "lavfi",
                    "-i",
                    "sine=frequency=440:duration=1",
                    "-c:v",
                    "libx264",
                    "-c:a",
                    "aac",
                    "-metadata",
                    "title=Sample",
                    *(["-moov_size", "8192"] if front else []),
                    self.src,
                )
                before = probe(self.src)
                self.assertEqual({s["codec_name"] for s in before["streams"]}, {"h264", "aac"})
                self.assertEqual({p["stream_index"] for p in before["packets"]}, {0, 1})
                self.assertTrue(
                    all(p["data_hash"].startswith("SHA256:") for p in before["packets"])
                )
                self.assertEqual(before["format"]["tags"]["title"], "Sample")
                info = mp4.write(self.src, self.out, RECORD, require_front=front)
                self.assertEqual(info["placement"], "header" if front else "tail")
                self.assertEqual(mp4.read(self.out), RECORD)
                self.assertEqual(probe(self.out), before)
                self.out.unlink()
