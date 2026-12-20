"""A throwaway RoomCast runtime for the tests. It never touches the real mixer or relay."""
import json, pathlib, sys, os, tempfile, threading, time, fcntl, struct, ipaddress
from unittest import mock
from http.server import ThreadingHTTPServer
here=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'front'))
tmp=tempfile.TemporaryDirectory(prefix='rc-remote-', dir=here)
os.environ.update(HOME=tmp.name,XDG_RUNTIME_DIR=tmp.name,QT_QPA_PLATFORM='offscreen')
import webcontrol as w, control as c, voice, slides, settings, titles, sonobus_sender as sono
assert settings.RUN.parent==pathlib.Path(tmp.name)==voice.CONTROL.parents[2]
settings.RUN.mkdir()
voice.CONTROL.parent.mkdir(parents=True)
slides.MARKER.touch()
settings.DATA.mkdir(parents=True)
sono.READY.touch()
net=('test0','192.168.10.19',str(w.VENUE))
settings.status(dict(state='Live',device=net[0],ip=net[1],lan=net[2],readers=2))
file=voice.CONTROL.open('w+b', buffering=0)
fcntl.flock(file,fcntl.LOCK_EX)
def heartbeat():
  tick=(time.monotonic_ns()//1000000)&0xffffffff
  mode=os.pread(file.fileno(),4,4)
  os.pwrite(file.fileno(),mode+struct.pack('=I',tick),8)
def reset_voice(count=13):
  os.pwrite(file.fileno(),struct.pack('=5I',0x52435631,65,65,0,count),0)
  heartbeat()
reset_voice()
def ticking():
  while True:
    heartbeat()
    time.sleep(.04)
c.obs_running=mock.Mock(return_value=True)
c.launch_obs=mock.Mock()
c.audio_standby=mock.Mock()
c.service=mock.Mock()
sono.running=mock.Mock(return_value=True)
w.network=mock.Mock(return_value=net)
w.obs_info=mock.Mock(return_value=(True,True))
w.overlay_ready=mock.Mock(return_value=True)
w.get_links=mock.Mock(return_value=([dict(name='Middle',ip='192.168.10.50',video=True,audio=True),dict(name='Back',ip='192.168.10.135',video=True,audio=True)],True))
w.subprocess.run=mock.Mock(side_effect=AssertionError('Unexpected external command in fixture'))
w.subprocess.Popen=mock.Mock(side_effect=AssertionError('Unexpected subprocess in fixture'))
controller=w.Controller(net[1])
web=w.Server(('127.0.0.1',0),ipaddress.ip_network('127.0.0.0/8'),controller)
overlay=ThreadingHTTPServer(('127.0.0.1',0),titles.Handler)
def start():
 for f in [ticking,web.serve_forever,overlay.serve_forever]:
  threading.Thread(target=f,daemon=True).start()
if __name__=='__main__':
 import signal
 def finish(*_):
  raise SystemExit(0)
 signal.signal(signal.SIGTERM, finish)
 start()
 (here/'test-ports.tmp').write_text(json.dumps([web.server_port,overlay.server_port]))
 (here/'test-ports.tmp').replace(here/'test-ports.json')
 print('Ready',web.server_port,overlay.server_port,flush=True)
 try:time.sleep(900)
 finally:
  web.shutdown()
  overlay.shutdown()
