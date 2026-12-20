"""Run the browser tests against a local mock server, then stop it."""
import json
import subprocess
import sys
import time
from pathlib import Path

def main():
    here = Path(__file__).resolve().parent
    port_file = here/'test-ports.json'
    port_file.unlink(missing_ok=True)
    fixture = subprocess.Popen([sys.executable, '-B', 'fixture.py'], cwd=here)
    try:
        for _ in range(150):
            if fixture.poll() is not None:
                raise RuntimeError('Controller fixture exited during startup')
            if port_file.is_file() and port_file.stat().st_size:
                ports = json.loads(port_file.read_text())
                if len(ports) == 2:
                    break
            time.sleep(.1)
        else:
            raise TimeoutError('No fixture ports')
        for suite in ('browser.cjs',):
            subprocess.run(['node', suite], cwd=here, check=True, timeout=150)
    finally:
        if fixture.poll() is None:
            fixture.terminate()
            try:
                fixture.wait(timeout=5)
            except subprocess.TimeoutExpired:
                fixture.kill()
                fixture.wait()
        port_file.unlink(missing_ok=True)

if __name__ == '__main__':
    main()
