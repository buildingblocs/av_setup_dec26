#!/usr/bin/python3
"""RoomCast command line: prepare and launch the OBS show, the MediaMTX relay and SonoBus."""
import json, os, sys, subprocess, time, re
from pathlib import Path
from settings import ROOT, read_status, network
from health import Health
from slides import standby
import sonobus_sender as sono
OBS=Path.home()/'.var/app/com.obsproject.Studio/config/obs-studio'
PROFILE=OBS/'basic/profiles/RoomCast'
SCENE=OBS/'basic/scenes/RoomCast.json'

def output(*args):
    return subprocess.check_output(args,text=True,timeout=8)

def service(action):
    subprocess.run(['systemctl','--user',action,'roomcast.service'],check=True)

def obs_running():
    return subprocess.run(['pgrep','-u',str(os.getuid()),'-x','obs'],stdout=subprocess.DEVNULL).returncode==0

def prepare():
    if obs_running(): raise RuntimeError('OBS is open. Close it before relaunching the RoomCast profile.')
    net=network()
    if not net: raise RuntimeError('Connect the wired 192.168.10.0/24 LAN first.')
    devices=list(Path('/dev/v4l/by-id').glob('usb-MACROSILICON_Hagibis_*-video-index0'))
    if len(devices)!=1: raise RuntimeError('Connect one HDMI capture card.')
    video=devices[0]
    caps=output('v4l2-ctl','-d',str(video),'--list-formats-ext')
    raw=caps.split("'YUYV'")[-1].split('Size: Discrete',2)
    fast=len(raw)>1 and '1920x1080' in raw[1] and '60.000 fps' in raw[1]
    fps=60 if fast else 30
    fmt='YUYV' if fast else 'MJPG'
    d=json.loads(SCENE.read_text())
    record_middle=sono.receiving()
    inputs=output('pactl','list','short','sources')
    for src in d['sources']:
        if src['id']=='v4l2_input' and src['name']=='Capture card video':
            src['settings'].update(device_id=str(video),pixelformat=int.from_bytes(fmt.encode(),'little'),resolution=(1920<<32)+1080,framerate=(1<<32)+fps,buffering=False)
        if src['id']=='pulse_input_capture' and src['name']=='HDMI audio':
            names=[line.split()[1] for line in inputs.splitlines() if 'alsa_input.usb-MACROSILICON_Hagibis_' in line]
            if len(names)==1: src['settings']['device_id']=names[0]
        if src['id']=='pulse_input_capture' and src['settings'].get('device_id')=='roomcast_middle_mic':
            src.update(muted=not record_middle,monitoring_type=0)
            continue
        if record_middle and src['id']=='pulse_input_capture':
            src.update(muted=True,monitoring_type=0)
            continue
        if src['id']=='pulse_input_capture' and src['settings']['device_id'] not in inputs:
            if src['name']=='USB mic':
                src['muted']=True
                print('USB mic disconnected. Continue with HDMI while waiting for the adapter.')
                continue
            raise RuntimeError('Connect the audio device for '+src['name']+'.')
    outputs=json.loads(output('kscreen-doctor','-j'))['outputs']
    main=next((x for x in outputs if x['name']=='eDP-1' and x['enabled']),None)
    ext=next((x for x in outputs if x['enabled'] and x['name']!='eDP-1' and x.get('connected',True)),None)
    if not main: raise RuntimeError('Enable the laptop display first.')
    if not ext: print('Waiting for the projector. Starting the LAN feed on its own.')
    if ext and ext.get('replicationSource'):
        output('kscreen-doctor','output.'+ext['name']+'.mirror.none','output.'+ext['name']+'.position.1829,0')
        time.sleep(0.5)
    if not sono.BINARY.exists(): raise RuntimeError('SonoBus is not installed.')
    if not sono.running() and any(x.startswith('SonoBus:') for x in sono.ports('-i')):
        raise RuntimeError('Close the existing SonoBus sender before launching the show.')
    output('systemctl','--user','start','roomcast-front.service')
    for _ in range(30):
        if 'roomcast_mix' in output('pactl','list','short','sinks'): break
        time.sleep(.1)
    else: raise RuntimeError('RoomCast mixer unavailable. Check the built-in AUX output.')
    if record_middle:
        output('systemctl','--user','start','roomcast-record-input.service')
        for _ in range(30):
            if 'roomcast_middle_mic' in output('pactl','list','short','sources'):break
            time.sleep(.1)
        else: raise RuntimeError('Middle recording input is unavailable.')
        for stream in json.loads(output('pactl','-f','json','list','sink-inputs')):
            if stream['properties'].get('media.name')=='RoomCast_AUX':
                output('pactl','set-sink-input-mute',str(stream['index']),'1')
    ini=PROFILE/'basic.ini'
    config=ini.read_text()
    config=re.sub(r'(?m)^MonitoringDeviceId=.*$', 'MonitoringDeviceId=roomcast_mix', config)
    config=re.sub(r'(?m)^MonitoringDeviceName=.*$', 'MonitoringDeviceName=RoomCast_Mix', config)
    ini.write_text(config)
    service('start')
    # Avoid projecting onto the laptop when its HDMI adapter is absent.
    d['saved_projectors']=[]
    if ext:
        idx=1 if main['priority']<ext['priority'] else 0
        d['saved_projectors']=[dict(type=3,monitor=idx,geometry='',alwaysOnTopOverridden=False)]
    p=PROFILE/'service.json'
    s=json.loads(p.read_text())
    s['settings']['server']=f'http://{net[1]}:8889/room/whip'
    for dest,conf in [(SCENE,d),(p,s)]:
        tmp=dest.with_suffix('.tmp')
        tmp.write_text(json.dumps(conf,indent=2))
        tmp.replace(dest)
    for i in range(40):
        if read_status().get('ip')==net[1]: break
        time.sleep(.1)
    else: raise RuntimeError('The relay is still waiting for the LAN.')

