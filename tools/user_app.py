# -*- coding: utf-8 -*-
"""End-user launcher for Call of Duty: Modern Warfare 3 Arabic translation.
Prompts for / remembers the game folder (containing zone and main), extracts gamefonts_pc.iwi
via tools/find_iwi.py, builds translated .ff files and Arabic font in parallel (ProcessPoolExecutor)
without a separate extract pass, and installs with .bak backups. Also supports restore and --help."""
import sys
import os
import re
import time
import zlib
import zipfile
import shutil
import tempfile
import subprocess
import contextlib
import runpy
import importlib.util
import warnings
import threading
import traceback
import multiprocessing
import concurrent.futures

if getattr(sys, 'frozen', False):
    BUNDLE_DIR = sys._MEIPASS
    APP_DIR = os.path.dirname(os.path.abspath(sys.executable))
else:
    BUNDLE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    APP_DIR = None

CFG = {
    'app_id': 'MW3_Arabic',
    'game_name': 'Call of Duty: Modern Warfare 3',
    'title': 'Call of Duty: Modern Warfare 3 Arabic - REDADEV',
    'header': 'تعريب Modern Warfare 3',
    'subtitle': 'ترجمة طور القصة (اللعب المنفرد)',
    'browse_title': 'Select the Call of Duty: Modern Warfare 3 folder (contains zone and main)',
    'iwd_name': 'localized_english_iw10.iwd',
    'reg_keys': (
        r'SOFTWARE\WOW6432Node\Activision\Call of Duty Modern Warfare 3',
        r'SOFTWARE\Activision\Call of Duty Modern Warfare 3',
        r'SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\Steam App 42680',
        r'SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\Steam App 42680',
    ),
}

TOOL_FILES = (
    'mw2.py',
    'fontlib.py',
    'shaper.py',
    'find_iwi.py',
    'wrap.txt',
    'font_scale.txt',
    'font_weight.txt',
)

_LOG_LOCK = threading.Lock()
_WORKER_CACHE = {}
_FF8 = b'\xff' * 8
_AR_RE = re.compile('[\u0600-\u06FF]')
_AZ_RE = re.compile('[A-Za-z]')


def _log_candidates():
    out = []
    if APP_DIR:
        out.append(os.path.join(APP_DIR, 'log.txt'))
    local = os.environ.get('LOCALAPPDATA') or os.path.expanduser('~')
    out.append(os.path.join(local, CFG['app_id'], 'log.txt'))
    return out


def write_log(line):
    ts = time.strftime('%H:%M:%S')
    msg = f'[{ts}] {line}\n'
    with _LOG_LOCK:
        for lp in _log_candidates():
            try:
                os.makedirs(os.path.dirname(lp), exist_ok=True)
                with open(lp, 'a', encoding='utf-8') as f:
                    f.write(msg)
                return lp
            except OSError:
                continue
    return None


def _ensure_console_io():
    if sys.stdout is None or sys.stderr is None:
        try:
            import ctypes
            if ctypes.windll.kernel32.AttachConsole(-1):
                if sys.stdout is None:
                    sys.stdout = open('CONOUT$', 'w', encoding='utf-8', errors='replace')
                if sys.stderr is None:
                    sys.stderr = open('CONOUT$', 'w', encoding='utf-8', errors='replace')
                if sys.stdin is None:
                    sys.stdin = open('CONIN$', 'r', encoding='utf-8', errors='replace')
        except Exception:
            pass
    for s in (sys.stdout, sys.stderr):
        try:
            if s is not None and hasattr(s, 'reconfigure'):
                s.reconfigure(encoding='utf-8', errors='replace')
        except Exception:
            pass


def is_game(p):
    return bool(p) and os.path.isdir(os.path.join(p, 'zone', 'english')) and os.path.isdir(os.path.join(p, 'main'))


def _config_candidates():
    out = []
    if APP_DIR:
        out.append(os.path.join(APP_DIR, 'game_path.txt'))
    local = os.environ.get('LOCALAPPDATA') or os.path.expanduser('~')
    out.append(os.path.join(local, CFG['app_id'], 'game_path.txt'))
    return out


def load_saved_game_path():
    for cp in _config_candidates():
        try:
            if os.path.isfile(cp):
                p = open(cp, encoding='utf-8-sig').read().strip().strip('"')
                if is_game(p):
                    return os.path.normpath(p)
        except OSError:
            pass
    return None


