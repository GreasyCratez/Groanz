"""Level the 16 equations (kTrim, written into src/gz_engine.h) and then every program (tools/gains.json) by
K-weighted loudness (BS.1770, loudest 400 ms of the check chord). Plain RMS is printed beside it.
python tools/level.py   (run tests/test.py build first, and again afterwards)"""
import json
import re
import sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
sys.path.insert(0, str(ROOT / 'tools'))
from lib import PROGRAMS, Syn, kloud, lib, loud   # noqa: E402
import spec                                       # noqa: E402

AIM = -14.0                                       # LUFS, momentary


def chord(s):
    s.run(0.5)
    s.on(36, 43, 48, 52, vel=100 / 127)
    return s.run(8.0)


def equation(e, trim):
    s = Syn(eq=e)
    lib.gz_trim(s.h, e, trim)
    return chord(s)


engine = ROOT / 'src' / 'gz_engine.h'
text = engine.read_text(encoding='utf8')
block = re.search(r'kTrim\[kNumEq\] = \{(.*?)\};', text, re.S)
trims = [float(v) for v in re.findall(r'([\d.]+)f', block.group(1))]
target = float(np.median([kloud(*equation(e, t)) for e, t in enumerate(trims)]))
for e in range(len(trims)):
    for _ in range(5):
        trims[e] = float(np.clip(trims[e] * 10 ** ((target - kloud(*equation(e, trims[e]))) / 20), 0.2, 3.0))
    l, r = equation(e, trims[e])
    print('eq %2d %-13s K %6.1f  plain %6.1f  trim %.3f' % (e + 1, spec.EQ_NAMES[e], kloud(l, r), max(loud(l), loud(r)), trims[e]))
rows = ''.join('    ' + ' '.join('%.3ff,' % v for v in trims[i:i + 8]) + '\n' for i in (0, 8))
engine.write_text(text[:block.start(1)] + '\n' + rows + text[block.end(1):], encoding='utf8', newline='\n')

gains = {}
for k, (name, _) in enumerate(PROGRAMS):
    vol = 70.0
    for _ in range(5):
        s = Syn(program=k, vol=vol)
        for e, t in enumerate(trims):
            lib.gz_trim(s.h, e, t)
        l, r = chord(s)
        L = kloud(l, r)
        vol = float(np.clip(vol * 10 ** ((AIM - L) / 40), 5, 100))
    gains[name] = round(vol, 1)
    print('%-18s K %6.1f  plain %6.1f  peak %.2f  level %.1f' % (name, L, max(loud(l), loud(r)), max(np.abs(l).max(), np.abs(r).max()), vol))
(ROOT / 'tools' / 'gains.json').write_text(json.dumps(gains, indent=1) + '\n', newline='\n')
