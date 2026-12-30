# Can a video watermark survive trimming?

**The 20-frame prototype recovered the complete record in all 32 core cases, all 16 planned trims and all four plain re-encodes. Only one of the 32 core cases also exceeded 46 dB after decoding and stayed below 5% growth.** A visible patch remains. This build is experimental.

[Download the 156 matched measurements and file hashes](video-temporal.csv) · [Compare the earlier four-frame experiment](video-pairs.md) · [See what the public SDK does](video.md#public-sdk)

The earlier writer lost every record when the first two frames were removed. The new writer divides a record into eight coded groups. Each group occupies a pair of frames. The last two pairs repeat the first two groups at reduced strength so a late cut has a second chance to recover them. The reader combines evidence across the surviving frames and returns a record only when all fields pass the consistency checks. It reads decoded pixels without relying on the MP4 header.

## Three blind rounds

Each round used a different experimental build and two new one-second scenes. Each scene had two H.264 exports, each with its own record. Twelve edits reused each export. The results describe four original exports per round. Comparing rounds cannot isolate the effect of changing the writer.

| Build | Frames changed | Core exact | Trims exact | Plain re-encode exact | Clear controls | Under 5% growth | Peak growth |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| clusters | 5–20 | 32/32 | 16/16 | 4/4 | 52/52 | 45/52 | +10.25% |
| sine | 3–18 | 32/32 | 16/16 | 4/4 | 52/52 | 49/52 | +10.88% |
| wrap | 3–22 | 32/32 | 16/16 | 4/4 | 52/52 | 26/52 | +18.16% |

## Picture quality

Before compression we compare the marked frames to the original source. After compression we compare decoded marked and unmarked outputs of the same edit. Both use 8-bit luma PSNR with peak 255. The second measurement includes encoder decisions. A high whole-frame score can hide a conspicuous local change.

| Build | Before encoding in dB | Worst source frame in dB | Decoded in dB | Decoded above 46 dB | All three limits met |
| --- | ---: | ---: | ---: | ---: | ---: |
| clusters | 50.30–50.49 | 47.94 | 36.71–44.13 | 0/52 | 0/52 |
| sine | 49.21–49.86 | 46.91 | 41.05–47.11 | 3/52 | 1/52 |
| wrap | 48.83–49.24 | 46.97 | 40.46–48.10 | 26/52 | 2/52 |

The last column requires an exact eight-field record, a clear control, decoded PSNR strictly above 46 dB and growth strictly below 5% on the same file pair. We compare complete MP4 byte counts against the unmarked file produced by the same operation and encoder settings. Each limit is checked before rounding.

## Twenty marked frames

| Operation | Exact | Under 5% | Largest change | Decoded in dB | All limits |
| --- | ---: | ---: | ---: | ---: | ---: |
| First export | 4/4 | 2/4 | +10.69% | 41.85–47.41 | 0/4 |
| Alternate frame drops (both parities) | 8/8 | 4/8 | +9.08% | 40.84–47.42 | 0/8 |
| Irregular frame drops | 4/4 | 3/4 | +5.26% | 41.98–47.23 | 1/4 |
| Adjacent averages only | 4/4 | 2/4 | +6.71% | 42.95–48.10 | 0/4 |
| Downscale to 640 × 360 | 4/4 | 0/4 | +7.80% | 44.21–46.93 | 0/4 |
| Crop 8 pixels per side | 4/4 | 2/4 | +9.68% | 41.11–47.26 | 0/4 |
| Crop and restore original size | 4/4 | 2/4 | +10.34% | 41.21–47.28 | 0/4 |
| Remove first two frames | 4/4 | 2/4 | +16.02% | 40.65–47.02 | 0/4 |
| Remove first six frames | 4/4 | 2/4 | +15.93% | 40.52–47.02 | 0/4 |
| Remove last six frames | 4/4 | 2/4 | +16.31% | 41.36–47.10 | 0/4 |
| Keep middle 12 frames | 4/4 | 3/4 | +13.77% | 40.46–46.58 | 1/4 |
| Plain second encode | 4/4 | 2/4 | +18.16% | 41.34–47.28 | 0/4 |

## Half-second trims at every starting frame

We re-encoded all 13 possible 12-frame windows of each of the four final exports at the original 24 fps and CRF. The reader recovered all 52 full records, and all 52 unmarked controls were clear. Adjacent windows share 11 frames. The four middle windows duplicate the earlier center trims byte for byte. These are supplementary measurements on the same two scenes.

| Scene | Exact | Under 5% growth | Decoded above 46 dB | All limits | Largest increase |
| --- | ---: | ---: | ---: | ---: | ---: |
| Mountain pan | 26/26 | 26/26 | 0/26 | 0/26 | 3.74% |
| Graphic zoom | 26/26 | 3/26 | 26/26 | 3/26 | 15.12% |
| Combined | 52/52 | 29/52 | 26/52 | 3/52 | 15.12% |

[Inspect every window, byte count, decoded quality measurement and file hash](video-windows.csv)

Separately, on the same four development clips at CRF 28, direct reads of every half-second window went from 40/52 with the sine build to 52/52 with the repeat schedule. All 52 also decoded after a second encode, with 41/52 under the size cap. Repeating just one marked frame 24 times yielded no record in 80 trials. The tests do not establish a minimum duration for arbitrary videos.

## Same-scene replay

After scoring, we ran all three frozen builds on the final round’s graphic and mountain scenes, using identical records and encoder settings. The replay reproduced all 52 marked file hashes for the 20-frame build. Each build read 52/52 records. Growth stayed under 5% on 29/52 for clusters, 26/52 for sine and 26/52 for wrap. On the same inputs, the high size pass rate from the second blind round did not hold. Scene choice matters. Timing, placement and strength changed together between builds.

## Where it breaks

The last round paired a mountain pan with a simple graphic. The mountain stayed below 5% growth in 24 of 26 comparisons. Both half-size exports exceeded the limit. The graphic stayed under 5% in just 2 of 26. Its CRF 28 second encode increased from 37,464 to 44,267 bytes, a gain of 18.16%. Summing file sizes would hide failures on small inputs.

On two development clips of the same lighthouse, a mottled 96 × 96 patch was visible against the water and hillside. The mean local flicker increased in all eight matched development exports compared with the preceding 16-frame sine build. We measured the maximum 32 × 32 luma error change at each frame transition, then averaged over the clip. These targeted observations are separate from a viewer study.

The 20-frame build also missed eight records in a 260-case development replay. All eight misses occurred on a moving zone plate or Mandelbrot zoom at CRF 28. The blind set is too small to establish a general recovery rate.

## Test protocol

- Each round used simulated camera movement on two previously unused ComfyUI Stable Diffusion 1.5 stills. The first pair shows a cave and fibers, the second a sunset and a bicycle, the third a graphic and mountains. These one-second clips do not cover natural motion, longer timelines, scene cuts or learned interpolation.
- Each source contains 24 frames at 1280 × 720, 24 fps, 8-bit YUV 4:2:0. The writer changes luma. Frame ranges in the tables start at one. The first two builds change 16 frames. The third changes 20.
- Each round locked its inputs, four random claims, encoder settings and controls before testing. A separate reader received shuffled, anonymized clips and a fixed profile. Predictions were hashed before comparison with the answer key. There were no partial records, wrong claims or reader errors in the three primary rounds.
- A full read matches provider, system, version, model ID, action, assistive flag, UUID and timestamp. The four text labels share a 32-byte UTF-8 limit. These unsigned claims do not establish authorship or prove the entire video is intact.
- Each MP4 used libx264 medium, four threads, CRF 23 or 28, without audio. Each edit starts from the decoded first export and is independently encoded again at the same CRF. The 32 core cases consist of the first export and seven edits per source and CRF. Frame drops retain 12 frames, the midpoint test keeps only 23 adjacent averages, and spatial resizing uses Lanczos. The extra trims and plain re-encode keep 24 fps.
- In the CSV, pre-encode quality and the number of changed frames refer to the original writer pass. These fields are blank on edits. The paired decoded measurement and byte counts are specific to each row.

### Frozen build identifiers

| Build | Reader and writer SHA-256 |
| --- | --- |
| clusters | `53daaf2a9e979488b5bfa4d194c1178844c9e91f849207592726158124d14cca` |
| sine | `fa7dc5bcc63af9417172e8c9b44986bb3b9b96f3426f6f9804171508f923b56b` |
| wrap | `a249cf58512c63711d86ec5698a3871988d5a994bcce32949ccff2e6e2ac97a9` |