def save_game_path(p):
    p = os.path.normpath(p)
    for cp in _config_candidates():
        try:
            os.makedirs(os.path.dirname(cp), exist_ok=True)
            with open(cp, 'w', encoding='utf-8') as f:
                f.write(p + '\n')
            return cp
        except OSError:
            continue
    return None


def find_games():
    """Search common drives, Steam libraries, and Windows Registry for the game folder."""
    roots = []
    if os.name == 'nt':
        for d in 'CDEFGHIJKLMNOPQRSTUVWXYZ':
            if not os.path.exists(d + ':\\'):
                continue
            for sub in (
                '',
                'Games',
                'Program Files (x86)',
                'Program Files',
                'Steam\\steamapps\\common',
                'SteamLibrary\\steamapps\\common',
                'Program Files (x86)\\Steam\\steamapps\\common',
                'Games\\Steam\\steamapps\\common',
                'Activision',
                'Program Files (x86)\\Activision',
                'Program Files\\Activision',
            ):
                roots.append('%s:\\%s' % (d, sub))
        try:
            import winreg
            for key in CFG['reg_keys']:
                for val_name in ('InstallPath', 'InstallLocation'):
                    try:
                        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as k:
                            roots.append(winreg.QueryValueEx(k, val_name)[0])
                    except OSError:
                        pass
        except ImportError:
            pass

    found = []
    for r in roots:
        if is_game(r) and r not in found:
            found.append(r)
        try:
            names = os.listdir(r)
        except OSError:
            continue
        for n in names:
            low = n.lower()
            if ('modern warfare 3' in low or 'mw3' in low) and 'mw2' not in low:
                p = os.path.join(r, n)
                if is_game(p) and p not in found:
                    found.append(p)
    return found


def browse():
    ps = (
        "Add-Type -AssemblyName System.Windows.Forms; "
        "$f=New-Object System.Windows.Forms.FolderBrowserDialog; "
        "$f.Description='" + CFG['browse_title'].replace("'", "''") + "'; "
        "if($f.ShowDialog() -eq 'OK'){$f.SelectedPath}"
    )
    try:
        return subprocess.run(['powershell', '-NoProfile', '-Command', ps], capture_output=True, text=True).stdout.strip()
    except Exception:
        return ''


def ask_game(arg=None):
    if is_game(arg):
        p = os.path.normpath(arg)
        save_game_path(p)
        return p
    saved = load_saved_game_path()
    if saved:
        print('Saved game folder: ' + saved)
        if input('Use this folder? [Y/n] ').strip().lower() in ('', 'y', 'yes'):
            return saved
    games = find_games()
    if len(games) == 1:
        print('Found the game: ' + games[0])
        if input('Use it? [Y/n] ').strip().lower() in ('', 'y', 'yes'):
            save_game_path(games[0])
            return games[0]
    elif len(games) > 1:
        for i, g in enumerate(games, 1):
            print('  %d) %s' % (i, g))
        c = input('Choose a number (or press Enter to browse): ').strip()
        if c.isdigit() and 1 <= int(c) <= len(games):
            p = games[int(c) - 1]
            save_game_path(p)
            return p
    while True:
        print('Select the %s folder (must contain zone and main)...' % CFG['game_name'])
        p = browse() or input('Or type/paste the folder path here: ').strip().strip('"')
        if is_game(p):
            p = os.path.normpath(p)
            save_game_path(p)
            return p
        print('That is not a valid game folder (zone\\english and main are required). Try again.')


@contextlib.contextmanager
def stage_workdir(game_dir):
    """Create an isolated temporary workspace containing only bundled code, DejaVu fonts, and work/arabic."""
    src_tools = os.path.join(BUNDLE_DIR, 'tools')
    src_ar = os.path.join(BUNDLE_DIR, 'work', 'arabic')
    with tempfile.TemporaryDirectory(prefix=CFG['app_id'] + '_') as tmp:
        dst_tools = os.path.join(tmp, 'tools')
        dst_ar = os.path.join(tmp, 'work', 'arabic')
        os.makedirs(dst_tools, exist_ok=True)
        os.makedirs(dst_ar, exist_ok=True)

        for fname in TOOL_FILES:
            sp = os.path.join(src_tools, fname)
            if os.path.isfile(sp):
                shutil.copy2(sp, os.path.join(dst_tools, fname))

        src_fonts = os.path.join(src_tools, 'fonts')
        if os.path.isdir(src_fonts):
            shutil.copytree(src_fonts, os.path.join(dst_tools, 'fonts'))

        if os.path.isdir(src_ar):
            for fname in os.listdir(src_ar):
                if fname.lower().endswith('.txt'):
                    shutil.copy2(os.path.join(src_ar, fname), os.path.join(dst_ar, fname))

        with open(os.path.join(tmp, 'game_path.txt'), 'w', encoding='utf-8') as f:
            f.write(os.path.normpath(game_dir) + '\n')

        yield tmp


