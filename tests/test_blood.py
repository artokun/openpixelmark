"""Exercise the public SDK on both sides of the native dispatch boundary."""

from types import SimpleNamespace
from zlib import crc32

import numpy as np
import pytest
from reedsolo import RSCodec

from bp1 import _blood, chroma, payload, portable, watermark


CLAIM = dict(
    provider="Example", system="Étude", version="1.0", model_id="demo/model",
    action="altered", assistive=True, uid="00000000-0000-4000-8000-000000000001",
    timestamp="2026-01-01T00:00:00Z",
)


@pytest.fixture
def native():
    lib = _blood.library()
    if lib is None:
        pytest.skip("No native library shipped for this platform")
    return lib


@pytest.fixture(params=["portable", "native"])
def backend(request, monkeypatch):
    if request.param == "portable":
        monkeypatch.setattr(_blood, "library", lambda: None)
    else:
        request.getfixturevalue("native")


def test_packet_interoperability_and_exact_erasure_budget(native, monkeypatch):
    word = payload.encode(CLAIM)
    errors = np.arange(26, dtype=np.int64) * 7
    damaged = bytearray(word)
    for i in errors:
        damaged[i] ^= 0x89
    # Twelve erasures plus fourteen unknown byte errors cost all forty parity bytes.
    for lib in (native, None):
        monkeypatch.setattr(_blood, "library", lambda lib=lib: lib)
        assert payload.encode(CLAIM) == word
        assert payload.decode(damaged, erasures=errors[:12].tolist()) == CLAIM
        assert payload.decode(damaged, erasures=errors[:12]) == CLAIM
        assert payload.decode(damaged, erasures=errors[:11].tolist()) is None


def test_corrupt_or_semantically_invalid_body_fails_closed(backend):
    packet = payload.encode(CLAIM)
    parity = RSCodec(40)
    # Correct parity alone cannot validate CRC, flags, UUIDv4, UTF-8 or padding.
    data = bytearray(packet[:144])
    data[8] ^= 1
    assert payload.decode(bytes(parity.encode(data))) is None
    for offset, value in [(3, 4), (14, 0), (16, 0), (28, 255), (28, ord("@")), (139, 1)]:
        raw = bytearray(packet[:140])
        raw[offset] = value
        word = bytes(parity.encode(raw + crc32(raw).to_bytes(4, "big")))
        assert payload.decode(word) is None


def test_packet_boundary_counts_bytes_instead_of_elements(backend):
    word = payload.encode(CLAIM)
    # Still 184 elements, but the extra bytes make this an invalid packet.
    oversized = memoryview(word + bytes(184)).cast("H")
    assert len(oversized) == 184 and oversized.nbytes == 368
    assert payload.decode(oversized) is None
    assert payload.decode_soft(oversized, list(range(288))) is None


def test_erasure_offsets_are_checked_before_dispatch(backend):
    word = payload.encode(CLAIM)
    for positions in ([-1], [184], [2, 2], list(range(41))):
        assert payload.decode(word, erasures=positions) is None
    for pos in (-1, 1472, 0):
        assert payload.decode_soft(word, list(range(287)) + [pos]) is None


def test_equal_byte_strengths_retain_packet_order(backend):
    # Fifty bytes share the lowest confidence. Stable ordering makes the first
    # twelve chosen erasures actual errors, leaving thirteen unknown errors.
    scores = (2.0 * watermark._bits(CLAIM) - 1) * 80
    positions = watermark._ORDER[128:].reshape(-1, 8)[:, 0]
    tied = np.sort(np.random.default_rng(7).choice(184, 50, replace=False))
    scores[positions[tied]] /= 10
    scores[positions[tied[:25]]] *= -1
    assert watermark._unpack(scores.reshape(40, 40)) == CLAIM


def test_soft_recovery_matches_portable(native, monkeypatch):
    bits = np.unpackbits(np.frombuffer(payload.encode(CLAIM), dtype=np.uint8))
    order = np.random.default_rng(443).permutation(len(bits))
    weakest = order[:288].tolist()
    bits[order[:288:2]] ^= 1
    for extra in (2, 3):
        damaged = bits.copy()
        damaged[order[288:288 + extra]] ^= 1
        word = np.packbits(damaged).tobytes()
        for lib in (native, None):
            monkeypatch.setattr(_blood, "library", lambda lib=lib: lib)
            assert payload.decode_soft(word, weakest) == (CLAIM if extra == 2 else None)


