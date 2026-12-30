# Video watermarking results

The public Python SDK writes a BP1 record across decoded frames. An experimental reader and writer also tested a time-varying border. The border results below apply only to that prototype. The web checker and creator signer accept still images only.

## Blood video port

The [native writer and reader](video-blood.md) replayed the encoder feedback experiment on an Apple M1 Max. Median writer time fell from 5.23 s to 1.23 s with the same output. Including the final MP4 export took 1.55 s in a separate run. This replay adds no new blind cases.

## Encoder feedback experiment

The same [encoder-aware prototype](video-encoder.md) recovered 32/32 core records on each of two fresh sets. Of 64 files, 55 stayed under 5% growth and 14 exceeded 46 dB after decoding. All nine joint passes came from one scene with a visible patch. The [matched replay](video-encoder-replay.csv) shows the previous writer passed six of the same 64 cases. Both sets failed visual review.

## Motion tracking experiment

[Build B](video-motion.md) recovered all 32 core records and all 52 overlapping half-second cuts. One core file grew by more than 5%. All 32 missed 46 dB after decoding, and visible mottling remained on smooth areas. [Matched replays](video-motion-replay.csv) include fixed placement and the earlier writer.

## Learned video experiment

The [learned writer and reader](video-learned.md) recovered 32/32 core records on the third blind run. Growth stayed below 5% on 21/32 files. None cleared 46 dB after decoding. Visible patches remain. In a [separate test of pattern timing](video-learned.md#why-changing-pixels-changes-the-file-size), changing the pattern every frame cost more than holding it steady on 14 of 16 exports.

## Adaptive experiment

The second [adaptive video build](video-adaptive.md) recovered all 32 core records. Eight met the full numeric targets. All 52 overlapping half-second cuts decoded, and 13 also stayed above 46 dB and below 5% growth. Visible texture remains on both new scenes. These experiments are separate from the public SDK.

## Twenty-frame experiment

The [20-frame prototype](video-temporal.md) recovered every record in 32 core cases and 16 planned trims. Only one core case also exceeded 46 dB after decoding and grew less than 5%. A visible patch remains. All [52 overlapping half-second windows](video-windows.csv) from two scenes decoded after re-encoding. Three met both quality and size limits.

## Two-pair experiment

A [separate prototype](video-pairs.md) recovered all 32 records in each of two blind rounds. All eight initial exports exceeded 46 dB before encoding and grew less than 5%. Seven edited files grew more than 5%, and trimming the first two frames erased every result on the eight initial exports. The public SDK results below remain unchanged.

## Public SDK

One second of FFmpeg 9.1 `testsrc2`, 1280 × 720 at 24 fps, six different records. We passed RGB frames through the [public codec](https://github.com/artokun/openpixelmark/tree/c21f1bb1b665371e1427a07be0b8d9dad1e06bcf), then encoded with libx264 and YUV 4:2:0. The local reader used recovery mode. An exact result requires all eight fields.

| Input to the decoder | Exact results |
| --- | ---: |
| Before encoding | 6/6 |
| H.264 CRF 23 | 0/6 |
| H.264 CRF 28 | 6/6 |
| Only even or only odd frames after decoding, both CRFs | 0/24 |

Both unmarked exports and their alternating subsets were clear. Files grew by 2.8–3.2% at CRF 23 and 3.7–4.7% at CRF 28. The higher CRF result on a single pattern cannot predict performance on other clips. This trial uses alternating frames without a second encode.

[Reference records, outcomes and hashes](video-sdk.json) · [Replay script](video_sdk.py)

Install the project from the repository root, make FFmpeg with libx264 available, then run `python benchmarks/video_sdk.py new-results`. The output folder must be new. Re-encoding can vary by build or machine. Compare decoded claims as well as file hashes.

## Experimental border

**These measurements describe an unreleased prototype.** One version put the mark at the outer edge. The revision moved it inward and changed how neighboring frames share information. The decoder received anonymous luma frames, the profile and no answer key. It used no metadata, creator account or reference file. We saved its predictions before scoring them.

We used two one-second clips from a single ComfyUI scene, a latent pan and a Wan 2.1 VAE sequence. Both were normalized to 1280 × 720 at 24 fps. After observing the first failures we tuned on those clips. We then froze the revision and tried two new 24-frame synthetic sequences, a Mandelbrot zoom and a moving zone plate. Each round used fresh short public labels and IDs with two CRF settings per clip. Each edit started from the first H.264 export and included a second encode at the same CRF, 23 or 28. Scores across edits are correlated.

| Operation | Outer edge, development | Inset, development | Inset, new scenes | Additional IDs only on new scenes |
| --- | ---: | ---: | ---: | ---: |
| Initial encode | 4/4 | 4/4 | 4/4 | 0 |
| Keep even frames | 4/4 | 4/4 | 2/4 | 1 |
| Keep odd frames | 4/4 | 4/4 | 3/4 | 0 |
| Keep an irregular half | 4/4 | 4/4 | 3/4 | 0 |
| Replace every frame with adjacent averages | 0/4 | 4/4 | 2/4 | 1 |
| Downscale to 640 × 360 | 2/4 | 2/4 | 0/4 | 0 |
| Remove 8 pixels from all four sides | 0/4 | 4/4 | 2/4 | 1 |
| Same crop, then restore dimensions | 0/4 | 4/4 | 1/4 | 1 |
| **Exact records** | **18/32** | **30/32** | **17/32** | **4** |

The original and revised development runs returned no partial IDs. On the new scenes, the four partial results recovered only the correct content UUID. They carry no model or creator attribution. Eleven more returned nothing. Each round had 32 clear unmarked controls and zero wrong IDs. The two development rounds reused identical controls. These tests do not measure a population false-positive rate.

For irregular removal we kept zero-based frames 0, 2, 3, 6, 8, 9, 10, 12, 16, 17, 19 and 22. The midpoint trial retained only the 23 pairwise averages rounded up to whole sample values. It did not test a learned interpolation model. The crop removed the entire original edge mark but left the revised band. A deeper crop can remove that band too.

### How many frames are enough?

The revised reader needs two distinct valid parts for a content ID and four for all eight fields. There are seven possible parts. Counting copies of one frame cannot satisfy either threshold. In the four development exports, starting at frame one, the ID first appeared at frame four and the full record at frame ten. Repeating a single frame 24 times yielded no ID. Other offsets, edits and compression can change the required duration. A mixed-clip test with conflicting recoverable IDs returned no claim.

### Picture quality and size

| Revised prototype | Development clips | Two new scenes |
| --- | ---: | ---: |
| Frame PSNR before encoding | 46.59–46.68 dB | 45.29–45.48 dB |
| Marked band before encoding | 31.67–31.76 dB | 30.37–30.57 dB |
| Frame PSNR after encoding | 41.18–44.65 dB | 33.62–37.53 dB |
| Marked band after encoding | 31.43–33.03 dB | 28.57–30.74 dB |
| Combined size increase on initial exports | 9.79% | 2.98% |
| Per-file size increase | 4.69–24.83% | 2.01–5.28% |

PSNR uses 8-bit luma with a peak of 255. The reference is the unmarked source before encoding and the corresponding unmarked H.264 export afterward. Both new scenes missed the 46 dB pre-encode target. Visible edge blocks, flicker and increased file size remain concerns. No viewer study was conducted.

[Per-file scores, paired controls, measurements and SHA-256 hashes](video-lab.csv). The table supports checking the arithmetic. The experimental codec and source videos are outside this release. This limited evaluation does not establish general robustness, parity with another system or legal compliance.

## Metadata is a separate channel

The [MP4 utility](../docs/mp4.md) stores the public claim in a 208-byte box. A test on one short H.264 and AAC clip reused reserved header space with zero added bytes. Without that space it appended 208 bytes. All three FFmpeg remux variants dropped the box. A separate experimental H.264 user-data message added 273 bytes on a one-keyframe example and survived all three remuxes. Re-encoding at either CRF removed both metadata layers.

We also combined the two metadata layers and the revised pixel mark on one Wan export. All three matched initially. Only the stream message and pixels survived remuxing. Only the pixels recovered the full record after re-encoding at CRF 28. A copied claim can be false. The MP4 utility does not create signatures or write the experimental stream message.
