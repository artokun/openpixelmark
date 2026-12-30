# Use the Blood SDK directly

[Run the example](../examples/blood/main.blood) with Blood 0.0.26 from the repository root. Its only input is a fixed test record. It checks every byte after reading a still and a sequence of six frames. No Python runtime or external media is necessary. Run the first command once to fetch the workspace's [locked image dependency](../package.lock).

```sh
blood pkg fetch
blood build demo.main --offline --release --opt 3 -o demo
./demo
```

The example imports the local `pixelmark` package. The [C header](../bp1/native/include/pixelmark.h) provides the same operations through the prebuilt libraries. Blood code calls the underlying functions directly. The C entry points live in [abi.blood](../bp1/native/abi.blood).

## Data contract

Supply tightly packed, interleaved RGB or RGBA bytes, 320 to 65,536 pixels per side and at most 64 million pixels. Height follows from the buffer length, channel count and width. Make a writable copy before marking. A failed write may have already changed the buffer. Never publish it. Alpha passes through unchanged.

The unsigned BP1 body occupies 140 bytes. Bytes 0–2 contain ASCII BP1. Byte 3 stores the altered flag in bit 0 and the assistive flag in bit 1. Bytes 4–7 contain unsigned big-endian UTC seconds since the Unix epoch. Bytes 8–23 hold a UUIDv4. The next four bytes specify the UTF-8 lengths of the provider, system, version and model ID in that order. Concatenate those strings into at most 111 bytes starting at offset 28. Zero-fill all remaining bytes. Hosts must check label policy and semantic validity before displaying a result. Never include private data or use CRC as proof of identity.

| Blood call | C symbol | Contract |
| --- | --- | --- |
| `bpwire.encode` / `bpwire.decode` | `bp1_encode` / `bp1_decode` | Convert between a 140-byte body and a 184-byte packet with CRC and 40 parity bytes. Erasures are distinct byte positions. |
| `pixelmark.embed_image` | `bp1_embed` | Set video, frame and count to zero for a still. For a clip set video to one, use a zero-based frame and supply the total frame count. Count zero at this boundary means unknown. |
| `pixelmark.extract_image` | `bp1_extract` | Enable crop search with search = 1. Set views = 1 to include rotations and reflections. |
| `pixelmark.retry` | `bp1_retry` | Try reconstruction, tile consensus and alternate profiles on the original grid, up to 8 MP. The three signed 32-bit outputs supply method, step and texture. |
| `pixelmark.step_frame` / `pixelmark.finish_video` | `bp1_video_step` / `bp1_video_finish` | Supply one zeroed 140-byte buffer and one zeroed array of doubles per clip. Keep both through the final call. Use 9,607 doubles in normal mode and 999,649 in extended mode. |
| `pixelmark.mp4_step` | `opm_mp4_step` | Incrementally inspect a top-level MP4 box. See the [scanner protocol](../bp1/native/mp4_layout.blood) and [container format](mp4.md). |

Except for the MP4 scanner, 1 means success, 0 means no usable result or a conflict, and negative status indicates an invalid call. During video reading, 1 means continue until finish. Use a record only after a successful final call. In C, check `blood_last_trap_code()` immediately after every call. A trapped operation can also return zero. Lengths count elements of the pointed-to type. Keep every writable buffer disjoint from all other arguments and do not change shared inputs while a call is in progress.

## Python integration

The Python adapter supplies validated public labels, file operations and NumPy arrays. Pillow performs the Python recovery path's geometric transforms and filtering. Native code checks the resulting hypotheses. On platforms without a listed binary the portable implementation remains available. The Python API uses `None` for an unknown frame count and rejects explicitly nonpositive counts. When byte confidences tie, both backends prioritize the earlier packet byte.
