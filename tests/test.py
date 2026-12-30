"""Groanz engine measurements. python tests/test.py [name ...]  (no name = all). Builds tests/shim.cpp first."""
import ctypes as C
import os
import subprocess
import sys
import time
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
ZIG = ROOT.parents[1] / '.sdk-tools' / 'zigenv' / 'Lib' / 'site-packages' / 'ziglang' / 'zig.exe'
TMP = ROOT / 'build' / 'tmp'
TMP.mkdir(parents=True, exist_ok=True)
env = dict(os.environ, TMP=str(TMP), TEMP=str(TMP), ZIG_LOCAL_CACHE_DIR=str(TMP / 'zc'), ZIG_GLOBAL_CACHE_DIR='F:/zigcache')
sys.path.insert(0, str(ROOT / 'tools'))
import spec   # noqa: E402
spec.write()
subprocess.run([str(ZIG), 'c++', '-O2', '-std=c++17', '-shared', '-I', str(ROOT.parents[1] / 'framework'), '-o',
                str(TMP / 'shim.dll'), str(ROOT / 'tests' / 'shim.cpp')], check=True, env=env)
sys.path.insert(0, str(ROOT / 'tests'))
from lib import PROGRAMS, SR, Syn, below30, kloud, lib, loud, rms   # noqa: E402

FAILS = []


def check(ok, text):
    print(('ok   ' if ok else 'FAIL ') + text)
    if not ok:
        FAILS.append(text)


# the source alone: filter wide open and flat, no delay, no reverb, no modulation
def dry(**kw):
    base = dict(cut=100, rez=0, mod=0, dmix=0, dfbk=0, rlev=0, fin=0, fout=0, vel=0, width=0, noise=0, osc=80)
    base.update(kw)
    return Syn(**base)


def t_scan():
    worst = 0
    for e, name in enumerate(spec.EQ_NAMES):
        dead, flat = C.c_double(), C.c_double()
        lib.gz_scan(e, C.byref(dead), C.byref(flat))
        worst = max(worst, dead.value, flat.value)
        print('     eq %2d %-13s dead settings %5.2f %%   constant windows %5.2f %%' % (e + 1, name, 100 * dead.value, 100 * flat.value))
    check(worst < 0.03, 'equation scan 16x16x16: worst silent/constant share %.2f %% (limit 3)' % (100 * worst))


def t_period():
    for e, name in enumerate(spec.EQ_NAMES):
        p = lib.gz_period(e, 64, 96, 32)
        print('     eq %2d %-13s period %7d ticks = %s' % (e + 1, name, p, '  '.join(
            '%.3f s @ %s' % (p / f, n) for f, n in ((250, '250'), (8000, '8k'), (44100, '44.1k')))) if p else
            '     eq %2d %-13s no repeat within 2^21 ticks' % (e + 1, name))
    # heard in the audio: after one period the output repeats, at three rates
    for e in (0, 3, 9):
        p = lib.gz_period(e, 64, 96, 32)
        for pos in (0, 67, 100):
            f = 250 * 176.4 ** (pos / 100)
            T = p / f
            if T > 8:
                continue
            s = dry(eq=e, rate=pos)
            s.on(60)
            n = max(int(0.5 * SR), int(2 * T * SR))
            x, _ = s.run(0.6 + (n + T * SR * 2) / SR)
            x = x[int(0.6 * SR):]
            d = T * SR
            idx = np.arange(n) + d
            y = np.interp(idx, np.arange(len(x)), x)
            cc = np.corrcoef(x[:n], y)[0, 1]
            check(cc > 0.9, 'eq %d repeats after %.4f s at %.0f Hz: correlation %.3f' % (e + 1, T, f, cc))
    # the rate moves pitch: strongest line of eq 1
    for pos in (34, 67, 90):
        f = 250 * 176.4 ** (pos / 100)
        s = dry(rate=pos, a0=0, a2=0)
        s.on(60)
        s.run(0.5)
        x, _ = s.run(4)
        X = np.abs(np.fft.rfft(x * np.hanning(len(x))))
        k = int(np.argmax(X > 0.5 * X.max()))
        while X[k + 1] > X[k]:
            k += 1
        got = k / 4.0
        check(abs(got / (f * 2 / 256) - 1) < 0.02, 'Sample Rate %.0f Hz: eq 1 sounds at %.1f Hz (expect %.1f)' % (f, got, f * 2 / 256))


