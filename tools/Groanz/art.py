"""Groanz's live picture: the groaning stone head in sand halftone. Its lamps show the equation number, its eyes
follow the LFO (cold white on Freeze), its mouth glows wider as Cut opens."""
import json
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

import geom as G
import art_head as H          # tools/art_head.py: the head and the halftone screen
import font5x7 as F

HERE = Path(__file__).parent
IDS = json.loads((HERE / "ids.json").read_text())
S = 3
SCALE = 1.15
HX, HY = 100, 86              # where the head stands
SHOW = {}
PROGRAM_MODE = [["a0", "a1", "a2", "rate"], ["cut", "rez", "mod", "lfor"], ["eq", "dmix", "rlev", "frz"],
                ["vol", "osc", "noise", "dtime"]]


def index(params):
    assert len(IDS) == len(params)
    return {p: i for i, p in enumerate(IDS)}


def SKIP(pid):
    return pid == "eye"


def ground(s, n):
    """a near-black navy board with a little sand dust"""
    import numpy as np
    rng = np.random.default_rng(7 + n)
    w, h = G.W * s, G.H * s
    cloud = np.asarray(Image.fromarray(rng.normal(128, 40, (h // 120, w // 120)).clip(0, 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), float) - 128
    a = np.stack([v + cloud * 0.07 + rng.normal(0, 2.0, (h, w)) for v in (19, 25, 46)], -1).clip(0, 255).astype(np.uint8)
    im = Image.fromarray(a).convert("RGBA")
    d = ImageDraw.Draw(im, "RGBA")
    rnd = random.Random(3 + n)
    for _ in range(420):
        x, y, r = rnd.uniform(0, w), rnd.uniform(60 * s, h), rnd.choice((1, 1, 1.4, 2)) * s
        d.ellipse((x - r, y - r, x + r, y + r), fill=H.SAND + (rnd.randrange(30, 80),))
    return im


def key_icon(d, pid, x, y, s, ink):
    pass


def glow(w, h, spots, colour, core, strength):
    q = 3
    halo, hard = Image.new("L", (w * q, h * q), 0), Image.new("L", (w * q, h * q), 0)
    for x, y, rx, ry in spots:
        ImageDraw.Draw(halo).ellipse(((x - rx) * q, (y - ry) * q, (x + rx) * q, (y + ry) * q), fill=int(255 * strength))
        ImageDraw.Draw(hard).ellipse(((x - rx * .45) * q, (y - ry * .45) * q, (x + rx * .45) * q, (y + ry * .45) * q), fill=int(255 * strength))
    im = Image.new("RGBA", (w * q, h * q), colour + (0,))
    im.putalpha(halo.filter(ImageFilter.GaussianBlur(3 * q)))
    top = Image.new("RGBA", (w * q, h * q), core + (0,))
    top.putalpha(hard.filter(ImageFilter.GaussianBlur(q)))
    im.alpha_composite(top)
    return im.resize((w, h), Image.LANCZOS)


def at(x, y):
    return HX + x * SCALE, HY + y * SCALE


def strip(frames):
    w, h = frames[0].size
    im = Image.new("RGBA", (w, h * len(frames)))
    for n, f in enumerate(frames):
        im.paste(f, (0, n * h))
    return im


def eyes():
    (lx, y), (rx, _) = at(91, 96), at(149, 96)
    w = int(rx - lx) + 60
    spots = [(30, 25, 20, 13), (30 + rx - lx, 25, 20, 13)]
    frames = [glow(w, 50, spots, (214, 70, 24), (255, 208, 130), .28 + .72 * j / 7) for j in range(8)]
    frames.append(glow(w, 50, spots, (70, 150, 220), (232, 248, 255), 1))
    return strip(frames)


def mouth():
    """frame 0..20 = Cut: an ember deep in the throat, growing"""
    frames = []
    for j in range(21):
        k = j / 20
        frames.append(glow(90, 100, [(45, 50, 8 + 24 * k, 9 + 30 * k)], (190, 56, 20), (255, 176, 90), .35 + .6 * k))
    return strip(frames)


def lamps():
    frames = []
    for j in range(16):
        spots = [(20, 20 + 40 * b, 13, 13) for b in range(4) if ((j + 1) >> b) & 1]
        base = Image.new("RGBA", (40, 160), (0, 0, 0, 0))
        d = ImageDraw.Draw(base)
        for b in range(4):
            d.ellipse((10, 10 + 40 * b, 30, 30 + 40 * b), fill=(3, 3, 5, 255), outline=(104, 92, 70, 255), width=2)
        base.alpha_composite(glow(40, 160, spots, (230, 110, 30), (255, 226, 160), 1))
        frames.append(base)
    return strip(frames)


def live(page, K):
    if page.id != "GROAN":
        return
    head = H.halftone(H.stone_head(), H.SAND, 4.2)
    head = head.resize((int(240 * SCALE), int(296 * SCALE)), Image.LANCZOS)
    K.bg.alpha_composite(head, (HX, HY))
    d = ImageDraw.Draw(K.bg)
    for n, t in enumerate("1248"):
        y = 170 + 40 * n
        d.rectangle((418, y - 15, 440, y + 15), fill=(4, 5, 9, 255))
        F.draw(d, 429, y, t, 3, (236, 232, 218, 255))
    mx, my = at(121, 210)
    K.picture("mouth", K.asset("mouth.png", mouth), 21, "cut", int(mx - 45), int(my - 50))
    ex, ey = at(91, 96)
    K.picture("eyes", K.asset("eyes.png", eyes), 9, "eye", int(ex - 30), int(ey - 25))
    K.picture("lamps", K.asset("lamps.png", lamps), 16, "eq", 448, 150)
    x0, y0, x1, y1 = page.glasses[0]
    K.text("eq", x0 + 16, y0 + 2, x1 - x0 - 32, y1 - y0 - 4, 44, (244, 222, 180), "left")