def audio_standby():
    if obs_running():raise RuntimeError('OBS is already running.')
    if not network():raise RuntimeError('Connect the wired venue LAN first.')
    if sono.running():return
    if any(x.startswith('SonoBus:') for x in sono.ports('-i')):
        raise RuntimeError('Close the other local SonoBus session first.')
    service('start')
    output('systemctl','--user','start','roomcast-front.service')
    for _ in range(50):
        if 'roomcast_mix:monitor_FL' in sono.ports('-o') and read_status().get('ip'):break
        time.sleep(.1)
    else:raise RuntimeError('The local mix and LAN relay are not ready.')
    if output('pactl','get-default-sink').strip()=='roomcast_mix':
        raise RuntimeError('Choose a different desktop output before starting SonoBus.')
    output('systemctl','--user','start','roomcast-sonobus.service')


def launch_obs():
    prepare()
    output('systemd-run','--user','--collect','--unit=roomcast-obs','--description=OBS Studio – RoomCast',
           '/usr/bin/systemd-inhibit','--what=sleep:idle:handle-lid-switch','--mode=block','--who=RoomCast','--why=Live OBS projection and streaming',
           '/usr/bin/kde-inhibit','--power','--screenSaver',str(ROOT/'audio-period'),'/usr/bin/flatpak','run','--env=PULSE_LATENCY_MSEC=6','com.obsproject.Studio','--profile','RoomCast','--collection','RoomCast','--startstreaming')
    subprocess.Popen(['systemd-run','--user','--collect','--unit=roomcast-layout',str(ROOT/'layout')])
    output('systemctl','--user','start','roomcast-sonobus.service')

def info():
    s=read_status()
    print('RoomCast  •  '+s['state'])
    if sono.receiving():
        print('Audio     SonoBus · Middle mic to recording · receive only' if sono.READY.exists() else 'Audio     Middle receiver idle')
    else:
        print('Audio     SonoBus · '+ ('stereo mix linked' if sono.READY.exists() else 'sender idle'))
    if s.get('ip'):
        print(f"Control   http://{s['ip']}:8891/")
        link,players=Health().update(s)
        print(link)
        print(f"Video     http://{s['ip']}:8890/screen/")
        print(f"SonoBus   {sono.MIDDLE if sono.receiving() else s['ip']}:10999  ·  {sono.GROUP}")
        print(f"Fallback  http://{s['ip']}:8889/room/")
        print(f"VLC       rtsp://{s['ip']}:8554/room")
        print('WebRTC    '+(players or 'No connected browsers'))
        if sono.receiving():print('Middle hosts SonoBus. Both browsers receive video only.')
        else:print('Receivers: muted browser for video, SonoBus for sound.')

if __name__=='__main__':
    cmd=sys.argv[1] if len(sys.argv)>1 else 'panel'
    try:
        if cmd=='panel':
            from panel import launch
            launch()
        elif cmd in ['start','stop','restart']: service(cmd)
        elif cmd=='soundcheck':audio_standby()
        elif cmd=='live': launch_obs()
        elif cmd=='standby': standby(sys.argv[2] if len(sys.argv)>2 else 'auto')
        elif cmd in ['join','status']: info()
        else: sys.exit('Usage: roomcast [panel|live|soundcheck|start|status|join|stop|restart|standby auto|standby on|standby half|standby off]')
    except (RuntimeError,subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
