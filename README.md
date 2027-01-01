# OpenPixelMark · Image and video watermarking

Write a compact provenance record into image pixels or share one record across video frames. The native Blood command line and Python SDK run offline. The [online checker](https://openpixelmark.com/) and [ComfyUI nodes](https://github.com/artokun/ComfyUI-OpenPixelMark) support still images. Video watermarking and [MP4 metadata](docs/mp4.md) are experimental local tools.

[Install the CLI](docs/cli.md#install-and-verify) · [Use Python](#try-it-locally) · [Mark video files](docs/cli.md#mark-and-check-h264-video) · [Check the measurements](#inspect-the-results)

**A readable record is an unsigned claim.** Anyone can write or copy one. A missing record is inconclusive. This release does not establish authorship, SynthID parity or regulatory compliance. See the [California AI Transparency Act guide](https://openpixelmark.com/california-ai-transparency-act).

## Native CLI

[Verify and install `opm`](docs/cli.md) for Apple Silicon on macOS 15+ or Windows x64. Still images and MP4 metadata need no Python, account or external codec. Video pixel operations use local FFmpeg and ffprobe. The writer checks the compressed export before publishing it to a new path.

```sh
opm read image.png --recover
opm embed source.jpg marked.png --provider Example --system Studio --version 1 --model-id example/model
opm video read clip.mp4
```

Use accurate public labels. A successful pixel read prints the complete JSON record. A miss prints `null`. See the [video limits](docs/cli.md#mark-and-check-h264-video) and [how to compare metadata with decoded pixels](docs/cli.md#add-a-separate-mp4-or-mov-record).

## Blood SDK

[Run a Blood example](docs/blood.md) or use the [native C interface](bp1/native/include/pixelmark.h). On the M1 Max and Core i9-13900KS, the SDK marked and read a 1024 × 1024 image in memory 1.31× faster than the previous SDK. The test excludes file decoding and compression. [See raw timings and reproduce the test](benchmarks/sdk-timing.md).

## Try it locally

If an image must stay on your device, install the SDK first and run `python -m bp1 read image.png --recover` offline. It reads the OpenPixelMark record without sending the file to a server. It cannot look up a creator handle or determine whether an image is a deepfake. The [hosted checker](https://openpixelmark.com/privacy) receives the whole file, including embedded metadata.

Use Python 3.10 or later and an image measuring at least 320 pixels on each side. Run these commands in a virtual environment from the repository root. Replace the example labels with accurate public information.

```sh
python -m pip install .
python -m bp1 embed source.png marked.png --provider Example --system Studio --version 1 --model-id example/model
python -m bp1 read marked.png
python -m bp1 read marked.png --recover
```

The output is JSON. The content UUID identifies a record, never a user account. The timestamp is UTC. The four public labels share a total of 111 UTF-8 bytes. Keep personal data, file paths and secrets out of them. The output PNG contains a pixel disclosure and should be saved separately from the original. Do not rely on the original file metadata surviving conversion.

The optional recovery pass examines orientation, geometry, filtering and repeated copies. A separate aligned reconstruction attempt needs at least 640 pixels per side and at most eight megapixels. It can take considerably longer. CRC and error correction check internal consistency. Failed records yield no partial labels.

### Video frames

Use one record and the same frame count for the clip. The application supplies and encodes an ordered sequence of 8-bit RGB or RGBA NumPy arrays.

```python
from bp1 import payload, watermark

record = payload.new_record("Example", "Studio", "1", "example/model", "created")

def mark_clip(frames, record):
    return [watermark.embed(frame, record, frame_index=i, frame_count=len(frames))
            for i, frame in enumerate(frames)]

def read_clip(decoded_frames):
    return watermark.extract_video(iter(decoded_frames), try_recovery=True)
```

Check the decoded export. Compression, cuts, edge crops and color changes can defeat recovery. Some images show fine texture. Some clips show chroma blocks or flicker and can grow in size. This code does not process audio.

### MP4 and MOV metadata

Use the [local MP4 utility](docs/mp4.md) to store a second copy of the same public record in a new file without re-encoding video or audio. It reuses reserved header space when available or appends 208 bytes. You can compare the result with a separately decoded pixel record. Metadata alone cannot prove a watermark survived. Remuxing can remove it.

```sh
python -m bp1.mp4 add input.mp4 output.mp4 record.json
python -m bp1.mp4 read output.mp4
```

## ComfyUI image watermarking and PNG signing

Install [OpenPixelMark from Comfy Registry](https://registry.comfy.org/nodes/comfyui-openpixelmark) or use the [tested 0.1.2 node release](https://github.com/artokun/ComfyUI-OpenPixelMark/releases/tag/v0.1.2). On stock ComfyUI, connect **Watermark Image** after your last edit and before **Save Image**. The [node guide](https://github.com/artokun/ComfyUI-OpenPixelMark#readme) covers optional creator signing, which requires authorization and upload permission. The pixel record itself is unsigned.

[Download the three example workflows](https://github.com/artokun/ComfyUI-OpenPixelMark/tree/main/example_workflows) or [watch a generated PNG go through the AI watermark checker](https://openpixelmark.com/comfyui). For provider integrations, see the [California AI Transparency Act and SB 1000 checklist](https://openpixelmark.com/california-ai-transparency-act#providers). A successful readback cannot establish legal compliance.

The released standalone custom nodes work with stock ComfyUI; no VAE Decode or frontend patch is required. Installing them does not watermark existing workflows by itself. Add the watermark node explicitly after the final image-producing step and verify the saved PNG offline with `python -m bp1 read final.png --recover` (see [Try it locally](#try-it-locally)). The earlier [VAE Decode](https://github.com/Comfy-Org/ComfyUI/pull/18739) and [frontend Settings](https://github.com/Comfy-Org/ComfyUI_frontend/pull/26210) proposals were closed unmerged.

## Hosted usage and privacy

Local SDK operations, including video watermarking, work offline and send no usage reports. The hosted checker processes the full image in memory. It keeps [daily aggregate counts](https://openpixelmark.com/privacy#counts) for service usage, processing, detections, signing and recognized model families. The reporting table contains no images, raw labels, file identifiers or account details. Browser signing reports are optional and off by default.

Repeated checks count again. The totals cannot identify unique files or tell which signed files came back. Provider and model categories reflect embedded claims. A verified signature identifies a registered signing key and does not validate the model claim.

## Contact

Email [contact@openpixelmark.com](mailto:contact@openpixelmark.com) for privacy, legal or public agency inquiries. Use [GitHub Issues](https://github.com/artokun/openpixelmark/issues) for public bugs and feature requests. Keep sensitive media, credentials and personal details out of public reports. See [how we handle email](https://openpixelmark.com/privacy#contact).

## Inspect the results

| Test | Outcome | Scope |
| --- | --- | --- |
| [Public SDK video replay](benchmarks/video.md#public-sdk) | 0/6 exact at CRF 23, 6/6 at CRF 28, 0/24 alternating-frame subsets | One synthetic clip, six records. [Run it locally](benchmarks/video_sdk.py). |
| [Blood video port](benchmarks/video-blood.md) | Median writer time fell from 5.23 s to 1.23 s. All eight MP4s matched byte for byte. | Private prototype, one-second clips. Reader matched 416 archived checks. The same visual defects remain. [Timings](benchmarks/video-blood.csv). |
| [Encoder-aware video prototype](benchmarks/video-encoder.md) | Recovered 64/64 core records and 104/104 overlapping half-second cuts. Only 9/64 core files passed every numeric check. | Four simulated camera moves. All nine passes came from one scene with visible mottling. [Per-file measurements](benchmarks/video-encoder.csv). |
| [Motion-tracked video prototype](benchmarks/video-motion.md) | Build B recovered 32/32 core records and 52/52 half-second cuts. Growth stayed under 5% on 31/32 core files. | Two new simulated camera moves. No core file exceeded 46 dB after decoding. Faint mottling remained. [Per-file measurements](benchmarks/video-motion.csv). |
| [Learned video prototype](benchmarks/video-learned.md) | Build C recovered 32/32 core records and 52/52 half-second cuts. 0/32 core files passed every numeric check. | Two new one-second clips. Visible patches remain. [All three blind runs](benchmarks/video-learned.csv) · [Pattern timing](benchmarks/video-learned.md#why-changing-pixels-changes-the-file-size) |
| [Adaptive video prototype](benchmarks/video-adaptive.md) | Build B recovered 32/32 core records and all 52 half-second cuts. Only 8/32 core cases met all numeric targets. | Two one-second scenes. Visible patches remain. See [paired size and decoded quality](benchmarks/video-adaptive.csv). |
| [20-frame video prototype](benchmarks/video-temporal.md) | 32/32 exact and 16/16 planned trims recovered. Only 1/32 core files also cleared both post-encode limits. | Two new scenes. All 52 overlapping half-second windows decoded after a second encode. Three cleared both limits. A visible patch remains. |
| [Two-pair video prototype](benchmarks/video-pairs.md) | 32/32 exact in each of two blind rounds. 64/64 clear controls. | All eight first exports exceeded 46 dB before encoding and grew under 5%. Seven edits exceeded 5%. Trimming the first two frames lost all eight records. |
| [Earlier experimental video border](benchmarks/video.md#experimental-border) | 30/32 exact on development clips. On two new scenes, 17/32 exact plus four content IDs. | The new scenes missed 46 dB. See the [per-file results](benchmarks/video-lab.csv) for frame drops, interpolation, crops and resizing. |
| [R6 image prototype](benchmarks/image-r6.md) | 44/44 masters passed six exports and two consecutive SD 1.5 VAE round trips on both RTX 4090 and 5090. Minimum 46.326 dB before reconstruction. | 14 scene families. Only 463/1,100 additional edits recovered the full record. All four crop conditions failed. |

The prototypes are research builds outside this SDK. The stronger results do not apply to the public codec, hosted checker or ComfyUI release.

### Historical results

The studies below tested the [earlier in-tree prototype](https://github.com/artokun/ComfyUI/tree/41d5e0cd340be59bf74b34f9b3b435ad48e8cdbb/comfy_extras/image_provenance). Its Save and Preview repair paths are not part of the released standalone node pack. The [marked sample and control](https://github.com/artokun/ComfyUI-OpenPixelMark/releases/tag/v0.1.1) are from the released node pack.

- [VAE reconstruction and partial recovery](https://github.com/artokun/ComfyUI/tree/2bd40c059fe75d82de8141b978d2ce40aba65224/provenance-evidence/v4) reports 8/18 full records after an SD 1.5 round trip with embedding disabled and zero detections on 18 matched controls.
- [Non-exhaustive still-image failures](https://github.com/artokun/ComfyUI/blob/2bd40c059fe75d82de8141b978d2ce40aba65224/provenance-evidence/v4/blind/DEFEATS.md) records 518/599 exact with recovery, 379/599 by default. The edits reuse a few scenes.
- [Video failures](https://github.com/artokun/ComfyUI/blob/2bd40c059fe75d82de8141b978d2ce40aba65224/provenance-evidence/v4/blind/VIDEO.md) and [matched decode measurements](https://github.com/artokun/ComfyUI/tree/2bd40c059fe75d82de8141b978d2ce40aba65224/provenance-evidence/v3) cover the earlier writer.

## Build and test

```sh
python -m pip install '.[test]'
python -m pytest -q
```

The repository includes [Blood source and rebuild instructions](BUILD.md), [CLI checksums](bin/SHA256SUMS), [SDK library checksums](bp1/native/SHA256SUMS) and a NumPy fallback for other platforms. Set `OPM_CLI` to the absolute executable path to include the native command tests. The [reader service and interface](reader/README.md) are optional.

## License and origin

The code is distributed under the [GNU GPL version 3](LICENSE) (GPL-3.0-only). Self-hosting and commercial use under the license have no audience threshold. Hosted plans and support are separate services. The public build has no private dependency.

The initial four codec modules and tile implementation came from the [BP1 proposal](https://github.com/artokun/ComfyUI/tree/41d5e0cd340be59bf74b34f9b3b435ad48e8cdbb/comfy_extras/image_provenance). On 2026-12-29 this distribution separated them from the ComfyUI graph adapter, adjusted the test imports, and added a standalone command line and a portable service example. Earlier grants and third-party terms remain in force. See the [Blood MIT notice](bin/notices/blood/LICENSE), [Unicode notice](bin/notices/blood/UNICODE-LICENSE.txt) and [third-party credits](bin/notices/blood/THIRD-PARTY-NOTICES.md). Other installed dependencies retain their own licenses.
