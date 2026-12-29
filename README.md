# OpenPixelMark

OpenPixelMark embeds a compact BP1 record in image pixels. You can write, read and test it locally without ComfyUI, a hosted account or a network call. The optional [online checker](https://openpixelmark.com/) reads still images.

**A readable record is an unsigned claim.** Anyone can write or copy one. A missing record is inconclusive. This release does not establish authorship, SynthID parity or regulatory compliance.

## Try it locally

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

def mark_clip(frames):
    record = payload.new_record("Example", "Studio", "1", "example/model", "created")
    return [watermark.embed(frame, record, frame_index=i, frame_count=len(frames))
            for i, frame in enumerate(frames)]

def read_clip(decoded_frames):
    return watermark.extract_video(iter(decoded_frames), try_recovery=True)
```

Check the decoded export. Compression, cuts, edge crops and color changes can defeat recovery. Some images show fine texture. Some clips show chroma blocks or flicker and can grow in size. This code does not process audio.

## Inspect the results

The [ComfyUI integration](https://github.com/Comfy-Org/ComfyUI/pull/18739) is a separate draft. Its decoder, export repair, model selection and workflow settings stay in that repository. The codec here matches its [tested revision](https://github.com/artokun/ComfyUI/tree/41d5e0cd340be59bf74b34f9b3b435ad48e8cdbb/comfy_extras/image_provenance). The integration can run offline without this checkout.

- [VAE reconstruction and partial recovery](https://github.com/artokun/ComfyUI/tree/2bd40c059fe75d82de8141b978d2ce40aba65224/provenance-evidence/v4) reports 8/18 full records after an SD 1.5 round trip with embedding disabled and zero detections on 18 matched controls.
- [Non-exhaustive still-image failures](https://github.com/artokun/ComfyUI/blob/2bd40c059fe75d82de8141b978d2ce40aba65224/provenance-evidence/v4/blind/DEFEATS.md) records 518/599 exact with recovery, 379/599 by default. The edits reuse a few scenes.
- [Video failures](https://github.com/artokun/ComfyUI/blob/2bd40c059fe75d82de8141b978d2ce40aba65224/provenance-evidence/v4/blind/VIDEO.md) and [matched decode measurements](https://github.com/artokun/ComfyUI/tree/2bd40c059fe75d82de8141b978d2ce40aba65224/provenance-evidence/v3) cover the earlier writer.

## Build and test

```sh
python -m pip install '.[test]'
python -m pytest -q
```

The repository includes [Blood source and rebuild instructions](BUILD.md), checksum-pinned libraries for Windows x64 and Apple Silicon on macOS 15+, and a NumPy fallback for other platforms. It also includes an optional [reader service and interface](reader/README.md).

## License and origin

The code is distributed under the [GNU GPL version 3](LICENSE) (GPL-3.0-only). Self-hosting and commercial use under the license have no audience threshold. Hosted plans and support are separate services. The public build has no private dependency.

The four codec modules and the native directory come from the [BP1 proposal](https://github.com/artokun/ComfyUI/tree/41d5e0cd340be59bf74b34f9b3b435ad48e8cdbb/comfy_extras/image_provenance). On 2026-12-29 this distribution separated them from the ComfyUI graph adapter, adjusted the test imports, and added a standalone command line and a portable service example. Earlier grants and third-party terms remain in force. The Blood runtime carries its [MIT notice](bp1/native/BLOOD-LICENSE). Other installed dependencies retain their own licenses.
