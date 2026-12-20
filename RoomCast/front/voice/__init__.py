"""RoomCast voice presets. Live state exists only while OBS owns the filter."""
import ctypes as C
import fcntl
import os
from pathlib import Path
import struct
import time
from typing import NamedTuple

ROOT = Path(__file__).resolve().parent
CONTROL = Path(os.environ["XDG_RUNTIME_DIR"]) / "app/com.obsproject.Studio/roomcast-voice"
NAMES = ("Normal", "Giant", "Chipmunk", "Robot", "Alien", "Walkie-talkie",
         "Eric Cartman", "Homer Simpson", "Peter Griffin",
         "Kermit", "Darth Vader", "Stadium PA", "Nature Narrator")
LEGACY_EFFECTS = 6
DEFAULT = (0, 65)


class State(NamedTuple):
    mode: int
    strength: int
    receiving: bool
    pending: bool
    effect_count: int


def exchange(change=None):
    """Inspect the active filter, optionally updating both parameters together."""
    try:
        fd = os.open(CONTROL, os.O_CLOEXEC | os.O_NOFOLLOW | os.O_RDWR)
    except FileNotFoundError:
        return None
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError:
            pass  # Only a running OBS filter holds the exclusive lock.
        else:
            return None
        data = os.pread(fd, 20, 0)
        if len(data) not in (16, 20):
            return None
        magic, request, applied, tick = struct.unpack_from("=4I", data)
        # A reopened panel may encounter yesterday's filter until OBS relaunches.
        count = struct.unpack_from("=I", data, 16)[0] if len(data) == 20 else LEGACY_EFFECTS
        count = min(count, len(NAMES))
        if magic != 0x52435631 or request >> 8 >= count or not 1 <= request & 255 <= 100:
            return None
        age = (time.monotonic_ns() // 1000000 - tick) & 0xffffffff
        receiving = tick != 0 and age < 1500
        if change is not None:
            mode, strength = change
            if not 0 <= mode < len(NAMES) or not 1 <= strength <= 100:
                raise ValueError("Invalid voice setting")
            if mode < count and (receiving or mode == 0):
                request = mode << 8 | strength
                if os.pwrite(fd, struct.pack("=I", request), 4) != 4:
                    raise OSError("Voice control write failed")
        return State(request >> 8, request & 255, receiving, request != applied, count)
    finally:
        os.close(fd)


def preview(mode, strength):
    """Render a synthetic mono sample in memory using the live DSP code."""
    sample = (ROOT / 'sample.f32').read_bytes()
    if not mode:
        return sample
    lib = C.CDLL(str(ROOT / "preview.so"))
    lib.voice_create.argtypes = [C.c_uint, C.c_uint]
    lib.voice_create.restype = C.c_void_p
    lib.voice_free.argtypes = [C.c_void_p]
    lib.voice_free.restype = None
    lib.voice_process.argtypes = [C.c_void_p, C.POINTER(C.c_void_p), C.c_uint, C.c_uint, C.c_uint]
    lib.voice_process.restype = None
    buf = C.create_string_buffer(sample, len(sample))
    channels = (C.c_void_p * 1)(C.addressof(buf))
    voice = lib.voice_create(48000, 1)
    if not voice:
        raise OSError("Could not start the preview")
    try:
        lib.voice_process(voice, channels, len(sample)//4, mode, strength)
        return buf.raw
    finally:
        lib.voice_free(voice)
