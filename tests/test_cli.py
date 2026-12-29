import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image


LABELS = ("--provider", "Example", "--system", "Demo", "--version", "1", "--model-id", "studio/demo")


class TestCLI(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.source = Path(temp.name) / "source.png"
        self.output = Path(temp.name) / "output.png"
        Image.new("RGBA", (384, 384), (80, 120, 160, 73)).save(self.source)

    def cli(self, *args, code=0):
        result = subprocess.run(
            [sys.executable, "-B", "-m", "bp1", *args],
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, code, result.stderr)
        if code:
            self.assertEqual(result.stdout, "")
            self.assertNotIn("Traceback", result.stderr)
        else:
            return json.loads(result.stdout)

    def test_round_trip(self):
        original = self.source.read_bytes()
        record = self.cli("embed", self.source, self.output, *LABELS)
        self.assertEqual(record["model_id"], "studio/demo")
        self.assertEqual(record["action"], "created")
        self.assertFalse(record["assistive"])
        self.assertEqual(record, self.cli("read", self.output))
        self.assertEqual(original, self.source.read_bytes())
        with Image.open(self.output) as image:
            self.assertEqual(image.getchannel("A").getextrema(), (73, 73))

    def test_recovery_and_flags(self):
        record = self.cli("embed", self.source, self.output, *LABELS, "--action", "altered", "--assistive")
        self.assertEqual(record["action"], "altered")
        self.assertTrue(record["assistive"])
        self.assertEqual(record, self.cli("read", self.output, "--recover"))

    def test_unmarked(self):
        self.assertIsNone(self.cli("read", self.source))

    def test_refuse_existing_or_non_png_output(self):
        self.output.write_bytes(b"keep")
        self.cli("embed", self.source, self.output, *LABELS, code=2)
        self.assertEqual(self.output.read_bytes(), b"keep")
        wrong = self.output.with_suffix(".jpg")
        self.cli("embed", self.source, wrong, *LABELS, code=2)
        self.assertFalse(wrong.exists())
