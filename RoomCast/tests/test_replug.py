from unittest import mock
import sys
from pathlib import Path
target=Path(__file__).resolve().parents[1]/'front'
sys.path.insert(0,str(target))
import video_link as video

import front_connect
assert Path(front_connect.__file__).parent==target
if '--hardware' in sys.argv:
    real_card=video.identity()
    assert real_card and video.attached(real_card) and not video.attached((0,-1,0))
with mock.patch.object(video,'identity',return_value='old') as card, mock.patch.object(video,'attached',return_value=False) as connected, mock.patch.object(video.time,'monotonic') as clock:
    calls=[]
    watcher=front_connect.Watch()
    def step(now,identity):
        card.return_value=identity
        clock.return_value=now
        watcher.video.poll(calls.append,lambda *a:None)
    step(0,'old')
    step(60,'old')
    assert not connected.called and not calls
    step(61,None)
    step(66,None)
    step(80,'new')
    step(81,'new')
    assert not calls
    step(83,'new')
    assert calls==['video-in']
    connected.return_value=True
    step(89,'new')
    step(92,'new')
    step(100,'automatic')
    step(103,'automatic')
    assert calls==['video-in']
    step(105,None)
    step(106,'flicker')
    step(107,None)
    step(110,None)
    assert calls==['video-in']
    connected.return_value=False
    step(120,'broken')
    for i in range(121,150):step(i,'broken')
    assert calls==['video-in']*3
print('Passed simulated no source, reattach, natural recovery, cable bounce and retry limit.')
