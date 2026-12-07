# -*- coding: utf-8 -*-
"""Arabic tool for Call of Duty: Modern Warfare 2 (single player). Texts are replaced IN PLACE (same byte length, padded
with a zero-width glyph), so nothing inside the fastfile moves and no pointer has to be fixed.

  python mw2.py extract            -> work/english/*.txt (reference) + work/arabic/*.txt (translate the part after '=')
  python mw2.py check              -> work/check_report.txt (too long / bad characters)
  python mw2.py fastcheck          -> same as check but cached (fast after the first run; 'fastcheck rebuild' refreshes the cache)
  python mw2.py build              -> work/output/zone/english/*.ff + work/output/main/localized_english_iw10.iwd
  python mw2.py install | restore  -> copy to the game (with .bak backups) / put the originals back
"""
import sys, os, re, json, zlib, struct, shutil, zipfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import shaper, fontlib
try: sys.stdout.reconfigure(encoding='utf-8')
except Exception: pass

HDR = 21                                   # 'IWffu100' + version + 9 bytes (flag + FILETIME), then one zlib stream
WORK = os.path.join(ROOT, 'work'); EN = os.path.join(WORK, 'english'); AR = os.path.join(WORK, 'arabic'); OUT = os.path.join(WORK, 'output')
IWD = 'localized_english_iw10.iwd'; FONT_FF = 'code_post_gfx.ff'; PAD = 160
PAT = re.compile(rb'\xff{8}([\x09\x0a\x0d\x20-\x7e\x80-\xfe]{1,3000})\x00([A-Z][A-Z0-9]*_[A-Z0-9_]{1,78})\x00')
SKIP = re.compile(r'^(mp_|dlc|alter|localized_|common_mp|ez_|iw4_credits)|_mp\.ff$|_load\.ff$|^code_(pre|post)_gfx_mp|^development|^patch_(mp|alter)|^t6_|^w2_|^weap_')
TOK = re.compile(r'\[\{[^}\s]*\}\]|\^\d|%[-\d.]*[a-zA-Z]|&&\d|\\n|\\r|\\t')

def game_dir():
    p = open(os.path.join(ROOT, 'game_path.txt'), encoding='utf-8-sig').read().strip().strip('"')
    if not os.path.isdir(os.path.join(p, 'zone', 'english')): sys.exit('game_path.txt: folder with zone\\english not found: ' + p)
    return p
def zone(): return os.path.join(game_dir(), 'zone', 'english')
def sp_files():
    return sorted((f for f in os.listdir(zone()) if f.endswith('.ff') and not SKIP.search(f)), key=lambda f: (f != 'common.ff', f))
def read_ff(path):
    if os.path.exists(path + '.bak'): path = path + '.bak'   # always read the ORIGINAL file
    d = open(path, 'rb').read(); assert d[:8] == b'IWffu100', 'not IWffu100: ' + path
    return d[:HDR], zlib.decompress(d[HDR:])
def dec(b):
    try: return b.decode('utf-8')
    except UnicodeDecodeError: return b.decode('cp1252', 'replace')
def entries(blob): return [(m.start(1), m.end(1), dec(m.group(2))) for m in PAT.finditer(blob)]
def esc(s): return s.replace('\r', '\\r').replace('\n', '\\n')

def load_txt(p):
    d = {}
    if not os.path.exists(p): return d
    for line in open(p, encoding='utf-8-sig'):
        line = line.rstrip('\r\n')
        if not line.strip() or line.startswith('//') or '=' not in line: continue
        k, v = line.split('=', 1); d[k.replace('\ufeff', '').strip()] = v.strip()
    return d