def _load_mw2(tools_dir):
    for mod in ('mw2', 'fontlib', 'shaper'):
        sys.modules.pop(mod, None)
    spec = importlib.util.spec_from_file_location('mw2', os.path.join(tools_dir, 'mw2.py'))
    mod = importlib.util.module_from_spec(spec)
    sys.modules['mw2'] = mod
    spec.loader.exec_module(mod)
    return mod


def _worker_get_mw2(tools_dir):
    cached = _WORKER_CACHE.get(tools_dir)
    if cached is None:
        if tools_dir not in sys.path:
            sys.path.insert(0, tools_dir)
        mw2_mod = _load_mw2(tools_dir)
        cached = mw2_mod
        _WORKER_CACHE[tools_dir] = cached
    return cached


def _fast_entries(blob, pat):
    """Equivalent to [(m.start(1), m.end(1), m.group(2)) for m in pat.finditer(blob)], ~20x faster."""
    res = []
    idx = blob.find(_FF8)
    n = len(blob)
    while idx != -1:
        end_ff = idx + 8
        while end_ff < n and blob[end_ff] == 0xff:
            end_ff += 1
        m = pat.match(blob, end_ff - 8)
        if m:
            res.append((m.start(1), m.end(1), m.group(2)))
            idx = blob.find(_FF8, m.end())
        else:
            idx = blob.find(_FF8, end_ff)
    return res


def _render_fast(mw2_mod, blob, ar_bytes_map, enc):
    """Single-pass scan + in-place render without needing pre-extracted work/english."""
    rep = []
    out = None
    done = 0
    matched_any = False
    pad_byte = mw2_mod.PAD
    dec = mw2_mod.dec
    esc = mw2_mod.esc

    for s, e, k_bytes in _fast_entries(blob, mw2_mod.PAT):
        item = ar_bytes_map.get(k_bytes)
        if item is None:
            continue
        k, v_ar, is_ar = item
        orig = dec(blob[s:e])
        if not _AZ_RE.search(orig):
            continue
        if not is_ar and esc(orig).strip() == v_ar:
            continue
        matched_any = True
        if out is None:
            out = bytearray(blob)
        raw, bad = enc.encode(k, v_ar)
        old = e - s
        if bad:
            rep.append('BADCHAR %s: %s' % (k, ' '.join(sorted(bad))))
        if len(raw) > old:
            rep.append('TOOLONG %s: %d > %d bytes (shorten by %d)  %s' % (k, len(raw), old, len(raw) - old, v_ar[:70]))
            continue
        out[s:e] = raw + bytes([pad_byte]) * (old - len(raw))
        done += 1

    if not matched_any:
        return None, 0, rep
    return bytes(out), done, rep


def _worker_process_ff(tools_dir, zd, od, ar_bytes_map, smap, fname):
    """Process one non-font .ff file in a worker process (exact byte-for-byte output)."""
    t0 = time.perf_counter()
    mw2_mod = _worker_get_mw2(tools_dir)
    enc = mw2_mod.Enc(smap)
    hdr, blob = mw2_mod.read_ff(os.path.join(zd, fname))
    nb, done, rep = _render_fast(mw2_mod, blob, ar_bytes_map, enc)
    if nb is None:
        return fname, time.perf_counter() - t0, 0, rep, False
    assert len(nb) == len(blob)
    with open(os.path.join(od, fname), 'wb') as fh:
        fh.write(hdr + zlib.compress(nb, 6))
    return fname, time.perf_counter() - t0, done, rep, True


