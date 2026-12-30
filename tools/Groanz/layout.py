"""Groanz in our Q-Link panel: near-black navy, sand print, blocky capitals in black boxes, the stone head as the
live picture. One colour per section, the same on every page. Parameter ids are tools/spec.py's."""
INK = (236, 232, 218)
SAND, EMBER, ECHO, VERB, MOVE, PALE = (222, 194, 146), (240, 140, 84), (128, 206, 166), (140, 186, 238), (190, 166, 232), (236, 232, 218)
RED = (176, 60, 44)
THEME = dict(ink=INK, soft=(208, 200, 180), line=(146, 128, 96), field=(2, 3, 8, 70), tabtext=(8, 9, 14),
             colours=dict(sand=SAND, ember=EMBER, echo=ECHO, verb=VERB, move=MOVE, pale=PALE), badge=["sand", "ember", "echo", "verb", "move"],
             wordmark=("semi", 37, 5), warm=INK,
             read=dict(sand=(244, 222, 180), ember=(255, 190, 146), echo=(180, 236, 204), verb=(188, 216, 255), move=(218, 202, 250), pale=INK),
             focus=(222, 194, 146), pointer=(250, 248, 238), back="ff0a0d19")
MATERIALS = dict(panel=(20, 26, 48), knob=(20, 20, 24), cap=(26, 26, 31), collar=(122, 126, 138), rim=(104, 92, 70),
                 wood=((10, 12, 22), (26, 31, 52), (52, 60, 90)), glass=(0.0016, 0.0018, 0.003))
BIPOLAR = set()
MENU = {"eq", "lfow", "lfos", "dsync"}


def key_colours(k, on):
    if k.get("red"):
        return (INK, (8, 9, 14)) if on else (RED, INK)
    c = THEME["colours"].get(k.get("c"), SAND)
    return (c, (8, 9, 14)) if on else ((8, 9, 14), c)


def tog(c):
    return dict(key=dict(c=c), c=c)


def stop():
    return dict(box=(900, 10, 1020, 56), text="STOP", red=True)


NAME_WINDOW = (58, 452, 490, 524)
HEAD = (44, 64, 504, 434)
PAGES = [
    dict(id="GROAN", key=0, tab=0, sub="a key starts it, stop ends it", x=512, w=236, cols=[
        ("EQUATION", "sand", [("a0", "A0"), ("a1", "A1"), ("a2", "A2"), ("rate", "RATE")]),
        ("FILTER", "ember", [("cut", "CUT"), ("rez", "REZ"), ("mod", "MOD"), ("lfor", "LFO", dict(c="move"))]),
        ("PLAY", "pale", [("eq", "PICK", dict(c="sand", size=24)), ("dmix", "ECHO", dict(c="echo")), ("rlev", "REVERB", dict(c="verb")),
                          ("frz", "FREEZE", tog("verb"))])],
        frames=[(HEAD, "THE STONE", "sand"), ((44, 440, 504, 620), "NOW PLAYING", "sand")], glasses=[(58, 478, 490, 536)],
        keys=dict(eqdn=dict(box=(58, 558, 190, 610), text="< BACK"), equp=dict(box=(200, 558, 332, 610), text="NEXT >"),
                  stop=dict(box=(350, 558, 490, 610), text="STOP", red=True))),
    dict(id="SPACE", key=1, tab=0, sub="echo into a room that can freeze", cols=[
        ("DELAY", "echo", [("dtime", "TIME"), ("dsync", "SYNC"), ("dfbk", "FEEDBACK"), ("dmix", "MIX")]),
        ("ECHO DIRT", "echo", [("rvs", "REVERSE"), ("grit", "GRIT"), ("lfot", "LFO-TIME", dict(c="move"))]),
        ("REVERB", "verb", [("rdec", "DECAY"), ("rlev", "LEVEL"), ("frz", "FREEZE", tog("verb"))]),
        ("OUTPUT", "pale", [("vol", "LEVEL"), ("osc", "OSC"), ("noise", "NOISE"), ("width", "WIDTH")])],
        keys=dict(stop=stop())),
    dict(id="MOVE", key=2, tab=0, sub="pads eq: notes 36-51 pick 1-16", cols=[
        ("LFO", "move", [("lfow", "WAVE"), ("lfor", "RATE"), ("lfos", "SYNC"), ("mod", "TO CUT", dict(c="ember"))]),
        ("WANDER", "move", [("wand", "WANDER"), ("wrate", "SPEED"), ("seed", "SEED"), ("slew", "A SLEW")]),
        ("PLAYING", "pale", [("hold", "HOLD", tog("pale")), ("ktrk", "KEYTRACK", tog("pale")), ("rstk", "RESTART", tog("pale")),
                             ("pads", "PADS EQ", tog("sand"))]),
        ("FEEL", "pale", [("vel", "VELOCITY"), ("whl", "WHEEL"), ("fin", "FADE IN"), ("fout", "FADE OUT")])],
        keys=dict(stop=stop())),
]
