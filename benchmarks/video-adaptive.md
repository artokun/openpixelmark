# Adaptive video watermarking after H.264 compression

**The second blind build recovered 32/32 core records and all 52 half-second cuts. Only 8/32 core cases met the recovery, quality and size targets together. The mark was visible in both scenes.** Neither experimental build qualifies for release.

[Download the matched measurements and file hashes](video-adaptive.csv) · [Earlier 20-frame build](video-temporal.md) · [Public SDK results](video.md#public-sdk)

Both builds carry the same eight fields in luma. In a stable, low-detail region, the writer can hold a 576-bit error-corrected word across frames 11–24. For other footage it splits an 896-bit word across four frame pairs, then repeats it. The [previous design](video-temporal.md) used 1,024 coded bits. The bit count describes the distinct codeword. It does not measure file growth, the number of altered pixels or how many times each bit is written.

## What passed

A full read must match provider, system, version, model ID, action, assistive flag, UUID and timestamp. A control is clear when the reader returns no record or ID. A numeric pass requires both outcomes, pre-encode and paired decoded luma PSNR above 46 dB, and MP4 byte growth below 5% on that pair. We checked the strict inequalities before rounding. Visual review is a separate requirement.

| Build | Cases | Full reads | Clear controls | Decoded >46 dB | Growth <5% | Numeric passes | Peak growth |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | Core | 31/32 | 32/32 | 16/32 | 27/32 | 11/32 | +8.00% |
| A | Extra edits | 20/20 | 20/20 | 10/20 | 19/20 | 9/20 | +5.37% |
| A | Half-second windows | 52/52 | 52/52 | 26/52 | 47/52 | 21/52 | +25.30% |
| B | Core | 32/32 | 32/32 | 16/32 | 24/32 | 8/32 | +9.65% |
| B | Extra edits | 20/20 | 20/20 | 10/20 | 14/20 | 4/20 | +17.75% |
| B | Half-second windows | 52/52 | 52/52 | 26/52 | 39/52 | 13/52 | +31.25% |

Each round used a different pair of new scenes. The rounds cannot isolate the effects of the changes. A missed the CRF 28 downscale of Lights and returned no fields. After scoring, a change to the way the reader combines timing evidence recovered that file on replay. B includes this change and a softer boundary on the stable signal.

Four core cases per round are first exports. Among the remaining 28 core cases that underwent a second encode, A met all numeric targets in 10 and B in 8. B’s additional edits included 16 planned trims and four simple re-encodes. All 20 records survived. Three planned trims and one simple re-encode also passed both post-encode limits.

## Where size and quality diverge

These are first exports. Before encoding, we compare marked frames against the source. After encoding, we compare the separately decoded marked and unmarked clips. PSNR uses 8-bit luma with peak 255. For a clip, the mean squared error includes every pixel of every frame.

| Build | Scene | CRF | Coded bits | Before (dB) | Worst frame before (dB) | Decoded (dB) | Growth |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | Flight | 23 | 576 | 51.38 | 49.04 | 50.51 | +5.96% |
| A | Lights | 23 | 896 | 48.76 | 46.80 | 43.51 | +1.57% |
| A | Flight | 28 | 576 | 51.35 | 49.01 | 50.72 | +3.88% |
| A | Lights | 28 | 896 | 48.76 | 46.70 | 42.80 | +2.79% |
| B | Beacon | 23 | 576 | 52.90 | 50.56 | 51.42 | +8.09% |
| B | Plants | 23 | 896 | 48.67 | 46.65 | 39.80 | +0.48% |
| B | Beacon | 28 | 576 | 52.87 | 50.53 | 50.80 | +7.57% |
| B | Plants | 28 | 896 | 48.63 | 46.55 | 37.98 | +0.86% |

On Beacon, a smooth sky, every primary case exceeded 46 dB after decoding. Only 12 of 26 stayed below 5% growth. On Plants, all 26 were below 5% growth and none exceeded 46 dB. The largest increase in the supplementary cuts came from frames 12–23 of Beacon at CRF 23. That half-second file grew from 30,783 to 40,404 bytes, or 31.25%.

**Visible artifacts remain.** A targeted comparison found a rounded patch in the sky on both Beacon exports, even above 50 dB. Added texture also appeared on Plants. Selected paused frames can reveal a defect, but they cannot measure how often viewers notice it during playback. We did not run a viewer study.

The decoded measurement includes changes the encoder makes away from the marked area. In a separate development check, increasing one luma sample by one level in frame 1 of a mountain pan changed all 24 decoded frames at CRF 28. The source comparison measured 121.58 dB. The matched exports measured 43.49 dB and the next encode measured 42.64 dB. Three other scene and CRF combinations had identical decoded luma after this one-sample change. We kept the decoded threshold unchanged.

## Replays on earlier footage

On the same graphic and mountain scenes used in the [earlier half-second benchmark](video-temporal.md#half-second-trims-at-every-starting-frame), build A kept all 52 records readable. The count under 5% growth rose from 29 to 52. The count meeting all numeric requirements rose from 3 to 27. On four other development clips at CRF 28, all 52 cuts also remained readable, but only six passed all numeric requirements.

A single frame can carry a whole claim in the stable mode. Repeating one marked frame 24 times produced a full read in all 12 such probes on the graphic and mountain exports. The moving mode returned no record in 96 repetition probes on the four other clips. A successful read does not prove continuity, authenticity or authorship.

## How to interpret the counts

- We used two one-second, 24 fps, 1280 × 720 scenes per round with simulated camera movement over distinct ComfyUI stills. This small sample does not cover live action, long videos, edits across scenes or learned video interpolation.
- Each scene was encoded at CRF 23 and 28 with a different random record per export. We locked inputs, settings and unmarked controls before evaluation. A separate reader received shuffled clips, used decoded luma only, and sealed its predictions before scoring. The reader had no reference video, claim registry or container metadata.
- The core tested the first export, both alternating frame selections, an irregular half of the frames, adjacent averages alone, 640 × 360 downscaling, an 8-pixel crop on every edge, and the same crop restored to 1280 × 720. Extra tests removed the first two, first six or last six frames, retained the middle 12, or simply re-encoded the clip.
- For each edit, we independently decoded the first export and encoded again with the same libx264 medium preset, four threads, CRF and no audio. The size comparison always uses the same edit of the unmarked file. The window test re-encoded all 13 possible 12-frame sections at 24 fps per export. Adjacent windows share 11 frames. The four center cuts per round are byte-identical repeats of earlier tests.
- The CSV uses zero-based window offsets. Each row includes matched byte counts, decoded luma squared error, parent quality, outcomes and hashes. The file contains measurements only. The unsigned prototypes and private clips are outside the public SDK.

| Build | Reader and writer SHA-256 |
| --- | --- |
| A | `217704c0fdf14641220e186ec1f07fc5c616ccce30334f7ba18a59cf944e39de` |
| B | `fc6991fb0854b01e4fb62d288d3ba248cc2938d575033dc76b0fcf5c7f990d6c` |