def _worker_font_and_gfx(tools_dir, zd, od, out_root, ar_bytes_map, smap):
    """Build font atlas + IWD and patch code_post_gfx.ff in a worker process."""
    t0 = time.perf_counter()
    mw2_mod = _worker_get_mw2(tools_dir)
    fontlib = mw2_mod.fontlib
    enc = mw2_mod.Enc(smap)

    _, fblob = mw2_mod.read_ff(os.path.join(zd, mw2_mod.FONT_FF))
    fonts = fontlib.find_fonts(fblob)
    fx = fontlib.expand_fonts(fonts, fontlib.GROW_CODES + [mw2_mod.PAD])
    for n in fx:
        fx[n]['recs'].sort(key=lambda r: (0 if 32 <= r[0] <= 127 else 1, r[0]))
    orig_p = os.path.join(tools_dir, 'mw2_gamefonts_pc.iwi')
    orig = fontlib.read_iwi_alpha(orig_p)
    oh = orig.size[1]
    H = oh * 2
    fontlib.FREED_ASCII[:] = list('`~|#$@<>=*')
    atlas, made, _ = fontlib.build_glyphs(fx, smap, W=512, H=H, orig=orig)
    for n in made:
        made[n] = [(mw2_mod.PAD, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0) if r[0] == mw2_mod.PAD else r for r in made[n]]
    iwi = os.path.join(out_root, 'gamefonts_ar.iwi')
    fontlib.write_iwi(atlas, iwi, orig_p)
    with zipfile.ZipFile(os.path.join(out_root, 'main', mw2_mod.IWD), 'w', zipfile.ZIP_DEFLATED) as z:
        z.write(iwi, 'images/gamefonts_ar.iwi')
    os.remove(iwi)
    atlas.save(os.path.join(out_root, 'atlas_preview.png'))

    hdr, blob = mw2_mod.read_ff(os.path.join(zd, mw2_mod.FONT_FF))
    nb, done, rep = _render_fast(mw2_mod, blob, ar_bytes_map, enc)
    if nb is None:
        nb = blob
    nb = fontlib.patch_stream(nb, fonts, made)
    nb = fontlib.rename_image(nb)
    nb = fontlib.patch_image_struct(nb, 512, H)
    assert len(nb) == len(blob)
    with open(os.path.join(od, mw2_mod.FONT_FF), 'wb') as fh:
        fh.write(hdr + zlib.compress(nb, 6))
    return mw2_mod.FONT_FF, time.perf_counter() - t0, done, rep, True


def _load_ar_bytes_map(mw2_mod, ar_dir):
    ar_raw = {}
    if os.path.isdir(ar_dir):
        for fname in sorted(os.listdir(ar_dir)):
            ar_raw.update(mw2_mod.load_txt(os.path.join(ar_dir, fname)))
    out = {}
    for k, v in ar_raw.items():
        if not v:
            continue
        out[k.encode('ascii', 'ignore')] = (k, v, bool(_AR_RE.search(v)))
    return out


