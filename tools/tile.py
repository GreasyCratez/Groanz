"""The Sounds tile and Track Edit icon: the stone head with lit eyes on the navy board, the name on a black band."""
import sys
from pathlib import Path
from PIL import Image, ImageDraw
TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
sys.path.insert(0, str(ROOT.parents[1] / 'tools'))
sys.path.insert(0, str(TOOLS / 'Groanz'))
sys.path.insert(0, str(TOOLS / 'kit'))
import art_head as art  # noqa: E402
import font5x7 as F  # noqa: E402
from art import glow  # noqa: E402  (tools/Groanz/art.py)
from skin_art import track_edit_icon  # noqa: E402

INK, BOX, SAND = (232, 228, 214), (5, 6, 10), art.SAND

# ---- Sounds tile and Track Edit icon: the stone head with lit eyes on the navy board, the name on a black band ----
folder = ROOT / 'browser_images'
folder.mkdir(exist_ok=True)
NAVY = (17, 22, 40)
head = art.halftone(art.stone_head(), SAND, 4.2)
big = Image.new('RGBA', (240, 296), NAVY + (255,))
big.alpha_composite(head)
eyes = glow(240, 296, [(91, 96, 19, 13), (149, 96, 19, 13)], (232, 80, 24), (255, 220, 140), 1)
big.alpha_composite(eyes)
tile = Image.new('RGBA', (540, 220), NAVY + (255,))
screen = art.halftone(Image.linear_gradient('L').rotate(90).resize((540, 220)).point(lambda v: v // 3), SAND, 7.0)
tile.alpha_composite(screen)
tile.alpha_composite(big.crop((36, 20, 204, 240)).resize((168, 220), Image.LANCZOS), (8, 0))
d = ImageDraw.Draw(tile)
d.rectangle((168, 64, 540, 156), fill=BOX)
F.draw(d, 355, 110, 'GROANZ', 10, INK)
d.rectangle((0, 0, 539, 219), outline=SAND, width=5)
tile.resize((270, 110), Image.LANCZOS).convert('RGB').save(folder / 'soundsmode.png')
icon = big.crop((40, 40, 200, 200)).resize((220, 220), Image.LANCZOS).convert('RGB')
_, info = track_edit_icon(icon, folder / 'trackedit.png')
print('tile and icon', info)
