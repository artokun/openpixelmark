# Experimental MP4 metadata

Store one unsigned BP1 record in a flat MP4 or MOV file without re-encoding audio or video. The record is public and anyone can copy or replace it. Remuxing and transcoding can strip it. Adding metadata can invalidate existing signatures. Use a copy and add the record before any final signing step.

## Add and read a record

Install the SDK with `python -m pip install .` from the repository root. For a clip already marked in the pixels, reuse its complete eight-field BP1 record, including the original UUID and timestamp. For a metadata-only example, replace the public labels and action below with accurate values.

```sh
python -c "import json; from bp1 import payload; print(json.dumps(payload.new_record('Example', 'Studio', '1', 'sample/model', 'created')))" > record.json
python -m bp1.mp4 add input.mp4 output.mp4 record.json
python -m bp1.mp4 read output.mp4
```

The destination must be new and its filesystem must support hard links. The writer reports `placement`, `offset` and `added_bytes`. Pass `--require-front` to `add` to fail unless the record fits before the first media box.

The reader returns `metadata` (a record or `null`) and `authenticated: false`. It does not examine pixels. To compare with an independent pixel decoder, supply a file containing that decoder's complete record or JSON `null`.

```sh
python -m bp1.mp4 read output.mp4 --pixels decoded.json
```

Comparison returns `agree`, `conflict`, `metadata_only`, `pixels_only` or `no_record`. A conflict exits with status 2. Invalid files and I/O errors exit with status 1. Never fill missing pixel fields from metadata or count a metadata hit as pixel recovery.

Python callers can use `from bp1 import mp4`, then `mp4.write(source, destination, record, require_front=False)`, `mp4.read(path)` and `mp4.compare(metadata, pixels)`.

## Container layout

The 208-byte top-level `uuid` box contains an 8-byte header, the 16-byte OpenPixelMark user type `52e07825-5a56-448c-a9dc-75891385c0f4` and a canonical 184-byte BP1 packet. The writer reuses available zero padding in a suitable `free` box before the first `mdat` or appends the new box at EOF. Existing media offsets stay fixed. Duplicate records and damaged packets are rejected.

The parser checks top-level bounds only. It does not validate the full movie structure. Use ordinary nonfragmented files with explicit box sizes, a supported `ftyp` first, one `moov` and at least one `mdat`. The [tests](../tests/test_mp4.py) include an optional FFmpeg check of H.264 and AAC packets, timestamps and tags.
