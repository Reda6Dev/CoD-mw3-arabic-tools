# -*- coding: utf-8 -*-
r"""READ-ONLY. Collects every key listed in work\keep_english.txt with its English text, byte capacity and the current Arabic line.
Writes work\keep_report.txt (send it to Claude). Run from the tools folder:  python keep_extract.py"""
import os, sys
try: sys.stdout.reconfigure(encoding='utf-8')
except Exception: pass
HERE = os.path.dirname(os.path.abspath(__file__)); WORK = os.path.join(os.path.dirname(HERE), 'work')
def load(p):
    d = {}
    for line in open(p, encoding='utf-8-sig'):
        line = line.rstrip('\r\n')
        if '=' in line and not line.startswith('//'):
            k, v = line.split('=', 1); d[k.strip()] = v.strip()
    return d
def cap(s):
    s = s.replace('\\n', '\n').replace('\\r', '\r').replace('\\t', '\t')
    try: return len(s.encode('cp1252', 'replace'))
    except Exception: return len(s)
keys = []
for l in open(os.path.join(WORK, 'keep_english.txt'), encoding='utf-8-sig'):
    k = l.strip()
    if k and k not in keys: keys.append(k)
en = {}; ar = {}; where = {}
for f in sorted(os.listdir(os.path.join(WORK, 'english'))):
    if not f.endswith('.txt'): continue
    e = load(os.path.join(WORK, 'english', f)); p = os.path.join(WORK, 'arabic', f)
    a = load(p) if os.path.exists(p) else {}
    for k, v in e.items():
        if k in keys: en[k] = v; ar[k] = a.get(k, ''); where[k] = f
out = ['%d keys in keep_english.txt, %d found in work\\english' % (len(keys), len(en)), '']
for k in keys:
    if k in en: out.append('%s | %s | cap %d | EN: %s | AR now: %s' % (where[k], k, cap(en[k]), en[k], ar[k]))
    else: out.append('NOT FOUND | ' + k)
open(os.path.join(WORK, 'keep_report.txt'), 'w', encoding='utf-8').write('\n'.join(out) + '\n')
print('written work\\keep_report.txt  (', len(en), 'keys )')