# ------------------------------------------------------------------ extract
def cmd_extract():
    os.makedirs(EN, exist_ok=True); os.makedirs(AR, exist_ok=True); seen = set(); total = 0
    for f in sp_files():
        try: _, blob = read_ff(os.path.join(zone(), f))
        except Exception as e: print('skip', f, e); continue
        rows = []
        for s, e, k in entries(blob):
            if k in seen: continue
            v = dec(blob[s:e])
            if not re.search('[A-Za-z]', v): continue          # numbers / symbols only: nothing to translate
            seen.add(k); rows.append((k, esc(v)))
        if not rows: continue
        body = '// %s  (translate the part after the first "=" ; keep ^1..^9 colours, \\n, %%s and [{...}] as they are)\n' % f + ''.join('%s=%s\n' % r for r in rows)
        open(os.path.join(EN, f[:-3] + '.txt'), 'w', encoding='utf-8').write(body)
        ap = os.path.join(AR, f[:-3] + '.txt')
        if not os.path.exists(ap): open(ap, 'w', encoding='utf-8').write(body)
        total += len(rows); print('%-30s %5d' % (f, len(rows)), flush=True)
    print('total unique texts:', total)

# ------------------------------------------------------------------ encoding
def wrap_cfg():
    w = {'': 38}
    try:
        for l in open(os.path.join(HERE, 'wrap.txt'), encoding='utf-8-sig'):
            l = l.split('#')[0].strip()
            if '=' in l: k, v = l.split('=', 1); w[k.strip()] = int(v)
            elif l: w[''] = int(l)
    except OSError: pass
    return w
def dlen(w):
    w = re.sub(r'\^\d', '', w); w = re.sub(r'\[\{[^}\s]*\}\]', 'xxxx', w); return len(re.sub(r'&&\d|%[-\d.]*[a-zA-Z]', 'xxx', w))
def wrap_text(text, n):
    out = []
    for seg in text.split('\\n'):
        if sum(dlen(w) + 1 for w in seg.split(' ')) - 1 <= n: out.append(seg); continue
        lines, cur, cl = [], '', 0
        for w in seg.split(' '):
            if cur and cl + 1 + dlen(w) > n: lines.append(cur); cur, cl = w, dlen(w)
            else: cur, cl = ((cur + ' ' + w) if cur else w), (cl + 1 + dlen(w) if cur else dlen(w))
        if cur: lines.append(cur)
        out.append('\\n'.join(lines))
    return '\\n'.join(out)

class Enc:
    def __init__(self, smap): self.smap = smap; self.free = set('`~|#$@<>=*'); self.wrap = wrap_cfg()
    def encode(self, key, text):
        """-> (bytes, bad chars)"""
        if shaper.ARABIC_RE.search(text):
            m = [p for p in self.wrap if p and key.startswith(p)]
            n = self.wrap[max(m, key=len)] if m else self.wrap['']
            text = wrap_text(text, n)
        vis = ''.join(chr(c) for c in shaper.visual(text)); inside = set(); bad = set(); out = bytearray()
        for m in TOK.finditer(vis): inside.update(range(m.start(), m.end()))
        for i, ch in enumerate(vis):
            cp = ord(ch)
            if i in inside and cp < 128: out.append(cp)
            elif str(cp) in self.smap: out.append(self.smap[str(cp)])
            elif cp < 128 and ch not in self.free: out.append(cp)
            else: out.append(63); bad.add(ch)
        return bytes(out).replace(b'\\n', b'\n').replace(b'\\r', b'\r').replace(b'\\t', b'\t'), bad

def font_setup(zone_dir):
    _, blob = read_ff(os.path.join(zone_dir, FONT_FF)); fonts = fontlib.find_fonts(blob)
    base, _ = fontlib.make_slotmap(fonts); caps = sorted((b, f) for f, b in base.items() if 65 <= b <= 90)
    smap = dict(base)
    for i, (b, f) in enumerate(caps): smap[f] = 128 + i
    assert 128 + len(caps) <= 151
    return blob, fonts, smap

