"""Every program for six seconds into build/demos/*.wav, and one spectrogram sheet (build/demos/sheet.png)."""
import sys
import wave
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
sys.path.insert(0, str(ROOT / 'tools'))
from lib import PROGRAMS, SR, Syn   # noqa: E402

out = ROOT / 'build' / 'demos'
out.mkdir(parents=True, exist_ok=True)
CW, CH = 320, 180
sheet = Image.new('RGB', (CW * 5, CH * 7), (0, 0, 0))
for k, (name, _) in enumerate(PROGRAMS):
    s = Syn(program=k)
    s.on(48)
    l, r = s.run(6.0)
    with wave.open(str(out / ('%02d %s.wav' % (k + 1, name))), 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.stack([l, r], 1) * 32767).astype('<i2').tobytes())
    m = (l + r) / 2
    n = 2048
    cols = np.linspace(0, len(m) - n, CW).astype(int)
    freqs = np.geomspace(30, 18000, CH)[::-1]
    S = np.stack([np.interp(freqs, np.fft.rfftfreq(n, 1 / SR), 20 * np.log10(np.abs(np.fft.rfft(m[i:i + n] * np.hanning(n))) / 512 + 1e-9)) for i in cols], 1)
    g = (np.clip((S + 80) / 75, 0, 1) * 255).astype(np.uint8)
    im = Image.merge('RGB', [Image.fromarray(g), Image.fromarray((g.astype(int) * g // 255).astype(np.uint8)), Image.fromarray(g // 3)])
    ImageDraw.Draw(im).text((4, 2), '%d %s' % (k + 1, name), fill=(255, 255, 255))
    sheet.paste(im, (CW * (k % 5), CH * (k // 5)))
sheet.save(out / 'sheet.png')
print('rendered', len(PROGRAMS))
