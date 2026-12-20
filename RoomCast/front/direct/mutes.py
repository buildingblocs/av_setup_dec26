"""Mirror the OBS mute buttons for USB mic and HDMI audio onto their monitor streams."""
import gi,json,subprocess,time
gi.require_version('Atspi','2.0')
from gi.repository import Atspi,GLib
names=('USB mic','HDMI audio')
keys={"Mute '"+n+"'":n for n in names}
controls={}
last={}
next_check=0
last_lookup=0
def pulse(*args):
    return subprocess.check_output(['pactl',*map(str,args)],timeout=2,text=True)
def walk(obj,depth=0):
    if depth>12:return
    if obj.get_role_name()=='check box' and obj.get_name() in keys:
        controls[keys[obj.get_name()]]=obj
    for child in obj:
        if len(controls)==len(names):break
        if child:walk(child,depth+1)
def lookup():
    global last_lookup
    controls.clear()
    last_lookup=time.monotonic()
    app,=[a for a in Atspi.get_desktop(0) if a.get_name().lower()=='obs']
    for top in app:
        if 'Profile: RoomCast' in (top.get_name() or ''):walk(top)
def read():
    # Only release a mute with both the correct control and an explicit unmuted state.
    result={n:True for n in names}
    for n,w in list(controls.items()):
        try:
            w.clear_cache()
            ss=w.get_state_set()
            if ss.contains(Atspi.StateType.DEFUNCT) or keys.get(w.get_name())!=n:raise ValueError()
            result[n]=ss.contains(Atspi.StateType.CHECKED) or w.get_description()!='Mute'
        except Exception: controls.pop(n,None)
    return result
def sync(force=False):
    global next_check,last
    now=time.monotonic()
    try:
        state=read()
        if state!=last or force or now>=next_check:
            sink=next(s['index'] for s in json.loads(pulse('-f','json','list','sinks')) if s['name']=='roomcast_mix')
            seen=set()
            for stream in json.loads(pulse('-f','json','list','sink-inputs')):
                p=stream['properties']; name=p.get('media.name')
                if name not in state or stream['sink']!=sink or p.get('node.name')!='OBS-Monitor' or p.get('application.name')!='OBS':continue
                seen.add(name)
                if stream['mute']!=state[name]:
                    pulse('set-sink-input-mute',stream['index'],int(state[name]))
            if state!=last:print('Monitor mutes',state,'controls',sorted(controls),'routes',sorted(seen),flush=True)
            next_check=now+2
            last=state
        if len(controls)<2 and now-last_lookup>2:lookup()
    except Exception as exc:
        print('Waiting for RoomCast mixer',str(exc)[:100],flush=True)
    return True
def changed(event):
    try:
        if event.source in controls.values():GLib.idle_add(immediate)
    except Exception:pass
def immediate():
    sync(True)
    return False
if __name__=='__main__':
    lookup()
    listener=Atspi.EventListener.new(changed)
    listener.register('object:state-changed:checked')
    sync(True)
    GLib.timeout_add(180,sync)
    GLib.MainLoop().run()