@pytest.mark.parametrize("channels", [3, 4])
def test_image_and_video_bytes_match_on_strided_inputs(native, monkeypatch, channels):
    source = np.random.default_rng(416).integers(40, 210, (419, 521, channels), dtype=np.uint8)
    pixels = source[:, ::-1]  # Negative stride, incomplete bottom and right blocks.
    pixels.flags.writeable = False
    original = pixels.copy()
    marked = watermark.embed(pixels, CLAIM)
    options = [dict(frame_index=i, frame_count=n) for i, n in [(0, 6), (1, None), (1, 3), (2, 6), (4, 6)]]
    frames = [watermark.embed(pixels, CLAIM, **opt) for opt in options]
    for lib in (native, None):
        monkeypatch.setattr(_blood, "library", lambda lib=lib: lib)
        np.testing.assert_array_equal(watermark.embed(pixels, CLAIM), marked)
        assert watermark.extract(marked[9:-13, 17:-6]) == CLAIM
        assert watermark.extract(np.rot90(marked), orientations=True) == CLAIM
        for frame, opt in zip(frames, options):
            np.testing.assert_array_equal(watermark.embed(pixels, CLAIM, **opt), frame)
        assert watermark.extract_video(iter(frames)) == CLAIM
        assert watermark.extract_video([np.rot90(frames[0])], try_recovery=True) == CLAIM
    np.testing.assert_array_equal(pixels, original)
    if channels == 4:
        for image in [marked, *frames]:
            np.testing.assert_array_equal(image[..., 3], original[..., 3])


def test_invalid_video_indices_are_rejected_consistently(backend):
    pixels = np.full((320, 320, 3), 128, np.uint8)
    for frame, count in [(-1, 3), (1, 0), (1, -2), (2**64, None), (0, 2**64)]:
        with pytest.raises(ValueError):
            watermark.embed(pixels, CLAIM, frame_index=frame, frame_count=count)


def test_native_paths_do_not_silently_call_the_portable_codec(native, monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("unexpected portable dispatch")

    # A byte-for-byte comparison would also pass if both calls used Python.
    monkeypatch.setattr(portable, "mark", unexpected)
    monkeypatch.setattr(portable, "votes", unexpected)
    monkeypatch.setattr(chroma, "mark", unexpected)
    monkeypatch.setattr(chroma, "votes", unexpected)
    monkeypatch.setattr(payload, "_ECC", None)
    assert payload.decode(payload.encode(CLAIM)) == CLAIM
    pixels = np.full((320, 320, 3), 140, np.uint8)
    assert watermark.extract(watermark.embed(pixels, CLAIM)) == CLAIM
    frame = watermark.embed(pixels, CLAIM, frame_index=0)
    assert watermark.extract_video([frame]) == CLAIM


def test_native_traps_cannot_look_like_misses(monkeypatch):
    word = payload.encode(CLAIM)
    # Native traps also return zero. The host must read the trap flag first.
    lib = SimpleNamespace(bp1_decode=lambda *args: 0, blood_last_trap_code=lambda: 1)
    monkeypatch.setattr(_blood, "library", lambda lib=lib: lib)
    with pytest.raises(RuntimeError):
        payload.decode(word)


def test_listed_binary_mismatch_does_not_select_portable(monkeypatch, tmp_path):
    folder = tmp_path / "native"
    target = "darwin-arm64/pixelmark.dylib"
    binary = folder / target
    binary.parent.mkdir(parents=True)
    (folder / "SHA256SUMS").write_text("0" * 64 + "  " + target + "\n")
    monkeypatch.setattr(_blood, "__file__", str(tmp_path / "_blood.py"))
    monkeypatch.setattr(_blood, "sys", SimpleNamespace(platform="darwin"))
    monkeypatch.setattr(_blood, "platform", SimpleNamespace(machine=lambda: "arm64"))
    # Bypass the process-wide cache so the real installation remains untouched.
    for present in (False, True):
        if present:
            binary.write_bytes(b"not a binary")
        with pytest.raises(RuntimeError, match="Missing or mismatched"):
            _blood.library.__wrapped__()
