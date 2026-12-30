"""ctypes access to the engine (tests/test.py builds tests/shim.cpp into build/tmp/shim.dll first)."""
import ctypes as C
import sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import spec                     # noqa: E402
from programs import PROGRAMS   # noqa: E402

SR = 44100
lib = C.CDLL(str(ROOT / 'build' / 'tmp' / 'shim.dll'))
lib.gz_new.restype = C.c_void_p
lib.gz_new.argtypes = [C.c_double]
for n, a in (('gz_del', []), ('gz_set', [C.c_int, C.c_float]), ('gz_program', [C.c_int]), ('gz_reset', []),
             ('gz_on', [C.c_int, C.c_float]), ('gz_off', [C.c_int]), ('gz_trim', [C.c_int, C.c_float]), ('gz_ctl', [C.c_int, C.c_float]),
             ('gz_run', [C.c_void_p, C.c_void_p, C.c_int]), ('gz_peek', [C.c_int])):
    getattr(lib, n).argtypes = [C.c_void_p] + a
lib.gz_peek.restype = C.c_float
lib.gz_index.argtypes = [C.c_char_p]
lib.gz_scan.argtypes = [C.c_int, C.POINTER(C.c_double), C.POINTER(C.c_double)]


class Syn:
    def __init__(self, sr=SR, program=0, **kw):
        self.sr = sr
        self.h = lib.gz_new(sr)
        lib.gz_program(self.h, program)
        self.set(**kw)
        lib.gz_reset(self.h)

    def __del__(self):
        lib.gz_del(self.h)

    def set(self, **kw):
        for k, v in kw.items():
            lib.gz_set(self.h, lib.gz_index(k.encode()), spec.value(k, v))

    def on(self, *notes, vel=0.8):
        for n in notes:
            lib.gz_on(self.h, n, vel)

    def off(self, *notes):
        for n in notes:
            lib.gz_off(self.h, n)

    def ctl(self, what, v=0.0):
        lib.gz_ctl(self.h, what, v)

    def peek(self, what):
        return lib.gz_peek(self.h, what)

    def run(self, seconds, block=128):
        n = int(seconds * self.sr)
        l = np.zeros(n, np.float32)
        r = np.zeros(n, np.float32)
        for i in range(0, n, block):
            m = min(block, n - i)
            lib.gz_run(self.h, l[i:].ctypes.data, r[i:].ctypes.data, m)
        return l.astype(float), r.astype(float)


def loud(x, sr=SR):
    """Loudest 400 ms, dBFS."""
    w = int(0.4 * sr)
    c = np.concatenate([[0], np.cumsum(x * x)])
    if len(x) <= w:
        return 10 * np.log10(np.mean(x * x) + 1e-12)
    return 10 * np.log10(np.max(c[w:] - c[:-w]) / w + 1e-12)


def rms(x):
    return 10 * np.log10(np.mean(x * x) + 1e-12)


def kweight(x, sr=SR):
    """BS.1770 K filter (high shelf + 38 Hz high-pass), the standard 48 kHz biquads applied by frequency."""
    n = 1 << int(np.ceil(np.log2(len(x) + sr)))
    f = np.fft.rfftfreq(n, 1 / sr)
    z = np.exp(-2j * np.pi * f / 48000)

    def h(b, a):
        return (b[0] + b[1] * z + b[2] * z * z) / (a[0] + a[1] * z + a[2] * z * z)
    H = (h((1.53512485958697, -2.69169618940638, 1.19839281085285), (1, -1.69065929318241, 0.73248077421585))
         * h((1.0, -2.0, 1.0), (1, -1.99004745483398, 0.99007225036621)))
    return np.fft.irfft(np.fft.rfft(x, n) * H, n)[:len(x)]


def kloud(l, r, sr=SR):
    """Loudest 400 ms, BS.1770 momentary loudness (LUFS): K-weighted, channel powers added."""
    w = min(int(0.4 * sr), len(l))
    p = kweight(l, sr) ** 2 + kweight(r, sr) ** 2
    c = np.concatenate([[0], np.cumsum(p)])
    return -0.691 + 10 * np.log10(np.max(c[w:] - c[:-w]) / w + 1e-12)


def below30(l, r, sr=SR):
    """Energy under 30 Hz against all of it, dB (both channels, whole render)."""
    lo = tot = 0.0
    for x in (l, r):
        P = np.abs(np.fft.rfft(x)) ** 2
        f = np.fft.rfftfreq(len(x), 1 / sr)
        lo += P[f < 30].sum()
        tot += P.sum()
    return 10 * np.log10(lo / (tot + 1e-30) + 1e-12)
