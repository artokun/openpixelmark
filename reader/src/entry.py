from io import BytesIO
import json

import numpy as np
from PIL import Image, ImageOps
from workers import WorkerEntrypoint, Response

from bp1 import _blood, watermark

# This private Worker uses the portable NumPy backend on WebAssembly.
_blood.library = lambda: None


def answer(value, status=200):
    return Response(json.dumps(value), status=status, headers={"content-type": "application/json", "cache-control": "no-store"})


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        if request.method != "POST":
            return answer({"error": "Use POST."}, 405)
        body = await request.bytes()
        if len(body) > 12 * 1024 * 1024:
            return answer({"error": "The image exceeds 12 MiB."}, 413)
        try:
            with Image.open(BytesIO(body), formats=("PNG", "JPEG", "WEBP")) as im:
                if im.width * im.height > 8_000_000 or max(im.size) > 65536:
                    return answer({"error": "Use an image of at most eight megapixels."}, 413)
                if min(im.size) < 320:
                    return answer({"error": "Both dimensions must be at least 320 pixels."}, 422)
                if getattr(im, "is_animated", False):
                    return answer({"error": "Use a single still image."}, 415)
                ImageOps.exif_transpose(im, in_place=True)
                pixels = np.asarray(im.convert("RGB") if im.mode != "RGB" else im)
        except (OSError, Image.DecompressionBombError, SyntaxError, ValueError, TypeError, OverflowError):
            return answer({"error": "Use a valid static PNG, JPEG or WebP image."}, 415)
        del body
        claim, method = watermark.recover(pixels)
        return answer({"record": claim, "method": method})
