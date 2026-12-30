# Blood SDK performance

**The public SDK marked and checked a 1 MP image 1.31× faster on both CPUs.** The biggest change for a checker handling ordinary uploads was the time to rule out a mark. The default unmarked image check took 25 ms on the Mac and 37 ms on Windows.

[Mac measurements](sdk-timing.csv) · [Windows measurements](sdk-windows.csv) · [Benchmark source](sdk_timing.py)

Each cell compares median wall time in milliseconds from the previous release to this build. The previous SDK already ran the two tile operations in Blood. This build also runs packet handling, crop alignment, reconstruction, temporal accumulation and the image and video processing loops in Blood.

| Operation | M1 Max, ms | Speedup | Core i9-13900KS, ms | Speedup |
| --- | ---: | ---: | ---: | ---: |
| Mark 1024 × 1024 | 8.569 → 6.732 | 1.27× | 16.696 → 13.386 | 1.25× |
| Read marked image | 2.185 → 1.435 | 1.52× | 4.444 → 3.117 | 1.43× |
| Mark and read | 10.629 → 8.106 | 1.31× | 21.389 → 16.374 | 1.31× |
| Read 500 × 500 off-grid crop | 29.422 → 5.088 | 5.78× | 61.792 → 8.115 | 7.61× |
| Read mirrored crop | 32.739 → 7.347 | 4.46× | 68.877 → 10.894 | 6.32× |
| Check unmarked image | 190.191 → 25.168 | 7.56× | 387.649 → 37.423 | 10.36× |
| Full recovery on unmarked image | 807.719 → 517.572 | 1.56× | 1644.575 → 788.369 | 2.09× |
| Mark 12 frames | 41.075 → 3.729 | 11.01× | 82.320 → 18.248 | 4.51× |
| Read 12 marked frames | 72.224 → 22.254 | 3.25× | 135.838 → 32.190 | 4.22× |
| Check 12 unmarked frames | 52.379 → 21.343 | 2.45× | 87.594 → 31.497 | 2.78× |

## What the numbers cover

Each operation used one warm-up pair and eight timed pairs with alternating order. Both versions processed exactly the same synthetic pixels. The benchmark checked every output against the expected record, absence of a record or exact marked bytes outside the timer. It also compared input hashes and required both native libraries to load. Every pair passed. All ten fixtures produced the same input hashes on both machines.

The image cases share one synthetic source. Video uses a second test pattern translated across twelve 1280 × 720 RGB frames. Writing includes immediate verification and assembling the frame stack. The benchmark excludes codecs, containers, disk I/O, network requests and signatures. It uses CPUs only. The [private video experiment](video-blood.md) has a different writer and includes trial encodes.

Repeated calls measure latency on these inputs. They supply no evidence about recovery rates on real uploads, survival after compression or other hardware.

## Reproduce

Use two trusted checkouts with the shipped native libraries. From the candidate checkout, install its test dependencies into a virtual environment and choose a new output filename. The baseline is [10b7386](https://github.com/artokun/openpixelmark/tree/10b7386167c49d65a3225cbb7282caad74922e95).

```sh
git worktree add --detach ../bp1-previous 10b7386167c49d65a3225cbb7282caad74922e95
python -m pip install '.[test]'
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
python -B benchmarks/sdk_timing.py ../bp1-previous . --rounds 8 --out replay.csv
```

We ran Python 3.12.11 on Apple Silicon and 3.13.13 on Windows x64 with NumPy 2.6.0. Both builds used Blood 0.0.26. The [SHA-256 manifest](../bp1/native/SHA256SUMS) lists the native libraries. The script prints the fingerprint of the Python modules and each native library. The measured Python fingerprints were `1160fb14c29c36541b271f7df727697e8ee8d9987fb322c7a0e61e733e4a738f` and `823d5c527ec309e496cf377d5ed22dc9d98bad82213b0b93720516c7af4110be`.
