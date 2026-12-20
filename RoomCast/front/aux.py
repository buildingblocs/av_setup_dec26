"""Keep the event mix on the built-in headphone jack and desktop apps silent."""
import json, os, select, sys, subprocess
from pathlib import Path

AUX='alsa_output.pci-0000_00_1f.3.analog-stereo'
MIC='alsa_input.usb-C-Media_Electronics_Inc._USB_Audio_Device-00.mono-fallback'
DESKTOP='roomcast_desktop'
SESSION=Path(os.environ['XDG_RUNTIME_DIR'])/'roomcast-aux-state.json'
def pulse(*args):
    return subprocess.check_output(['pactl',*map(str,args)],text=True,timeout=5).strip()
def sinks():
    return {s['name']:s for s in json.loads(pulse('-f','json','list','sinks'))}
def local_trim():
    # The LAN mix is 5.17 dB hotter. Cancel that increase only on the AUX leg.
    for stream in json.loads(pulse('-f','json','list','sink-inputs')):
        if stream['properties'].get('node.name')=='output.roomcast_speakers':
            pulse('set-sink-input-volume',stream['index'],'82%')
            return True
    return False
def start():
    current=sinks()
    if AUX not in current: raise RuntimeError('Built-in audio output unavailable')
    previous=pulse('get-default-sink')
    if previous==DESKTOP: previous=AUX
    if DESKTOP not in current:
        pulse('load-module','module-null-sink','sink_name='+DESKTOP,'channels=2','rate=48000',
              'sink_properties=device.description=RoomCast_Muted_Desktop')
    if not SESSION.exists(): SESSION.write_text(json.dumps({'default':previous}))
    pulse('set-sink-mute',DESKTOP,1)
    if pulse('get-default-sink')!=DESKTOP: pulse('set-default-sink',DESKTOP)
    if 'roomcast_hdmi' in current: pulse('set-sink-mute','roomcast_hdmi',1)
    for stream in json.loads(pulse('-f','json','list','sink-inputs')):
        name=stream['properties'].get('node.name','')
        if stream['sink']==current[AUX]['index'] and name not in ('output.roomcast_speakers','effect_output.dell-speakers'):
            pulse('move-sink-input',stream['index'],DESKTOP)
    local_trim()
    if MIC in {o['name'] for o in json.loads(pulse('-f','json','list','sources'))}:
        pulse('set-source-volume',MIC,'67%')
        subprocess.run(['amixer','-q','-c','Device','sset','Auto Gain Control','off'],timeout=4)
    # Do not force a headphone port when unplugged or fall back to speakers.
    if sinks()[AUX].get('active_port')!='analog-output-headphones':
        for stream in json.loads(pulse('-f','json','list','sink-inputs')):
            if stream['properties'].get('node.name')=='output.roomcast_speakers':
                pulse('set-sink-input-mute',stream['index'],'1')
        print('Local AUX held until headphones are connected.', flush=True)
        return
    pulse('set-sink-volume',AUX,'35%')
    pulse('set-sink-mute',AUX,0)
    subprocess.run(['amixer','-q','-c','PCH','sset','Speaker','mute'],timeout=4)
def stop():
    if not SESSION.exists():return
    current=sinks()
    previous=json.loads(SESSION.read_text())['default']
    if AUX in current: pulse('set-sink-mute',AUX,1)
    if pulse('get-default-sink')==DESKTOP and previous in current:
        pulse('set-sink-mute',previous,1)
        pulse('set-default-sink',previous)
    # pactl's JSON module list can omit the module ID. The short list includes it.
    for line in pulse('list','short','modules').splitlines():
        fields=line.split(None,2)
        if len(fields)==3 and fields[1]=='module-null-sink' and ('sink_name='+DESKTOP) in fields[2].split():
            pulse('unload-module',fields[0])
    SESSION.unlink(missing_ok=True)
def mix():
    import time
    gains={'HDMI audio':'100%', 'USB mic':'122%'}
    for _ in range(20):
        streams=json.loads(pulse('-f','json','list','source-outputs'))
        found={s['properties'].get('media.name'):s['index'] for s in streams
               if s['properties'].get('application.name')=='OBS'}
        if gains.keys() <= found.keys() and local_trim():
            for name,value in gains.items():
                pulse('set-source-output-volume',found[name],value)
            return
        time.sleep(.25)
    raise RuntimeError('RoomCast audio connections missing. Check the OBS inputs and AUX output.')
if __name__=='__main__':
    if sys.argv[1]=='mix':mix()
    if sys.argv[1]=='start':start()
    if sys.argv[1]=='stop':stop()
    if sys.argv[1]=='follow':
        fd=os.pidfd_open(int(sys.argv[2]))
        poll=select.poll()
        poll.register(fd,select.POLLIN)
        poll.poll()
        stop()
