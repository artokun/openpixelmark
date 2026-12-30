"""Native grid modulation with deterministic bit placement and crop synchronization."""

from operator import index
from functools import lru_cache
from heapq import heappush, heappushpop
from hashlib import shake_256

import numpy as np
from PIL import Image, ImageFilter

from . import _blood, chroma, payload, portable

_STILL_PROFILES = (portable.SOFT, portable.DETAIL, portable.STILL, portable.GRAIN, portable.LEGACY)
SIDE = 40
MIN_SIZE = SIDE * 8
_CELLS = SIDE * SIDE
# A fixed, public shuffle disperses adjacent bytes and camouflages zero padding.
# The first 128 cells stay fixed to locate a tile after cropping.
_SHUFFLE = shake_256(b"BP1/order").digest(4 * _CELLS)
_ORDER = np.argsort(np.frombuffer(_SHUFFLE, dtype="<u4"), kind="stable")
_MASK = np.unpackbits(np.frombuffer(shake_256(b"BP1/mask").digest(200), dtype=np.uint8))
_PILOT = np.zeros(_CELLS)
_PILOT[_ORDER[:128]] = _MASK[_ORDER[:128]].astype(float) * 2 - 1
_PILOT_FFT = np.fft.rfft2(_PILOT.reshape(SIDE, SIDE)).conj()


def _library():
    return _blood.library()


def _recover_native(pixels, mode, profile):
    lib = _library()
    pixels = np.ascontiguousarray(pixels)
    return payload._from_body(_blood.body(lib, lib.bp1_recover, *_blood.image(pixels), mode, *profile))


def _call(fn, pixels, buffer, *offset):
    result = fn(
        pixels.ctypes.data,
        pixels.size,
        pixels.shape[1],
        pixels.shape[2],
        *offset,
        buffer.ctypes.data,
        buffer.size,
    )
    trap = _library().blood_last_trap_code()
    if trap or result != 1:
        raise RuntimeError(f"Blood pixel codec rejected the call (result={result}, trap={trap})")


def _check(pixels):
    if (
        not isinstance(pixels, np.ndarray)
        or pixels.ndim != 3
        or pixels.dtype != np.uint8
        or pixels.shape[-1] not in (3, 4)
    ):
        raise ValueError("Expected an H×W×3 or H×W×4 uint8 array")
    if max(pixels.shape[:2]) > 65536 or pixels.shape[0] * pixels.shape[1] > 64_000_000:
        raise ValueError("Image exceeds 64 megapixels or 65536 pixels per side")


def _bits(record):
    bits = _MASK.copy()
    bits[_ORDER[128:]] ^= np.unpackbits(np.frombuffer(payload.encode(record), dtype=np.uint8))
    return bits


# Change the spatial location of every coded bit between frames. A pilot lets
# the reader align each frame independently of the clip's start time.
_PHASES = tuple((7 * i % SIDE, 13 * i % SIDE) for i in range(SIDE))
_PILOTS = np.stack([np.roll(_PILOT.reshape(SIDE, SIDE), shift, axis=(0, 1)) for shift in _PHASES])


