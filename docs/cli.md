# OpenPixelMark command line

`opm` embeds and reads unsigned BP1 provenance records on your device. It runs without Python, an account or a network connection. It does not upload files, report usage, sign as a creator or look up handles.

A record tells you what someone wrote into a file. Anyone can copy or replace it. A missing record is inconclusive. See the [California AI Transparency Act guide](https://openpixelmark.com/california-ai-transparency-act) for the scope of the project and its limitations.

## Install and verify

Use a trusted copy of this repository. Run the matching block from its root. These commands verify the files against [bin/SHA256SUMS](../bin/SHA256SUMS) and put `opm` on the current shell's search path. The checksums detect changed bytes. They cannot authenticate a publisher.

### Apple Silicon, macOS 15 or later

```sh
shasum -a 256 -c bin/SHA256SUMS &&
  export PATH="$PWD/bin/macos-arm64:$PATH" &&
  opm --help
```

The macOS executable has an ad hoc linker signature. If your system requires a trusted publisher, [build from source](../BUILD.md) or follow your organization's software review process.

### Windows x64

Use PowerShell with the Microsoft Visual C++ x64 runtime available.

```powershell
$line = Get-Content .\bin\SHA256SUMS | Where-Object { $_ -match '  bin/windows-x64/opm\.exe$' }
$actual = (Get-FileHash .\bin\windows-x64\opm.exe -Algorithm SHA256).Hash
if ($line -ne "$actual  bin/windows-x64/opm.exe") { throw "OpenPixelMark checksum mismatch" }
$env:Path = (Resolve-Path .\bin\windows-x64).Path + ";" + $env:Path
opm --help
```

For a lasting installation, copy the verified executable to a directory already on your search path. The native CLI ships in the repository, separately from the Python wheel. [Build instructions](../BUILD.md) cover other source builds.

## Check or mark a still

```sh
opm read image.png
opm read image.png --recover
opm embed image.png marked.png --provider Example --system Studio --version 1 --model-id example/model --action created
opm read marked.png
```

Replace the example labels with accurate public values. Run the writer after your last edit. Use a fresh output path on a local filesystem that supports hard links. The writer saves a new PNG only after decoding it again, comparing its pixels and recovering the full record.

- Use static PNG, JPEG or WebP input up to 256 MiB, 64 million pixels and 65,536 pixels per side. Marking requires at least 320 pixels on each side.
- Orientation is applied to the raster. Alpha is preserved. Keep your original separately because file metadata, color profiles and signatures may be lost.
- A normal read searches for the mark, including on crops. `--recover` tries additional orientations. It can also try reconstruction, sharpening, angle corrections and resizing for inputs up to 8 MP. Some searches require larger images and take more time.

## What the record means

Both `embed` and a successful pixel read print one JSON object. The command generates a random UUIDv4 and UTC timestamp for a new record. Use `--action altered` for an edit to existing content. The default is `created`. Set `--assistive` when it applies. Neither field is inferred from the pixels.

```json
{"action":"created","assistive":false,"model_id":"demo/model","provider":"Test","system":"Example","timestamp":"2026-01-01T12:34:56Z","uid":"0199d07d-f031-4b6e-9306-d2f8112d3aa7","version":"1"}
```

The four labels share 111 UTF-8 bytes. Use printable NFC text with no surrounding spaces. Avoid contact details, local paths, prompts and secrets. The model ID can include one slash, as in `studio/model`. The UUID identifies a record and should never identify a person.

To reuse a record from the same asset, supply `--record record.json` in place of all labels, action and assistive flags. Provide exactly the eight fields above in UTF-8 JSON up to 8 KiB. Use a lowercase UUIDv4 and UTC seconds in the illustrated format. The timestamp range is 1970-01-01T00:00:00Z through 2106-02-07T06:28:15Z.

## Mark and check H.264 video

The experimental `video` commands need local `ffmpeg` and `ffprobe` on your search path. Writing requires FFmpeg with the `libx264` encoder. These external programs are not included. The CLI streams decoded RGB frames through the Blood SDK. It checks the frame count and recovers the complete record from the compressed MP4 before publishing.

```sh
opm video embed input.mp4 marked.mp4 --provider Example --system Studio --version 1 --model-id example/model --crf 17
opm video read marked.mp4
opm video read marked.mp4 --recover
```

| Limit | Accepted input |
| --- | --- |
| File | Regular local H.264 MP4 up to 128 MiB. Output must remain below 128 MiB. |
| Dimensions | 320–4,096 per side, up to 8,294,400 pixels per frame |
| Length | Up to 1,800 frames and one billion pixels across all frames, whichever comes first |
| Writing | Even dimensions, square pixels, no display rotation, constant 1–120 fps with timestamps starting at zero |
| Compression | CRF 0–51, default 17. Lower values usually increase quality and file size. |

The writer processes the first video track, outputs 8-bit H.264 with 4:2:0 chroma and a BT.709 matrix, and copies MP4-compatible audio streams without re-encoding. Do not rely on subtitles, chapters, extra video tracks, HDR or custom metadata surviving. The tool uses temporary local files for compressed input and output. Normal returns and handled failures clean them up. Interrupted runs may leave temporary files.

If verification fails, try a lower CRF from the original clip. Review the visible result and file size. Some clips show blocks or flicker. A successful export does not guarantee recovery after a later trim, crop or re-encode. Video recovery also tries rotations, reflections and weighted evidence from multiple frames.

## Add a separate MP4 or MOV record

The `mp4` commands work directly on supported flat containers without FFmpeg. They can store a second copy of the same public record without re-encoding. First decode the pixels and inspect the result. Continue only if it contains the expected complete record.

```sh
opm video read marked.mp4 > pixels.json
opm mp4 add marked.mp4 labeled.mp4 pixels.json
opm video read labeled.mp4 > checked.json
opm mp4 read labeled.mp4 --pixels checked.json
```

Use fresh JSON filenames because shell redirection can overwrite files. These redirects work in a POSIX shell or Windows Command Prompt. In Windows PowerShell 5.1 use `cmd.exe /d /c "opm video read marked.mp4 > pixels.json"` and the equivalent command for `checked.json` to keep the output in UTF-8.

`mp4 add` reuses suitable header padding or appends 208 bytes. Pass `--require-front` to refuse an append. `mp4 read labeled.mp4` examines metadata alone. With `--pixels`, the command compares against your separate decoder output, which may also be JSON `null`. The result is `agree`, `conflict`, `metadata_only`, `pixels_only` or `no_record`. Even an agreement is unauthenticated. See the [container format](mp4.md#container-layout).

## Automation

Read JSON from standard output and diagnostics from standard error. Exit code 0 includes a valid negative pixel check, which prints `null`. Exit code 2 covers invalid input, processing or verification errors and metadata conflicts. With a conflict, the comparison JSON still appears on standard output. Keep the original file and never treat a metadata-only result as pixel recovery.

[Blood and C APIs](blood.md) · [Rebuild and test](../BUILD.md) · [Blood and Unicode credits](../bin/notices/blood/THIRD-PARTY-NOTICES.md)
