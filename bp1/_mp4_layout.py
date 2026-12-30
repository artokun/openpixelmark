"""Bounded file access for the native top-level BP1 box scanner."""
import ctypes as ct

_ERRORS = {
    -1: "Invalid MP4 scanner state",
    -2: "Too many top-level boxes",
    -3: "Invalid box bounds or open-ended size",
    -4: "Expected ftyp first",
    -5: "Unsupported MP4/MOV brand or file type",
    -6: "Fragmented or indexed media is unsupported",
    -7: "Empty movie header",
    -8: "No media data",
    -9: "Short user type",
    -10: "Expected one movie header and media data",
    -11: "Duplicate BP1 metadata or invalid size",
}


def configure_ctypes(lib):
    lib.opm_mp4_step.argtypes = [
        ct.c_void_p, ct.c_size_t, ct.c_uint64, ct.c_void_p, ct.c_size_t,
    ]
    lib.opm_mp4_step.restype = ct.c_int32


def _exact(file, count):
    chunk = file.read(count)
    if len(chunk) != count:
        raise ValueError("Short read in MP4")
    return chunk


def scan(lib, file, size, payload):
    """Call after checking the regular file and its size in the host."""
    if not 0 <= size < 1 << 64:
        raise ValueError("Invalid MP4 size")
    state = (ct.c_uint64 * 7)()
    record = None
    while True:
        at = state[0]
        file.seek(at)
        prefix = b"" if at == size else _exact(file, 8)
        while True:
            result = lib.opm_mp4_step(prefix, len(prefix), size, state, len(state))
            if lib.blood_last_trap_code():
                raise RuntimeError("Blood MP4 scanner trapped")
            if result < 0:
                raise ValueError(_ERRORS.get(result, "Invalid MP4 layout"))
            if result == 0:
                break
            if not len(prefix) < result <= 216:
                raise RuntimeError("Invalid native MP4 prefix request")
            prefix += _exact(file, result - len(prefix))
        if at == size:
            return record, (state[5], state[6]) if state[5] else None
        if not at < state[0] <= size:
            raise RuntimeError("Invalid native MP4 box position")
        if state[4] and record is None:
            if not at < state[4] <= state[0] - 184:
                raise RuntimeError("Invalid native BP1 offset")
            file.seek(state[4])
            packet = _exact(file, 184)
            record = payload.decode(packet)
            # Metadata is lossless. A repaired payload is not canonical.
            if record is None or payload.encode(record) != packet:
                raise ValueError("Invalid BP1 metadata")
