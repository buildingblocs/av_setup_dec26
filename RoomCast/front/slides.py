"""Shared titles for the desktop, LAN remote and the OBS browser overlay."""
import fcntl
import os
import tempfile
import time
from pathlib import Path
from settings import RUN

MARKER = RUN.parent / 'app/com.obsproject.Studio/roomcast-picture'
TITLE = RUN / 'force-standby'
LIVE = RUN / 'force-live'
MODES = ('auto', 'on', 'half', 'off')


def standby_mode():
    try:
        return 'half' if TITLE.read_bytes() == b'half' else 'on'
    except FileNotFoundError:
        return 'off' if LIVE.exists() else 'auto'


def standby(mode, expected=None):
    if mode not in MODES:
        raise RuntimeError('Choose auto, on, half or off.')
    if not RUN.is_dir():
        raise RuntimeError('Start RoomCast first.')
    with (RUN / 'slides.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if expected is not None and expected != standby_mode():
            raise RuntimeError('The slide changed on another controller.')
        if mode in ('on', 'half'):
            # Keep the previous title visible until its replacement is complete.
            with tempfile.NamedTemporaryFile(dir=RUN, delete=False) as f:
                if mode == 'half':
                    f.write(b'half')
            try:
                os.replace(f.name, TITLE)
            finally:
                Path(f.name).unlink(missing_ok=True)
            LIVE.unlink(missing_ok=True)
        else:
            if mode == 'off':
                LIVE.touch()
            else:
                LIVE.unlink(missing_ok=True)
            TITLE.unlink(missing_ok=True)
    print('Standby image', mode)


def visible(mode):
    if mode != 'auto':
        return mode != 'off'
    try:
        return time.time() - MARKER.stat().st_mtime > 1.15
    except OSError:
        return False
