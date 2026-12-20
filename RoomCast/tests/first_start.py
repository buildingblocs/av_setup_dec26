"""Exercise both service startup orders with a disposable HOME and no LAN."""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

front = Path(__file__).resolve().parents[1] / 'front'
sys.path.insert(0, str(front))

with TemporaryDirectory() as location:
    os.environ.update(HOME=location, XDG_RUNTIME_DIR=location)
    import settings
    assert not settings.AUTH.exists()
    # No status.json is created, so the receiver has no interface to bind.
    for first in (True, False):
        p = subprocess.Popen(['/usr/bin/node', 'receiver.cjs'], cwd=front)
        try:
            p.wait(timeout=1)
            raise AssertionError(f'receiver exited during startup, status {p.returncode}')
        except subprocess.TimeoutExpired:
            pass
        finally:
            if p.poll() is None:
                p.terminate()
                p.wait(timeout=5)
        if first:
            assert not settings.AUTH.exists()
            settings.configure(('test0', '192.168.10.19', '192.168.10.0/24'))
            assert settings.AUTH.stat().st_mode & 0o777 == 0o600
            initial = settings.access()
        assert settings.access() == initial
print('Receiver can start before or after local relay setup.')
