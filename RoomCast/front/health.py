"""Receiver count and local link state for the RoomCast panel."""
from pathlib import Path
import time
from settings import metrics

class Health:
    def __init__(self):
        self.last=None
        self.down=0
        self.name=None
        self.updated=0
        self.sessions=[]
    def update(self,state):
        if 'device' not in state:
            self.name=None
            return '', ''
        name=state['device']
        base=Path('/sys/class/net')/name
        try:
            carrier=(base/'carrier').read_text().strip()=='1'
            changes=int((base/'carrier_down_count').read_text())
            if self.name!=name:
                self.last,self.name,self.down=changes,name,0
            if changes!=self.last:
                self.last,self.down=changes,time.monotonic()
            if not carrier:
                return 'Ethernet link down. Check the sender cable.', 'Receiver status unavailable'
            speed=(base/'speed').read_text().strip()
            link=f'Ethernet  ·  {speed} Mbps'
            if self.down and time.monotonic()-self.down<120: link+='  ·  Link dropped recently'
        except (OSError,ValueError):
            link='Waiting for Ethernet'
        if time.monotonic()-self.updated>2:
            self.updated=time.monotonic()
            try:
                self.sessions=[(x.get('remoteCandidate') or '').split('/')[-2]
                               if (x.get('remoteCandidate') or '').count('/')>=3 else x['remoteAddr'].rsplit(':',1)[0]
                               for x in metrics('/v3/webrtcsessions/list')['items']
                               if x['peerConnectionEstablished'] and x['state']=='read' and x['path']=='room']
            except Exception: return link,'Receiver status unavailable'
        remotes=[x for x in self.sessions if x!=state['ip']]
        if not self.sessions: return link,''
        summary='  ·  '.join(remotes)
        if state['ip'] in self.sessions:
            summary+=('  ·  ' if summary else '')+'Local preview'
        return link,summary
