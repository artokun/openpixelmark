# Does following camera motion help a video watermark?

**The second prototype recovered 32/32 records. It failed the quality target on all 32 files.** One file also exceeded the growth limit. Both prototypes are private experiments. The [public SDK](video.md#public-sdk) uses a different writer.

[Blind measurements](video-motion.csv) · [Same-scene replays](video-motion-replay.csv) · [Motion-only study](video-tracking.csv)

## Blind results

Each file needs an exact match on all eight fields, a clear unmarked control, whole-clip luma PSNR above 46 dB before encoding and after decoding, and MP4 growth below 5%. Each comparison uses a separately encoded control with the same edits and settings. We apply strict thresholds before rounding. Visible artifacts are a separate reason to reject a build.

| Build | Cases | Exact | Clear controls | Decoded >46 dB | Growth <5% | Numeric pass | Peak growth |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | Core | 31/32 | 32/32 | 7/32 | 27/32 | 3/32 | +11.97% |
| A | Extra edits | 20/20 | 20/20 | 0/20 | 20/20 | 0/20 | +4.45% |
| A | 12-frame windows | 52/52 | 52/52 | 1/52 | 45/52 | 1/52 | +7.00% |
| B | Core | 32/32 | 32/32 | 0/32 | 31/32 | 0/32 | +6.81% |
| B | Extra edits | 20/20 | 20/20 | 0/20 | 20/20 | 0/20 | +2.59% |
| B | 12-frame windows | 52/52 | 52/52 | 0/52 | 52/52 | 0/52 | +2.59% |

A missed the half-resolution version of Fronds at CRF 28. B recovered **28/28** core re-encodes, **16/16** planned trims and **4/4** plain re-encodes. Its core results ranged from 35.72 to 42.39 dB after decoding. The only oversized core file was Aerial at CRF 23 with adjacent frames averaged, up 6.81%. The two runs used different scenes. The difference between their scores cannot be attributed to the change in writer alone.

## What the viewer sees

In A, the mark added a visible mottled patch to a smooth blue background in three of eight selected comparisons. That includes Marine at CRF 28, which passed every numeric check. In B we saw no sharply outlined square, but faint mottling appeared on the red balloon and yellow field in one of eight selected pairs. Both additional checks of frame 11 on Aerial also showed the effect, especially at CRF 28. B fails the visibility requirement.

We viewed decoded pairs at native resolution without enhancing the differences. We sampled high-change regions on 8- and 16-pixel grids. This targeted inspection cannot establish invisibility across all frames or rule out flicker in motion.

## First exports

| Build | Scene | CRF | Changed frames | Source dB | Worst source frame dB | Paired decoded dB | Growth |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | Fronds | 23 | 6 | 52.20 | 46.03 | 37.23 | +0.26% |
| A | Fronds | 28 | 6 | 52.18 | 46.00 | 34.89 | -0.11% |
| A | Marine | 23 | 6 | 52.21 | 46.05 | 45.42 | +1.65% |
| A | Marine | 28 | 6 | 52.16 | 46.00 | 46.08 | +2.94% |
| B | Aerial | 23 | 6 | 51.37 | 45.34 | 37.99 | -0.04% |
| B | Aerial | 28 | 6 | 51.44 | 45.41 | 36.61 | +0.06% |
| B | Clocks | 23 | 6 | 51.41 | 45.32 | 40.85 | +0.92% |
| B | Clocks | 28 | 6 | 51.44 | 45.34 | 39.61 | +1.37% |

Every parent cleared 46 dB across the full 24 frames. In B the worst individual source frames measured 45.32–45.41 dB. The 18 unchanged frames raise the whole-clip score.

## What moved

Both writers estimate camera translation and zoom directly from the video. One smooth, tapered brightness pattern moves with the scene on frames 10–15 of a 24-frame period. The reader estimates motion again, aligns the received frames, subtracts a background estimate from neighboring frames and searches possible timings. It accepts a complete record only after error correction and validation. The record is unsigned. The decoder has no access to file metadata, original frames or motion vectors from the writer.

A used a 352 × 352 region. B chooses a 352, 384 or 448 pixel square according to scene detail. Both new B sources selected the largest size. The smaller settings have development results only in this run. Camera motion here is global. We did not test independently moving people or objects, shot transitions or long recordings.

## Where the error came from

In B's four first exports, **86.6–90.4% of decoded squared error fell outside the regions changed by the writer**. We used the smallest rectangle enclosing the changed pixels in each frame. Frames with no changed pixels counted entirely as outside. Even setting every difference inside the rectangles to zero would yield only 37.05–41.48 dB across those files.

H.264 can make different prediction and quantization decisions after a small change to its input. The paired measurement includes those differences and their propagation to later frames. It does not measure the watermark in isolation. A useful next test is to constrain changes during encoding and check the result again after a separate transcode.

## Same-scene replays

After scoring, we applied B and the [previous writer](video-learned.md) to all four scenes and both CRFs. We also held B's pattern at fixed screen coordinates to isolate the effect of motion on size. This last condition tests size and quality only. Warp interpolation changes the samples slightly. These are replays on known clips and do not increase the blind sample size.

| Operation | Writer | Exact | Median growth | Growth <5% | Decoded >46 dB |
| --- | --- | ---: | ---: | ---: | ---: |
| initial | v5C | 8/8 | +0.60% | 7/8 | 1/8 |
| initial | tracked | 8/8 | +0.69% | 8/8 | 1/8 |
| initial | fixed | — | +0.82% | 6/8 | 1/8 |
| transcode | v5C | 8/8 | +0.52% | 7/8 | 0/8 |
| transcode | tracked | 8/8 | +0.55% | 8/8 | 0/8 |
| transcode | fixed | — | +0.75% | 6/8 | 1/8 |
| half | v5C | 8/8 | +3.14% | 5/8 | 2/8 |
| half | tracked | 8/8 | +1.40% | 7/8 | 1/8 |
| half | fixed | — | +2.62% | 6/8 | 1/8 |

Motion tracking produced a smaller file than fixed placement in 5/8 first exports, 5/8 plain re-encodes and 6/8 half-resolution re-encodes. The tracked version used fewer bytes than the previous writer in all eight half-resolution replays. Both recovered all eight records. Neither cleared the quality threshold on any plain re-encode.

## Repeating the same signal versus changing it every frame

An independent control experiment used eight earlier camera moves at two CRFs. A synthetic 96 × 96 pattern changed 1% of luma samples in every frame at a constant 54.91 dB before compression. It carried no payload. Each pass compares 16 files per condition. All 32 control replays matched their archived exports byte for byte.

| Encode | Pattern | Placement | Median growth | Mean decoded dB | Scene RMS | Screen RMS |
| ---: | --- | --- | ---: | ---: | ---: | ---: |
| 1 | Repeated | Fixed | +3.14% | 45.22 | 3.67 | 3.38 |
| 1 | Repeated | Tracked | +0.48% | 45.19 | 1.70 | 4.70 |
| 1 | Changed every frame | Fixed | +4.45% | 45.31 | 4.07 | 4.95 |
| 1 | Changed every frame | Tracked | +4.16% | 45.33 | 4.07 | 5.09 |
| 2 | Repeated | Fixed | +2.96% | 44.61 | 3.32 | 3.52 |
| 2 | Repeated | Tracked | +0.19% | 44.53 | 1.78 | 4.69 |
| 2 | Changed every frame | Fixed | +3.14% | 44.71 | 3.46 | 4.53 |
| 2 | Changed every frame | Tracked | +2.22% | 44.71 | 3.49 | 4.73 |

RMS measures frame-to-frame change in the decoded difference from the control, in luma levels. Scene RMS follows the estimated movement. Screen RMS samples fixed coordinates. With a repeated pattern, tracking cut file size relative to fixed placement on every comparison, including after the second encode. It reduced variation relative to the scene but increased variation at fixed screen positions. Changing the pattern every frame usually cost more bytes.

## Test design and limits

- Each round used two new generated stills with simulated camera movement, one second at 1280 × 720, 24 fps, without audio. A separate evaluator locked the source files, expected records and controls before testing. The reader received decoded luma from randomly named files. Predictions were sealed before scoring.
- Each source had two unsigned records, one per CRF. The experimental format limits the four text labels to 32 UTF-8 bytes combined. The records identify a provider, system, version, model, content UUID, timestamp, action and assistive-use flag. No real creator signatures were tested.
- Encodes used libx264 medium, four threads, 8-bit YUV 4:2:0, CRF 23 and 28. The eight core conditions were first export, even frames, odd frames, irregular drops, adjacent averages, 640 × 360 downscale, cropping eight pixels per edge, and restoring the crop to 720p. Each second encode starts from the decoded first export.
- Extra cases include a plain second encode, removal of two or six leading frames, removal of six trailing frames, and the central 12 frames. Each contiguous 12-frame window was also re-encoded separately at offsets 0–12. Offset 6 duplicates the central cut. The windows overlap and share four parent exports per round. Every such window retains at least three of the six marked frames. Shorter cuts can remove the entire mark.
- The paired score is `10 log10(255² × luma sample count / sum of squared differences)`. Growth is `100 × (marked bytes / control bytes − 1)`. The [CSV](video-motion.csv) includes per-file counts and hashes. Frame quality, visual inspection and file size are separate measurements. These experiments do not establish performance on arbitrary footage or compliance with a legal standard.
