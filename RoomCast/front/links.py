"""Which receivers are linked by WebRTC video and SonoBus, and their LAN round trip."""
import ipaddress, os, re, subprocess
from settings import metrics

LAN=ipaddress.ip_network('192.168.10.0/24')

def on_lan(addr,local):
    try:
        ip=ipaddress.ip_address(addr)
        return ip in LAN and ip not in (LAN.network_address,LAN.broadcast_address) and addr!=local
    except ValueError:return False

def video_links(local):
    result=set()
    try:
        for s in metrics('/v3/webrtcsessions/list')['items']:
            if s['state']!='read' or s['path']!='room' or not s['peerConnectionEstablished']:continue
            peer=(s.get('remoteCandidate') or '').split('/')
            addr=peer[-2] if len(peer)>=4 else s['remoteAddr'].rsplit(':',1)[0]
            if on_lan(addr,local):result.add(addr)
        return result
    except (OSError,ValueError,KeyError,TypeError):return None

def sono_links(local):
    # TCP indicates group server membership only, never playback delay.
    try:
        report=subprocess.check_output(['ss','-H4ntip','sport = :10999'],text=True,timeout=.6)
        result={}
        addr=None
        for line in report.splitlines():
            if line[:1].isspace() and addr in result:
                # Linux TCP smoothed RTT of the signaling link. Suppress stale estimates.
                r=re.search(r'\brtt:([\d.]+)/',line)
                age=re.search(r'\blastack:(\d+)',line)
                if r and age and int(age.group(1))<=25000:result[addr]=float(r.group(1))
                continue
            addr=None
            fields=line.split()
            if len(fields)<6 or fields[0]!='ESTAB' or '"sonobus"' not in line:continue
            if fields[3]!=local+':10999':continue
            addr=fields[4].rsplit(':',1)[0]
            if on_lan(addr,local): result[addr]=None
        return result
    except (OSError,subprocess.SubprocessError):return None

def ping(iface,addr):
    try:
        reply=subprocess.run(['/usr/bin/ping','-n','-I',iface,'-c','1','-W','0.6',addr],
            capture_output=True,text=True,timeout=.9,env=dict(os.environ,LC_ALL='C'))
        v=re.search(r'time[=<]([\d.]+) ms',reply.stdout)
        if v:return float(v.group(1))
    except (OSError,subprocess.SubprocessError):pass
    return None
