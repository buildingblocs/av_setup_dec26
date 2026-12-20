import ipaddress, json, os, secrets, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = Path.home()/'.config/roomcast'
RUN = Path(os.environ['XDG_RUNTIME_DIR'])/'roomcast'
AUTH = DATA/'access.json'
def access():
    DATA.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not AUTH.exists():
        with AUTH.open('x') as f:
            os.fchmod(f.fileno(), 0o600)
            json.dump({'publish':secrets.token_hex(24)},f)
    return json.loads(AUTH.read_text())

def network():
    # Only directly connected physical LAN devices with a private IPv4 address.
    choices=[]
    venue = ipaddress.ip_network('192.168.10.0/24')
    for link in json.loads(subprocess.check_output(['ip','-j','-4','address','show','up','scope','global'])):
        name=link['ifname']
        dev=Path('/sys/class/net')/name
        if not (dev/'device').exists() or (dev/'wireless').exists(): continue
        for addr in link.get('addr_info',[]):
            ip=ipaddress.ip_interface(f"{addr['local']}/{addr['prefixlen']}")
            if ip.network == venue:
                choices.append((name,str(ip.ip),str(ip.network)))
    if choices: return min(choices)

def configure(net):
    iface,ip,cidr=net
    keys=access()
    RUN.mkdir(mode=0o700,exist_ok=True)
    conf=RUN/'mediamtx.yml'
    conf.write_text(f"""logLevel: info
logDestinations: [stdout]
authMethod: internal
authInternalUsers:
  - user: any
    ips: ["{ip}"]
    permissions:
      - action: publish
        path: room
  - user: any
    ips: ["{cidr}"]
    permissions:
      - action: read
        path: room
  - user: operator
    pass: "{keys['publish']}"
    ips: ["127.0.0.1"]
    permissions:
      - action: api
api: true
apiAddress: 127.0.0.1:19997
rtsp: true
rtspTransports: [tcp]
rtspAddress: {ip}:8554
rtmp: false
hls: false
srt: false
moq: false
webrtc: true
webrtcAddress: {ip}:8889
webrtcAllowOrigins: ["http://{ip}:8889"]
webrtcLocalUDPAddress: {ip}:8189
webrtcLocalTCPAddress: {ip}:8189
webrtcIPsFromInterfaces: false
webrtcAdditionalHosts: ["{ip}"]
webrtcICEServers2: []
paths:
  room:
    source: publisher
    overridePublisher: false
    record: false
    alwaysAvailable: true
    alwaysAvailableFile: "{ROOT/'standby-av.mp4'}"
""")
    return conf

def metrics(path='/v3/paths/get/room'):
    import base64, http.client
    client=http.client.HTTPConnection('127.0.0.1',19997,timeout=0.6)
    token=base64.b64encode(('operator:'+access()['publish']).encode()).decode()
    try:
        client.request('GET',path,headers={'Authorization':'Basic '+token})
        response=client.getresponse()
        if response.status!=200: raise ConnectionError('MediaMTX is not ready')
        return json.loads(response.read())
    finally: client.close()

def status(data):
    temp=RUN/'status.tmp'
    temp.write_text(json.dumps(data))
    temp.replace(RUN/'status.json')

def read_status():
    try: return json.loads((RUN/'status.json').read_text())
    except FileNotFoundError: return {'state':'Stopped'}
