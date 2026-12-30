"""Optional real MP4 round trips. Set OPM_CLI and put FFmpeg and ffprobe on PATH."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest


CLI = os.environ.get("OPM_CLI")
pytestmark = pytest.mark.skipif(not CLI, reason="Set OPM_CLI to a built opm executable")

CLAIM = dict(
    action="created", assistive=False, provider="Test", system="Example", version="1",
    model_id="demo/model", uid="0199d07d-f031-4b6e-9306-d2f8112d3aa7",
    timestamp="2026-01-01T12:34:56Z",
)


def run(*args, code=0):
    result = subprocess.run(args, capture_output=True, timeout=45)
    assert result.returncode == code, (args, result.stdout, result.stderr)
    return result


def opm(*args, code=0):
    return json.loads(run(Path(CLI).resolve(), *args, code=code).stdout)


@pytest.fixture(scope="module", autouse=True)
def encoders():
    if not all(shutil.which(tool) for tool in ("ffmpeg", "ffprobe")):
        pytest.skip("Video tests need ffmpeg and ffprobe")
    lines = run("ffmpeg", "-hide_banner", "-encoders").stdout.splitlines()
    names = {line.split()[1] for line in lines if len(line.split()) > 1}
    if b"libx264" not in names:
        pytest.skip("Video tests need FFmpeg with libx264")
    return names


@pytest.fixture
def record(tmp_path):
    path = tmp_path / "claim.json"
    path.write_text(json.dumps(CLAIM), encoding="utf-8")
    return path


def clip(path, source, *, audio=False):
    sound = ("-f", "lavfi", "-i", "sine=frequency=997:sample_rate=48000", "-c:a", "aac") if audio else ()
    run("ffmpeg", "-v", "error", "-nostdin", "-n", "-f", "lavfi", "-i", source,
        *sound, "-t", "1", "-threads", "2", "-c:v", "libx264", "-pix_fmt", "yuv420p", path)
    return path


@pytest.fixture(scope="module")
def source(tmp_path_factory):
    path = tmp_path_factory.mktemp("opm-video") / "moving pattern.mp4"
    return clip(path, "testsrc2=s=640x360:r=24000/1001")


def audio_packets(path):
    # Compare compressed access units in order. Container offsets may change.
    data = run("ffprobe", "-v", "error", "-select_streams", "a:0", "-show_data_hash", "sha256",
               "-show_entries", "stream=codec_name:packet=data_hash", "-of", "json", path)
    audio = json.loads(data.stdout)
    assert audio["streams"][0]["codec_name"] == "aac"
    hashes = [p["data_hash"] for p in audio["packets"]]
    assert len(hashes) > 1
    return hashes


def test_video_keeps_aac_and_frame_timing(tmp_path, record, encoders):
    if b"aac" not in encoders:
        pytest.skip("Audio preservation test needs an AAC encoder")
    original = clip(tmp_path / "with audio.mp4", "testsrc2=s=640x360:r=24000/1001", audio=True)
    before = original.read_bytes()
    out = tmp_path / "marked.mp4"
    assert opm("video", "read", original) is None
    assert opm("video", "embed", original, out, "--record", record) == CLAIM
    assert original.read_bytes() == before
    assert audio_packets(original) == audio_packets(out)
    probe = run("ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                "stream=codec_name,width,height,nb_frames,avg_frame_rate", "-of", "json", out)
    video = json.loads(probe.stdout)["streams"][0]
    assert video["codec_name"] == "h264"
    assert (video["width"], video["height"], video["nb_frames"]) == (640, 360, "24")
    assert video["avg_frame_rate"] == "24000/1001"
    assert opm("video", "read", out) == CLAIM
    assert opm("video", "read", out, "--recover") == CLAIM


def test_video_and_mp4_metadata_are_independent(tmp_path, source, record):
    marked, labeled = tmp_path / "pixels.mp4", tmp_path / "both.mp4"
    assert opm("video", "embed", source, marked, "--record", record, "--crf", "17") == CLAIM
    assert opm("mp4", "read", marked) == {"metadata": None, "authenticated": False}
    opm("mp4", "add", marked, labeled, record)
    pixels = opm("video", "read", labeled)
    assert pixels == CLAIM
    record.write_text(json.dumps(pixels), encoding="utf-8")
    expected = {"metadata": CLAIM, "authenticated": False}
    assert opm("mp4", "read", labeled, "--pixels", record) == dict(expected, comparison="agree")

    # A valid but contradictory container claim must not override decoded pixels.
    other = dict(CLAIM, action="altered")
    different = tmp_path / "other.json"
    different.write_text(json.dumps(other), encoding="utf-8")
    conflict = tmp_path / "disagreement.mp4"
    opm("mp4", "add", marked, conflict, different)
    assert opm("video", "read", conflict, "--recover") == CLAIM
    assert opm("mp4", "read", conflict, "--pixels", record, code=2) == {
        "metadata": other, "authenticated": False, "comparison": "conflict",
    }


def test_video_never_replaces_an_existing_file(tmp_path, source, record):
    dest = tmp_path / "existing.mp4"
    dest.write_bytes(b"keep these bytes")
    result = run(Path(CLI).resolve(), "video", "embed", source, dest, "--record", record, code=2)
    assert not result.stdout
    assert dest.read_bytes() == b"keep these bytes"


def test_video_refuses_unsupported_dimensions(tmp_path, record):
    tiny = clip(tmp_path / "too small.mp4", "color=gray:s=320x318:r=24")
    out = tmp_path / "rejected.mp4"
    for args in (("read", tiny), ("embed", tiny, out, "--record", record)):
        result = run(Path(CLI).resolve(), "video", *args, code=2)
        assert not result.stdout and b"320" in result.stderr
        assert not out.exists()


def test_video_refuses_irregular_frame_timing(tmp_path, record):
    # Leave a gap before frame 5. Replacing these timestamps with an average
    # frame rate would silently change playback timing.
    src, dest = tmp_path / "irregular.mp4", tmp_path / "flattened.mp4"
    run("ffmpeg", "-v", "error", "-nostdin", "-n", "-f", "lavfi", "-i", "color=gray:s=320x320:r=30",
        "-frames:v", "12", "-vf", r"setpts=PTS+gte(N\,4)*2", "-fps_mode", "passthrough",
        "-threads", "2", "-c:v", "libx264", src)
    result = run(Path(CLI).resolve(), "video", "embed", src, dest, "--record", record, code=2)
    assert not result.stdout and b"constant" in result.stderr
    assert not dest.exists()


def test_video_only_publishes_a_verifiable_encode(tmp_path, record):
    # This high-CRF flat clip loses the mark with the tested x264 builds.
    # Other encoders may preserve it. Either way, a published file must read back.
    original = clip(tmp_path / "flat.mp4", "color=gray:s=1280x720:r=30")
    out = tmp_path / "extreme.mp4"
    result = subprocess.run([Path(CLI).resolve(), "video", "embed", original, out,
                             "--record", record, "--crf", "51"], capture_output=True, timeout=45)
    if result.returncode == 0:
        assert json.loads(result.stdout) == CLAIM
        assert opm("video", "read", out) == CLAIM
    else:
        assert result.returncode == 2 and b"did not recover" in result.stderr
        assert not result.stdout and not out.exists()
