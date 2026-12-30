"""Full SDK bindings for images, video frames and the MP4 box scanner."""

from functools import lru_cache
from pathlib import Path
import platform
import sys

from . import _mp4_layout, _open_library, body, call, data, image

__all__ = ("library", "call", "body", "data", "image")


@lru_cache(maxsize=1)
def library():
    lib = _open_library(Path(__file__).parent / "native", sys.platform, platform.machine().lower())
    if lib is not None:
        _mp4_layout.configure_ctypes(lib)
    return lib
