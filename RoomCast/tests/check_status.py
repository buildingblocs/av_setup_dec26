from fixture import *
import urllib.request
start()
def check():
 with urllib.request.urlopen('http://127.0.0.1:'+str(web.server_port)+'/check',timeout=1) as r:return r.read()
p=settings.RUN/'preflight.txt'
assert check()==b'No recent RoomCast check.'
p.write_bytes(b'Test report')
assert check()==p.read_bytes()
os.utime(p,(time.time()-8000,)*2)
assert check()==b'No recent RoomCast check.'
web.shutdown()
print('Check report endpoint passed with missing, recent and stale data.')
