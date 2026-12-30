"""Experimental, unsigned OpenPixelMark BP1 metadata for flat MP4/MOV files."""

import argparse
import json
import os
import shutil
import stat
import sys
from pathlib import Path
from struct import Struct
from tempfile import NamedTemporaryFile
from uuid import UUID

from . import _blood, _mp4_layout, payload

# Project-private user type. This is neither a registered standard nor a proof of identity.
USER_TYPE = UUID("52e07825-5a56-448c-a9dc-75891385c0f4").bytes
BOX = Struct(">I4s")
PACKET_SIZE = 184
SIZE = BOX.size + len(USER_TYPE) + PACKET_SIZE
BRANDS = {b"isom", b"iso2", b"iso4", b"iso5", b"iso6", b"mp41", b"mp42", b"avc1", b"qt  ", b"M4V "}


def _get(f, n):
    data = f.read(n)
    if len(data) != n:
        raise ValueError("Short read in MP4")
    return data


def _layout(f):
    """Read only top-level box headers and bounded payloads. Never decode media."""
    info = os.fstat(f.fileno())
    if not stat.S_ISREG(info.st_mode):
        raise ValueError("Expected a regular MP4/MOV file")
    lib = _blood.library()
    if lib is not None:
        return _mp4_layout.scan(lib, f, info.st_size, payload)
    record = slot = None
    at = count = movies = media = 0
    while at < info.st_size:
        count += 1
        if count > 65536:
            raise ValueError("Too many top-level boxes")
        f.seek(at)
        length, kind = BOX.unpack(_get(f, BOX.size))
        head = BOX.size
        if length == 1:
            length = int.from_bytes(_get(f, 8), "big")
            head += 8
        if length < head or at + length > info.st_size:
            raise ValueError("Invalid box bounds or open-ended size")
        body = length - head
        if at == 0 and kind != b"ftyp":
            raise ValueError("Expected ftyp first")
        if kind == b"ftyp":
            if at or body < 8 or body % 4 or _get(f, 4) not in BRANDS:
                raise ValueError("Unsupported MP4/MOV brand or file type")
        elif kind in {b"moof", b"mfra", b"sidx", b"styp"}:
            raise ValueError("Fragmented or indexed media is unsupported")
        elif kind == b"moov":
            if body < 8:
                raise ValueError("Empty movie header")
            movies += 1
        elif kind == b"mdat":
            if not body:
                raise ValueError("No media data")
            media += 1
        elif kind == b"uuid":
            if body < len(USER_TYPE):
                raise ValueError("Short user type")
            if _get(f, len(USER_TYPE)) == USER_TYPE:
                if record is not None or body != len(USER_TYPE) + PACKET_SIZE:
                    raise ValueError("Duplicate BP1 metadata or invalid size")
                packet = _get(f, PACKET_SIZE)
                record = payload.decode(packet)
                # The metadata channel should be lossless. Even correctable
                # errors are suspect here. Require the canonical packet exactly.
                if record is None or payload.encode(record) != packet:
                    raise ValueError("Invalid BP1 metadata")
        elif kind == b"free" and not media and head == 8 and slot is None:
            left = length - SIZE
            if left == 0 or left >= BOX.size:
                # The new box and any replacement free header may only take
                # space that was padding. Leave all other bytes untouched.
                consumed = SIZE - head + (BOX.size if left else 0)
                if not any(_get(f, consumed)):
                    slot = (at, left)
        at += length
    if movies != 1 or media < 1:
        raise ValueError("Expected one movie header and media data")
    return record, slot


def read(source):
    """Return an unsigned record or None. Malformed and duplicate records raise."""
    with open(source, "rb") as f:
        return _layout(f)[0]


def write(source, destination, record, *, require_front=False):
    """Copy to a new file, without remuxing. Return placement and size delta."""
    packet = payload.encode(record)
    box = BOX.pack(SIZE, b"uuid") + USER_TYPE + packet
    dest = Path(destination)
    with open(source, "rb") as src:
        old, slot = _layout(src)
        if old is not None:
            raise ValueError("Source already has an OpenPixelMark box")
        if slot is None and require_front:
            raise ValueError("No reserved header space before media")
        if dest.exists() or dest.is_symlink():
            raise FileExistsError(str(dest))
        # Publish atomically without clobbering an existing destination.
        temp = NamedTemporaryFile(dir=dest.parent, delete=False)
        try:
            with temp:
                src.seek(0)
                shutil.copyfileobj(src, temp, 1024 * 1024)
                if slot is not None:
                    offset, left = slot
                    temp.seek(offset)
                    temp.write(box)
                    if left:
                        temp.write(BOX.pack(left, b"free"))
                else:
                    offset = temp.tell()
                    temp.write(box)
                temp.flush()
                if _layout(temp)[0] != record:
                    raise ValueError("Metadata readback failed")
            os.link(temp.name, dest)
        finally:
            Path(temp.name).unlink(missing_ok=True)
    return {
        "placement": "header" if slot else "tail",
        "offset": offset,
        "added_bytes": 0 if slot else SIZE,
    }


def compare(metadata, pixels):
    """Classify two independent unsigned reads. Never merge partial claims."""
    for rec in (metadata, pixels):
        if rec is not None:
            payload.validate(rec)
    if pixels is None:
        return "no_record" if metadata is None else "metadata_only"
    if metadata is None:
        return "pixels_only"
    return "agree" if metadata == pixels else "conflict"


def _json(path):
    def unique(items):
        result = dict(items)
        if len(result) != len(items):
            raise ValueError("Duplicate JSON field")
        return result

    with path.open("rb") as f:
        data = f.read(8193)
    if len(data) > 8192:
        raise ValueError("BP1 JSON too long")
    return json.loads(data, object_pairs_hook=unique)


def main():
    parser = argparse.ArgumentParser(prog="python -m bp1.mp4", description=__doc__)
    actions = parser.add_subparsers(dest="op", required=True)
    add = actions.add_parser("add", help="Copy a file with one unsigned BP1 record")
    add.add_argument("source")
    add.add_argument("destination")
    add.add_argument("record", type=Path, help="Complete BP1 record as JSON")
    add.add_argument(
        "--require-front",
        action="store_true",
        help="Require spare header space before the first media box",
    )
    get = actions.add_parser("read", help="Read unsigned container metadata")
    get.add_argument("source")
    get.add_argument("--pixels", type=Path, help="Independent pixel decoder JSON record or null")
    args = parser.parse_args()
    try:
        if args.op == "add":
            result = write(
                args.source, args.destination, _json(args.record), require_front=args.require_front
            )
        else:
            rec = read(args.source)
            result = {"metadata": rec, "authenticated": False}
            if args.pixels:
                result["comparison"] = compare(rec, _json(args.pixels))
        print(json.dumps(result))
        return 2 if result.get("comparison") == "conflict" else 0
    except (ValueError, OSError, RecursionError, OverflowError) as exc:
        print(f"Metadata error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
