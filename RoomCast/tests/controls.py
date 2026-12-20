from fixture import *
import http.client,concurrent.futures as futures
start()
host='127.0.0.1:%d'%web.server_port
def req(action=None,value=None,before=None,origin=None,path=None):
 c=http.client.HTTPConnection(host,timeout=3)
 if action is None:
  c.request('GET',path or '/state')
 else:
  h={'Origin':origin or 'http://'+host,'Content-Type':'application/json','X-RoomCast':'1'}
  c.request('POST',path or '/command',json.dumps(dict(action=action,value=value,before=before)),h)
 r=c.getresponse();body=r.read();c.close()
 return r.status,json.loads(body)
assert req()[1]['slide']=='auto'
assert req('slide','on','auto','http://example.com')[0]==403
assert req(path='/command')[0]==404
for action,value,before in [('slide','bad','auto'),('voice',[13,40],[0,65]),('voice',[True,40],[0,65]),('voice',[1,0],[0,65]),('voice',[1,101],[0,65]),('setup','browser','Live'),('bogus','start',None)]:
 assert req(action,value,before)[0]==400
for name in ['launch','start','stop','soundcheck']:
 assert req('setup',name,'Live')[0]==409
assert not c.service.called and not c.launch_obs.called and not c.audio_standby.called
with futures.ThreadPoolExecutor(max_workers=6) as pool:
 tasks=[pool.submit(req,'slide',v,'auto') for v in ('on','half')]
 assert sorted(t.result()[0] for t in tasks)==[200,409]
 checks=[pool.submit(req) for i in range(60)]
 assert all(check.result()[0]==200 for check in checks)
assert req('slide','auto',slides.standby_mode())[0]==200
assert req('voice',[8,65],[0,65])[0]==200
assert req('voice',[1,65],[0,65])[0]==409
reset_voice(8)
assert req('voice',[8,65],[0,65])[0]==409
reset_voice()
print('Concurrent writers, 60 reads, live guardrails, bad inputs and older plugins passed.')
settings.status(dict(state='Standby',device=net[0],ip=net[1],lan=net[2],readers=0))
assert req('setup','stop','Standby')[0]==409
w.obs_info.return_value=(False,False)
c.obs_running.return_value=False
sono.READY.unlink()
for name in ('launch','stop','soundcheck'):
 assert req('setup',name,'Standby')[0]==200
assert c.service.call_args.args==('stop',) and c.launch_obs.called and c.audio_standby.called
sono.READY.touch()
assert req('slide','half','auto')[0]==409
w.obs_info.return_value=(True,False)
c.obs_running.return_value=True
controller.expires=0
import panel
panel.obs_running=lambda:True
panel.Health.update=lambda self,s:('Ethernet','Testing')
q=panel.QApplication(['test'])
win=panel.Panel()
win.show();q.processEvents()
for m in ('half','on','auto','off','half','auto'):
 win.standby[m].click();q.processEvents()
 assert req()[1]['slide']==m
assert req('slide','half','auto')[0]==200
win.refresh()
assert win.standby['half'].isChecked()
assert win.height()<=990
print('Desktop control sync passed',win.width(),win.height())
win.grab().save(str(here/'desktop-qt.png'))
win.close()
web.shutdown()
