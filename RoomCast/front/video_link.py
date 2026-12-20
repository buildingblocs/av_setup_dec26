"""Find the capture card across unplug and replug, with or without an HDMI signal."""
from pathlib import Path
import os
import subprocess
import time

CARD=Path('/dev/v4l/by-id/usb-MACROSILICON_Hagibis_CARD_ID-video-index0')

def identity(path=CARD):
    try:
        s=path.stat()
        return (s.st_dev,s.st_ino,s.st_rdev)
    except FileNotFoundError:
        return None

def attached(card):
    if card is None:
        return False
    # A stale handle may still be open even after Linux reuses the device number.
    p=subprocess.run(['pgrep','-x','-u',str(os.getuid()),'obs'],
                     capture_output=True,text=True,timeout=1)
    if p.returncode!=0:
        return False
    for pid in p.stdout.split():
        try:
            for f in (Path('/proc')/pid/'fd').iterdir():
                try:
                    dest=os.readlink(f)
                    if dest.startswith('/dev/video') and not dest.endswith(' (deleted)') and identity(f)==card:
                        return True
                except FileNotFoundError:
                    continue
        except FileNotFoundError:
            continue
    return False

class Replug:
    """Retry only after a physical device change. Black frames never trigger a reset."""
    def __init__(self):
        self.card=identity()
        self.check_at=None
        self.attempts=0

    def poll(self,send,log):
        now=time.monotonic()
        device=identity()
        if device!=self.card:
            self.card=device
            self.attempts=0
            self.check_at=now+2 if device else None
            log('Capture card attached' if device else 'Capture card disconnected')
            return
        if self.check_at is None or now<self.check_at:
            return
        if attached(device):
            self.check_at=None
            log('OBS has the current capture card')
        elif self.attempts<2:
            self.attempts+=1
            self.check_at=now+5
            send('video-in')
        else:
            self.check_at=None
            log('Check the HDMI video source in OBS')
