# -*- coding: utf-8 -*-
r"""Applies EXACT replacement lines from work\fixes.txt (KEY=arabic text) to work\arabic\*.txt.
Only the listed keys change. Safe checks: key must exist; all placeholders/newlines/colors must match the English line;
length (chars) must not exceed the English byte capacity. Rejected lines are listed and NOT applied.
A backup copy of every changed file goes to work\arabic_backup_fixes\. Usage (from tools):  python apply_fixes.py"""
import os, sys, re, shutil, collections
try: sys.stdout.reconfigure(encoding='utf-8')
except Exception: pass
HERE = os.path.dirname(os.path.abspath(__file__)); WORK = os.path.join(os.path.dirname(HERE), 'work')
TOK = re.compile(r'\[\{[^}\s]*\}\]|\^\d|%[-\d.]*[a-zA-Z]|&&\d|\\n|\\r|\\t')
BAD = set('`~|#$@<>*')
def unesc(s): return s.replace('\\n', '\n').replace('\\r', '\r').replace('\\t', '\t')
def cap(s):
    try: return len(unesc(s).encode('cp1252', 'replace'))
    except Exception: return len(s)
fx = {}
for l in open(os.path.join(WORK, 'fixes.txt'), encoding='utf-8-sig'):
    l = l.rstrip('\r\n')
    if '=' in l and not l.startswith('//') and l.strip(): k, v = l.split('=', 1); fx[k.strip()] = v.strip()
print(len(fx), 'fixes read')
files = [f for f in sorted(os.listdir(os.path.join(WORK, 'english'))) if f.endswith('.txt')]
eng = {}; home = {}
for f in files:
    for l in open(os.path.join(WORK, 'english', f), encoding='utf-8-sig'):
        l = l.rstrip('\r\n')
        if '=' in l:
            k, v = l.split('=', 1); k = k.strip()
            if k in fx and k not in eng: eng[k] = v.strip(); home[k] = f
ok = {}; rej = []
for k, v in fx.items():
    if k not in eng: rej.append((k, 'key not found in work\\english')); continue
    if collections.Counter(TOK.findall(eng[k])) != collections.Counter(TOK.findall(v)): rej.append((k, 'placeholder/newline/color mismatch')); continue
    if set(v) & BAD: rej.append((k, 'forbidden symbol')); continue
    if len(unesc(v)) > cap(eng[k]): rej.append((k, 'too long: %d > %d' % (len(unesc(v)), cap(eng[k])))); continue
    ok[k] = v
bak = os.path.join(WORK, 'arabic_backup_fixes'); done = 0; changed_files = set()
for f in files:
    mine = {k: v for k, v in ok.items() if home[k] == f}
    if not mine: continue
    p = os.path.join(WORK, 'arabic', f); raw = open(p, 'rb').read()
    bom = raw.startswith(b'\xef\xbb\xbf'); nl = '\r\n' if b'\r\n' in raw else '\n'
    lines = raw.decode('utf-8-sig').split('\n'); lines = [x.rstrip('\r') for x in lines]; n = 0
    for i, l in enumerate(lines):
        if '=' in l:
            k = l.split('=', 1)[0].strip()
            if k in mine: lines[i] = k + '=' + mine[k]; n += 1
    if n:
        os.makedirs(bak, exist_ok=True)
        if not os.path.exists(os.path.join(bak, f)): shutil.copy2(p, os.path.join(bak, f))
        open(p, 'wb').write((('﻿' if bom else '') + nl.join(lines)).encode('utf-8')); done += n; changed_files.add(f)
print('applied:', done, '| files changed:', sorted(changed_files))
print('rejected:', len(rej))
for k, why in rej: print('  ', k, '->', why)