def _run_install_parallel(game_dir, emit):
    t_total_0 = time.perf_counter()

    emit('[PROGRESS:2] تجهيز ملفات الأداة والترجمة...')
    t0 = time.perf_counter()
    with stage_workdir(game_dir) as work_root:
        t_stage = time.perf_counter() - t0
        tools_dir = os.path.join(work_root, 'tools')
        sys.path.insert(0, tools_dir)
        old_modules = {k: sys.modules.get(k) for k in ('mw2', 'fontlib', 'shaper')}
        try:
            emit('[PROGRESS:6] استخراج صورة الخط من ملفات اللعبة (find_iwi)...')
            t1 = time.perf_counter()
            with warnings.catch_warnings():
                warnings.simplefilter('ignore', SyntaxWarning)
                runpy.run_path(os.path.join(tools_dir, 'find_iwi.py'), run_name='__main__')
            t_find_iwi = time.perf_counter() - t1

            mw2_mod = _load_mw2(tools_dir)
            zd = mw2_mod.zone()
            od = os.path.join(mw2_mod.OUT, 'zone', 'english')
            os.makedirs(od, exist_ok=True)
            os.makedirs(os.path.join(mw2_mod.OUT, 'main'), exist_ok=True)

            t2 = time.perf_counter()
            _, _, smap = mw2_mod.font_setup(zd)
            ar_bytes_map = _load_ar_bytes_map(mw2_mod, mw2_mod.AR)
            all_sp = mw2_mod.sp_files()
            others = [f for f in all_sp if f != mw2_mod.FONT_FF]
            others.sort(key=lambda f: os.path.getsize(os.path.join(zd, f)), reverse=True)
            total_tasks = len(others) + 1
            t_prep = time.perf_counter() - t2

            emit('[PROGRESS:12] بناء الخط العربي ومعالجة %d ملفاً بالتوازي...' % total_tasks)
            t3 = time.perf_counter()
            workers = min(max(2, os.cpu_count() or 4), 8)
            all_rep = []
            done_files = 0
            built_count = 0

            with concurrent.futures.ProcessPoolExecutor(max_workers=workers) as pool:
                futures = [
                    pool.submit(_worker_font_and_gfx, tools_dir, zd, od, mw2_mod.OUT, ar_bytes_map, smap)
                ]
                for fname in others:
                    futures.append(pool.submit(_worker_process_ff, tools_dir, zd, od, ar_bytes_map, smap, fname))

                for fut in concurrent.futures.as_completed(futures):
                    fname, f_sec, f_done, f_rep, was_built = fut.result()
                    done_files += 1
                    all_rep.extend(f_rep)
                    if was_built:
                        built_count += 1
                        tag = '  + font' if fname == mw2_mod.FONT_FF else ''
                        emit('built %-28s texts: %4d (%.2fs)%s' % (fname, f_done, f_sec, tag))
                    pct = 12 + int(72 * done_files / max(1, total_tasks))
                    emit('[PROGRESS:%d] معالجة الملفات (%d/%d): %s' % (pct, done_files, total_tasks, fname))

            with open(os.path.join(mw2_mod.WORK, 'check_report.txt'), 'w', encoding='utf-8') as fh:
                fh.write('\n'.join(all_rep))
            t_build = time.perf_counter() - t3
            emit('problems (kept English): %d | built files: %d/%d (%.2fs)' % (len(all_rep), built_count, total_tasks, t_build))

            t4 = time.perf_counter()
            built_ffs = sorted(os.listdir(od))
            md = os.path.join(mw2_mod.game_dir(), 'main')
            total_inst = len(built_ffs) + 1
            for idx, f in enumerate(built_ffs, 1):
                dst = os.path.join(zd, f)
                if not os.path.exists(dst + '.bak'):
                    shutil.copy2(dst, dst + '.bak')
                shutil.copy2(os.path.join(od, f), dst)
                pct = 85 + int(14 * idx / max(1, total_inst))
                emit('[PROGRESS:%d] تركيب في اللعبة (%d/%d): %s' % (pct, idx, total_inst, f))
                emit('installed ' + f)

            dst_iwd = os.path.join(md, mw2_mod.IWD)
            if os.path.exists(dst_iwd) and not os.path.exists(dst_iwd + '.bak'):
                shutil.copy2(dst_iwd, dst_iwd + '.bak')
            shutil.copy2(os.path.join(mw2_mod.OUT, 'main', mw2_mod.IWD), dst_iwd)
            emit('installed ' + mw2_mod.IWD)
            t_install = time.perf_counter() - t4

            t_total = time.perf_counter() - t_total_0
            emit(
                'TIMING | stage=%.2fs | find_iwi=%.2fs | prep=%.2fs | build=%.2fs | install=%.2fs | TOTAL=%.2fs'
                % (t_stage, t_find_iwi, t_prep, t_build, t_install, t_total)
            )
            emit('[PROGRESS:100] اكتمل التركيب بنجاح')
        finally:
            while tools_dir in sys.path:
                sys.path.remove(tools_dir)
            for k, v in old_modules.items():
                if v is None:
                    sys.modules.pop(k, None)
                else:
                    sys.modules[k] = v


def _run_restore(game_dir, emit):
    t0 = time.perf_counter()
    emit('[PROGRESS:10] تجهيز استعادة الملفات الأصلية...')
    with stage_workdir(game_dir) as work_root:
        tools_dir = os.path.join(work_root, 'tools')
        sys.path.insert(0, tools_dir)
        old_modules = {k: sys.modules.get(k) for k in ('mw2', 'fontlib', 'shaper')}
        old_argv = sys.argv[:]
        try:
            mw2_mod = _load_mw2(tools_dir)
            zd = mw2_mod.zone()
            baks = sorted(f for f in os.listdir(zd) if f.endswith('.ff.bak'))
            total_baks = max(1, len(baks) + 1)
            for idx, f in enumerate(baks, 1):
                shutil.copy2(os.path.join(zd, f), os.path.join(zd, f[:-4]))
                pct = 15 + int(75 * idx / total_baks)
                emit('[PROGRESS:%d] استرجاع (%d/%d): %s' % (pct, idx, len(baks), f[:-4]))
                emit('restored ' + f[:-4])
            p = os.path.join(mw2_mod.game_dir(), 'main', mw2_mod.IWD)
            backup = p + '.bak'
            if os.path.exists(backup):
                shutil.copy2(backup, p)
                os.remove(backup)
                emit('restored ' + mw2_mod.IWD)
            elif os.path.exists(p):
                os.remove(p)
                emit('removed ' + mw2_mod.IWD)
            emit('TIMING | restore=%.2fs' % (time.perf_counter() - t0))
            emit('[PROGRESS:100] اكتملت استعادة النسخة الأصلية')
        finally:
            sys.argv = old_argv
            while tools_dir in sys.path:
                sys.path.remove(tools_dir)
            for k, v in old_modules.items():
                if v is None:
                    sys.modules.pop(k, None)
                else:
                    sys.modules[k] = v


