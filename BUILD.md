# Build OpenPixelMark from source

To use the existing executables, follow [Install and verify](docs/cli.md#install-and-verify). The repository contains two separate sets of binaries.

| Artifact | Source | Checksums |
| --- | --- | --- |
| Standalone `opm` for macOS arm64 and Windows x64 | [CLI](cli/) and [BP1](bp1/native/) | [bin/SHA256SUMS](bin/SHA256SUMS) |
| Shared libraries for the Python SDK and C callers | [BP1](bp1/native/) and [C header](bp1/native/include/pixelmark.h) | [bp1/native/SHA256SUMS](bp1/native/SHA256SUMS) |

Use [Blood 0.0.26](https://github.com/anomalyco/blood/releases/tag/v0.0.26). The compiler is pre-alpha. The Apple Silicon build uses Xcode Command Line Tools. The Windows build used VS 2022 BuildTools x64, Windows SDK 10.0.26100.0 and LLVM 20.1.8 with clang and lld-link on PATH. Start PowerShell from an x64 Native Tools environment. Prebuilt executables require macOS 15+ on Apple Silicon or Windows x64 with the Visual C++ runtime.

## Fetch the locked dependency

From the repository root, set `BLOOD_TOOLCHAIN` to `local` and run `blood pkg fetch` once with network access. The [workspace](workspace.blood) includes the CLI, SDK and direct Blood example. The [lock file](package.lock) pins Blood's image package to revision `5e39bf1df33b6f948a10ad29dc8060682bf0233d` and its content hash. Fetching verifies it and prepares the workspace cache. Repeat this step for a fresh workspace or empty cache. The remaining Blood commands run offline. No Python installation is needed to build the binaries.

## macOS arm64

```sh
export BLOOD_TOOLCHAIN=local BLOOD_NO_VERDICT_CACHE=1
blood pkg fetch
blood build opmcli.main --offline --release --opt 3 -o opm
./opm --help
blood build demo.main --offline --release --opt 3 -o demo
./demo
blood test --offline --release
shasum -a 256 opm
cd bp1/native
blood build pixelmark --offline --release --opt 3 --emit cdylib --emit-header pixelmark.h -o pixelmark.dylib
cmp pixelmark.h include/pixelmark.h
shasum -a 256 pixelmark.dylib
cd ../..
```

## Windows x64

```powershell
$env:BLOOD_TOOLCHAIN = "local"
$env:BLOOD_CPU = "x86-64"
$env:BLOOD_NO_VERDICT_CACHE = "1"
blood pkg fetch
blood build opmcli.main --offline --release --opt 3 -o opm.exe
.\opm.exe --help
blood build demo.main --offline --release --opt 3 -o demo.exe
.\demo.exe
blood test --offline --release
Get-FileHash .\opm.exe -Algorithm SHA256
Push-Location bp1\native
blood build pixelmark --offline --release --opt 3 --emit cdylib --emit-header pixelmark.h -o pixelmark.dll
Get-FileHash .\pixelmark.h, .\include\pixelmark.h -Algorithm SHA256
Get-FileHash .\pixelmark.dll -Algorithm SHA256
Pop-Location
```

The commands produce separate local files and leave the tracked binaries untouched. The example must recover the same record from a still and six frames. The generated header should match the tracked header. Compare hashes with the relevant manifest. Toolchains and linker settings can affect the result. Review the build and rerun the tests before replacing a tracked artifact or updating any hash.

The Python SDK loads its shared library on first use and checks its digest. A listed but missing or mismatched library fails verification. On platforms without a listed binary the SDK uses NumPy. For a local Linux library use the Unix build command with a `.so` output. Install it under `bp1/native/linux-x86_64/` or `bp1/native/linux-aarch64/` and add a checksum after review. No Linux binary is bundled.

## Test the command line and SDK

Install test dependencies in a virtual environment with `python -m pip install '.[test]'`. For video integration tests provide local `ffmpeg` and `ffprobe` with libx264 and AAC encoding support. The native CLI tests skip when `OPM_CLI` is unset. The live file tests also skip when their codecs are unavailable.

On macOS, run from the repository root.

```sh
OPM_CLI="$PWD/opm" python -m pytest -q
```

On Windows, use PowerShell.

```powershell
$env:OPM_CLI = (Resolve-Path .\opm.exe).Path
python -m pytest -q
```

The tests exercise the executable at that path and the SDK libraries in `bp1/native/`. To test a rebuilt shared library, use a separate checkout and replace its platform copy and matching checksum there. The [native CLI tests](tests/test_native_cli.py) compare decoded stills to the portable implementation. The [video tests](tests/test_native_video.py) check export verification, audio packet preservation, frame timing, overwrite refusal and metadata conflicts.

## Generated sources and benchmarks

- `python tools/wire_tables.py` regenerates `bp1/native/wire_tables.blood` in place.
- With CPython 3.12 and Unicode data 15.0.0, `python tools/record_tables.py bin/notices/blood/UNICODE-LICENSE.txt` writes the contents of `cli/record_unicode.blood` to standard output. Compare the UTF-8 bytes with the checked-in file.
- The [SDK CPU benchmark](benchmarks/sdk-timing.md) measured the Python modules at [679b026](https://github.com/artokun/openpixelmark/tree/679b02675537ea52770cad56bafb4568cf41a21a). The later [10d19b0](https://github.com/artokun/openpixelmark/commit/10d19b0498b634c327058021fb3ab7996241367c) renamed the MP4 adapter helper from `bind` to `configure_ctypes`. This changes the Python fingerprint printed by the benchmark. Use 679b026 to reproduce the recorded fingerprint. The benchmark measures in-memory SDK calls and excludes CLI startup, file I/O and video encoding.

## Redistribution notices

OpenPixelMark uses the [GPL version 3](LICENSE). The CLI includes the Blood runtime and image package. The [Blood MIT notice](bin/notices/blood/LICENSE), [Unicode License V3](bin/notices/blood/UNICODE-LICENSE.txt) and full [Blood third-party notices](bin/notices/blood/THIRD-PARTY-NOTICES.md) accompany the binaries. The latter include credits for image-rs and compression routines. FFmpeg and ffprobe are separate local programs and are not bundled here.

## Compatibility with ComfyUI Git installations

ComfyUI-OpenPixelMark 0.1.0 and 0.1.1 fetch a fixed subset of the SDK. Keep the shared image bindings in `bp1/__init__.py` so those installations can still verify and load the native library. The 0.1.2 installer also includes `_blood.py` and `_mp4_layout.py`. Use the [current node](https://github.com/artokun/ComfyUI-OpenPixelMark) for a complete SDK source snapshot. Registry releases use their own bundled version.