def embed(pixels: np.ndarray, record: dict, *, frame_index=None, frame_count=None) -> np.ndarray:
    """Return a marked copy. Never emit an image that fails immediate recovery."""
    _check(pixels)
    if min(pixels.shape[:2]) < MIN_SIZE:
        raise ValueError(f"Watermark requires both dimensions to be at least {MIN_SIZE} pixels")
    video = frame_index is not None
    if video:
        frame_index = index(frame_index)
        if frame_count is not None:
            frame_count = index(frame_count)
            if not 0 < frame_count < 2**63:
                raise ValueError("Invalid frame count")
        if not 0 <= frame_index < 2**63:
            raise ValueError("Invalid frame index")
    result = pixels.copy(order="C")
    lib = _library()
    if lib is not None:
        raw = payload._body(record)
        frame = frame_index if video else 0
        count = frame_count if video and frame_count is not None else 0
        if not _blood.call(lib, lib.bp1_embed, *_blood.image(result), int(video), frame, count, raw, len(raw)):
            raise RuntimeError("Pixel disclosure could not be verified after embedding")
        return result
    bits = _bits(record)
    profile = portable.still_profile(result) if frame_index is None else portable.SPARSE
    shift = None
    if frame_index is not None:
        # An odd period alternates between the two frame parities. Give
        # short clips a second anchor before the usual interval elapses.
        anchor, offset = divmod(frame_index, chroma.PERIOD)
        if frame_index == 1 and frame_count is not None and frame_count <= chroma.PERIOD:
            anchor, offset = 1, 0
        # Color edges interfere with Cr after 4:2:0 compression. Add one
        # displaced copy between anchors only on high-variation frames.
        if offset == chroma.PERIOD // 2 and chroma.high_variation(result):
            anchor, offset = anchor + SIDE // 2, 0
        if offset == 0:
            chroma.mark(result, np.roll(bits.reshape(SIDE, SIDE), _PHASES[anchor % SIDE], axis=(0, 1)))
        shift = _PHASES[frame_index % SIDE]
        bits = np.roll(bits.reshape(SIDE, SIDE), shift, axis=(0, 1)).ravel()
    portable.mark(result, bits, profile)
    scores = _votes(result, profile=profile)
    if shift is not None:
        scores = np.roll(scores, (-shift[0], -shift[1]), axis=(0, 1))
    if _unpack(scores) != record:
        raise RuntimeError("Pixel disclosure could not be verified after embedding")
    return result


def _votes(pixels, x=0, y=0, profile=portable.STILL):
    lib = _library()
    if lib is None:
        return portable.votes(pixels, x, y, profile)
    votes = np.empty((SIDE, SIDE), dtype=np.int32)
    _call(lib.read_tile_v2, pixels, votes, x, y, *profile)
    return votes


def _unpack(votes, *, recovery=False):
    lib = _library()
    if lib is not None:
        scores = np.require(votes, dtype=np.float64, requirements=["A", "C"])
        return payload._from_body(_blood.body(lib, lib.bp1_unpack, *_blood.data(scores), int(recovery)))
    encoded = (votes.ravel() > 0).astype(np.uint8) ^ _MASK
    if np.count_nonzero(encoded[_ORDER[:128]]) > 30:
        return None
    packet = np.packbits(encoded[_ORDER[128:]]).tobytes()
    record = payload.decode(packet)
    if record:
        return record
    # With a matching pilot and damaged data, tell Reed-Solomon which bytes
    # have the least certain bits. Each erasure costs one parity byte.
    strength = np.abs(votes.ravel()[_ORDER[128:]]).reshape(-1, 8).min(axis=1)
    weakest = np.argsort(strength, kind="stable").tolist()
    counts = (2, 4, 6, 8, 10, 12, 16, 20, 24, 28, 32, 36) if recovery else (12, 24, 36)
    candidate = None
    for n in counts:
        record = payload.decode(packet, erasures=weakest[:n])
        if record:
            if candidate and candidate != record:
                return None
            candidate = record
            if not recovery:
                break
    return candidate


def _keep_strongest(heap, scores, strength, index):
    # Use the public pilot alone to rank copies. Keep memory bounded on
    # long videos. The sequence index breaks ties without comparing arrays.
    if strength >= 68:
        push = heappush if len(heap) < 12 else heappushpop
        push(heap, (strength, index, scores))


def _consensus(heap):
    if not heap:
        return None
    # Confidence-weighted mean. The common denominator cancels in both
    # the bit decision and the ranking of the weakest bytes.
    votes = sum(strength * scores.astype(np.float64) for strength, _, scores in heap)
    return _unpack(votes, recovery=True)


def _recover_tiles(pixels, profile):
    if _library() is not None:
        return _recover_native(pixels, 2, profile)
    # A local edit can overwhelm an otherwise readable mark. Compare
    # complete copies on the original grid after ordinary pooling fails.
    height, width = pixels.shape[:2]
    heap = []
    for y in range(0, height - MIN_SIZE + 1, MIN_SIZE):
        for x in range(0, width - MIN_SIZE + 1, MIN_SIZE):
            tile = np.ascontiguousarray(pixels[y:y + MIN_SIZE, x:x + MIN_SIZE])
            votes = _votes(tile, profile=profile)
            strength = np.sign(votes.ravel()) @ _PILOT
            _keep_strongest(heap, votes, strength, y * width + x)
    return _consensus(heap)


