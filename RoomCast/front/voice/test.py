"""Run with python3 -m voice.test from the RoomCast directory. No hardware I/O."""
import ctypes as C
import json
import fcntl
import struct
import os
import subprocess
import tempfile
import time
from pathlib import Path

import numpy as np
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QProcess

import voice
from . import ROOT, NAMES, exchange, preview, widget as gui
# Redirect all IPC before creating any UI. Never inspect or command a real filter.
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
runtime = tempfile.TemporaryDirectory(dir=ROOT.parent)
voice.CONTROL = Path(runtime.name)/'app/com.obsproject.Studio/roomcast-voice'
voice.CONTROL.parent.mkdir(parents=True)
os.environ['ROOMCAST_TEST_DIR'] = runtime.name
fixture = json.loads((ROOT/'test-mic.json').read_text())
assert fixture['id'] == 'test_mic'
assert [f['id'] for f in fixture['filters']] == ["compressor_filter","roomcast_voice","limiter_filter"]
assert exchange() is None

# Inject a sine into the preview path and verify pitch, channel coherence and bypass.
lib=C.CDLL(str(ROOT/'preview.so'))
lib.voice_create.argtypes=[C.c_uint,C.c_uint]
lib.voice_create.restype=C.c_void_p
lib.voice_free.argtypes=[C.c_void_p]
lib.voice_free.restype=None
lib.voice_process.argtypes=[C.c_void_p,C.POINTER(C.c_void_p),C.c_uint,C.c_uint,C.c_uint]
lib.voice_process.restype=None
rate = 48000
for mode in (0,1,2,6,7,8,9,10,11,12):
    for strength in (1,65,100):
        samples=(np.sin(2*np.pi*200*np.arange(rate*2)/rate)*.2).astype('f')
        orig=samples.copy()
        other=orig.copy()
        v=lib.voice_create(rate,2)
        for start in range(0,len(samples),256):
            channels=(C.c_void_p*2)(samples[start:].ctypes.data,other[start:].ctypes.data)
            lib.voice_process(v,channels,min(256,len(samples)-start),mode,strength)
        lib.voice_free(v)
        assert np.array_equal(samples,other)
        if not mode: assert np.array_equal(samples,orig)
        hz=np.argmax(abs(np.fft.rfft(samples[-rate:]*np.hanning(rate))))
        a=strength/100
        steps={0:0, 1:-3-8*a, 2:3+8*a, 6:1.8+4.8*a, 7:-1-2.6*a, 8:-.35-1.1*a,
               9:1.1+2.35*a, 10:-2.7-3.45*a, 11:0, 12:-.65-1.9*a}
        expected=200*2**(steps[mode]/12)
        assert abs(hz-expected)<(3 if mode==9 else 1.5),(hz, expected)
        print(NAMES[mode], strength, 'measured Hz', hz, 'expected',round(expected,1))
dry=np.frombuffer(preview(0,65),'f')
for mode in range(1,len(NAMES)):
    outputs=[np.frombuffer(preview(mode,i),'f') for i in (1,65,100)]
    for x in outputs:
        assert len(x)==len(dry) and np.isfinite(x).all() and abs(x).max()<1
        assert np.mean(abs(x-dry))>.005
    assert np.mean(abs(outputs[0]-outputs[-1]))>.003
    if mode >= 6:
        for x in outputs:
            assert abs(10*np.log10(np.mean(x*x)/np.mean(dry*dry)))<3
        assert preview(mode,0)==dry.tobytes()

app=QApplication([])
widget=gui.VoicePanel()
widget.resize(512,widget.sizeHint().height())
widget.show()
app.processEvents()
assert widget.offline
gui.desktop_silent = lambda: True
widget.play.click()
assert "volume is off" in widget.status.text() and widget.player.state()==QProcess.ProcessState.NotRunning
gui.desktop_silent = lambda: False
# Replace the player with a local test receiver. Never play into the speakers.
with tempfile.TemporaryDirectory() as tmp:
    dest=Path(tmp)/'sample'
    fake=Path(tmp)/'paplay'
    fake.write_text('#!/bin/sh\ncat >"'+str(dest)+'"\n')
    fake.chmod(0o700)
    path=os.environ['PATH']
    os.environ['PATH']=tmp+':'+path
    for i in range(len(NAMES)):
        widget.buttons.button(i).click()
        widget.play.click()
        assert widget.player.waitForFinished(2000)
        assert dest.read_bytes()==preview(i,65)
    os.environ['PATH']=path
assert widget.mode==len(NAMES)-1
# All earlier filter versions must accept their supported presets only.
for count in (6,8,9):
    with voice.CONTROL.open('wb') as legacy:
        fcntl.flock(legacy, fcntl.LOCK_EX)
        legacy.write(struct.pack("=4I", 0x52435631,65,65,(time.monotonic_ns()//1000000)&0xffffffff))
        if count>6:legacy.write(struct.pack("=I",count))
        legacy.flush()
        widget.update_context(True)
        assert widget.mode==0
        assert [widget.buttons.button(i).isEnabled() for i in range(len(NAMES))]==[i<count for i in range(len(NAMES))]
        assert exchange((count,77)).mode==0
        assert exchange((count-1,75)).mode==count-1
    assert exchange() is None
    widget.update_context(False)
p=subprocess.Popen([str(ROOT/'test-obs.sh')],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                   stderr=subprocess.STDOUT,text=True,bufsize=1)
def result(prefix):
    lines=[]
    for line in p.stdout:
        lines.append(line)
        if line.startswith(prefix):return line
    raise RuntimeError(''.join(lines[-25:]))
def tone():
    p.stdin.write('tone\n')
    p.stdin.flush()
    _,n,err,peak=result('RESULT').split()
    assert int(n)==11520 and .001<float(peak)<.06,(n,err,peak)
    return float(err)
try:
    result('TEST_READY')
    assert tone()==0
    widget.update_context(True)
    assert not widget.offline and not widget.play.isVisible() and widget.mode==0
    for i in (*range(1,len(NAMES)),0):
        widget.buttons.button(i).click()
        if i: widget.slider.setValue(28+6*i)
        error=tone()
        state=exchange()
        print(NAMES[i], state, 'difference',error)
        assert state.mode==i and state.receiving and not state.pending and state.effect_count==len(NAMES)
        if i:
            assert state.strength==28+6*i and error>.001
        else:
            assert error==0
        widget.sync()
        app.processEvents()
    widget.select(3)
    tone()
    time.sleep(1.6)
    widget.sync()
    assert not widget.buttons.button(2).isEnabled() and widget.buttons.button(0).isEnabled()
    widget.buttons.button(0).click()
    assert tone()==0
finally:
    if p.poll() is None:
        p.stdin.write('quit\n')
        p.stdin.flush()
    assert p.wait(6)==0
assert exchange() is None
widget.update_context(False)
assert widget.offline and widget.mode==0
widget.close()
runtime.cleanup()
print('RoomCast voice tests passed')
