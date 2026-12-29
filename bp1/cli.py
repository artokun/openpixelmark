"""Local still-image interface for unsigned BP1 records."""

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from . import payload, watermark


def _pixels(path):
    with Image.open(path, formats=("PNG", "JPEG", "WEBP")) as image:
        if getattr(image, "is_animated", False):
            raise ValueError("Use a single still image")
        if max(image.size) > 65536 or image.width * image.height > 64_000_000:
            raise ValueError("Image exceeds 64 megapixels or 65536 pixels per side")
        alpha = "A" in image.getbands() or "transparency" in image.info
        return np.asarray(ImageOps.exif_transpose(image).convert("RGBA" if alpha else "RGB"))


def main(argv=None):
    parser = argparse.ArgumentParser(description="Work with unsigned BP1 marks in still PNG, JPEG or WebP files.")
    commands = parser.add_subparsers(dest="command", required=True)
    embed = commands.add_parser("embed", help="Write a new marked PNG and print its public record.")
    embed.add_argument("input", type=Path)
    embed.add_argument("output", type=Path, help="New .png file. Source metadata is omitted.")
    for field in ("provider", "system", "version", "model-id"):
        embed.add_argument("--" + field, required=True)
    embed.add_argument("--action", choices=("created", "altered"), default="created")
    embed.add_argument("--assistive", action="store_true", help="Set the assistive technology flag.")
    read = commands.add_parser("read", help="Print an unsigned record or null if no mark is recovered.")
    read.add_argument("input", type=Path)
    read.add_argument("--recover", action="store_true", help="Try additional, slower recovery methods.")
    args = parser.parse_args(argv)

    try:
        if args.command == "read":
            pixels = _pixels(args.input)
            record = watermark.recover(pixels)[0] if args.recover else watermark.extract(pixels)
        else:
            if args.output.suffix.lower() != ".png":
                parser.error("Output must have a .png extension")
            record = payload.new_record(
                args.provider, args.system, args.version, args.model_id, args.action, args.assistive
            )
            marked = watermark.embed(_pixels(args.input), record)
            with args.output.open("xb") as stream:
                Image.fromarray(marked).save(stream, format="PNG")
    except (OSError, ValueError, RuntimeError, Image.DecompressionBombError) as exc:
        parser.error(str(exc))

    print(json.dumps(record, sort_keys=True))
    return 0