def _align_video(votes):
    correlation = (_PILOTS * np.sign(votes)).sum(axis=(1, 2))
    best = int(correlation.argmax())
    dy, dx = _PHASES[best]
    return np.roll(votes, (-dy, -dx), axis=(0, 1)), correlation[best]


def _video_votes(frame, *, extended=False):
    # Keep the carriers separate. Their units and spatial phases differ.
    yield _align_video(_votes(frame, profile=portable.SPARSE))
    for votes in chroma.votes(frame, extended=extended):
        yield _align_video(votes)
    yield _align_video(_votes(frame, profile=portable.VIDEO))


def _orient(array, index):
    # Four quarter turns, then the same four views with a reflection.
    return np.rot90(np.fliplr(array) if index >= 4 else array, index % 4)


@lru_cache(maxsize=1)
def _orientation_pilots():
    # One axis reversal negates the diagonal coefficient. Its half-step
    # offset then swaps the bit centers. Transform the pilot instead of
    # repeating the block projection on seven full-sized copies.
    base = _PILOT.reshape(SIDE, SIDE)
    bank = [_orient(base, i) * (-1 if (i % 2) ^ (i >= 4) else 1) for i in range(8)]
    return np.fft.rfft2(np.stack(bank)).conj()


def _frame_votes(frame, try_recovery):
    for view in range(8 if try_recovery else 1):
        pixels = np.ascontiguousarray(_orient(frame, view) if view else frame)
        for index, (scores, strength) in enumerate(_video_votes(pixels, extended=True)):
            yield (view, index), scores, strength


def extract_video(frames, *, try_recovery=False):
    """Combine temporal evidence for one clip, rejecting conflicting readable records."""
    lib = _library()
    if lib is not None:
        # One running sum per carrier and orientation. Recovery keeps up to
        # twelve independent candidates per stream regardless of clip length.
        state = np.zeros(1 + (48 * 20826 if try_recovery else 6 * 1601), dtype=np.float64)
        raw = np.zeros(140, dtype=np.uint8)
        args = (int(try_recovery), *_blood.data(state), *_blood.data(raw))
        for frame in frames:
            _check(frame)
            if min(frame.shape[:2]) < MIN_SIZE:
                continue
            frame = np.ascontiguousarray(frame)
            if not _blood.call(lib, lib.bp1_video_step, *_blood.image(frame), *args):
                return None
        if _blood.call(lib, lib.bp1_video_finish, *args):
            return payload._from_body(raw.tobytes())
        return None
    totals = {}
    strongest = {}
    candidate = None
    for position, frame in enumerate(frames):
        _check(frame)
        if min(frame.shape[:2]) < MIN_SIZE:
            continue
        for index, scores, strength in _frame_votes(frame, try_recovery):
            if strength < 44:
                continue
            if try_recovery:
                _keep_strongest(strongest.setdefault(index, []), scores, strength, position)
            totals[index] = totals.get(index, 0) + scores.astype(np.float64)
            record = _unpack(scores)
            if record is not None:
                if candidate is not None and record != candidate:
                    return None
                candidate = record
    for index, total in totals.items():
        combined = _unpack(total, recovery=try_recovery)
        if try_recovery and combined is None:
            combined = _consensus(strongest[index])
        if candidate and combined and candidate != combined:
            return None
        candidate = combined or candidate
    return candidate


def extract(pixels: np.ndarray, *, search_crop: bool = True, orientations: bool = False) -> dict | None:
    """Return the unverified pixel claim, or None for no recoverable BP1 record."""
    _check(pixels)
    if min(pixels.shape[:2]) < MIN_SIZE:
        return None
    pixels = np.ascontiguousarray(pixels)
    lib = _library()
    if lib is not None:
        return payload._from_body(_blood.body(lib, lib.bp1_extract, *_blood.image(pixels),
                                             int(search_crop), int(orientations)))
    # Crops and edits can change scene statistics. Check both diagonal
    # amplitudes and retain the original horizontal profiles for old files.
    for profile in _STILL_PROFILES:
        record = _unpack(_votes(pixels, profile=profile))
        if record:
            return record
    for scores, strength in _video_votes(pixels):
        if strength >= 68:
            record = _unpack(scores)
            if record:
                return record
    if search_crop:
        for profile in _STILL_PROFILES:
            record = _crop(pixels, profile, orientations)
            if record:
                return record
    return None


