# -*- coding: utf-8 -*-
"""diag.py - READ-ONLY report for the MW2 Arabic project. Writes work/diag_report.txt (send that file to Claude).
It never changes the game, the translation files or the output. Usage:  python diag.py        (all sections)
                                                                         python diag.py nofonts (skip the slow font scan)"""
import sys, os, re, random, struct, zlib, time, collections
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
WORK = os.path.join(ROOT, 'work'); EN = os.path.join(WORK, 'english'); AR = os.path.join(WORK, 'arabic')
REP = os.path.join(WORK, 'diag_report.txt')
try: sys.stdout.reconfigure(encoding='utf-8')
except Exception: pass
TOK = re.compile(r'\[\{[^}\s]*\}\]|\^\d|%[-\d.]*[a-zA-Z]|&&\d|\\n|\\r|\\t')
LAT = re.compile(r'[A-Za-z]{2,}')
ARB = re.compile(r'[؀-ۿ]')
BAD = set('`~|#$@<>*')
GLOSS = {'Soap': 'سوب', 'Price': 'برايس', 'Ghost': 'غوست', 'Shepherd': 'شيبرد', 'Makarov': 'ماكاروف', 'Roach': 'روتش',
         'Nikolai': 'نيقولاي', 'MacTavish': 'ماكتافيش', 'Foley': 'فولي', 'Ramirez': 'راميريز', 'Rojas': 'روخاس', 'Worm': 'ورم'}
out = []
def P(*a):
    s = ' '.join(str(x) for x in a); out.append(s)
def H(t): P(''); P('=' * 70); P(t); P('=' * 70)
def flush():
    os.makedirs(WORK, exist_ok=True)
    open(REP, 'w', encoding='utf-8').write('\n'.join(out) + '\n')

def load(p):
    d = {}
    if not os.path.exists(p): return d
    for line in open(p, encoding='utf-8-sig'):
        line = line.rstrip('\r\n')
        if not line.strip() or line.startswith('//') or '=' not in line: continue
        k, v = line.split('=', 1); d[k.replace('﻿', '').strip()] = v.strip()
    return d
def unesc(s): return s.replace('\\n', '\n').replace('\\r', '\r').replace('\\t', '\t')
def cap(en):
    try: return len(unesc(en).encode('cp1252', 'replace'))
    except Exception: return len(en)
def prefix(k): return k.split('_')[0] + '_'

# ---------------------------------------------------------------- load all
files = sorted(f for f in os.listdir(EN) if f.endswith('.txt')) if os.path.isdir(EN) else []
rows = []   # (file, key, en, ar)
for f in files:
    e = load(os.path.join(EN, f)); a = load(os.path.join(AR, f))
    for k, v in e.items(): rows.append((f, k, v, a.get(k)))
P('MW2 diag report - %s' % time.strftime('%Y-%m-%d %H:%M'))
P('english files: %d | keys: %d | arabic files: %d' % (len(files), len(rows), len([f for f in os.listdir(AR) if f.endswith('.txt')]) if os.path.isdir(AR) else 0))

# ---------------------------------------------------------------- A. counts
H('A. translated vs English, by file and by key prefix')
missing = [r for r in rows if r[3] is None]
P('keys missing from arabic files:', len(missing))
for r in missing[:15]: P('   missing', r[0], r[1])
same = lambda r: r[3] is not None and r[3] == r[2]
byf = collections.OrderedDict(); byp = collections.defaultdict(lambda: [0, 0])
for r in rows:
    t = byf.setdefault(r[0], [0, 0]); t[0] += 1; t[1] += (r[3] is not None and r[3] != r[2])
    q = byp[prefix(r[1])]; q[0] += 1; q[1] += (r[3] is not None and r[3] != r[2])