def spectrum(x, sr=SR):
    n = 8192
    w = np.hanning(n)
    P = sum(np.abs(np.fft.rfft(x[i:i + n] * w)) ** 2 for i in range(0, len(x) - n, n // 2))
    return np.fft.rfftfreq(n, 1 / sr), P


def band(f, P, a, b):
    return 10 * np.log10(P[(f >= a) & (f < b)].mean() + 1e-20)


def t_filter():
    def noise(cut, rez):
        s = dry(osc=0, noise=40, cut=cut, rez=rez)
        s.on(60)
        s.run(0.3)
        x, _ = s.run(6)
        return spectrum(x)
    pos = lambda hz: 100 * np.log(hz / 30) / np.log(533.3333)
    f, ref = noise(100, 20)
    for hz in (100, 400, 1600):
        _, P = noise(pos(hz), 20)
        curve = [band(f, P, m * hz * 0.9, m * hz * 1.1) - band(f, ref, m * hz * 0.9, m * hz * 1.1) for m in (0.5, 1, 2, 4, 8)]
        print('     cut %4d Hz, rez 20: %s dB at 0.5 1 2 4 8 x cut' % (hz, ' '.join('%6.1f' % v for v in curve)))
        check(curve[0] > -5 and -40 < curve[4] < -28 and 9 < (curve[3] - curve[4]) < 15,
              'cut %d Hz: low-pass, %.1f dB per octave far above' % (hz, curve[3] - curve[4]))
    # self-oscillation: no oscillator, no noise
    for hz in (60, 250, 1000, 4000, 12000):
        s = dry(osc=0, noise=0, cut=pos(hz), rez=100)
        s.on(60)
        s.run(3)
        x, _ = s.run(2)
        X = np.abs(np.fft.rfft(x * np.hanning(len(x)), 4 * len(x)))
        got = np.argmax(X) / 8.0
        thd = np.sqrt(sum(X[int(got * h * 8) - 8:int(got * h * 8) + 9].max() ** 2 for h in (2, 3, 4, 5) if got * h < 20000)) / X.max()
        check(abs(1200 * np.log2(got / hz)) < 100 and -30 < rms(x) < 0 and np.abs(x).max() < 1,
              'self-oscillation at cut %5d Hz: %.1f Hz, %.1f dB rms, peak %.2f, distortion %.1f %%' % (hz, got, rms(x), np.abs(x).max(), 100 * thd))
    for rez in (70, 90, 96):
        s = dry(eq=0, cut=pos(80), rez=rez)
        s.on(60)
        s.run(0.5)
        x, _ = s.run(4)
        fq, P = spectrum(x)
        low = 10 * np.log10(P[(fq > 25) & (fq < 120)].sum() / P[fq > 25].sum())
        check(low > -3, 'cut 80 Hz rez %d: share under 120 Hz %.1f dB, rms %.1f dB' % (rez, low, rms(x)))


def t_lfo():
    names = spec.params['lfow']['choices']
    for w, name in enumerate(names):
        s = dry(lfow=w, lfor=75)      # 4.8 Hz
        s.on(60)
        v = []
        for _ in range(4000):
            s.run(64 / SR, 64)
            v.append(s.peek(1))
        v = np.array(v)
        d = np.diff(v)
        print('     %-10s min %.2f max %.2f mean %.2f  rises %3.0f%% falls %3.0f%% jumps %d'
              % (name, v.min(), v.max(), v.mean(), 100 * np.mean(d > 1e-6), 100 * np.mean(d < -1e-6), np.sum(np.abs(d) > 0.2)))
        ok = v.min() >= 0 and v.max() <= 1 and v.max() - v.min() > 0.4
        up, dn = np.mean(d > 1e-6), np.mean(d < -1e-6)
        ok &= [up > 0.9, dn > 0.9, up < 0.02 and dn < 0.02, abs(up - dn) < 0.12, abs(up - dn) < 0.12, up > 0.3 and dn > 0.3,
               np.mean(np.abs(d) < 1e-6) > 0.98, np.sum(np.abs(d) > 0.2) == 0][w]
        check(bool(ok), 'LFO %s shape' % name)
    for pos in (0, 100):
        want = 0.02 * 1500 ** (pos / 100)
        s = dry(lfow='Ramp Up', lfor=pos)
        s.on(60)
        T = 60 if pos == 0 else 4
        v = []
        for _ in range(int(T * SR / 512)):
            s.run(512 / SR, 512)
            v.append(s.peek(1))
        d = np.diff(v)
        rate = np.sum(np.where(d < 0, d + 1, d)) / (len(d) * 512 / SR)
        check(abs(rate / want - 1) < 0.05, 'LFO rate knob %d: %.3f Hz (expect %.3f)' % (pos, rate, want))
    for bpm in (80, 120, 160):
        for transport in (0, 1):
            s = dry(lfow='Ramp Up', lfos='1/4')
            s.ctl(3, bpm)
            s.ctl(4, transport)
            s.on(60)
            stamps, prev, at = [], 0, 0
            for i in range(int(6 * SR / 64)):
                if transport:
                    s.ctl(5, i * 64 / SR * bpm / 60)
                s.run(64 / SR, 64)
                v = s.peek(1)
                if v < prev - 0.5:
                    stamps.append(i * 64 / SR)
                prev = v
            got = np.mean(np.diff(stamps))
            check(abs(got - 60 / bpm) < 0.003, 'LFO 1/4 at %d bpm, transport %s: %.4f s (expect %.4f)' % (bpm, 'on' if transport else 'off', got, 60 / bpm))


def burst(s, start, length, f0, f1):
    """noise is off: play the self-oscillating filter for a short time by moving cut, then silence the source"""


def t_delay():
    # a click made by the source gate: the source sounds briefly, then the echo is watched
    def echo(**kw):
        s = dry(eq=15, a0=0, rate=100, dmix=100, hold='Off', **kw)
        s.on(60)
        a, _ = s.run(0.05)
        s.off(60)
        b, _ = s.run(3.0)
        return np.concatenate([a, b])

    def onset(x, after):
        i = int(after * SR)
        k = np.argmax(np.abs(x[i:]) > 0.05)
        return (i + k) / SR
    for pos in (20, 60, 100):
        want = 0.02 * 50 ** (pos / 100)
        x = echo(dtime=pos)
        w = int(0.05 * SR)
        src = x[:w]
        cc = np.correlate(x[w // 2:int((want + 0.3) * SR)], src, 'valid') if want > 0.09 else None
        if cc is not None:
            got = (np.argmax(np.abs(cc)) + w // 2) / SR
            check(abs(got - want) < 0.003, 'delay knob %d: %.1f ms (expect %.1f)' % (pos, 1000 * got, 1000 * want))
    for bpm in (80, 120, 160):
        for name, beats in (('1/8D', 0.75), ('1/4', 1.0), ('1/2', 2.0)):
            s = dry(eq=15, a0=0, rate=100, dmix=100, hold='Off', dsync=name)
            s.ctl(3, bpm)
            s.on(60)
            a, _ = s.run(0.05)
            s.off(60)
            b, _ = s.run(3.0)
            x = np.concatenate([a, b])
            w = int(0.05 * SR)
            cc = np.correlate(x[w:int(1.9 * SR)], x[:w], 'valid')
            got = (np.argmax(np.abs(cc)) + w) / SR
            check(abs(got - beats * 60 / bpm) < 0.003, 'delay %s at %d bpm: %.1f ms (expect %.1f)' % (name, bpm, 1000 * got, 60000 * beats / bpm))
    # reverse: a tone that rises inside the burst comes back falling
    def chirp(rvs):
        s = dry(osc=0, rez=100, cut=45, dmix=100, dtime=85, rvs=rvs, hold='Off', fin=10, fout=0)
        s.on(60)
        for i in range(20):
            s.set(cut=45 + i)
            s.run(0.02)
        s.off(60)
        s.set(rez=0, cut=100)
        s.run(0.02)
        x, _ = s.run(1.6)
        return x

    def slope(x):
        n = 1024
        pts = []
        for i in range(0, len(x) - n, n // 2):
            seg = x[i:i + n]
            if rms(seg) > -30:
                X = np.abs(np.fft.rfft(seg * np.hanning(n), 8 * n))
                pts.append((i / SR, np.log2(np.argmax(X) * SR / (8 * n) + 1)))
        if len(pts) < 4:
            return 0.0
        d = np.diff([p[1] for p in pts])
        return float(np.median(d))
    f, r = slope(chirp(0)), slope(chirp(100))
    check(f > 0 > r, 'reverse: a rising tone echoes rising (%+.3f oct/step) forward, falling (%+.3f) reversed' % (f, r))
    s = dry(eq=0, dmix=50, dfbk=105, grit=0, rlev=0)
    s.on(60)
    s.run(20)
    x, _ = s.run(2)
    check(np.isfinite(x).all() and np.abs(x).max() <= 1, 'feedback 105 %%: bounded, peak %.2f' % np.abs(x).max())


def t_freeze():
    for name, kw in (('plain', {}), ('long', dict(rdec=100, width=100))):
        s = dry(eq=11, rlev=100, rdec=50 if name == 'plain' else 100, hold='Off', fout=0)
        s.on(60)
        s.run(1.5)
        s.set(frz='On')
        s.run(0.2)
        s.off(60)
        s.run(1.0)
        lv = []
        for i in range(60):
            x, r = s.run(1.0)
            lv.append(rms(np.concatenate([x, r])))
        check(max(lv) - min(lv) <= 1.0 and lv[0] > -40, 'Freeze %s: 60 s, level %.2f to %.2f dB (span %.2f)' % (name, max(lv), min(lv), max(lv) - min(lv)))
    s = dry(eq=11, rlev=100, rdec=30, hold='Off', fout=0)
    s.on(60)
    s.run(1)
    s.off(60)
    a, _ = s.run(0.5)
    b, _ = s.run(4)
    check(rms(b[-SR:]) < rms(a) - 40, 'Freeze off: the tail dies (%.1f to %.1f dB)' % (rms(a), rms(b[-SR:])))


def t_decay():
    for pos in (30, 60):
        want = 0.3 * 66.6667 ** (pos / 100)
        s = dry(eq=15, a0=0, rate=100, rlev=100, rdec=pos, hold='Off', fout=0)
        s.on(60)
        s.run(0.5)
        s.off(60)
        x, _ = s.run(want * 1.2 + 0.5)
        hop = int(0.05 * SR)
        e = np.array([rms(x[i:i + hop]) for i in range(0, len(x) - hop, hop)])
        a, b = int(0.15 / 0.05), int((0.15 + want * 0.4) / 0.05) + 1
        k = np.polyfit(np.arange(a, b) * 0.05, e[a:b], 1)[0]
        check(0.6 < (-60 / k) / want < 1.3, 'reverb decay knob %d: %.2f s (nominal %.2f, damped highs shorten it)' % (pos, -60 / k, want))


EXTREMES = dict(vol=100, osc=100, noise=100, rez=100, mod=100, lfor=100, lfot=100, dfbk=105, dmix=100, rvs=100,
                grit=100, rdec=100, rlev=100, width=100, wand=100, wrate=100, whl=100, rate=100)


def t_extreme():
    rng = np.random.default_rng(3)
    cases = [dict(EXTREMES), dict(EXTREMES, cut=0, rate=0, dtime=0), dict(EXTREMES, cut=100, dtime=100, lfow='Square', frz='On'),
             dict(EXTREMES, cut=50, lfow='Rnd Levels', dsync='1/2', lfos='1/16', eq=15, a0=255, a1=255, a2=255)]
    for i in range(12):
        c = {}
        for k, p in spec.params.items():
            if k in ('stop', 'eqdn', 'equp', 'eye', 'pads'):
                continue
            pick = rng.integers(0, 2)
            c[k] = float(p['lo'] if pick == 0 else p['hi'])
        c.update(osc=100, vol=100, hold='On')
        cases.append(c)
    worst, bad = 0.0, 0
    for i, c in enumerate(cases):
        s = Syn(sr=SR, **c)
        s.ctl(0, 1.0)
        s.on(96 if i % 2 else 24, vel=1.0)
        for sec in range(60 if i < 4 else 8):
            x, r = s.run(1.0, 512)
            if not (np.isfinite(x).all() and np.isfinite(r).all()):
                bad += 1
                break
            worst = max(worst, np.abs(x).max(), np.abs(r).max())
    check(bad == 0 and worst <= 1.0, 'extremes: %d cases (4 of 60 s), peak %.3f, non-finite %d' % (len(cases), worst, bad))
    for sr in (48000, 96000):
        s = Syn(sr=sr, **cases[0])
        s.on(60)
        x, r = s.run(5)
        check(np.isfinite(x).all() and np.abs(x).max() <= 1, '%d Hz: finite, peak %.2f' % (sr, np.abs(x).max()))


def jumps(x, at, sr=SR):
    """largest second difference in the 40 ms after `at`, against the 99.99th of the steady sound around"""
    d = np.abs(np.diff(x, 2))
    i = int(at * sr)
    here = d[i - 64:i + int(0.04 * sr)].max()
    around = max(d[i - int(0.25 * sr):i - 64].max(), d[i + int(0.3 * sr):i + int(0.55 * sr)].max())
    return here / max(around, 1e-9)


def t_clicks():
    def move(name, a, b, base=None, sr=SR):
        # a clean tone (the filter singing alone) so any step shows
        kw = dict(osc=0, rez=100, cut=50, dmix=50, rlev=50, dfbk=40, hold='On', fin=0)
        kw.update(base or {})
        s = dry(**{**kw, name: a})
        s.on(60)
        s.run(2.0)
        x1, _ = s.run(0.6)
        s.set(**{name: b})
        x2, _ = s.run(0.6)
        x = np.concatenate([x1, x2])
        r = jumps(x, 0.6)
        check(r < 1.6, 'move %-6s %s -> %s: worst step %.2f x the steady sound' % (name, a, b, r))
    for name, a, b in (('cut', 40, 70), ('cut', 80, 30), ('vol', 70, 0), ('vol', 0, 100), ('dmix', 0, 100), ('dmix', 100, 0),
                       ('rlev', 100, 0), ('rlev', 0, 100), ('dfbk', 0, 105), ('dtime', 30, 80), ('rvs', 0, 100), ('rvs', 100, 0),
                       ('grit', 0, 100), ('rdec', 100, 0), ('frz', 'Off', 'On'), ('frz', 'On', 'Off'), ('dsync', 'Free', '1/4'),
                       ('mod', 0, 60), ('width', 0, 100), ('osc', 0, 1), ('noise', 0, 1)):
        move(name, a, b)
    # start, release and stop are fades
    for what in ('start', 'release', 'stop', 'allnotes'):
        s = dry(osc=0, rez=100, cut=50, hold='Off', fin=25, fout=20)
        s.on(60)
        s.run(1.0)
        s.off(60) if what == 'start' else None
        if what == 'start':
            s.run(2.0)
            s.on(60)
            x, _ = s.run(0.4)
            first = np.abs(x[:64]).max()
            check(first < 0.02, 'start: first 64 samples peak %.4f' % first)
            continue
        x1, _ = s.run(0.6)
        s.off(60) if what == 'release' else s.ctl(2)
        x2, _ = s.run(0.6)
        x = np.concatenate([x1, x2])
        d = np.abs(np.diff(x, 2))
        check(d[int(0.6 * SR) - 64:].max() < 1.5 * d[:int(0.6 * SR)].max(), '%s: fades without a step' % what)


def t_play():
    s = Syn()
    x, r = s.run(2)
    check(np.abs(x).max() == 0 and np.abs(r).max() == 0, 'silent after loading until a key')
    s.on(60)
    s.run(1)
    s.off(60)
    x, _ = s.run(5)
    check(rms(x[-SR:]) > -40, 'Hold on: the drone goes on after the key (%.1f dB)' % rms(x[-SR:]))
    s.set(stop='Stop', frz='On')
    s.run(2.1)
    x, r = s.run(1)
    check(np.abs(x).max() == 0 and np.abs(r).max() == 0, 'Stop: exact silence, frozen tail included')
    s.set(stop='-', frz='Off')
    x, _ = s.run(0.5)
    check(np.abs(x).max() == 0, 'after Stop it waits for the next key')
    s.on(60)
    x, _ = s.run(2)
    check(rms(x[-SR:]) > -40, 'the next key starts it again')
    s.ctl(2)
    s.run(2.1)
    x, _ = s.run(1)
    check(np.abs(x).max() == 0, 'all-notes-off: exact silence')
    for fout in (0, 40, 100):
        s = Syn(fout=fout, rlev=100, rdec=100, frz='On', dfbk=105)
        s.on(60)
        s.run(3)
        s.ctl(2)
        T = min(max(0.005 * 2000 ** (fout / 100), 0.03), 2.0)
        s.run(T + 0.05)
        x, _ = s.run(0.2)
        check(np.abs(x).max() == 0, 'all-notes-off with Fade Out %d: silent after %.2f s' % (fout, T))
    s = dry(hold='Off', fout=30)
    s.on(60)
    s.run(1)
    s.off(60)
    s.run(1)
    x, _ = s.run(1)
    check(np.abs(x).max() < 1e-4, 'Hold off: silent after the key and the fade')
    s = dry(hold='Off', fout=30)
    s.on(60)
    s.ctl(1, 1)
    s.off(60)
    s.run(1)
    x, _ = s.run(1)
    s.ctl(1, 0)
    s.run(1)
    y, _ = s.run(1)
    check(rms(x) > -40 and np.abs(y).max() < 1e-4, 'sustain pedal keeps it, lifting ends it')
    # key track
    s = dry(rate=67, ktrk='On')
    for n, m in ((60, 1.0), (72, 2.0), (48, 0.5)):
        s.on(n)
        s.run(0.05)
        want = 250 * 176.4 ** 0.67 * m
        check(abs(s.peek(5) / want - 1) < 0.001, 'Key Track: note %d gives %.0f Hz (C3 = the knob)' % (n, s.peek(5)))
        s.off(n)
    s = dry(rate=67)
    s.on(72)
    s.run(0.05)
    check(abs(s.peek(5) / (250 * 176.4 ** 0.67) - 1) < 0.001, 'Key Track off: keys do not move the rate')
    s = dry(pads='On', ktrk='On', rate=67)
    s.on(36 + 9)
    s.run(0.05)
    check(int(s.peek(8)) == 9 and abs(s.peek(5) / (250 * 176.4 ** 0.67) - 1) < 0.001, 'pad note 45 picks equation 10 and leaves the pitch')
    s = dry(pads='Off')
    s.on(45)
    check(int(s.peek(8)) == 0, 'pads off: note 45 is a normal key')
    # velocity
    lv = []
    for v in (0.2, 1.0):
        s = dry(vel=100)
        s.on(60, vel=v)
        s.run(0.3)
        x, _ = s.run(1)
        lv.append(rms(x))
    check(lv[1] - lv[0] > 10, 'velocity to level: %.1f dB between 0.2 and 1.0' % (lv[1] - lv[0]))
    s = dry(cut=20, whl=100)
    s.on(60)
    s.run(0.1)
    a = s.peek(6)
    s.ctl(0, 1)
    s.run(0.1)
    check(s.peek(6) > a * 20, 'wheel opens Cut: %.0f to %.0f Hz' % (a, s.peek(6)))
    # restart on key: the same pattern again
    s = dry(eq=6, rstk='On', hold='Off')
    s.on(60)
    a, _ = s.run(1)
    s.on(62)
    b, _ = s.run(1)
    check(np.corrcoef(a[SR // 4:], b[SR // 4:])[0, 1] > 0.95, 'Restart On Key: the pattern starts over')


def t_ours():
    s = dry(width=0, noise=30)
    s.on(60)
    x, r = s.run(2)
    check(np.array_equal(x, r), 'Width 0: left equals right')
    s = dry(width=0, rlev=80, dmix=50)
    s.on(60)
    x, r = s.run(2)
    check(np.array_equal(x, r), 'Width 0 with delay and reverb: still mono')
    s = dry(width=100)
    s.on(60)
    x, r = s.run(3)
    check(np.abs(np.corrcoef(x, r)[0, 1]) < 0.9, 'Width 100: left and right differ (correlation %.2f)' % np.corrcoef(x, r)[0, 1])

    def walk(seed, slew=0, wand=100):
        s = dry(wand=wand, wrate=80, seed=seed, slew=slew)
        s.on(60)
        v = []
        for _ in range(100):
            s.run(0.05)
            v.append(s.peek(2))
        return np.array(v)
    a, b, c = walk(3), walk(3), walk(4)
    check(np.array_equal(a, b) and not np.array_equal(a, c) and np.ptp(a) > 20, 'Wander: same seed same walk, other seed other walk (range %d)' % np.ptp(a))
    check(np.ptp(walk(3, wand=0)) == 0, 'Wander 0: A0 does not move')
    s = dry(slew=100, a0=0)
    s.on(60)
    s.run(0.1)
    s.set(a0=200)
    s.run(1.0)
    mid = s.peek(2)
    s2 = dry(slew=0, a0=0)
    s2.on(60)
    s2.run(0.1)
    s2.set(a0=200)
    s2.run(0.01)
    check(20 < mid < 180 and s2.peek(2) == 200, 'A Slew: at 100 A0 glides (%d after 1 s), at 0 it jumps' % mid)
    for p in (0, 9, 26):
        a = Syn(program=p)
        a.on(48)
        x, _ = a.run(3)
        b = Syn(program=p)
        b.on(48)
        y, _ = b.run(3)
        check(np.array_equal(x, y), 'program %d renders the same twice' % (p + 1))


def level(s, secs=8):
    s.run(0.5)
    s.on(36, 43, 48, 52, vel=100 / 127)
    x, r = s.run(secs)
    return kloud(x, r), max(loud(x), loud(r)), max(np.abs(x).max(), np.abs(r).max()), (x, r)


def t_levels():
    out = []
    for e, name in enumerate(spec.EQ_NAMES):
        K, L, pk, _ = level(Syn(eq=e))
        out.append(K)
        print('     eq %2d %-13s K %6.1f  plain %6.1f dB  peak %.2f' % (e + 1, name, K, L, pk))
    check(max(out) - min(out) <= 2.0, '16 equations on the default patch: K-weighted span %.2f dB' % (max(out) - min(out)))
    out, pks, lows = [], [], []
    for k, (name, _) in enumerate(PROGRAMS):
        K, L, pk, (x, r) = level(Syn(program=k))
        d = Syn(program=k)
        d.on(48)
        dl, dr = d.run(6.0)
        low = max(below30(x, r), below30(dl, dr))
        pk = max(pk, np.abs(dl).max(), np.abs(dr).max())
        out.append(K)
        pks.append(pk)
        lows.append(low)
        print('     %2d %-18s K %6.1f  plain %6.1f dB  peak %.2f  under 30 Hz %6.1f dB' % (k + 1, name, K, L, pk, low))
    check(max(out) - min(out) <= 2.0, '%d programs K-weighted: %.1f to %.1f (span %.2f)' % (len(out), min(out), max(out), max(out) - min(out)))
    check(max(pks) < 0.9, 'highest program peak %.2f (limit 0.9)' % max(pks))
    check(max(lows) < -10, 'most energy under 30 Hz in a program: %.1f dB (limit -10)' % max(lows))


def t_highpass():
    # the source alone, noise through an open filter, against 1 kHz
    s = dry(osc=0, noise=40)
    s.on(60)
    s.run(0.3)
    f, P = spectrum(s.run(20)[0])
    ref = band(f, P, 500, 2000)
    lv = {hz: band(f, P, hz * 0.9, hz * 1.1) - ref for hz in (40, 60, 80, 120)}
    print('     ' + '  '.join('%d Hz %+.2f dB' % (h, v) for h, v in lv.items()))
    check(all(abs(v) <= 1.5 for v in lv.values()), 'source high-pass keeps 40 to 120 Hz within 1.5 dB')


def t_mono():
    # the reverb alone on noise: the same render with and without it
    for width in (25, 100):
        both = []
        for rlev in (0, 100):
            s = dry(osc=0, noise=30, rdec=60, rlev=rlev, width=width, vol=40)
            s.on(60)
            s.run(1.0)
            both.append(s.run(12.0))
        l, r = both[1][0] - both[0][0], both[1][1] - both[0][1]
        f, PL = spectrum(l)
        PR = spectrum(r)[1]
        PM = spectrum((l + r) / 2)[1]
        worst, hz = 0.0, 50.0
        while hz < 16000:
            a, b = hz / 2 ** (1 / 6), hz * 2 ** (1 / 6)
            sel = (f >= a) & (f < b)
            if sel.sum():
                loss = 10 * np.log10(PM[sel].sum() / ((PL[sel].sum() + PR[sel].sum()) / 2))
                worst = min(worst, loss)
            hz *= 2 ** (1 / 3)
        cc = np.corrcoef(l, r)[0, 1]
        check(worst >= -3.0, 'reverb at Width %d: mono sum loses at most %.2f dB in a third octave (correlation %.2f)' % (width, -worst, cc))


def t_idle():
    for name, kw in (('plain', dict(rlev=60)), ('echoes 2 s', dict(dmix=100, dfbk=60, dsync='1/2', rvs=50, rlev=30)),
                     ('Level 0', dict(vol=0))):
        s = Syn(hold='Off', **kw)
        s.ctl(3, 40)
        s.on(60)
        s.run(1.0)
        s.off(60)
        out, secs = [], 0.0
        while s.peek(0) and secs < 120:
            out.append(np.concatenate(s.run(0.5)) if False else np.maximum(*map(np.abs, s.run(0.5))))
            secs += 0.5
        y = np.concatenate(out)
        check(secs < 120 and y[-int(0.9 * SR):].max() < 1e-5, 'idle (%s): after %.1f s, last second peak %.1e' % (name, secs, y[-int(0.9 * SR):].max()))
        x, r = s.run(1.0)
        check(np.abs(x).max() == 0 and not s.peek(0), 'idle (%s): stays silent' % name)
        s.on(60)
        x, r = s.run(1.0)
        d = np.abs(np.diff(x, 2))
        check(np.abs(x[:64]).max() < 0.02 and d[:int(0.02 * SR)].max() <= 1.5 * d[int(0.02 * SR):].max() and (kw.get('vol') == 0 or rms(x) > -40),
              'idle (%s): the next key starts without a click (first 64 samples %.4f)' % (name, np.abs(x[:64]).max()))
    for name, kw in (('Freeze on', dict(frz='On', rlev=60)), ('feedback 105 %', dict(dfbk=105, dmix=60)), ('Hold on', dict(hold='On'))):
        s = Syn(**{'hold': 'Off', **kw})
        s.on(60)
        s.run(1.0)
        s.off(60)
        s.run(30.0, 512)
        check(bool(s.peek(0)), '%s: keeps running' % name)


def t_cpu():
    for name, kw in (('default', {}), ('everything on', dict(EXTREMES, dtime=40))):
        best = 0
        for _ in range(7):
            s = Syn(**kw)
            s.on(60)
            t = time.perf_counter()
            s.run(5, 512)
            best = max(best, 5 / (time.perf_counter() - t))
        check(100 / best < 3.0, 'CPU %s: %.2f %% of one PC core (best of 7)' % (name, 100 / best))


if __name__ == '__main__':
    names = sys.argv[1:] or [n[2:] for n in list(globals()) if n.startswith('t_')]
    if names != ['build']:
        for n in names:
            print('--', n)
            globals()['t_' + n]()
    print('FAILED %d' % len(FAILS) if FAILS else 'all ok')
