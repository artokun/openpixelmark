"""Keep released ComfyUI Git installers working when they fetch the latest SDK."""

import importlib
import importlib.util
from pathlib import Path
import shutil
import sys

import numpy as np
import pytest

from bp1 import _blood


@pytest.fixture
def legacy(tmp_path, monkeypatch):
    # Both Git tags 0.1.0 and 0.1.1 extract this exact Python allowlist.
    source = Path(__file__).resolve().parents[1] / "bp1"
    base = tmp_path / "bp1"
    base.mkdir()
    for name in ("__init__", "payload", "watermark", "chroma", "portable"):
        shutil.copyfile(source / (name + ".py"), base / (name + ".py"))
    for name in ("SHA256SUMS", "lib.blood", "tests.blood", "package.blood", "BLOOD-LICENSE",
                 "darwin-arm64/pixelmark.dylib", "windows-x86_64/pixelmark.dll"):
        target = base / "native" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / "native" / name, target)

    def load():
        name = "_opm_bp1_" + "a" * 40
        spec = importlib.util.spec_from_file_location(name, base / "__init__.py")
        package = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, name, package)
        spec.loader.exec_module(package)
        return importlib.import_module(name + ".payload"), importlib.import_module(name + ".watermark")

    yield base, load
    for key in list(sys.modules):
        if key.startswith("_opm_bp1_" + "a" * 40 + "."):
            del sys.modules[key]


def test_legacy_installer_keeps_native_backend(legacy):
    _, load = legacy
    payload, watermark = load()
    assert (watermark._library() is None) == (_blood.library() is None)
    record = payload.new_record("Test", "OpenPixelMark", "1", "test", "created")
    frame = np.full((320, 320, 3), 128, dtype=np.uint8)
    image = watermark.embed(frame, record)
    assert watermark.extract(image, search_crop=False) == record


def test_legacy_installer_rejects_damaged_binary(legacy):
    base, load = legacy
    if _blood.library() is None:
        pytest.skip("No native library for this platform")
    for binary in (base / "native").glob("*/pixelmark.*"):
        binary.write_bytes(b"invalid")
    _, watermark = load()
    with pytest.raises(RuntimeError, match="Missing or mismatched"):
        watermark._library()


def test_partial_new_install_does_not_select_legacy(legacy):
    base, load = legacy
    (base / "native" / "sdk.blood").touch()
    with pytest.raises(ImportError):
        load()
