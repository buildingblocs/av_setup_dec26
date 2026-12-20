"""Send the OBS room mix to SonoBus, or receive the Middle mic for recording. Hardware auto-connect stays off."""
import os
import shutil
import signal
import subprocess
import time

from room_addresses import MIDDLE
from settings import DATA, ROOT, RUN, network

DIST = ROOT / 'sonobus'
BINARY = DIST / 'bin/sonobus'
READY = RUN / 'sonobus-ready'
GROUP = 'RoomCast-DecConf'
PORT = 10999
RECORD = DATA / 'record-from-middle'


def receiving():
    return RECORD.is_file()


def running():
    return READY.exists() and subprocess.run(['systemctl','--user','is-active','--quiet','roomcast-sonobus.service']).returncode==0


def ports(action):
    return set(subprocess.check_output(['pw-link',action],text=True,timeout=3).splitlines())


def environment(home):
    config=home/'.config'
    path=config/'sonobus/SonoBus.settings'
    path.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(DIST/('record.settings' if receiving() else 'sender.settings'),path)
    shutil.copytree(DIST/'config/pipewire',config/'pipewire',dirs_exist_ok=True)
    return dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(config),
                LD_LIBRARY_PATH=str(DIST/'lib'), JACK_NO_START_SERVER='1',
                PIPEWIRE_LATENCY='256/48000', ALSA_CONFIG_PATH=str(DIST/'asound.conf'))


def attach(proc):
    expected=[('roomcast_mix:monitor_FL','SonoBus:in_1'),('roomcast_mix:monitor_FR','SonoBus:in_2')]
    if receiving():
        expected=[('SonoBus:out_1','roomcast_mix:playback_FL'),('SonoBus:out_2','roomcast_mix:playback_FR')]
    for _ in range(70):
        if proc.poll() is not None:
            raise RuntimeError('SonoBus exited before the mixer was ready.')
        if all(a in ports('-o') and b in ports('-i') for a,b in expected):break
        time.sleep(.1)
    else:raise RuntimeError('No SonoBus JACK inputs.')
    for source,target in expected:
        subprocess.run(['pw-link',source,target],check=True,timeout=3)
    verify()


def verify():
    text=subprocess.check_output(['pw-link','-l'],text=True,timeout=3)
    links={}
    name=None
    for line in text.splitlines():
        if line and not line[0].isspace():
            name=line
        elif name and name.startswith('SonoBus:') and line.strip().startswith(('|<-','|->')):
            links.setdefault(name,[]).append(line.split()[-1])
    if receiving():
        if links!={'SonoBus:out_1':['roomcast_mix:playback_FL'],'SonoBus:out_2':['roomcast_mix:playback_FR']}:
            raise RuntimeError('Check receive-only routing. All SonoBus inputs must remain disconnected.')
        return
    if links!={'SonoBus:in_1':['roomcast_mix:monitor_FL'],'SonoBus:in_2':['roomcast_mix:monitor_FR']}:
        raise RuntimeError('Unexpected SonoBus connections. Check the stereo monitor.')


def stop(*_):
    raise SystemExit(0)


def main():
    net=network()
    if not net:raise RuntimeError('Connect wired venue Ethernet first.')
    if any(p.startswith('SonoBus:') for p in ports('-i')):
        raise RuntimeError('Close the other local SonoBus session first.')
    if not {'roomcast_mix:monitor_FL','roomcast_mix:monitor_FR'} <= ports('-o'):
        raise RuntimeError('Waiting for the RoomCast mix.')
    signal.signal(signal.SIGTERM,stop)
    READY.unlink(missing_ok=True)
    server=MIDDLE if receiving() else net[1]
    proc=subprocess.Popen([str(BINARY),'-c',server+':10999','-g',GROUP,'-n','Dell Recorder' if receiving() else 'Front'],
                          env=environment(RUN/('recorder-home' if receiving() else 'sender-home')),cwd=DIST)
    try:
        attach(proc)
        READY.write_text(server+'\n')
        print('Receive only from Middle to recording. No sends.' if receiving() else 'Stereo OBS mix connected to SonoBus. No local return.',flush=True)
        while proc.poll() is None:
            time.sleep(1)
            if network()!=net:raise RuntimeError('Venue LAN changed. Reconnect the sender on wired Ethernet.')
            verify()
    finally:
        READY.unlink(missing_ok=True)
        if proc.poll() is None:
            proc.terminate()
            try:proc.wait(2)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()

if __name__=='__main__':
    main()
