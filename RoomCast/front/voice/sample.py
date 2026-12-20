"""Regenerate the local preview using the system's Flite speech synthesizer."""
from ctypes import CDLL, c_char_p, c_void_p, c_int
from pathlib import Path
import tempfile
import wave
import numpy as np

flite = CDLL('libflite.so.1')
flite.flite_init()
voice_lib = CDLL('libflite_cmu_us_rms.so.1')
voice_lib.register_cmu_us_rms.restype = c_void_p
voice_lib.register_cmu_us_rms.argtypes = [c_char_p]
voice = voice_lib.register_cmu_us_rms(None)
flite.flite_text_to_wave.argtypes = [c_char_p, c_void_p]
flite.flite_text_to_wave.restype = c_void_p
speech = flite.flite_text_to_wave(b'Testing, one, two. Who gave me the microphone?', voice)
flite.cst_wave_resample.argtypes = [c_void_p, c_int]
flite.cst_wave_resample.restype = None
flite.cst_wave_resample(speech, 48000)
flite.cst_wave_save_riff.argtypes = [c_void_p, c_char_p]
with tempfile.NamedTemporaryFile(suffix='.wav') as output:
    flite.cst_wave_save_riff(speech, output.name.encode())
    with wave.open(output.name, 'rb') as audio:
        assert (audio.getframerate(),audio.getnchannels(),audio.getsampwidth()) == (48000,1,2)
        data = np.frombuffer(audio.readframes(audio.getnframes()),'<i2').astype('f')
        data *= 0.45 / max(1,np.max(np.abs(data)))
        print(len(data)/48000, 'seconds of synthetic speech')
        data.tofile(Path(__file__).with_name('sample.f32'))
