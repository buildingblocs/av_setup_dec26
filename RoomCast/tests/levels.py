import os,sys,ctypes as C,numpy as np, time
from pathlib import Path
d=Path(__file__).resolve().parent
os.environ['XDG_RUNTIME_DIR']=str(d)
sys.path.insert(0,str(d.parent))
from front import voice
lib=C.CDLL(str(voice.ROOT/'preview.so'))
lib.voice_create.argtypes=[C.c_uint,C.c_uint]
lib.voice_create.restype=C.c_void_p
lib.voice_free.argtypes=[C.c_void_p]
lib.voice_free.restype=None
lib.voice_process.argtypes=[C.c_void_p,C.POINTER(C.c_void_p),C.c_uint,C.c_uint,C.c_uint]
lib.voice_process.restype=None
def process(v,left,mode,strength,paired=True):
 left=left.copy()
 right=left.copy() if paired else np.zeros_like(left)
 planes=(C.c_void_p*2)(left.ctypes.data,right.ctypes.data)
 lib.voice_process(v,planes,len(left),mode,strength)
 assert np.isfinite(left).all() and abs(left).max()<=1.001,(mode,strength,np.max(abs(left)))
 if paired:assert np.array_equal(left,right)
 else:assert np.all(right==0)
 return left
rng=np.random.default_rng(4434)
for rate in (16000,22050,32000,44100,48000,88200,96000,192000):
 for n in (1,2):
  for mode in range(7,len(voice.NAMES)):
   v=lib.voice_create(rate,n)
   assert v
   assert not process(v,np.zeros(rate//5,dtype='f'),mode,80,n==2).any()
   for a in (1,25,65,80,100):
    x=rng.uniform(-.8,.8,int(rate*.3)).astype('f')
    y=process(v,x,mode,a,n==2)
    assert np.any(x!=y)
   z=process(v,np.zeros(rate//5,dtype='f'),0,65,n==2)
   assert not z[rate//20:].any()
   lib.voice_free(v)
 v=lib.voice_create(rate,2)
 for i in range(520):
  n=1+i*121%1024
  process(v,rng.uniform(-.3,.3,n).astype('f'),i*7%13,i*19%101,False)
 lib.voice_free(v)
 print('Mono, stereo, silence, level, switching and unchanged bypass',rate)
for i in range(7,13):
 t=time.process_time()
 for a in (1,25,65,80,100):buf=voice.preview(i,a)
 print(voice.NAMES[i],'single-core time as % of audio duration:', round((time.process_time()-t)*100/(5*len(buf)/4/48000),2))