def run_install(game_dir, emit=print):
    if not is_game(game_dir):
        sys.exit('Invalid game folder (zone\\english and main required): ' + str(game_dir))
    save_game_path(game_dir)
    _run_install_parallel(game_dir, emit)


def run_restore(game_dir, emit=print):
    if not is_game(game_dir):
        sys.exit('Invalid game folder (zone\\english and main required): ' + str(game_dir))
    save_game_path(game_dir)
    _run_restore(game_dir, emit)


def print_help():
    _ensure_console_io()
    txt = (
        f"{CFG['game_name']} - Arabic Translation Installer\n"
        f"Usage:\n"
        f"  {CFG['app_id']}.exe                  Open the graphical installer window\n"
        f"  {CFG['app_id']}.exe <GAME_DIR>       Open window with <GAME_DIR> pre-selected\n"
        f"  {CFG['app_id']}.exe --console        Use interactive console menu\n"
        f"  {CFG['app_id']}.exe --install [DIR]  Run find_iwi -> parallel build -> install\n"
        f"  {CFG['app_id']}.exe --restore [DIR]  Restore original .ff.bak files and remove {CFG['iwd_name']}\n"
        f"  {CFG['app_id']}.exe --help           Show this help message and exit\n"
    )
    if sys.stdout is not None:
        sys.stdout.write(txt)
        sys.stdout.flush()


def _show_fatal_error(msg):
    write_log('FATAL:\n' + msg)
    try:
        import tkinter as tk
        from tkinter import messagebox
        r = tk.Tk()
        r.withdraw()
        messagebox.showerror('خطأ - ' + CFG['title'], msg)
        r.destroy()
    except Exception:
        _ensure_console_io()
        if sys.stderr is not None:
            sys.stderr.write(msg + '\n')


def main():
    args = sys.argv[1:]
    if any(a in ('--help', '-h', '/?') for a in args):
        print_help()
        return True

    if '--install' in args:
        _ensure_console_io()
        pos = [a for a in args if not a.startswith('-')]
        g = ask_game(pos[0] if pos else None)
        run_install(g, lambda s: (write_log(s), print(s)))
        return False

    if '--restore' in args:
        _ensure_console_io()
        pos = [a for a in args if not a.startswith('-')]
        g = ask_game(pos[0] if pos else None)
        run_restore(g, lambda s: (write_log(s), print(s)))
        return False

    arg = next((a for a in args if not a.startswith('-')), None)
    if '--console' not in args:
        try:
            tools_here = os.path.dirname(os.path.abspath(__file__))
            if tools_here not in sys.path:
                sys.path.insert(0, tools_here)
            import gui_app
            font_dir = os.path.join(BUNDLE_DIR, 'tools', 'fonts')
            gui_app.run(
                CFG,
                font_dir,
                find_games,
                is_game,
                load_saved_game_path,
                save_game_path,
                run_install,
                run_restore,
                write_log,
                arg,
            )
            return True
        except ImportError:
            pass
        except Exception as e:
            _ensure_console_io()
            write_log('Window failed: ' + traceback.format_exc())
            print('Window failed (%s), switching to console menu.' % e)

    _ensure_console_io()
    print(CFG['game_name'] + ' - Arabic translation')
    print('  1) Install Arabic (find_iwi -> parallel build -> install)')
    print('  2) Restore original game files')
    c = input('Choose 1 or 2: ').strip()
    g = ask_game(arg)
    if c == '2':
        run_restore(g, lambda s: (write_log(s), print(s)))
    else:
        run_install(g, lambda s: (write_log(s), print(s)))
    print('\nDone.')
    return False


if __name__ == '__main__':
    multiprocessing.freeze_support()
    gui = False
    try:
        gui = main()
    except SystemExit as e:
        if e.code not in (None, 0):
            _show_fatal_error(str(e.code))
            sys.exit(1)
    except Exception:
        _show_fatal_error(traceback.format_exc())
        sys.exit(1)
    if not gui:
        try:
            input('Press Enter to close...')
        except (EOFError, RuntimeError):
            pass
