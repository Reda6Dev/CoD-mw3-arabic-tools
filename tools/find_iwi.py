# -*- coding: utf-8 -*-
"""Finds images/gamefonts_pc.iwi inside the game's main\*.iwd files and saves it next to this script as mw2_gamefonts_pc.iwi
(the name mw2.py expects). Read-only on the game. Run:  python find_iwi.py"""
import os, sys, zipfile, struct
try: sys.stdout.reconfigure(encoding='utf-8')
except Exception: pass
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
game = open(os.path.join(ROOT, 'game_path.txt'), encoding='utf-8-sig').read().strip().strip('"')
main = os.path.join(game, 'main'); hits = []
if not os.path.isdir(main): sys.exit('main folder not found: ' + main)
for f in sorted(os.listdir(main)):
    if not f.lower().endswith('.iwd'): continue
    try:
        with zipfile.ZipFile(os.path.join(main, f)) as z:
            for n in z.namelist():
                if n.lower().replace('\\', '/') == 'images/gamefonts_pc.iwi': hits.append((f, n, z.getinfo(n).file_size))
    except Exception as e: print('cannot open', f, e)
print('found in:', hits)
if not hits: sys.exit('gamefonts_pc.iwi not found in any iwd')
f, n, sz = hits[-1]
with zipfile.ZipFile(os.path.join(main, f)) as z: data = z.read(n)
print('using', f, '| size', len(data), '| header', data[:16].hex(), '| version', data[3], '| format', data[8] if len(data) > 8 else None,
      '| W,H', struct.unpack('<HH', data[10:14]))
out = os.path.join(HERE, 'mw2_gamefonts_pc.iwi')
if os.path.exists(out) and open(out, 'rb').read() != data:
    os.replace(out, out + '.old'); print('old file kept as mw2_gamefonts_pc.iwi.old')
open(out, 'wb').write(data); print('saved ->', out)
