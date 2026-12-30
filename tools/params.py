"""Writes tools/Groanz/params.json and ids.json for the panel kit, from spec.py."""
import json
from pathlib import Path
import spec

HERE = Path(__file__).resolve().parent / 'Groanz'


def shown(pid, p):
    v = p['default']
    if p['choices']:
        return p['choices'][int(v)]
    special = {'rate': '8.0 kHz', 'cut': '1.5 kHz', 'lfor': '0.37 Hz', 'wrate': '0.10 Hz', 'dtime': '309 ms',
               'rdec': '3.02 s', 'fin': '33 ms', 'fout': '105 ms', 'slew': '0 ms'}
    if pid in special:
        return special[pid]
    return ('%g %s' % (v, p['unit'])).strip()


def write():
    out = []
    for i, (pid, p) in enumerate(spec.params.items()):
        out.append(dict(index=i, name=p['name'], display=shown(pid, p), default=(p['default'] - p['lo']) / (p['hi'] - p['lo']),
                        kind=p['kind'], choices=p['choices']))
    (HERE / 'params.json').write_text(json.dumps(dict(params=out), indent=1) + '\n', newline='\n')
    (HERE / 'ids.json').write_text(json.dumps(spec.IDS) + '\n', newline='\n')


if __name__ == '__main__':
    write()
