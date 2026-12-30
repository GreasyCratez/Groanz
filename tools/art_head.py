"""Our figure: a groaning stone head, shaded in grey and then screened into sand halftone dots."""
import math
import random
from PIL import Image, ImageChops, ImageDraw, ImageFilter

SAND = (206, 178, 132)


def stone_head(w=240, h=296, q=3):
    """An "L" picture of the head's light: 0 = nothing printed. Eye sockets sit at (91, 96) and (149, 96) of 240."""
    W, H = w * q, h * q
    rnd = random.Random(11)
    P = lambda pts: [(x * q, y * q) for x, y in pts]
    mask = Image.new('L', (W, H), 0)
    head = [(70, 14), (128, 6), (178, 18), (198, 52), (196, 96), (206, 118), (194, 134), (192, 196), (174, 244),
            (146, 270), (96, 272), (64, 250), (46, 200), (44, 140), (33, 118), (44, 98), (42, 54)]
    ImageDraw.Draw(mask).polygon(P(head), fill=255)
    # shoulders of rock fading away
    base = Image.new('L', (W, H), 0)
    ImageDraw.Draw(base).polygon(P([(8, 296), (30, 262), (70, 240), (170, 236), (214, 258), (234, 296)]), fill=120)
    light = Image.new('L', (W, H), 128)
    d = ImageDraw.Draw(light)

    def blob(pts, v, blur):
        nonlocal light
        m = Image.new('L', (W, H), 0)
        ImageDraw.Draw(m).polygon(P(pts), fill=255)
        m = m.filter(ImageFilter.GaussianBlur(blur * q))
        light = Image.composite(Image.new('L', (W, H), v), light, m)

    def oval(cx, cy, rx, ry, v, blur):
        blob([(cx + rx * math.cos(a / 24 * math.tau), cy + ry * math.sin(a / 24 * math.tau)) for a in range(24)], v, blur)

    blob([(30, 0), (110, 0), (90, 300), (20, 300)], 196, 22)        # lit from the left
    blob([(168, 0), (240, 0), (240, 300), (150, 300)], 62, 20)
    blob([(50, 30), (190, 34), (186, 66), (56, 62)], 214, 7)         # forehead
    blob([(46, 74), (112, 84), (118, 70), (128, 84), (196, 74), (192, 92), (130, 96), (120, 88), (110, 96), (48, 90)], 238, 2)  # brow ridge
    oval(91, 102, 27, 17, 6, 3)                                      # sockets
    oval(149, 102, 27, 17, 6, 3)
    blob([(112, 90), (128, 90), (134, 150), (106, 150)], 226, 3)     # nose
    blob([(126, 92), (140, 100), (146, 156), (128, 150)], 74, 3)
    oval(120, 156, 24, 8, 36, 2)
    oval(72, 142, 24, 18, 208, 8)                                    # cheekbones
    oval(172, 142, 18, 16, 140, 8)
    blob([(56, 154), (84, 182), (76, 226), (60, 206)], 70, 7)        # hollow cheeks
    blob([(184, 154), (160, 182), (166, 228), (182, 206)], 30, 7)
    oval(120, 207, 43, 47, 236, 3)                                   # lips
    oval(121, 210, 31, 37, 0, 1.6)                                   # the howl
    for x in (101, 114, 127, 140):                                   # a few stone teeth
        blob([(x - 5, 176), (x + 5, 176), (x + 3, 188), (x - 3, 188)], 176, .7)
    oval(122, 236, 17, 7, 92, 3)
    oval(118, 262, 40, 12, 190, 5)                                   # chin
    d = ImageDraw.Draw(light)
    for x0, y0, steps, dx in ((150, 12, 9, 3), (52, 118, 8, 2), (170, 176, 8, -3), (96, 20, 5, -2)):     # cracks
        x, y = x0, y0
        for _ in range(steps):
            nx, ny = x + dx + rnd.uniform(-5, 5), y + rnd.uniform(4, 9)
            d.line(P([(x, y), (nx, ny)]), fill=0, width=int(3.4 * q))
            d.line(P([(x + 2, y), (nx + 2, ny)]), fill=220, width=q)
            x, y = nx, ny
    grain = Image.effect_noise((W // 6, H // 6), 34).resize((W, H), Image.BILINEAR)
    light = ImageChops.add(light, grain, 1.0, -128)
    out = Image.composite(light, base, mask)
    # the shoulders sink into the dark
    fade = Image.linear_gradient('L').resize((W, 70 * q))
    out.paste(0, (0, H - 70 * q), fade)
    out = out.point(lambda v: int(255 * (v / 255) ** 1.45))
    return out.resize((w, h), Image.LANCZOS)


def halftone(grey, colour=SAND, cell=5.0, q=4, angle=30.0, gamma=1.0):
    """Screen an "L" picture into dots on a turned grid. Returns RGBA."""
    w, h = grey.size
    big = Image.new('L', (w * q, h * q), 0)
    d = ImageDraw.Draw(big)
    soft = grey.filter(ImageFilter.GaussianBlur(cell / 4))
    ca, sa = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    n = int((w + h) / cell) + 2
    for i in range(-n, n):
        for j in range(-n, n):
            x, y = (i * ca - j * sa) * cell, (i * sa + j * ca) * cell
            if not (0 <= x < w and 0 <= y < h):
                continue
            v = (soft.getpixel((int(x), int(y))) / 255) ** gamma
            r = cell * 0.66 * math.sqrt(v)
            if r > 0.45:
                d.ellipse(((x - r) * q, (y - r) * q, (x + r) * q, (y + r) * q), fill=255)
    a = big.resize((w, h), Image.LANCZOS)
    out = Image.new('RGBA', (w, h), colour + (0,))
    out.putalpha(a)
    return out
