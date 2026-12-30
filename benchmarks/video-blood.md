# Porting a video watermark to Blood

**Median writer time fell from 5.23 s to 1.23 s per one-second clip.** The standalone Blood command took 1.55 s when it also exported the final MP4. Every exported MP4 matched the earlier writer byte for byte on this machine.

This measures a private research prototype. The [public SDK](video.md#public-sdk) uses a different, simpler frame watermark. These times describe neither the web checker nor ComfyUI.

[Per-clip measurements](video-blood.csv) · [Original blind results](video-encoder.md)

## Where the time went

| Cumulative changes | Median time | Speed vs baseline |
| --- | ---: | ---: |
| Original Python and NumPy writer | 5.234 s | 1.00× |
| Move compute-heavy loops to Blood | 3.247 s | 1.61× |
| Decode the trial encode in the same FFmpeg process | 2.725 s | 1.92× |
| Run independent trials together and check candidates in score order | 1.290 s | 4.06× |
| Run the entire writer as a Blood executable | 1.231 s | 4.25× |

The largest gains came from two changes. Moving the numerical work to Blood cut elapsed time by 38% on its own. Changing the order of the work let the writer stop after verifying the highest-ranked candidate that passed. The 4.25× figure includes all changes. It compares two implementations of this workload and cannot predict how much faster another Python program would run in Blood.

## What we timed

- Apple M1 Max, Blood 0.0.26 release build at optimization level 3, FFmpeg 9.1 with software x264, medium preset. No hardware encoding.
- Four simulated camera moves over still images. Each source has 24 frames of 1280 × 720 8-bit I420 at 24 fps, with no audio. We tested each source at CRF 23 and 28.
- Each of the five variants ran once on each of eight inputs. We rotated run order across inputs and compared the median of eight wall-clock times per variant. Python modules were already loaded. The executable started a new process every time.
- Each timed run read the same raw clip and claim, ran the internal encode and decode checks and wrote a raw clip to disk. All five variants produced identical raw output on each input. The check included both luma and chroma.
- A separate invocation per input went from raw input through final MP4 export. Median total time was 1.549 s. Reading those eight exports back from disk, including probing and decoding, took a median of 0.148 s.

The standalone program uses Blood for the watermark, motion estimates, recovery, error correction and orchestration. It calls FFmpeg and ffprobe for standard media operations. It runs without a Python interpreter. The CSV contains the timing series and equality checks. The private prototype and source media are outside this repository, so the end-to-end timings are reported measurements.

## Did the output change?

The eight MP4s matched the prior exports by SHA-256. The reader reproduced all 208 marked records exactly and returned no record on 208 controls. These 416 archived checks contain 400 distinct files because two trim recipes yielded the same cut. Replaying existing cases checks compatibility. It adds no independent blind evidence.

The [earlier quality limits](video-encoder.md) still apply. Only 9 of 64 core files passed all numerical checks together. Both sets failed visual review. The new writer still takes longer than playback on these short clips. Longer footage, audio preservation and other codec builds need separate measurements.
