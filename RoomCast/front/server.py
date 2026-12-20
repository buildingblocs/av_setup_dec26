"""Run the wired MediaMTX relay. OBS owns all capture, mixing and encoding."""
import os, signal, subprocess, time
from settings import ROOT, configure, network, status, metrics

os.umask(0o077)
def shutdown(*args): raise SystemExit(0)
signal.signal(signal.SIGTERM,shutdown)
server=None
try:
    while True:
        net=network()
        if not net:
            status({'state':'Waiting for Ethernet'})
            time.sleep(1)
            continue
        iface,ip,cidr=net
        config=configure(net)
        server=subprocess.Popen([str(ROOT/'bin/mediamtx'),str(config)])
        while net==network():
            if server.poll() is not None: raise RuntimeError('MediaMTX stopped')
            try:
                m=metrics()
                status(dict(state='Live' if m['online'] else 'Standby',ip=ip,device=iface,lan=cidr,readers=m['readerCount']))
            except OSError: pass
            time.sleep(1)
        server.terminate()
        server.wait(timeout=5)
        server=None
finally:
    if server is not None and server.poll() is None:
        server.terminate()
        try: server.wait(timeout=4)
        except subprocess.TimeoutExpired: server.kill()
