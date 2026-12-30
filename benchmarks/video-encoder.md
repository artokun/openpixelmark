# Can encoder feedback keep a video watermark invisible?

**Both blind sets recovered 32/32 core records. Only 9/64 files passed every numeric check. All nine came from one flower scene with a visible patch.** The second set scored 0/32 on decoded quality. The candidate failed visual review on both sets and remains a private experiment. The [public SDK](video.md#public-sdk) uses a different writer.

[Blind results for each file](video-encoder.csv) · [Matched comparison with the earlier writer](video-encoder-replay.csv) · [Writer timings and source fidelity](video-encoder-timing.csv)

## Results on four new scenes

A and B used the same frozen writer and reader on different scenes. Passing requires exact recovery of all eight fields, a clear control, luma PSNR strictly above 46 dB both before encoding and between the two decoded files, and MP4 growth strictly below 5%. We apply thresholds before rounding. Visible artifacts can disqualify any numeric pass.

| Set | Cases | Exact | Clear controls | Decoded >46 dB | Growth <5% | Numeric pass | Peak growth |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | Core | 32/32 | 32/32 | 14/32 | 26/32 | 9/32 | +7.69% |
| A | Extra edits | 20/20 | 20/20 | 7/20 | 15/20 | 5/20 | +7.22% |
| A | 12-frame windows | 52/52 | 52/52 | 14/52 | 41/52 | 14/52 | +7.95% |
| B | Core | 32/32 | 32/32 | 0/32 | 29/32 | 0/32 | +6.34% |
| B | Extra edits | 20/20 | 20/20 | 0/20 | 20/20 | 0/20 | +4.66% |
| B | 12-frame windows | 52/52 | 52/52 | 0/52 | 50/52 | 0/52 | +7.30% |

The 64 core cases include eight first exports. Among the **56 edited re-encodes**, 56 recovered the record, 48 stayed below 5% growth, 12 exceeded 46 dB and eight passed all numeric checks. The worst core score was 38.34 dB on odd frames of Ravine at CRF 23. The largest core increase was 7.69% on a cropped copy of Blooms at CRF 28.

The extra edits split into 32 planned trims and eight plain second encodes. All recovered the record, but only four trims and one plain re-encode cleared every numeric threshold. Among the 104 overlapping half-second windows, 91 stayed under the size limit and 14 passed all numeric checks. All 208 control comparisons were clear. Eight pairs are repeated, leaving 200 distinct pairs from eight parent exports.

## What changed on the same clips?

After scoring, we replayed the [previous motion-tracked writer](video-motion.md) on the same sources, records, encoder settings and controls. The table uses the matched 64 core cases. The replay CSV includes another 32 matched comparisons covering plain re-encoding and three cuts. This retrospective comparison has no separate blind seal.

| Writer | Exact | Decoded >46 dB | Growth <5% | Numeric pass | Median paired dB | Median growth |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Previous (V6B) | 64/64 | 11/64 | 51/64 | 6/64 | 43.30 | +2.34% |
| Encoder feedback (V7) | 64/64 | 14/64 | 55/64 | 9/64 | 43.51 | +2.03% |

The new writer improved paired PSNR on 53 files and reduced size on 44. All three additional passes were Blooms. The median writer time for one second of footage rose from 0.146 s to 5.700 s. V7 includes its internal encoder searches. Both times exclude the final export, which we timed separately only for V6B (median 0.504 s). Jobs ran with different concurrency and copying costs on one Mac. These are indicative component times. The V7 reader alone took a median 0.137 s on core marked clips and 0.236 s on controls, excluding FFmpeg.

## Why the source score can mislead

The source columns compare uncompressed luma before and after marking. The paired decoded column compares the marked export to its identically encoded unmarked control. Compression can change other frames and blocks even when the writer only changes six frames. The timing CSV also compares each first export against the original uncompressed source, which includes ordinary compression loss.

| Set | Scene | CRF | Changed frames | Source dB | Worst source frame dB | Paired decoded dB | Growth |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | Bamboo | 23 | 6 | 55.62 | 49.21 | 42.79 | +0.44% |
| A | Bamboo | 28 | 6 | 53.80 | 47.37 | 42.80 | +0.57% |
| A | Blooms | 23 | 6 | 55.60 | 49.21 | 48.32 | +2.54% |
| A | Blooms | 28 | 6 | 53.82 | 47.42 | 47.36 | +6.76% |
| B | Hearth | 23 | 6 | 55.69 | 49.30 | 45.27 | +0.81% |
| B | Hearth | 28 | 6 | 51.60 | 45.57 | 44.15 | +2.38% |
| B | Ravine | 23 | 6 | 55.57 | 49.16 | 40.08 | +0.26% |
| B | Ravine | 28 | 6 | 52.15 | 45.71 | 39.30 | -0.04% |

The worst decoded frame across the core pairs scored 37.59 dB. Paired, native-size stills showed uneven texture between the flowers at both CRFs, including a file that passed the numeric checks. It remained visible at half resolution. Reviewers also saw changes beside the stove after trimming and an abrupt texture boundary on the river. Still comparisons cannot rule out flicker.

## How we tested

- The writer receives the full 8-bit YUV 4:2:0 source and intended CRF. It changes brightness in frames 10–15, counting from one. It tracks camera movement and uses trial H.264 encodes to adjust the strength of 16 frequency bands. It ranks candidates by recovery, distortion and size. It tests a full export and a half-resolution transcode during selection, plus cuts and alternating frames of a decoded preview. Those transforms were known to the writer. The later test files were encoded separately.
- A separate evaluator locked four generated stills with simulated camera movement and their controls. Each silent clip lasts one second at 1280 × 720 and 24 fps. We used libx264 medium with four threads at CRF 23 and 28. Each scene and CRF had its own unsigned record with provider, system, version, model, content UUID, timestamp, action and assistive-use flag. The four labels share 32 UTF-8 bytes. No creator signature or container metadata was used for recovery.
- The reader received decoded luma from randomized filenames without originals or labels. Predictions were sealed before scoring. Both sets used the same implementation with SHA-256 `ab805a158e97f92f42ec15633a72f09509e3568ec66f41ad22f50124a09ab99c`.
- Core operations were the first export, keeping even frames, keeping odd frames, irregular drops, averaging adjacent frames, resizing to 640 × 360, cropping eight pixels from each edge and restoring that crop to 720p. Each edit starts from the decoded first export. We also removed two or six leading frames, removed six trailing frames, kept the middle 12 frames and did a plain transcode.
- The window test re-encoded every 12-frame slice at offsets 0–12. Offset 6 repeats the middle cut. Every window includes at least three marked frames. A shorter cut may remove the whole mark. These overlapping tests cannot establish robustness on arbitrary trims, natural motion, scene changes or longer videos.
- Paired PSNR is `10 log10(255² × luma sample count / sum of squared differences)`. Growth is `100 × (marked bytes / control bytes − 1)`. The CSV includes byte counts, luma error, frame counts, dimensions and file hashes. These measurements cannot establish regulatory compliance or parity with another system.
