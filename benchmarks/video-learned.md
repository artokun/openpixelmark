# Learned video watermarking under H.264 compression

**The latest reader recovered 32/32 core records and all 52 half-second cuts. No core file passed every requirement.** Growth stayed below 5% on 21/32 core files. None exceeded 46 dB after decoding, and localized patterns remain visible. This prototype is experimental. The public SDK is unchanged.

[Blind measurements](video-learned.csv) · [Same-file and same-scene replays](video-learned-replays.csv) · [How timing affects file size](#why-changing-pixels-changes-the-file-size) · [Public SDK results](video.md#public-sdk)

## What passed

Each row counts individual files. A numeric pass requires an exact match on all eight fields, a clear control, luma PSNR above 46 dB both before and after compression, and a size increase below 5%. For the decoded comparison, we match each marked file against an unmarked export with the same edits and encoder settings. We used a peak of 255 and tested the unrounded values. Passing the visual review is a separate requirement.

| Build | Cases | Exact | Clear controls | Decoded >46 dB | Growth <5% | Numeric passes | Peak growth |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | Core | 32/32 | 32/32 | 16/32 | 16/32 | 0/32 | +20.50% |
| A | Extra edits | 20/20 | 20/20 | 10/20 | 8/20 | 1/20 | +20.97% |
| A | 12-frame windows | 52/52 | 52/52 | 26/52 | 26/52 | 2/52 | +18.40% |
| B | Core | 29/32 | 32/32 | 15/32 | 32/32 | 13/32 | +3.92% |
| B | Extra edits | 19/20 | 20/20 | 8/20 | 20/20 | 7/20 | +2.47% |
| B | 12-frame windows | 49/52 | 52/52 | 14/52 | 52/52 | 13/52 | +4.62% |
| C | Core | 32/32 | 32/32 | 0/32 | 21/32 | 0/32 | +10.66% |
| C | Extra edits | 20/20 | 20/20 | 0/20 | 20/20 | 0/20 | +4.71% |
| C | 12-frame windows | 52/52 | 52/52 | 0/52 | 48/52 | 0/52 | +6.55% |

Four core cases per run are first exports. C recovered all 28 core records after a second encode, with 18 files under the size limit. All 16 planned trims and all four plain re-encodes yielded the full record and stayed under 5% growth. None exceeded 46 dB after decoding. The four overlapping cuts above 5% growth came from Citrus at CRF 28, starting at offsets 1–4. All unmarked controls were clear across the three runs. There were no partial or incorrect records.

## First exports

| Build | Scene | CRF | Altered frames | Before (dB) | Worst frame before (dB) | Decoded (dB) | Growth |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | Stones | 23 | 16 | 48.71 | 46.60 | 39.21 | +0.35% |
| A | Stones | 28 | 16 | 48.56 | 46.38 | 37.89 | -0.09% |
| A | Streak | 23 | 16 | 49.16 | 47.14 | 48.62 | +11.24% |
| A | Streak | 28 | 16 | 49.26 | 47.19 | 48.74 | +11.81% |
| B | Glider | 23 | 6 | 55.60 | 49.58 | 49.27 | +2.87% |
| B | Glider | 28 | 6 | 55.65 | 49.63 | 47.74 | +1.30% |
| B | Twines | 23 | 16 | 48.50 | 46.43 | 40.59 | +1.31% |
| B | Twines | 28 | 16 | 48.44 | 46.42 | 40.05 | +1.89% |
| C | Citrus | 23 | 16 | 48.50 | 46.51 | 43.01 | +2.74% |
| C | Citrus | 28 | 16 | 48.41 | 46.38 | 43.56 | +5.73% |
| C | Cosmos | 23 | 16 | 48.34 | 46.46 | 42.11 | +0.85% |
| C | Cosmos | 28 | 16 | 48.50 | 46.46 | 40.98 | -0.22% |

**Visual review failed.** In both A and B, we found visible patches on seven of eight selected pairs. Build B’s two plane exports passed the numeric requirements, yet a rounded patch was visible in the sky above the left wing. In C, six of eight pairs showed visible squares, including all four first exports. We compared targeted native-size paused frames. The sample cannot measure the fraction of frames affected or how often viewers would notice the mark in motion.

### Where the decoded error appears

For C’s four initial exports, **70.9–81.0% of the decoded squared error fell outside the areas the writer changed**. For each source frame, we drew the smallest rectangle containing all altered samples. We counted all error on untouched frames as outside. The encoder can make different prediction and quantization decisions elsewhere in a clip after a local change.

As a diagnostic, we removed all error inside those rectangles from the measurement. The remaining error alone still yielded only 41.90–45.06 dB on these four exports. This calculation does not predict the result of encoding a weaker mark. The original scores stand. [Per-export error measurements](video-error-regions.csv)

## What failed and what changed

**A** recovered every record. On the core tests, all 16 sky files exceeded the size limit while all 16 stone files fell below the decoded quality threshold. Overall byte growth across those 32 files was only 1.62%. That average hid every individual failure.

**B** changed how the writer handles a bright sky. It kept file growth below 5% on all 104 reported rows in its blind round. It lost the full record on seven files, all from Glider at CRF 28. Those were the adjacent-frame averages, downscale, crop followed by restoration, removal of the last six frames, and half-second cuts starting at offsets 0, 1 and 4. The offset 1 cut scored 45.99965 dB, slightly below the threshold. None of the textured Twines files cleared 46 dB after compression.

**C** kept B’s writer and added a fallback to the reader. The reader looks for a consistent signal over three to six frames. It estimates the background from the other frames in the same clip, subtracts it and retries the full record with checksum verification. Both new scenes used the moving pattern, so this round tests the combined reader on new footage. The evidence that the fallback helps the quiet mode comes from the replay below.

### Replays on previously scored files

These replays are development measurements. Each step uses the same scenes as its comparison.

| Comparison | Core exact | Core numeric passes | Extra numeric passes | Window numeric passes |
| --- | ---: | ---: | ---: | ---: |
| A → B on A’s scenes | 32 → 32 | 0 → 7 | 1 → 4 | 2 → 13 |
| B → C on B’s files | 29 → 32 | 13 → 15 | 7 → 8 | 13 → 14 |

B reduced 49 of the 52 sky files on A’s scenes. At CRF 28 the first sky export went from +11.81% to +4.65%. At CRF 23 it went from +11.24% to +7.90%. B produced byte-identical marked files on Stones. C recovered all seven of B’s misses without changing the files and returned no record on all 104 matched controls. Replays leave the original blind scores intact.

## Why changing pixels changes the file size

The writer modifies existing luma samples. The raw frame dimensions and sample count stay the same. An encoder at a fixed CRF can still spend more bits representing the new detail. A screen-fixed pattern can also disagree with motion in the scene. Changing the pattern every frame usually makes prediction harder.

We tested timing separately from recovery. On eight earlier clips at CRF 23 and 28, we changed only a centered 192 × 192 region. A sequence of spatially smoothed random patterns had the same value histogram and 3.97 luma levels RMS per frame. Each pattern lasted for 24, six, two or one frame. There was no record in these patterns. Each column shows median MP4 growth over 16 matched exports against the corresponding unmodified encode.

| Frames per pattern | First export | After another encode |
| ---: | ---: | ---: |
| 24 | +8.03% | +5.95% |
| 6 | +10.26% | +9.43% |
| 2 | +10.84% | +10.87% |
| 1 | +16.55% | +15.90% |

Changing the pattern every frame cost more than holding it still in 14 of 16 comparisons on each pass. Both exceptions were the mountain pan at different CRFs. At CRF 28, the sky clip Flight grew 13.84% with one pattern and 47.95% with independent patterns. Summit grew 29.89% and 15.67% respectively. [Timing measurements](video-cadence.csv) include whole MP4 sizes in bytes and first-export video packet bytes by frame type. The latter omit container overhead.

We also tested whether removing existing texture could offset the new detail. We subtracted 55% of a local high-frequency residual, capped at five luma levels, in the earlier adaptive writer’s active areas. On 16 development clips at two CRFs with three outputs each, this saved bytes in 63 of 96 files. Six stayed the same and 27 grew. The combined size fell by 13,978 bytes out of 9,634,641, about 0.15%. Exact reads fell from 95 to 94. [Matched texture tests](video-texture.csv) cover the first export, half resolution and the middle 12 frames.

## What the learned writer does

A small neural network adjusts pixel changes using local texture, brightness and variation between frames. We trained it on paired crops from 14 earlier scenes with measured H.264 errors. Its loss penalizes local distortion, flicker and changes to the encoded signal. An ensemble ranks placements and strengths on moving footage. It learned from 144 trial writes across 12 of those scenes, with six choices and two CRFs. We retained three choices after the others lost records. The model sees no control export or CRF at inference.

All three builds write one unsigned BP1 record per 24 frames. The compact representation uses 400 bits including its checksum, with a 488-bit fallback and a 32-byte total limit for the four text fields. Error correction expands these values into a longer codeword.

- On stable, low-detail footage, a 576-bit codeword can stay in one area for frames 10–15. Even a 12-frame cut at the very beginning or end includes three of those frames. The primary quiet mode caps changes at seven luma levels.
- On other footage, the writer places an 896-bit codeword across four pairs on frames 5–12, then repeats those groups on frames 17–24. The assignment repeats after 12 frames. Individual pixel changes depend on the local image. Changes can reach 22 levels.
- Build B adds a second check before falling back to motion mode. It removes the local mean brightness during analysis to recognize stable bright regions. That path uses a wider, 224 × 224 area and caps the change at six levels. It preserves the six-frame schedule.

An alternative learned writer distributed a static signal across the frame in 16-pixel cells. We tested two quantization steps, 1.25 and 2.5 luma levels, with a maximum of 1,800 selected cells. It recovered 17/24 and 22/24 development records respectively. No case at either setting combined recovery, quality and size. On Beacon, shifts of at most three levels at the smaller step increased the first CRF 28 file by 97.5%. Spreading a weaker signal can still increase the bitrate substantially.

## Test protocol and limits

- Each round used two new one-second 1280 × 720 clips at 24 fps, with simulated camera motion over distinct ComfyUI stills. Each scene had a different record per CRF. Only replays on the same footage isolate the effect of changing builds.
- We locked the inputs and controls, froze the candidate, then shuffled marked and unmarked clips for a separate reader. It received decoded luma alone. Predictions were sealed before scoring. There was no reference video, registry, audio, signature or container payload in the reader.
- The first export used libx264 medium at CRF 23 or 28 with four threads and YUV 4:2:0. Each edit started independently from that export and used the same encoder settings on both sides.
- The eight core operations were the initial export, keeping even frames, keeping odd frames, keeping an irregular half, keeping only adjacent frame averages, reducing to 640 × 360, cropping eight pixels off each edge, and restoring the crop to the original size. The extras were a plain re-encode and four trims. We removed the first two, first six or last six frames, or kept the middle 12.
- Each of the four parent exports also yielded all 13 possible 12-frame cuts, re-encoded at 24 fps. Adjacent cuts share 11 frames. The four center cuts duplicate earlier extra cases. Each round has 100 distinct pairs across 104 reported rows. Window offsets are zero-based.
- A successful read establishes that the reader recovered a record. It cannot establish authorship, frame-by-frame continuity or the absence of other edits. These trials do not cover long footage, live action, scene changes, other codecs or learned interpolation. We have no claim of production readiness.

## Experiment identifiers

The CSVs contain measurements and file hashes. The research builds and test footage remain separate from the public SDK. The fields checked were provider, system, version, model ID, assistive flag, action, UUID and timestamp.

| Build | Frozen module SHA-256 |
| --- | --- |
| A | `2aef686928eb9c872a9b9aed924b148f0ed4b00c10b2d684f5a605ccadb017db` |
| B | `af7731c81b01df41f456d3c2ea60caad2e7f75c2635a8c89410b342a4a976689` |
| C | `85c2ca8da885985fcdd97fe65d6c97b5e8065b2a5650441a8e931204a9af8d9e` |