P('%-28s %7s %10s' % ('file', 'keys', 'translated'))
for f, (n, t) in byf.items(): P('%-28s %7d %10d' % (f, n, t))
P(''); P('%-16s %7s %10s %6s' % ('prefix', 'keys', 'translated', 'pct'))
for p, (n, t) in sorted(byp.items(), key=lambda x: -x[1][0])[:45]: P('%-16s %7d %10d %5d%%' % (p, n, t, 100 * t // max(n, 1)))
tot = sum(v[1] for v in byf.values()); P('TOTAL translated (differs from English):', tot, 'of', len(rows))

# ---------------------------------------------------------------- B. dialogue
H('B. subtitle lines (SUBTITLE_ / VIDSUBTITLES_): classification + random samples')
sub = [r for r in rows if r[1].startswith(('SUBTITLE_', 'VIDSUBTITLES_')) and r[3] is not None]
cls = collections.defaultdict(list)
for r in sub:
    a = r[3]; body = re.sub(r'\^\d', '', a)
    if a == r[2]: c = 'unchanged(English)'
    elif not ARB.search(body): c = 'no_arabic_but_changed'
    else:
        n = len(LAT.findall(re.sub(r'\[\{[^}]*\}\]|%[-\d.]*[a-z]|&&\d', '', body)))
        c = 'arabic_only' if n == 0 else ('arabic+1-2_latin' if n <= 2 else 'MIXED(3+ latin words)')
    cls[c].append(r)
for c, l in sorted(cls.items()): P('%-26s %5d' % (c, len(l)))
P('(of %d subtitle keys)' % len(sub))
for c in ('MIXED(3+ latin words)', 'arabic+1-2_latin', 'no_arabic_but_changed'):
    P(''); P('-- examples: ' + c)
    for r in cls.get(c, [])[:12]: P('  ' + r[1]); P('    EN: ' + r[2][:140]); P('    AR: ' + r[3][:140])
P(''); P('-- 30 random arabic_only pairs (seed 7)')
random.seed(7); pool = cls.get('arabic_only', [])
for r in random.sample(pool, min(30, len(pool))): P('  ' + r[1]); P('    EN: ' + r[2][:160]); P('    AR: ' + r[3][:160])
P(''); P('-- long arabic subtitle lines (> 160 chars)')
for r in [r for r in sub if r[3] != r[2] and len(r[3]) > 160][:15]: P('  ', r[1], len(r[3]), 'cap', cap(r[2]))

# ---------------------------------------------------------------- C. names
H('C. speaker-name consistency (English name present in the line -> is the Arabic form used?)')
for en_name, ar_name in GLOSS.items():
    have = [r for r in sub if en_name in r[2] and r[3] != r[2]]
    ok = [r for r in have if ar_name in r[3]]; lat = [r for r in have if en_name in r[3]]
    P('%-10s lines:%4d | uses "%s":%4d | still Latin "%s":%4d' % (en_name, len(have), ar_name, len(ok), en_name, len(lat)))
    for r in [r for r in have if r not in ok and r not in lat][:2]: P('     other form? ' + r[1] + ' | ' + r[3][:80])

# ---------------------------------------------------------------- D. tokens
H('D. token mismatches (\\n \\r \\t &&N %s [{..}]) and forbidden symbols, Arabic vs English')
mm = []; bad = []; toolong = []
for r in rows:
    if r[3] is None or r[3] == r[2]: continue
    te = collections.Counter(TOK.findall(r[2])); ta = collections.Counter(TOK.findall(r[3]))
    te2 = {k: v for k, v in te.items() if not k.startswith('^')}; ta2 = {k: v for k, v in ta.items() if not k.startswith('^')}
    if te2 != ta2: mm.append((r, te2, ta2))
    s = set(r[3]) & BAD
    if s: bad.append((r, ''.join(sorted(s))))
    if len(unesc(r[3])) > cap(r[2]) + 4: toolong.append(r)
P('lines with different placeholder/newline counts (colors ^N ignored here):', len(mm))
for r, a, b in mm[:40]: P('  %s | EN %s | AR %s' % (r[1], dict(a), dict(b)))
P('lines with forbidden symbols ` ~ | # $ @ < > *:', len(bad))
for r, s in bad[:25]: P('  %s [%s] %s' % (r[1], s, r[3][:80]))
P('rough length check (chars > english bytes + 4; exact check is mw2.py check):', len(toolong))
for r in toolong[:15]: P('  %s ar=%d cap=%d' % (r[1], len(unesc(r[3])), cap(r[2])))

# ---------------------------------------------------------------- E. still English
H('E. lines still identical to English (excluding obvious technical ones)')
tech = re.compile(r'^(CREDIT_|AC130_HUD_|DSM|BTR80|CAMERA)')
rem = [r for r in rows if same(r) and re.search('[A-Za-z]{3,}', TOK.sub('', r[2])) and not tech.match(r[1])]
P('count:', len(rem))
rp = collections.Counter(prefix(r[1]) for r in rem)
P('by prefix:', ', '.join('%s %d' % x for x in rp.most_common(25)))
for r in rem[:70]: P('  %s [%s] %s' % (r[1], r[0], r[2][:90]))

# ---------------------------------------------------------------- F. menu + weapons
H('F. keys seen in the screenshots: menus, weapons, hints (key | capacity | EN | AR)')
watch = re.compile(r'STATS|NEW_GAME|NEWGAME|CREDITS|BADGE|ACHIEV|INTEL|MISSION_SELECT|OPTIONS|RESUME|M240|FRAGGRENADE|FRAG_GREN|OUT_OF_AMMO|NO_AMMO|SWAP|PICKUP|FOLLOW', re.I)
w = [r for r in rows if watch.search(r[1])]
P('matches:', len(w))
for r in w[:80]: P('  %s | cap %d | EN: %s | AR: %s' % (r[1], cap(r[2]), r[2][:50], (r[3] or '-')[:50]))
P(''); P('-- all WEAPON_ keys: total / translated / identical')
wk = [r for r in rows if r[1].startswith('WEAPON_')]
P(len(wk), sum(1 for r in wk if r[3] is not None and r[3] != r[2]), sum(1 for r in wk if same(r)))
for r in wk[:40]: P('  %s | cap %d | EN: %s | AR: %s' % (r[1], cap(r[2]), r[2][:40], (r[3] or '-')[:40]))
P(''); P('-- all MENU_ keys with capacity <= 22 bytes (the short ones that get squeezed)')
mk = [r for r in rows if r[1].startswith('MENU_') and cap(r[2]) <= 22]
P(len(mk))
for r in mk[:140]: P('  %s | cap %d | EN: %s | AR: %s' % (r[1], cap(r[2]), r[2], r[3] or '-'))

flush()
print('sections A-F written to', REP)
if 'nofonts' in sys.argv: P('(font scan skipped)'); flush(); sys.exit(0)

# ---------------------------------------------------------------- G. fonts
H('G. font assets inside the fastfiles (why some big texts are garbled)')
try:
    sys.path.insert(0, HERE); import mw2
    zdir = mw2.zone(); gdir = mw2.game_dir()
except Exception as e:
    P('cannot load mw2/game path:', repr(e)); flush(); print('font scan failed:', e); sys.exit(0)
ALL = ['consoleFont', 'bigFont', 'smallFont', 'boldFont', 'normalFont', 'extraBigFont', 'objectiveFont']
names = [f for f in sorted(os.listdir(zdir)) if f.endswith('.ff') and not re.search(r'_mp\.ff$|^(mp_|dlc|alter|localized_|common_mp|development|t6_|w2_|weap_)|_load\.ff$', f)]
names.sort(key=lambda f: (f != 'code_post_gfx.ff', f))
P('install state: code_post_gfx.ff.bak exists:', os.path.exists(os.path.join(zdir, 'code_post_gfx.ff.bak')),
  '| iwd exists:', os.path.exists(os.path.join(gdir, 'main', 'localized_english_iw08.iwd')))
FN = re.compile(rb'fonts/([A-Za-z0-9_]+)\x00'); fontnames = collections.defaultdict(set); other = collections.Counter()
for f in names:
    t0 = time.time(); print('scanning', f, '...', flush=True)
    try: _, blob = mw2.read_ff(os.path.join(zdir, f))
    except Exception as e: P('%s: cannot read (%r)' % (f, e)); continue
    found = []
    for m in FN.finditer(blob):
        o = m.start()
        try: pix, cnt = struct.unpack_from('<II', blob, o - 20)
        except Exception: pix = cnt = -1
        found.append((m.group(1).decode(), pix, cnt)); fontnames[m.group(1).decode()].add(f)
    ng = blob.count(b'gamefonts_pc'); na = blob.count(b'gamefonts_ar')
    P('%-26s %6.1fs size %dMB | fonts/ strings: %d | gamefonts_pc x%d, gamefonts_ar x%d' % (f, time.time() - t0, len(blob) >> 20, len(found), ng, na))
    for n, pix, cnt in found:
        if (n not in ALL) or f == 'code_post_gfx.ff': P('     fonts/%s pixelHeight=%s glyphs=%s %s' % (n, pix, cnt, '' if n in ALL else '<-- NOT patched by the tool'))
    for m in re.finditer(rb'[A-Za-z0-9_/]{0,24}[Ff]ont[A-Za-z0-9_]{0,24}', blob):
        s = m.group(0).decode('latin1')
        if not s.startswith('fonts/'): other[s] += 1
    flush()
P(''); P('-- all distinct font names found, with the ffs that hold them')
for n, s in sorted(fontnames.items()): P('  fonts/%-18s %s %s' % (n, 'patched' if n in ALL else 'NOT PATCHED', ','.join(sorted(s))[:80]))
P(''); P('-- other strings containing "font" (materials etc.), top 40')
for s, c in other.most_common(40): P('  %-50s %d' % (s, c))
try:
    d = open(os.path.join(zdir, 'code_post_gfx.ff'), 'rb').read(); b = zlib.decompress(d[21:])
    P(''); P('installed code_post_gfx.ff: gamefonts_pc x%d, gamefonts_ar x%d, size %d' % (b.count(b'gamefonts_pc'), b.count(b'gamefonts_ar'), len(b)))
except Exception as e: P('installed font ff read failed', repr(e))
flush(); print('done ->', REP)