def translations():
    en = {}; tr = {}
    for f in sorted(os.listdir(EN)) if os.path.isdir(EN) else []:
        en.update(load_txt(os.path.join(EN, f)))
    for f in sorted(os.listdir(AR)) if os.path.isdir(AR) else []:
        for k, v in load_txt(os.path.join(AR, f)).items():
            if k in en and v and v != en[k]: tr[k] = v
    return en, tr

def render(blob, tr, enc, report):
    """in-place replacement. returns new blob"""
    out = bytearray(blob); done = 0
    for s, e, k in entries(blob):
        if k not in tr: continue
        raw, bad = enc.encode(k, tr[k]); old = e - s
        if bad: report.append('BADCHAR %s: %s' % (k, ' '.join(sorted(bad))))
        if len(raw) > old: report.append('TOOLONG %s: %d > %d bytes (shorten by %d)  %s' % (k, len(raw), old, len(raw) - old, tr[k][:70])); continue
        out[s:e] = raw + bytes([PAD]) * (old - len(raw)); done += 1
    return bytes(out), done

def cmd_check():
    en, tr = translations(); zd = zone(); _, _, smap = font_setup(zd); enc = Enc(smap); rep = []; n = 0
    for f in sp_files():
        _, blob = read_ff(os.path.join(zd, f)); keys = {k for _, _, k in entries(blob) if k in tr}
        if keys: _, d = render(blob, {k: tr[k] for k in keys}, enc, rep); n += d
    open(os.path.join(WORK, 'check_report.txt'), 'w', encoding='utf-8').write('\n'.join(rep))
    print('translated texts that fit: %d | problems: %d (see work\\check_report.txt)' % (n, len(rep)))
    for r in rep[:15]: print(' ', r)

# ------------------------------------------------------------------ build
def cmd_build():
    en, tr = translations(); zd = zone(); fb, fonts, smap = font_setup(zd); enc = Enc(smap); rep = []
    od = os.path.join(OUT, 'zone', 'english'); os.makedirs(od, exist_ok=True); os.makedirs(os.path.join(OUT, 'main'), exist_ok=True)
    # --- font
    fx = fontlib.expand_fonts(fonts, fontlib.GROW_CODES + [PAD])
    for n in fx: fx[n]['recs'].sort(key=lambda r: (0 if 32 <= r[0] <= 127 else 1, r[0]))
    orig_p = os.path.join(HERE, 'mw2_gamefonts_pc.iwi'); orig = fontlib.read_iwi_alpha(orig_p); oh = orig.size[1]; H = oh * 2
    fontlib.FREED_ASCII[:] = list('`~|#$@<>=*')
    atlas, made, _ = fontlib.build_glyphs(fx, smap, W=512, H=H, orig=orig)
    for n in made: made[n] = [(PAD, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0) if r[0] == PAD else r for r in made[n]]      # zero-width padding glyph
    iwi = os.path.join(OUT, 'gamefonts_ar.iwi'); fontlib.write_iwi(atlas, iwi, orig_p)
    with zipfile.ZipFile(os.path.join(OUT, 'main', IWD), 'w', zipfile.ZIP_DEFLATED) as z: z.write(iwi, 'images/gamefonts_ar.iwi')
    os.remove(iwi); atlas.save(os.path.join(OUT, 'atlas_preview.png'))
    # --- fastfiles
    names = [f for f in sp_files() if f != FONT_FF] + [FONT_FF]
    if len(sys.argv) > 2 and sys.argv[2] == 'font': names = [FONT_FF]
    for f in names:
        hdr, blob = read_ff(os.path.join(zd, f)); keys = {k for _, _, k in entries(blob) if k in tr}
        if not keys and f != FONT_FF: continue
        nb, done = render(blob, {k: tr[k] for k in keys}, enc, rep)
        if f == FONT_FF:
            nb = fontlib.patch_stream(nb, fonts, made); nb = fontlib.rename_image(nb)
            nb = fontlib.patch_image_struct(nb, 512, H)
        assert len(nb) == len(blob)
        open(os.path.join(od, f), 'wb').write(hdr + zlib.compress(nb, 6)); print('built %-28s texts: %d%s' % (f, done, '  + font' if f == FONT_FF else ''), flush=True)
    open(os.path.join(WORK, 'check_report.txt'), 'w', encoding='utf-8').write('\n'.join(rep))
    print('problems (kept English): %d -> work\\check_report.txt\nNext: install' % len(rep))

