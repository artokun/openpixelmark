"""Checksum-pinned Blood codec. All buffers stay owned by the caller."""

import ctypes as ct
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import platform
import sys

import numpy as np

from . import _mp4_layout


@lru_cache(maxsize=1)
def library():
    arch = platform.machine().lower()
    if arch == "amd64":
        arch = "x86_64"
    system = "windows" if sys.platform == "win32" else sys.platform
    ext = {"darwin": ".dylib", "linux": ".so", "windows": ".dll"}.get(system)
    if ext is None:
        return None
    root = Path(__file__).parent / "native"
    target = f"{system}-{arch}/pixelmark{ext}"
    hashes = {name: digest for digest, name in (line.split() for line in (root / "SHA256SUMS").read_text().splitlines())}
    if target not in hashes:
        return None
    path = root / target
    if not path.is_file() or sha256(path.read_bytes()).hexdigest() != hashes[target]:
        raise RuntimeError(f"Missing or mismatched image provenance binary: {path}")
    try:
        lib = ct.CDLL(str(path))
    except OSError as exc:
        raise RuntimeError(f"Cannot load image provenance library {path}: {exc}") from exc
    buf = [ct.c_void_p, ct.c_size_t]
    index = [ct.c_uint64]
    profile = [ct.c_int32, ct.c_int32]
    image = buf + index * 2
    signatures = {
        "blood_last_trap_code": [],
        "mark_tile_v2": image + profile + buf,
        "read_tile_v2": image + index * 2 + profile + buf,
        "bp1_encode": buf * 2,
        "bp1_decode": buf * 3,
        "bp1_soft": buf * 3,
        "bp1_unpack": buf + index + buf,
        "bp1_embed": image + index * 3 + buf,
        "bp1_extract": image + index * 2 + buf,
        "bp1_recover": image + index + profile + buf,
        "bp1_retry": image + buf * 2,
        "bp1_probe": buf + [ct.c_int32] + buf * 2,
        "bp1_video_step": image + index + buf * 2,
        "bp1_video_finish": index + buf * 2,
    }
    for name, args in signatures.items():
        fn = getattr(lib, name)
        fn.argtypes, fn.restype = args, ct.c_int32
    _mp4_layout.configure_ctypes(lib)
    return lib


def call(lib, fn, *args):
    # A trap also returns zero. Check it before any other native call.
    result = fn(*args)
    trap = lib.blood_last_trap_code()
    if trap or result not in (0, 1):
        raise RuntimeError(f"Blood {fn.__name__} failed (result={result}, trap={trap})")
    return result


def body(lib, fn, *args):
    raw = (ct.c_uint8 * 140)()
    if call(lib, fn, *args, raw, len(raw)):
        return bytes(raw)
    return None


def data(a):
    if not a.flags.c_contiguous or not a.flags.aligned:
        raise ValueError("Expected a packed, aligned buffer")
    return a.ctypes.data, a.size


def image(pixels):
    if pixels.dtype != np.uint8 or pixels.ndim != 3 or pixels.shape[-1] not in (3, 4):
        raise ValueError("Expected RGB or RGBA bytes")
    return (*data(pixels), pixels.shape[1], pixels.shape[2])
