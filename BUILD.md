# Rebuilding the Blood libraries

The library is loaded only on use. The SHA-256 file pins the bundled libraries for Windows x64 (Visual C++ runtime) and macOS 15+ arm64. The hashes detect a mismatched checkout. They do not establish publisher identity. Platforms without a bundled library use the same algorithm in NumPy. A missing or corrupt file for a listed target fails verification. The loader makes no network requests.

To review or rebuild, use [Blood 0.0.26](https://github.com/anomalyco/blood/releases/tag/v0.0.26) and run the following from the `bp1/native` directory. The compiler is pre-alpha. The Windows build used VS 2022 x64 Native Tools, Windows SDK 10.0.26100.0 and LLVM 20.1.8 with clang and lld-link on PATH.

```powershell
$env:BLOOD_TOOLCHAIN = "local"
$env:BLOOD_CPU = "x86-64"
blood test --offline --release
blood build pixelmark --offline --release --opt 3 --emit cdylib --emit-header pixelmark.h -o pixelmark.dll
Get-FileHash pixelmark.dll -Algorithm SHA256
```

On Apple Silicon use Xcode Command Line Tools.

```sh
export BLOOD_TOOLCHAIN=local
blood test --offline --release
blood build pixelmark --offline --release --opt 3 --emit cdylib --emit-header pixelmark.h -o pixelmark.dylib
shasum -a 256 pixelmark.dylib
```

These commands leave the tracked libraries untouched. To use a local build, place it under the matching target folder and update its entry in `SHA256SUMS` after review. On Linux the corresponding targets are `linux-x86_64/pixelmark.so` and `linux-aarch64/pixelmark.so`. Use the Unix build command with a .so output and add the appropriate checksum. No Linux prebuild is included. The runtime carries the [Blood MIT notice](bp1/native/BLOOD-LICENSE).


## Verify the SDK

The [native guide](docs/blood.md) covers the direct Blood API, the C header and the streaming state. To force every native test to run, set `BLOOD_NO_VERDICT_CACHE=1`. Running `python tools/wire_tables.py` from the repository root should reproduce `bp1/native/wire_tables.blood` byte for byte. Rebuilding the native library should reproduce the declarations in `bp1/native/include/pixelmark.h`. A new toolchain or different linker options can change a library's digest.

Run `python -m pytest -q` with the test dependencies installed. The tests compare native and portable images, video frames, erasures, soft recovery, malformed records and MP4 layouts. The [CPU benchmark](benchmarks/sdk-timing.md) checks a separate set of deterministic in-memory inputs against the earlier SDK.
