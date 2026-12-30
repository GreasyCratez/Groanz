"""Rebuild everything: parameters, art, skin, both ARM libraries, host simulator, previews.
python tools/build_all.py [--bake]   (--bake renders the plates again with Blender; levels: tools/level.py)"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SDK = ROOT.parents[1]
TMP = ROOT / 'build' / 'tmp'
TMP.mkdir(parents=True, exist_ok=True)
env = dict(os.environ, PYTHONUTF8='1', PYTHONDONTWRITEBYTECODE='1', TMP=str(TMP), TEMP=str(TMP),
           ZIG_GLOBAL_CACHE_DIR='F:/zigcache', ZIG_LOCAL_CACHE_DIR=str(TMP / 'zc'))
BLENDER = 'C:/Program Files/Blender Foundation/Blender 5.1/blender.exe'


def run(*args):
    subprocess.run([str(a) for a in args], cwd=SDK, check=True, env=env)


def py(*args):
    run(sys.executable, '-B', *args)


py(ROOT / 'tools' / 'spec.py')
py(ROOT / 'tools' / 'build_panel.py', *([] if '--bake' in sys.argv or not (ROOT / 'tools' / 'Groanz' / 'chassis' / 'plate_groan.png').exists() else ['--no-bake']))
py('tools/build.py', ROOT)
dll, = (ROOT / 'build' / 'native').glob('*.dll')
run(SDK / '.sdk-tools' / 'host_sim.exe', dll, 'test', '--seconds', '3', '--wav', ROOT / 'build' / 'test.wav')
py('tools/preview_ui.py', ROOT)