def _crop(pixels, profile, orientations=False):
    if orientations and _library() is not None:
        return _recover_native(pixels, 1, profile)
    # For each possible position of the 8x8 grid use circular correlation to
    # find the strongest pilot match. Bound the search cost on big negatives.
    patch = np.ascontiguousarray(pixels[: 2 * MIN_SIZE, : 2 * MIN_SIZE])
    pilots = _orientation_pilots() if orientations and profile[1] == -1 else _PILOT_FFT[None]
    candidates = []
    for y in range(8):
        for x in range(8):
            votes = _votes(patch, x, y, profile)
            corr = np.fft.irfft2(np.fft.rfft2(np.sign(votes)) * pilots)
            view, row, col = np.unravel_index(np.argmax(corr), corr.shape)
            if corr[view, row, col] >= 67:
                candidates.append((corr[view, row, col], x, y, row, col, int(view)))
    for _, x, y, row, col, view in sorted(candidates, reverse=True)[:8]:
        aligned = np.roll(_votes(pixels, x, y, profile), (-row, -col), axis=(0, 1))
        if view:
            # Reflections are self-inverse. Undo a pure rotation in reverse.
            aligned = _orient(aligned, view if view >= 4 else -view)
            if (view % 2) ^ (view >= 4):
                aligned = -aligned
        record = _unpack(aligned, recovery=orientations)
        if record:
            return record
    return None


def _reconstruction(pixels):
    if _library() is not None:
        return _recover_native(pixels, 3, portable.SOFT)
    estimate, weight = portable.reconstruction_votes(pixels)
    if np.count_nonzero(estimate.ravel() * _PILOT > 0) < 98:
        return None
    claim = _unpack(estimate, recovery=True)
    if claim:
        return claim
    data = _ORDER[128:]
    packet = np.packbits(((estimate.ravel() > 0).astype(np.uint8) ^ _MASK)[data]).tobytes()
    # Different cells can have very different counts of usable repetitions.
    for score in (estimate, estimate * np.sqrt(weight)):
        weakest = np.argsort(np.abs(score.ravel()[data]), kind="stable")[:288]
        claim = payload.decode_soft(packet, weakest.tolist())
        if claim:
            return claim
    return None


def recover(pixels: np.ndarray) -> tuple[dict | None, str | None]:
    """Try the original first, then bounded filtering and scale guesses in memory."""
    claim = extract(pixels, orientations=True)
    if claim:
        return claim, "direct_or_crop"
    if pixels.shape[0] * pixels.shape[1] > 8_000_000:
        return None, None
    # Grain can make a previously smooth region look textured. Contrast and
    # sharpening can also change the apparent spacing of the luma coefficients.
    if min(pixels.shape[:2]) >= MIN_SIZE:
        pixels = np.ascontiguousarray(pixels)
        lib = _library()
        if lib is not None:
            method = np.zeros(3, dtype=np.int32)
            claim = payload._from_body(_blood.body(lib, lib.bp1_retry, *_blood.image(pixels), *_blood.data(method)))
            if claim:
                kind, step, texture = method
                names = {1: "reconstruction", 2: "tile_consensus", 3: f"profile_{step}_{texture}"}
                return claim, names[kind]
        else:
            if min(pixels.shape[:2]) >= 2 * MIN_SIZE:
                claim = _reconstruction(pixels)
                if claim:
                    return claim, "reconstruction"
            for base in (portable.SOFT, portable.DETAIL):
                claim = _recover_tiles(pixels, base)
                if claim:
                    return claim, "tile_consensus"
            step, threshold = portable.STILL
            profiles = [(step, threshold * factor) for factor in (2, 6)]
            profiles.extend((round(step * gain), threshold) for gain in (0.75, 1.25, 1.5))
            for base in (portable.SOFT, portable.DETAIL):
                profiles.extend((round(base[0] * gain), base[1]) for gain in (0.75, 1.25, 4 / 3))
            for profile in profiles:
                claim = _unpack(_votes(pixels, profile=profile))
                if claim:
                    return claim, f"profile_{profile[0]}_{profile[1]}"
    image = Image.fromarray(pixels)
    if min(image.size) >= MIN_SIZE:
        claim, method = _deskew(image)
        if claim:
            return claim, method
    for amount in (150, 40):
        adjusted = image.filter(ImageFilter.UnsharpMask(radius=1, percent=amount, threshold=0))
        claim = extract(np.asarray(adjusted), search_crop=False)
        if claim:
            return claim, f"unsharp_{amount}"
    for scale in (2, 4 / 3, 1.25, 0.5, 2 / 3, 0.8):
        size = tuple(round(side * scale) for side in image.size)
        if min(size) < MIN_SIZE or max(size) > 65536 or size[0] * size[1] > 8_000_000:
            continue
        resized = image.resize(size, Image.Resampling.LANCZOS)
        claim = extract(np.asarray(resized), search_crop=False)
        if claim:
            return claim, f"resize_{size[0]}x{size[1]}"
    return None, None


