from fixture import *
import links
from room_addresses import MIDDLE, BACK, PHONE
assert MIDDLE==sono.MIDDLE=='192.168.10.50'
assert BACK=='192.168.10.135'
assert PHONE=='192.0.2.44'
real_links={}
exec(compile((here.parent/'front/webcontrol.py').read_bytes(),'webcontrol.py','exec'),real_links)
for bitmask in range(16):
 active={ip for n,ip in enumerate([MIDDLE,BACK,PHONE,'192.0.2.31']) if bitmask&(1<<n)}
 links.video_links=lambda _:active
 links.sono_links=lambda _:{a:10 for a in active}
 rooms,known=real_links['get_links'](net[1])
 assert known and {r['ip'] for r in rooms}==active-{PHONE}
 assert all(r['name']=={MIDDLE:'Middle',BACK:'Back'}.get(r['ip'],'Receiver') for r in rooms)
 assert all(r['video'] and r['audio'] for r in rooms)
print('16 room address combinations verified')
