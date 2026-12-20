"""Direct mic route: send live speech around OBS monitoring. OBS capture and recording are unchanged."""
import signal,sys,subprocess as sp,json,time,math
from pathlib import Path
w=Path(__file__).resolve().parent
root=w.parent
sys.path.insert(0,str(root))
from aux import MIC
import voice,mutes
def run(*a):return sp.check_output(a,text=True,timeout=3).strip()
def engine():
 return sp.Popen(['/bin/bash','-c','source ./environment; exec ./direct'],stdin=sp.PIPE,text=True,cwd=w)
def waitports(p):
 for _ in range(40):
  if p.poll()!=None:raise RuntimeError("engine exited")
  if 'RoomCastDirect:right' in run('pw-link','-o').splitlines():return
  time.sleep(.05)
 raise RuntimeError("missing port")
def connect(src,tgt):run('pw-link',src,tgt)
MIX='roomcast_mix'
HOLD='roomcast_pause'
MICNAME='USB mic'
STATE=w/'monitor.json'
READY=w/'live'
def pulse(*a):return run('pactl',*map(str,a))
def items(name):return json.loads(pulse('-f','json','list',name))
def sinks():return {i['name']:i['index'] for i in items('sinks')}
def monitor(name):
 a=[s for s in items('sink-inputs') if s['properties'].get('node.name')=='OBS-Monitor' and s['properties'].get('media.name')==name and s['properties'].get('application.name')=='OBS']
 if len(a)!=1:raise RuntimeError('Ambiguous/missing OBS playback for '+name)
 return a[0]
def setupcontrols():
 mutes.lookup()
 if MICNAME not in mutes.controls:raise RuntimeError('Mic unavailable')
 mic=mutes.controls[MICNAME]
 group=mic.get_parent()
 db,=[n for n in group if n.get_role_name()=='label' and n.get_name().endswith(' dB')]
 mon,=[n for n in group if n.get_role_name()=='check box' and 'Monitoring' in n.get_description()]
 return db,mon
def settings(ctrl):
 mute=mutes.read().get(MICNAME,True)
 db,mon=ctrl
 db.clear_cache();mon.clear_cache()
 vol=db.get_name().split(' dB')[0].replace('−','-').replace(',','.')
 try:vol=min(float(vol),0.)
 except ValueError:vol=-100.
 enabled=mon.get_description()=='Disable Monitoring'
 v=voice.exchange()
 if not v or not v.receiving or mute or not enabled or vol<=-96 or not math.isfinite(vol):return (65,0.)
 return ((v.mode<<8)|v.strength,round(1.8158*10**(vol/20),5))
def validate():
 s=sinks()
 if HOLD in s or MIX not in s or STATE.exists():raise RuntimeError('Check existing route')
 old=monitor(MICNAME)
 assert old['sink']==s[MIX] and not old['mute']
 assert monitor('HDMI audio')['sink']==s[MIX]
 assert run('pw-link','-o').splitlines().count('OBS:monitor_MONO')==1
 assert 'RoomCastDirect:' not in run('pw-link','-o')
 src,=[i for i in items('source-outputs') if i['properties'].get('node.name')=='OBS' and i['properties'].get('media.name')==MICNAME]
 assert src['source']==next(i['index'] for i in items('sources') if i['name']==MIC) and not src['mute']
 assert src['volume']['mono']['value_percent']=='122%'
 assert pulse('get-default-sink')=='roomcast_desktop'
 ctrl=setupcontrols()
 print('OBS monitor',old['index'],'mic controls',settings(ctrl),'mute status',mutes.read())
 assert settings(ctrl)[1]>0
 return old,ctrl
def restore():
 READY.unlink(missing_ok=True)
 if not STATE.exists():return
 state=json.loads(STATE.read_text())
 for _ in range(10):
  if 'RoomCastDirect:' not in run('pw-link','-o'):break
  time.sleep(.05)
 else:raise RuntimeError('Direct sound still active')
 s=sinks()
 if s.get(HOLD)==state['sink']:
  for old in items('sink-inputs'):
   if old['index']==state['id'] and old['sink']==s[HOLD] and MIX in s and old['properties'].get('media.name')==MICNAME:
    pulse('move-sink-input',old['index'],MIX)
    print('Restored OBS playback',old['index'])
  if not any(t['sink']==s[HOLD] for t in items('sink-inputs')):
   pulse('unload-module',state['module'])
  else:raise RuntimeError('Isolated monitor still occupied')
 STATE.unlink(missing_ok=True)
def routing(old,s):
 a=monitor(MICNAME)
 if a['index']!=old['index'] or a['sink']!=s[HOLD]:raise RuntimeError('OBS playback changed')
 net=run('pw-link','-l')
 seq=net.splitlines()
 for port,target in [('left','roomcast_mix:playback_FL'),('right','roomcast_mix:playback_FR'),('mic','OBS:monitor_MONO')]:
  start=seq.index('RoomCastDirect:'+port)
  if seq[start+1].split()[-1]!=target or (start+2<len(seq) and seq[start+2].startswith(' ')):raise RuntimeError('Route changed: '+port)
 if any(i.startswith(HOLD+':monitor') for i in seq):raise RuntimeError('Isolated monitor has output')
 return a['mute']
def start():
 old,ctrl=validate()
 p=engine()
 try:
  waitports(p)
  module=pulse('load-module','module-null-sink','sink_name='+HOLD,'channels=2','rate=48000','sink_properties=device.description=RoomCast_Isolated priority.session=1')
  s=sinks()
  state=dict(id=old['index'],module=int(module),sink=s[HOLD])
  STATE.write_text(json.dumps(state))
  assert pulse('get-default-sink')=='roomcast_desktop'
  connect('OBS:monitor_MONO','RoomCastDirect:mic')
  for ch,n in [('left','FL'),('right','FR')]:
   connect('RoomCastDirect:'+ch,MIX+':playback_'+n)
  time.sleep(.15)
  assert p.poll() is None
  assert monitor(MICNAME)['sink']==s[MIX]
  assert monitor('HDMI audio')['sink']==s[MIX]
  # The engine sends only zeros until the old return is isolated and verified.
  pulse('move-sink-input',old['index'],HOLD)
  time.sleep(.045)
  paused=routing(old,s)
  assert monitor('HDMI audio')['sink']==s[MIX]
  checkat=time.monotonic()+.35
  print('Playback isolated. Direct path ready.')
  prev=None
  READY.write_text(str(p.pid))
  while p.poll() is None:
   now=time.monotonic()
   if now>=checkat:
    paused=routing(old,s)
    checkat=now+.45
   if MICNAME not in mutes.controls:ctrl=setupcontrols()
   preset,level=settings(ctrl)
   if paused:level=0
   if prev!=(preset,level):
    print(time.strftime('%T'),'control',preset,'level',level)
    prev=preset,level
   p.stdin.write(f'{preset} {level}\n')
   p.stdin.flush()
   time.sleep(.070)
  raise RuntimeError('Direct processor exited')
 finally:
  try:p.stdin.close()
  except Exception:pass
  try:p.wait(timeout=.7)
  except sp.TimeoutExpired:p.kill();p.wait()
  restore()
def stop(*args):raise SystemExit(0)
if __name__=='__main__':
 if sys.argv[1]=='check':validate()
 elif sys.argv[1]=='restore':restore()
 elif sys.argv[1]=='start':
  signal.signal(signal.SIGTERM,stop)
  start()