def _transforms():
    for degrees in (0.5, 1, 2, 0.25, 3, 5, 10, 15, 30, 45):
        yield "rotate", -degrees
        yield "rotate", degrees
    # A one-pixel drift per tile separates adjacent shear hypotheses.
    for drift in range(1, 11):
        for slope in (drift / MIN_SIZE, -drift / MIN_SIZE):
            yield "shear_x", slope
            yield "shear_y", slope


def _correct(image, method, value, center):
    if method == "rotate":
        return image.rotate(value, resample=Image.Resampling.BICUBIC, center=center)
    cx, cy = center
    if method == "shear_x":
        matrix = (1, value, -value * cy, 0, 1, 0)
    else:
        matrix = (1, 0, 0, value, 1, -value * cx)
    return image.transform(image.size, Image.Transform.AFFINE, matrix, Image.Resampling.BICUBIC)


def _deskew(image):
    # One centered tile plus a seven-pixel border covers every grid
    # origin. Use a cheap luma probe before resampling a full RGB image.
    side = MIN_SIZE + 7
    left, top = ((n - side) // 2 for n in image.size)
    probe = image.crop((left, top, left + side, top + side)).convert("L")
    center = image.width / 2 - left, image.height / 2 - top
    candidates = []
    for method, value in _transforms():
        patch = _correct(probe, method, value, center)
        lib = _library()
        if lib is not None:
            gray = np.ascontiguousarray(patch, dtype=np.uint8)
            aligned = np.empty(1600, dtype=np.float64)
            best = np.empty(2, dtype=np.float64)
            for profile in (portable.SOFT, portable.DETAIL):
                if not _blood.call(lib, lib.bp1_probe, *_blood.data(gray), profile[0],
                                   *_blood.data(aligned), *_blood.data(best)):
                    continue
                claim = _unpack(aligned, recovery=True)
                if claim:
                    return claim, f"{method}_{value}"
                candidates.append((float(best[0]), method, value, profile))
            continue
        projection = portable.diagonal_probe(np.asarray(patch))
        for profile in (portable.SOFT, portable.DETAIL):
            step = profile[0]
            scores = np.abs(portable._residual(projection + step // 2, step)) - step // 2
            correlations = np.fft.irfft2(np.fft.rfft2(np.sign(scores)) * _PILOT_FFT)
            y, x, row, col = np.unravel_index(np.argmax(correlations), correlations.shape)
            strength = correlations[y, x, row, col]
            if strength < 67:
                continue
            aligned = np.roll(scores[y, x], (-row, -col), axis=(0, 1))
            claim = _unpack(aligned, recovery=True)
            if claim:
                return claim, f"{method}_{value}"
            candidates.append((strength, method, value, profile))
    for _, method, value, profile in sorted(candidates, reverse=True)[:4]:
        corrected = _correct(image, method, value, (image.width / 2, image.height / 2))
        claim = _crop(np.asarray(corrected), profile, orientations=True)
        if claim:
            return claim, f"{method}_{value}"
    return None, None
