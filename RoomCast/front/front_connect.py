"""Attach the Dell's usual AV devices to a RoomCast show that is already running."""
import json, os, subprocess as sp, time
from pathlib import Path
from aux import AUX, MIC, pulse
from video_link import Replug
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtCore import QTimer

HDMI='alsa_input.usb-MACROSILICON_Hagibis_CARD_ID-02.analog-stereo'
BASE=Path(os.environ['XDG_RUNTIME_DIR'])/'app/com.obsproject.Studio'
EVENT=BASE/'roomcast-connect'
ACK=BASE/'roomcast-connect.ack'
def log(*args):print(time.strftime('%T'),*args,flush=True)
def obs_event(action):
    token=str(time.time_ns())+' '+action
    tmp=EVENT.with_suffix('.tmp')
    tmp.write_text(token+'\n')
    tmp.replace(EVENT)
    for _ in range(15):
        if ACK.exists() and ACK.read_text().strip()==token:
            log('OBS acknowledged',action)
            return True
        time.sleep(.07)
    log('No OBS response to',action)
    return False

def listed(kind):return json.loads(pulse('-f','json','list',kind))
def mix_playback():return next((s for s in listed('sink-inputs') if s['properties'].get('node.name')=='output.roomcast_speakers'),None)
def mic_configured(src):
    child=next((s for s in listed('source-outputs') if s['properties'].get('application.name')=='OBS' and s['properties'].get('media.name')=='USB mic' and s['source']==src['index']),None)
    if child is None:return False
    pulse('set-source-volume',MIC,'67%')
    sp.run(['amixer','-q','-c','Device','sset','Auto Gain Control','off'],timeout=3,stderr=sp.DEVNULL)
    pulse('set-source-output-volume',child['index'],'122%')
    pulse('set-source-output-mute',child['index'],'0')
    pulse('set-source-mute',MIC,0)
    log('USB mic attached to OBS. Use the OBS mixer to take it live.')
    return True

def plugged(s):
    if not s:return False
    port=next((p for p in s.get('ports',[]) if p.get('name')=='analog-output-headphones'),{})
    if port.get('availability')=='available':return True
    if port.get('availability')!='availability unknown' or s['active_port']!='analog-output-headphones':return False
    # On the Dell's combined jack PipeWire sometimes labels a connected port 'unknown'.
    raw=sp.run(['amixer','-c','PCH','cget','iface=CARD,name=Headphone Mic Jack'],capture_output=True,text=True,timeout=2)
    return raw.returncode==0 and ': values=on' in raw.stdout
def external_index(screens):
    if len(screens)!=2:return None
    if screens[0][0]!='eDP-1' or not screens[1][0].startswith(('DP-','HDMI-')):return None
    if screens[0][1:3]==screens[1][1:3]:return None
    return 1
class Watch:
    def __init__(self):
        self.video=Replug()
        self.jack=None
        self.mic=None
        self.ready=False
        self.mic_attempt=0
        self.hdmi=None
        self.screen=None
        self.sent=False
        self.since=0
        self.failed=0
    def resume(self):
        # Reattach this watcher to an already-running show without resetting
        # the existing projector, mute buttons, speaker level or device gains.
        self.screen=[(s.name(),*s.geometry().getRect()) for s in QGuiApplication.screens()]
        self.sent=external_index(self.screen)==1
        self.jack=plugged(next((s for s in listed('sinks') if s['name']==AUX),None))
        src={s['name']:s['index'] for s in listed('sources')}
        self.hdmi=src.get(HDMI)
        self.mic=src.get(MIC)
        self.ready=self.mic is not None and any(s['source']==self.mic and s['properties'].get('media.name')=='USB mic' for s in listed('source-outputs'))
        log('Tracking existing setup',self.screen,'headphones',self.jack,'mic',self.ready)
    def display(self):
        screens=[(s.name(),*s.geometry().getRect()) for s in QGuiApplication.screens()]
        now=time.monotonic()
        if screens!=self.screen:
            log('Displays',screens)
            self.sent=self.sent and external_index(screens)==1
            self.screen=screens;self.since=now
        if not self.sent and now-self.since>2 and external_index(screens)==1:
            self.sent=obs_event('external-1')
            self.since=now+8
    def audio(self):
        sources={s['name']:s for s in listed('sources')}
        m=sources.get(MIC)
        ident=m and m['index']
        if ident!=self.mic:
            self.ready=False
            self.mic_attempt=0
            self.mic=ident
            if not m:obs_event('mic-out')
        if m and not self.ready and self.mic_attempt<12:
            if self.mic_attempt in (0,4,9):
                if not obs_event('mic-in'):return
            self.mic_attempt+=1
            self.ready=mic_configured(m)
        h=sources.get(HDMI)
        if not h:self.hdmi=None
        if h and h['index']!=self.hdmi:
            self.hdmi=h['index']
            if not any(s['properties'].get('media.name')=='HDMI audio' and s['source']==h['index'] for s in listed('source-outputs')):
                obs_event('hdmi-in')
            pulse('set-source-mute',HDMI,0)
            for s in listed('source-outputs'):
                if s['source']==h['index'] and s['properties'].get('media.name')=='HDMI audio':
                    pulse('set-source-output-volume',s['index'],'100%')
                    pulse('set-source-output-mute',s['index'],'0')
        aux=next((s for s in listed('sinks') if s['name']==AUX),None)
        present=plugged(aux)
        if present!=self.jack:
            out=mix_playback()
            if not out:return
            pulse('set-sink-input-mute',out['index'],'1')
            if not present and self.jack:obs_event('mic-out')
            if present:
                pulse('set-sink-port',AUX,'analog-output-headphones')
                pulse('set-sink-volume',AUX,'35%')
                pulse('set-sink-input-volume',out['index'],'82%')
                aux=next(s for s in listed('sinks') if s['name']==AUX)
                if not plugged(aux) or aux['active_port']!='analog-output-headphones' or out['sink']!=aux['index']:return
                sp.run(['amixer','-q','-c','PCH','sset','Speaker','mute'],timeout=3,check=True)
                pulse('set-sink-mute',AUX,0)
                pulse('set-sink-input-mute',out['index'],'0')
                log('Front PA on built-in headphones at 35%')
            else:log('No built-in headphone cable. Local playback muted.')
            self.jack=present
    def poll(self):
        try:
            self.display()
            self.audio()
            self.video.poll(obs_event,log)
            self.failed=0
        except (OSError,StopIteration,sp.SubprocessError,ValueError) as e:
            self.failed+=1
            if self.failed in (1,10):log('Waiting for AV devices',e)
if __name__=='__main__':
    app=QGuiApplication(['RoomCast front connections'])
    app.setQuitOnLastWindowClosed(False)
    if not obs_event('check'):raise SystemExit('Load front-connect.lua in OBS first.')
    w=Watch()
    w.resume()
    timer=QTimer(); timer.timeout.connect(w.poll);timer.start(850);w.poll()
    app.exec()
