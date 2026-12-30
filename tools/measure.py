"""Every program: plain level and K-weighted level of the check chord, peak, and the share of energy under 30 Hz
(on the 6 s demo note, as tools/demos.py renders it, and on the chord). python tools/measure.py"""
import sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
sys.path.insert(0, str(ROOT / 'tools'))
from lib import PROGRAMS, Syn, below30, kloud, loud   # noqa: E402

for k, (name, _) in enumerate(PROGRAMS):
    s = Syn(program=k)
    s.run(0.5)
    s.on(36, 43, 48, 52, vel=100 / 127)
    l, r = s.run(8.0)
    d = Syn(program=k)
    d.on(48)
    dl, dr = d.run(6.0)
    P = np.abs(np.fft.rfft((dl + dr) / 2)) ** 2
    f = np.fft.rfftfreq(len(dl), 1 / 44100)
    share = lambda a, b: 10 * np.log10(P[(f >= a) & (f < b)].sum() / P.sum() + 1e-12)
    print('%2d %-18s plain %6.1f  K %6.1f  peak %.2f  <30 Hz %6.1f/%6.1f  30-120 %6.1f  side %s' % (
        k + 1, name, max(loud(l), loud(r)), kloud(l, r), max(np.abs(l).max(), np.abs(r).max(), np.abs(dl).max(), np.abs(dr).max()),
        below30(dl, dr), below30(l, r), share(30, 120), 'none' if np.array_equal(dl, dr) else '%.1f' % (10 * np.log10(np.sum((dl - dr) ** 2) / np.sum((dl + dr) ** 2) + 1e-12))))
