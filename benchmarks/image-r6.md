# R6 image pilot · Two consecutive VAE round trips

**All 44 marked images passed ten checks each on the same masters.** Each retained the full record through two consecutive Stable Diffusion 1.5 VAE round trips on both GPUs. The lowest PSNR of a marked master was **46.326 dB**. In a separate set of 25 edits, the reader recovered only **463 of 1,100** records. All four crop tests failed on every image.

These results apply to an **experimental R6 prototype**. They do not describe the public BP1 codec, the released ComfyUI nodes, the web checker or video watermarking. The prototype targeted these reconstruction conditions. The study tests a blind reader on fresh images, with no independent replication.

[Download the 44 rows of measurements](image-r6.csv)

## What counted as a pass

The reader received anonymized, metadata-free images without the expected records. Scoring required exact agreement on all eight fields of a synthetic, unsigned test record. Every marked test had a matched unmarked control. An image passed only if all ten marked reads were exact, all ten controls returned no record and the marked master exceeded 46 dB.

- Six separate exports used PNG, WebP quality 80 (method 4) and JPEG 4:2:0 at qualities 95, 85, 75 and 70. Each started from the master.
- Two independent runs started from the same master. One ran on a Windows RTX 4090 in BF16 and the other on a Linux RTX 5090 in FP32. Each encoded and decoded twice. The second pass took the saved 8-bit RGB PNG from the first pass. Both passes ran without embedding or repair. The reader checked each output separately.
- All 44 jobs counted. No JPEG or crop was chained with a VAE run. The GPU, operating system, precision and software varied together. The results cannot isolate any one of those factors.

| Source family | Scenes | Masters | Passed all ten and quality | Minimum PSNR | Median PSNR |
| --- | ---: | ---: | ---: | ---: | ---: |
| Stable Diffusion 1.5 | 12 | 36 | 36/36 | 46.326 dB | 49.776 dB |
| Krea 2 Turbo | 1 | 4 | 4/4 | 47.169 dB | 48.328 dB |
| MiniMax H3 Image | 1 | 4 | 4/4 | 48.600 dB | 49.018 dB |
| **Total** | **14** | **44** | **44/44** | **46.326 dB** | **49.461 dB** |

Each SD 1.5 scene contributed related 704, 1000 and 1416 pixel square images from successive latent stages. Each other source contributed one 1024 pixel square image and three resizes at the same sizes as SD 1.5. All 44 rasters were distinct, but there were only 14 scene families. **Every reconstruction used the SD 1.5 VAE**, including those of the Krea and H3 images. Their native VAEs remain untested here.

## Quality and time

The 46 dB threshold applies **before** reconstruction. For each master we computed the mean squared error across all RGB samples relative to the unmarked source, then calculated `10 × log10(255² / MSE)`. Visual inspection still found faint mottling and streaks in some smooth areas. The test did not measure viewer perception.

The following medians include the effects of reconstruction. Each comparison uses the same source image and pass number. The control followed the same reconstruction steps without a watermark.

| Device and pass | Source vs reconstructed control | Source vs reconstructed marked | Reconstructed control vs marked |
| --- | ---: | ---: | ---: |
| 4090 first | 29.16 dB | 28.95 dB | 35.51 dB |
| 4090 second | 26.84 dB | 26.83 dB | 33.12 dB |
| 5090 first | 29.14 dB | 28.93 dB | 35.64 dB |
| 5090 second | 26.78 dB | 26.76 dB | 33.24 dB |

On the 4090 the prototype writer took **5.36 seconds per image at the median** (1.47–26.92 seconds). This measures additional export work after loading the models. It excludes image generation, external checks, storage and signing. It does not measure the latency of a stock VAE decoder.

## Where the reader missed

Each result below counts exact records out of 44. A miss means the reader returned no record. The 25 additional conditions used the original masters separately, with no inverse orientation or geometry search. The conditions are correlated and non-exhaustive.

| Change | Exact results in listed order |
| --- | --- |
| Center 500 × 500 crop, PNG and JPEG Q80 | 0, 0 |
| Fixed random 500 × 500 crop per size, PNG and JPEG Q75 | 0, 0 |
| Grain with standard deviation 3, 6, 12 | 44, 38, 31 |
| Grayscale, saturation ×0.5, saturation ×1.5 | 44, 44, 35 |
| Hue +12°, contrast ×1.25, gamma 0.8, gamma 1.25 | 16, 11, 28, 27 |
| Gaussian blur radius 1, unsharp mask | 35, 25 |
| Halve both dimensions and restore original size | 43 |
| Resize to 90%, 75%, 50% and keep the new size | 0, 0, 0 |
| Horizontal shear 0.1%, tilt 0.1°, horizontal mirror, rotate 90° | 33, 9, 0, 0 |
| Resize to 75%, grain 3, saturation ×1.25 and JPEG Q80 together | 0 |

Across all 35 conditions, 903 of 1,540 marked reads were exact, 637 were missing and none returned the wrong record. All 1,540 unmarked reads were clear. There were no execution errors. These counts cannot establish a population false-positive rate or predict results on other scenes, models or record lengths.

## Check the arithmetic

The CSV contains one row per square master. `exports_exact` counts six exports. Each GPU column counts the two sequential reads. The two `clear` columns count unmarked controls. The twelve reconstruction PSNR columns correspond to the three comparisons above for each device and pass. The last 25 columns follow the edits table in order, with 1 for exact and 0 for missing. The public measurements support recalculating the scores. The source images and prototype are outside this release.

Run this Python snippet beside the CSV.

```python
import csv
from statistics import median

with open("image-r6.csv", newline="", encoding="utf-8") as f:
    rows = list(csv.DictReader(f))

assert len(rows) == len({r["row_id"] for r in rows}) == 44
db = [float(r["master_db"]) for r in rows]
primary = sum(
    float(r["master_db"]) > 46
    and int(r["exports_exact"]) == 6
    and int(r["rtx4090_exact"]) == int(r["rtx5090_exact"]) == 2
    and int(r["primary_clear"]) == 10
    for r in rows
)
edits = list(rows[0])[-25:]
extra = sum(int(r[k]) for r in rows for k in edits)
clear = sum(int(r["primary_clear"]) + int(r["extra_clear"]) for r in rows)
assert (primary, extra, clear) == (44, 463, 1540)
print(round(min(db), 3), round(median(db), 3))
print(round(median(float(r["writer_s"]) for r in rows), 2))
```