# ------------------------------------------------------------------ install / restore
def cmd_install():
    od = os.path.join(OUT, 'zone', 'english')
    if not os.path.isdir(od): sys.exit('run build first')
    zd = zone(); md = os.path.join(game_dir(), 'main')
    for f in os.listdir(od):
        dst = os.path.join(zd, f)
        if not os.path.exists(dst + '.bak'): shutil.copy2(dst, dst + '.bak')
        shutil.copy2(os.path.join(od, f), dst); print('installed', f)
    dst = os.path.join(md, IWD)
    if os.path.exists(dst):
        if not os.path.exists(dst + '.bak'): shutil.copy2(dst, dst + '.bak')
    shutil.copy2(os.path.join(OUT, 'main', IWD), dst); print('installed', IWD)
def cmd_restore():
    zd = zone()
    for f in os.listdir(zd):
        if f.endswith('.ff.bak'): shutil.copy2(os.path.join(zd, f), os.path.join(zd, f[:-4])); print('restored', f[:-4])
    p = os.path.join(game_dir(), 'main', IWD)
    backup = p + '.bak'
    if os.path.exists(backup): shutil.copy2(backup, p); os.remove(backup); print('restored', IWD)
    elif os.path.exists(p): os.remove(p); print('removed', IWD)

def cmd_fastcheck():
    """Same checks as 'check' but reads a cache instead of decompressing every .ff each time.
    First run (or 'fastcheck rebuild') builds work/limits_cache.json (slow, one time). Later runs take seconds."""
    cp = os.path.join(WORK, 'limits_cache.json')
    if (len(sys.argv) > 2 and sys.argv[2] == 'rebuild') or not os.path.exists(cp):
        zd = zone(); _, _, smap = font_setup(zd); lim = {}; fl = sp_files()
        print('building cache (one time, slow)...', flush=True)
        for i, f in enumerate(fl, 1):
            _, blob = read_ff(os.path.join(zd, f))
            for s, e, k in entries(blob): lim[k] = min(lim.get(k, 1 << 30), e - s)
            print('  [%d/%d] %s' % (i, len(fl), f), flush=True)
        json.dump({'smap': smap, 'limits': lim}, open(cp, 'w', encoding='utf-8'))
    c = json.load(open(cp, encoding='utf-8')); smap, lim = c['smap'], c['limits']
    en, tr = translations(); enc = Enc(smap); rep = []; n = 0
    for k, v in tr.items():
        if k not in lim: continue
        raw, bad = enc.encode(k, v); old = lim[k]
        if bad: rep.append('BADCHAR %s: %s' % (k, ' '.join(sorted(bad))))
        if len(raw) > old: rep.append('TOOLONG %s: %d > %d bytes (shorten by %d)  %s' % (k, len(raw), old, len(raw) - old, v[:70])); continue
        n += 1
    open(os.path.join(WORK, 'check_report.txt'), 'w', encoding='utf-8').write('\n'.join(rep))
    print('translated texts that fit: %d | problems: %d (see work\\check_report.txt)' % (n, len(rep)))

if __name__ == '__main__':
    cmds = {'extract': cmd_extract, 'check': cmd_check, 'fastcheck': cmd_fastcheck, 'build': cmd_build, 'install': cmd_install, 'restore': cmd_restore}
    if len(sys.argv) < 2 or sys.argv[1] not in cmds: sys.exit(__doc__)
    cmds[sys.argv[1]]()
