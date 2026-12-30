# Video watermarking across two frame pairs

**The experimental reader recovered all eight fields in 32 of 32 tests, then repeated that result on two more clips.** All 64 unmarked controls returned no claim. All eight first exports exceeded 46 dB before compression and grew less than 5%. Seven later encodes exceeded the size limit. Removing just the first two frames left **0 of 8** first exports readable.

This is an unreleased research build. The [public Python SDK](video.md#public-sdk) uses a different method. The hosted checker and ComfyUI nodes currently handle still images.

[Download all 64 pairs, byte counts, quality measurements and file hashes](video-pairs.csv)

## What passed

The writer and reader stayed unchanged across two blind rounds. Each round tested two one-second scenes at two H.264 settings under eight conditions. Each initial export carried a fresh record. Its seven edits reused that record. The trials share source material and cannot be treated as 64 independent videos.

| Blind round | Full records | Correct ID only | Wrong or missing | Clear controls | All files below 5% growth |
| --- | ---: | ---: | ---: | ---: | ---: |
| Moving ball over a court and simulated tide | 32/32 | 0 | 0 | 32/32 | 27/32 |
| Lantern pan and shore zoom | 32/32 | 0 | 0 | 32/32 | 30/32 |

The second round used simulated camera moves over two distinct Stable Diffusion 1.5 stills generated in ComfyUI. These four clips do not cover live action, longer videos, scene changes or learned frame interpolation.

| Input to the reader | Full records | Clear controls | Below 5% growth | Largest increase |
| --- | ---: | ---: | ---: | ---: |
| First H.264 export | 8/8 | 8/8 | 8/8 | 3.88% |
| Keep even indices | 8/8 | 8/8 | 8/8 | 4.73% |
| Keep odd indices | 8/8 | 8/8 | 8/8 | 3.12% |
| Keep an irregular half | 8/8 | 8/8 | 7/8 | 5.38% |
| Replace all frames with adjacent averages | 8/8 | 8/8 | 8/8 | 4.24% |
| Downscale to 640 × 360 | 8/8 | 8/8 | 4/8 | 8.06% |
| Remove 8 pixels from each side | 8/8 | 8/8 | 7/8 | 5.30% |
| Same crop, restore original size | 8/8 | 8/8 | 7/8 | 5.59% |

The largest size increase came from the lantern pan at CRF 23. After downscaling, its unmarked file occupied 35,262 bytes and the marked version occupied 38,103 bytes. Each size comparison uses the unmarked version of the **same operation** at the same settings.

## Where the mark shows

The writer changes an upper band in four frames per second. A whole-clip average includes the other 20 frames, which are identical before compression. A block pattern is visible on some smooth backgrounds. No viewer study was conducted.

| Scene | CRF | Clip before | Worst frame before | Active area before | Clip after | Byte growth |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Court | 23 | 49.84 | 40.27 | 28.54 | 45.03 | 2.97% |
| Court | 28 | 50.11 | 40.41 | 28.81 | 42.38 | 3.88% |
| Tide | 23 | 47.37 | 37.66 | 26.06 | 41.24 | 1.64% |
| Tide | 28 | 47.43 | 37.49 | 26.12 | 39.03 | 3.47% |
| Lantern | 23 | 49.80 | 39.94 | 28.50 | 43.94 | 1.70% |
| Lantern | 28 | 49.68 | 40.19 | 28.37 | 41.68 | 1.91% |
| Shore | 23 | 49.86 | 40.20 | 28.56 | 35.68 | 0.12% |
| Shore | 28 | 49.88 | 40.15 | 28.58 | 32.93 | 0.60% |

All quality columns use 8-bit luma PSNR in dB, with peak 255 and mean squared error over the specified samples. The 46 dB target applies to the full 24-frame clip against the input **before encoding**. The active area includes all scheduled cells, even where a sample did not change. Restricting the measurement to the four marked frames gives 39.58–42.33 dB. The last quality column compares the two separately decoded exports, which includes differences introduced by the encoder. **None reached 46 dB after encoding.**

## What breaks recovery

The first two frames carry the content ID. The second part completes the record on frames 3–4 or 23–24, depending on the scene. All three scheduled removal patterns retained at least one member of both pairs. A separate trim test removed frames 1–2 from the decoded one-second clips without another encode. The reader returned neither an ID nor a full record on any of the eight exports.

On four development clips, repeating frame 1 gave only the ID. Keeping the four marked frames and replacing the other 20 with unrelated footage preserved the complete record in all four tests at CRF 28. An unsigned record can describe only part of a video. It cannot establish authorship or prove that the rest is intact.

## Test protocol

- Each round locked the source bytes, four records, encoder settings and 32 controls before evaluation. The reader received only decoded luma and a fixed profile in random file order. It had no original video, filenames describing the trials, metadata, answer key or account lookup. Predictions were saved and hashed before scoring.
- An exact read matched provider, system, version, model ID, action, assistive flag, UUID and timestamp. The four text labels share a 32-byte UTF-8 limit in this prototype. Checksums detect errors. They provide no authentication.
- Each clip contained 24 distinct 1280 × 720 frames at 24 fps in 8-bit YUV 4:2:0. Both sides used libx264 medium with four encoding threads at CRF 23 or 28. Each edit independently decoded the first export and encoded the result at the same CRF. Both scaling tests used Lanczos.
- Irregular removal retained zero-based indices 0, 2, 3, 6, 8, 9, 10, 12, 16, 17, 19 and 22. The averaging test kept only the 23 adjacent midpoints, rounded up.
- The CSV includes both file hashes for each pair. Original quality and trim columns apply only to the first exports. A zero in the trim column means no part was recovered. The measurements support arithmetic checks. The experimental code and test media are outside this release.

Frozen writer and reader SHA-256 `c385e01a1bc19eaf549130b652bc32cd0c29ee4aa288e403c94ac03a6a749f9d`.

### Replay of earlier results

We also reused the four [previous test clips](video.md#experimental-border), their original claims and matching first-export controls. The earlier inset version recovered 30/32 on the ComfyUI clips and 17/32 on the procedural clips. The new build recovered 32/32 on each set. All four scenes informed development of this build, so these replay results are separate from both blind rounds.
