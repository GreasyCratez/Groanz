"""paint.py - the print on the panel and on the key caps (3x), into <Plugin>/chassis/.   STUDY=Morsez python kit/paint.py"""
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import geom as G  # noqa: E402
sys.path.insert(0, str(HERE.parent))
import font5x7 as F  # noqa: E402  (our blocky capitals)
BOX = (4, 5, 9)
import header_mark  # noqa: E402  (tools/header_mark.py)
sys.path.insert(0, str(G.DIR))
import art  # noqa: E402

T, S = G.L.THEME, 3


def font(size, kind="semi"):
    if kind == "jura":
        f = ImageFont.truetype(str(HERE / "fonts/Jura-VF.ttf"), int(round(size * S)))
        f.set_variation_by_name("Bold")
        return f
    name = {"semi": "BarlowSemiCondensed-SemiBold.ttf", "medium": "BarlowSemiCondensed-Medium.ttf",
            "black": "TitilliumWeb-Black.ttf", "bold": "TitilliumWeb-Bold.ttf"}[kind]
    return ImageFont.truetype(str(HERE / "fonts" / name), int(round(size * S)))


def width(s, size, track=0.0, kind="semi"):
    f = font(size, kind)
    return sum(f.getlength(c) for c in s) / S + track * (len(s) - 1)


def text(d, x, y, s, size, fill, anchor="l", track=0.0, kind="semi"):
    f = font(size, kind)
    w = width(s, size, track, kind)
    cx = x - {"l": 0, "m": w / 2.0, "r": w}[anchor]
    for c in s:
        d.text((cx * S, y * S), c, font=f, fill=fill, anchor="lm")
        cx += f.getlength(c) / S + track
    return w


def block(d, x, y, s, size, fill, boxed=True):
    """blocky capitals in a small black box; x is the left end of the letters, y the middle"""
    w = F.width(s, size)
    if boxed:
        d.rectangle([(x - 6) * S, (y - 3.5 * size - 4) * S, (x + w + 6) * S, (y + 3.5 * size + 4) * S], fill=BOX)
    F.draw(d, x * S, y * S, s, size * S, fill, "lm")
    return w


def frame(im, box, title, colour):
    x0, y0, x1, y1 = box
    veil = Image.new("RGBA", im.size)
    ImageDraw.Draw(veil).rounded_rectangle([v * S for v in box], radius=9 * S, fill=T["field"], outline=T["line"] + (255,), width=int(1.5 * S))
    im.alpha_composite(veil)
    d = ImageDraw.Draw(im)
    tab = T["colours"].get(colour, T["ink"])
    w = F.width(title, 3)
    d.rectangle([x0 * S, y0 * S, (x0 + w + 28) * S, (y0 + G.TAB_H + 3) * S], fill=BOX)
    d.rectangle([x0 * S, y0 * S, (x0 + 6) * S, (y0 + G.TAB_H + 3) * S], fill=tab)
    block(d, x0 + 17, y0 + (G.TAB_H + 3) / 2.0, title, 3, tab, False)


def scale(d, x, y, bipolar, steps):
    r = G.KNOB[0] * G.PPU
    few = 2 <= steps <= 12
    n = steps if few else 11
    for i in range(n):
        a = math.radians(-G.SWEEP / 2.0 + G.SWEEP * i / (n - 1))
        major = i in (0, n - 1) or (n % 2 == 1 and i == n // 2) or few
        centre = bipolar and n % 2 == 1 and i == n // 2
        p = [((x + q * math.sin(a)) * S, (y - q * math.cos(a)) * S) for q in (r + 5, r + (13 if centre else 11.5 if major else 9))]
        d.line(p, fill=T["ink"] if major else T["soft"], width=int((3.2 if centre else 2.2 if major else 1.5) * S))


def header(im, d, page):
    header_mark.stamp(im, S, G.HEADER_Y, T["ink"])
    x = 184
    x += block(d, x, G.HEADER_Y, G.NAME.upper(), 4, T["ink"]) + 24
    d.line([x * S, (G.HEADER_Y - 14) * S, x * S, (G.HEADER_Y + 14) * S], fill=T["soft"], width=int(1.4 * S))
    text(d, x + 16, G.HEADER_Y, page.d["sub"], 22, T["soft"], "l", 0.4, "medium")
    w = F.width(page.id, 3)
    block(d, G.W - 74 - w, G.HEADER_Y, page.id, 3, T["ink"])
    x1 = G.W - 74 - w - 16
    bars = T["badge"]
    h = 24.0 / len(bars)
    for k, c in enumerate(bars):
        d.rectangle([(x1 - 26) * S, (G.HEADER_Y - 12 + h * k) * S, x1 * S, (G.HEADER_Y - 12 + h * (k + 1) - 1) * S], fill=T["colours"][c])
    d.line([44 * S, 57 * S, (G.W - 44) * S, 57 * S], fill=T["line"], width=int(1.2 * S))


def paint(page, ground, params, ids):
    im = ground.copy()
    header(im, ImageDraw.Draw(im), page)
    for title, colour, box, _ in page.columns:
        frame(im, box, title, colour)
    for box, title, colour in page.frames:
        frame(im, box, title, colour)
    d = ImageDraw.Draw(im)
    for c in page.cells:
        p = params[ids[c.pid]]
        scale(d, *c.knob, c.pid in G.L.BIPOLAR, len(p["choices"]))
        room = c.box[2] - c.name[0] - 4
        assert F.width(c.label, 3) <= room, (page.id, c.label, F.width(c.label, 3), room)
        block(d, c.name[0] + 2, c.name[1], c.label, 3, T["ink"])
    for x, y, lines in page.notes:
        for line in lines:
            strong = line.startswith("*")
            text(d, x, y, line.lstrip("*"), 22, T["ink"] if strong else T["soft"], "l", 1.0 if strong else 0.2, "semi" if strong else "medium")
            y += 30 if line else 14
    im.convert("RGB").save(G.CHASSIS / ("print_%s.png" % page.id.lower().replace(" ", "")))


def key_file(page, pid, on):
    return "key_%s_%s%s.png" % (page.id.lower().replace(" ", ""), pid.lower().replace(" ", ""), "_on" if on else "")


def key_print(page, pid, k, on):
    x0, y0, x1, y1 = k["box"]
    w, h = x1 - x0, y1 - y0
    base, ink = G.L.key_colours(k, on)
    im = Image.new("RGB", (w * S, h * S), base)
    d = ImageDraw.Draw(im)
    size = k.get("size", 3)
    assert F.width(k["text"], size) <= w - 8, (page.id, pid, k["text"], F.width(k["text"], size), w)
    F.draw(d, w * S / 2.0, h * S / 2.0, k["text"], size * S, ink)
    im.save(G.CHASSIS / key_file(page, pid, on))


if __name__ == "__main__":
    import json
    G.CHASSIS.mkdir(exist_ok=True)
    params = json.loads((G.DIR / "params.json").read_text(encoding="utf8"))["params"]
    ids = art.index(params)
    for n, page in enumerate(G.PAGES):
        paint(page, art.ground(S, n), params, ids)
        for pid, k in page.keys.items():
            for on in (False, True):
                key_print(page, pid, k, on)
    print("print:", G.NAME, len(G.PAGES), "pages")
