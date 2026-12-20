"""Read-only check of the running show. Never captures, plays or changes audio. Writes the report shown on /check."""
import json, os, sys, time, shutil, tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from statistics import median
from datetime import datetime
root=Path.home()/'.local/share/roomcast'
sys.path.insert(0,str(root))
import links, settings, slides, voice, webcontrol, sonobus_sender as sono
import video_link
from room_addresses import ROOMS
from aux import AUX, MIC, pulse

issues=[]
lines=[]
def verify(ok,description):
    lines.append(('OK    ' if ok else 'CHECK ')+description)
    if not ok:issues.append(description)

def snapshot():
    state=settings.read_status()
    host=state.get('ip','')
    interfaces=settings.network()
    verify(state['state']=='Live' and host and interfaces and host==interfaces[1],'OBS → LAN video')
    if not host or not interfaces:return
    samples={ip:[] for ip in ROOMS}
    times={ip:[] for ip in ROOMS}
    with ThreadPoolExecutor(max_workers=2) as pool:
        start=time.monotonic()
        for step in range(11):
            time.sleep(max(0,start+step-time.monotonic()))
            jobs={ip:pool.submit(links.ping,interfaces[0],ip) for ip in ROOMS}
            audio=links.sono_links(host) or {}
            video={}
            for s in settings.metrics('/v3/webrtcsessions/list')['items']:
                if s['state']!='read' or s['path']!='room' or not s['peerConnectionEstablished']:continue
                remote=(s.get('remoteCandidate') or '').split('/')
                addr=remote[-2] if len(remote)>=4 else s['remoteAddr'].rsplit(':',1)[0]
                video[addr]=(s['created'],s['outboundRTPPackets'])
            for ip in ROOMS:
                samples[ip].append((*video.get(ip,(None,0)),ip in audio))
                ms=jobs[ip].result()
                if ms is not None:times[ip].append(ms)
    device=video_link.identity()
    if device is None:
        verify(False,'Capture card disconnected')
    elif not video_link.attached(device):
        verify(False,'Capture card connected, but OBS has closed its video')
    else:
        verify(True,'Capture card video in OBS')
        marker=slides.MARKER
        picture=marker.is_file() and time.time()-marker.stat().st_mtime<=1.15
        if picture:
            lines.append('      HDMI picture detected')
        else:
            lines.append('      No visible HDMI picture. Check the presenter laptop when ready.')
    for ip,name in ROOMS.items():
        log=samples[ip]
        flow=all(i[0] and i[0]==j[0] and j[1]>i[1] for i,j in zip(log,log[1:]))
        linked=all(r[2] for r in log)
        verify(flow and linked,f"{name} · {ip} · video {'flowing' if flow else 'interrupted'} · SonoBus {'linked' if linked else 'check link'}")
        ms=times[ip]
        if ms:
            lines.append(f'      LAN round trips · {len(ms)}/11 replies · median {median(ms):.1f} ms · peak {max(ms):.1f} ms')
        else:lines.append('      No ping replies')
    try:
        sono.verify()
        verify(sono.running(),'SonoBus stereo routing')
    except Exception:verify(False,'Check SonoBus stereo routing')
    def items(kind):return json.loads(pulse('-f','json','list',kind))
    sources={s['name']:s for s in items('sources')}
    sinks={s['name']:s for s in items('sinks')}
    inputs,outputs=items('source-outputs'),items('sink-inputs')
    def active(rows,node,media,key,index):
        return any(s['properties'].get('node.name')==node and s['properties'].get('media.name')==media and
                   s.get(key)==index and not s.get('mute',True) for s in rows)
    aux=sinks.get(AUX,{})
    mix=sinks.get('roomcast_mix',{})
    verify(aux.get('active_port')=='analog-output-headphones' and not aux.get('mute',True) and
           active(outputs,'output.roomcast_speakers','RoomCast_AUX','sink',aux.get('index')),'Front AUX connected and unmuted')
    for name,src in [('USB mic',MIC),('HDMI audio',next((n for n in sources if n.startswith('alsa_input.usb-') and 'Hagibis' in n),''))]:
        source=sources.get(src,{})
        captured=not source.get('mute',True) and active(inputs,'OBS',name,'source',source.get('index'))
        standard=active(outputs,'OBS-Monitor',name,'sink',mix.get('index'))
        if name=='USB mic' and ('roomcast_pause' in sinks or (Path(__file__).resolve().parent/'direct'/'live').exists()):
            sys.path.insert(0,str(Path(__file__).resolve().parent/'direct'))
            import route
            direct=False
            try:
                held=json.loads(route.STATE.read_text())
                direct=(route.run('systemctl','--user','is-active','roomcast-direct.service')=='active'
                        and route.READY.exists() and route.sinks().get(route.HOLD)==held['sink']
                        and not route.routing({'index':held['id']},route.sinks())
                        and route.settings(route.setupcontrols())[1]>0)
            except Exception:pass
            verify(captured and direct and not standard and not mix.get('mute',True),
                   'USB mic → direct room mix · OBS captures separately')
        else:
            verify(captured and not mix.get('mute',True) and standard,name+' → OBS → room mix')
    v=voice.exchange()
    verify(v and v.receiving,'Mic filter processing audio blocks')
    if v:lines.append('      Selected voice · '+voice.NAMES[v.mode])
    page={'on':'Full slide','half':'Halfslide','auto':'Automatic','off':'Live only'}
    lines.append('      Picture · '+page[slides.standby_mode()])
    lines.append('      Recording '+('on' if webcontrol.obs_info()[1] else 'off')+f' · {shutil.disk_usage(root).free/2**30:.1f} GiB free')
try:snapshot()
except Exception as e:
    verify(False,'Incomplete check · '+type(e).__name__)
stamp=datetime.now().astimezone().strftime('%d %b %Y · %H:%M:%S %Z')
heading='RoomCast · '+('Review the checks below' if issues else 'Connections and routing passed')
message='\n'.join([heading, stamp, '', *lines, '', 'Silent check only. Verify speech at the room boundaries in person.',''])
print(message)
for path in [Path(__file__).parent/'latest-check.txt',settings.RUN/'preflight.txt']:
    if not path.parent.is_dir():continue
    with tempfile.NamedTemporaryFile(mode='w',dir=path.parent,delete=False) as tmp:
        tmp.write(message)
    os.replace(tmp.name,path)
