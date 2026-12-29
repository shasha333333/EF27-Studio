"""卡面重绘 · 预览（阶段 2）

把「原版卡面」和「替换后的卡面」都合成出来做对比，供 GUI / CLI 用。

层的来源：
  原版   cue4parse 导出到 orig-cache\\<卡号>\\（每卡只导一次，之后复用）
         f01 = <设计>_f01_<卡号>_.png      `_l` = <卡号>_l.png
         f09 = <设计>_f09_<卡号>_.png      `_`  = <卡号>_.png
  替换   调用方传进来的 PIL.Image 或图片路径（不给就用原版）

合成规则沿用 `compose_card.py`：底纹 cover → 人物整高贴底 → 角标 → OVR/名字文字。
f01 纯黑层会自动跳过（部分设计码的 f01 是黑底，直接贴会成黑卡）。

CLI：
  python preview.py 89133456301399 --bg 底纹.png --portrait 人物.png [--small 小图.png] [--out 目录]
  python preview.py 89133456301399 --fetch-only     # 只把原版层导出到缓存
"""
import argparse
import json
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
from cardrender_paths import studio_root
STUDIO = studio_root(HERE)
ROOT = Path(os.environ.get('EF27_GAME_ROOT') or HERE.parents[3])   # 发行包里 addcard 用 EF27_GAME_ROOT 指到游戏根（cue4parse -i 要用）                           # 仓库根
sys.path.insert(0, str(HERE))

import layers  # noqa: E402
import compose_card  # noqa: E402
import cue_env  # noqa: E402

CUE = cue_env.cue_dir()
ORIG = Path(os.environ.get('EF27_CARD_ORIG')
            or (STUDIO / 'src' / 'tools' / 'card-redraw' / '_data' / 'cache' / 'orig'))
CANVAS = (240, 340)
SMALL = (180, 180)
# 游戏里人物层是放大后上移绘制的（2026-11-28 按游戏截图量取）
PERSON_SCALE = 1.02


# ---------------------------------------------------------------- 原版层导出

def _key():
    return cue_env.aes_key()


_CACHE_VERSION = '2026-11-29-modhiding'


def _ensure_cache_version():
    """原版层缓存版本标记：旧缓存可能把**已装 mod** 当成原版导进来。

    `_hide_own_mods()` 以前写成 `glob('CF_*')`，而容器名是 `CF<6位>_P`（CF 后没有下划线），
    等于从来没隐藏过 → 2026-11-29 之前只要装过包，导出的「原版」就是 mod 图（日期角标就是
    这样被"改掉"的），而且缓存 `.done` 之后不会自己失效。这里一次性把旧缓存整体作废，
    下次预览会重新导出真正的原版（每张卡约 2~4 s，只发生一次）。
    """
    marker = ORIG / '_cache_version'
    try:
        if marker.read_text('utf-8').strip() == _CACHE_VERSION:
            return
    except OSError:
        pass
    import shutil

    if ORIG.is_dir():
        for sub in ORIG.iterdir():
            try:
                if sub.is_dir():
                    shutil.rmtree(sub, ignore_errors=True)
                else:
                    sub.unlink()
            except OSError:
                pass
    ORIG.mkdir(parents=True, exist_ok=True)
    try:
        marker.write_text(_CACHE_VERSION, 'utf-8')
    except OSError:
        pass
    # 内存里的负缓存也一起清（文件已被删掉）
    global _MISS, _EMPTY
    _MISS = None
    _EMPTY = None


def fetch_orig(card_id, refetch=False, quiet=True, hide_mods=True):
    """cue4parse 导出这张卡的全部卡面资源到 orig-cache\\<卡号>\\，返回 {槽位: 路径}。

    导出前把 `~mods` 里**我们自己装的** `CF_*` 容器临时改名成 `.disabled`，否则 cue4parse 会把
    已装的 mod 当成"原版"导出来（2026-11-27 踩到：原版面板显示的是刚换上去的图）。
    `hide_mods=False`：调用方自己负责（加卡器预览在游戏可能开着的状态下用，不改名）。
    """
    _ensure_cache_version()
    folder = ORIG / str(card_id)
    marker = folder / '.done'
    if marker.is_file() and not refetch:
        return _collect(folder)
    if not refetch and str(card_id) in _empty():
        return {}                        # 上次确认「容器里没有这张卡的层」，别再扫 3.4 s
    if refetch and folder.is_dir():
        import shutil
        shutil.rmtree(folder, ignore_errors=True)
    key = _key()
    if not key:
        raise RuntimeError('skill 手册里找不到 AES key')
    exe = CUE / 'cue4parse.exe'
    if not exe.is_file():
        raise RuntimeError('cue4parse 不存在：%s' % exe)
    folder.mkdir(parents=True, exist_ok=True)
    cmd = [str(exe), '-i', str(ROOT / 'game'), '-k', key, *cue_env.args(),
           '-p', '*Thumbnail/Player/*%s_*' % card_id,
           '-o', str(folder), '-f', 'png']
    started = time.time()
    if not quiet:
        print('  导出原版层…', end='', flush=True)
    hidden = _hide_own_mods() if hide_mods else []
    try:
        r = subprocess.run(cmd, cwd=str(CUE), capture_output=True, text=True,
                           encoding='utf-8', errors='ignore', timeout=300,
                           creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    finally:
        _restore_mods(hidden)
    if r.returncode != 0:
        tail = ((r.stdout or '') + (r.stderr or '')).strip().splitlines()
        raise RuntimeError('cue4parse 退出码 %s：%s' % (r.returncode, tail[-1] if tail else ''))
    found = _collect(folder)
    if not quiet:
        print(' %.1fs，%d 个文件' % (time.time() - started, sum(1 for _ in folder.rglob('*.png'))))
    if found:
        marker.write_text('ok', 'utf-8')
    else:
        _empty_add(card_id)              # 空结果也记下来，别每帧重扫（2026-11-28）
    return found


MODS = ROOT / 'game' / 'PesConsole' / 'Content' / 'Paks' / '~mods'


def _hide_own_mods():
    """把 `~mods` 下**我们自己装的**容器临时改成 `.disabled`，导出原版后再改回来。

    2026-11-29 两个坑一起修：
    1. 容器名现在是 `CF<后6位>_P`（如 `CF765504_P.pak`，**CF 后面没有下划线**），
       旧代码 `glob('CF_*')` 一个都匹配不上 → 装过 mod 的卡，「原版」导出拿到的是 mod 图
       （用户报「写日期角标后，原图预览的日期也跟着变」就是它）；
    2. 包装在 `~mods\\CardFace\\` 子目录，旧代码只扫根目录 → 必须递归。
    用正则匹配 `CF`/`CF_` + 数字 + `_P`，不会误伤作者的其它包。
    """
    import re

    moved = []
    if not MODS.is_dir():
        return moved
    pat = re.compile(r'^CF_?\d+_P\.(pak|utoc|ucas)$', re.I)
    for path in MODS.rglob('*'):
        if not path.is_file() or not pat.match(path.name):
            continue
        target = path.with_name(path.name + '.disabled')
        try:
            path.rename(target)
            moved.append((path, target))
        except OSError:
            pass
    return moved


def _restore_mods(moved):
    for path, disabled in moved:
        try:
            disabled.rename(path)
        except OSError:
            pass


SHARED = ORIG / '_shared'
_MISS_FILE = SHARED / '_miss.json'
_MISS = None
_EMPTY_FILE = ORIG / '_empty.json'      # 卡号列表：容器里根本没有这张卡的卡面层
_EMPTY = None


_GAME_MARK = SHARED / '_gamever.txt'     # 游戏资源指纹（更新包/补丁变了就作废旧负缓存）
_NEGFRESH = {'done': False}


def _game_stamp():
    r"""游戏资源指纹：`game\pak` 与更新包目录的 mtime + dt870 的 size。
    换游戏版本/装新补丁后它一定会变（这也是「新签版权卡」进来的方式）。"""
    parts = []
    for rel in ('game/pak', 'game/ProgramData/KONAMI/eFootball/ST/Download'):
        try:
            parts.append('%d' % int((ROOT / rel).stat().st_mtime_ns))
        except OSError:
            parts.append('-')
    for name in ('dt870_console_win.cpk',):
        p = ROOT / 'game' / 'ProgramData' / 'KONAMI' / 'eFootball' / 'ST' / 'Download' / name
        try:
            st = p.stat()
            parts.append('%d:%d' % (int(st.st_mtime_ns), st.st_size))
        except OSError:
            parts.append('-')
    return '|'.join(parts)


def _ensure_negcache_fresh():
    """**自动作废旧负缓存**（2026-11-29，配合「漏用文件」修复）。

    以前 `.scanned` / `_miss.json` / `_empty.json` 是永久缓存，游戏更新添了新期次资源也照旧挡着
    （设计级 f01/m01 带代表卡号那次，就是被这些假「没有」永久短路）。现在每个进程第一次用到
    负缓存时比对 `_game_stamp()`：变了就整体清掉，重新扫一次。
    """
    if _NEGFRESH['done']:
        return
    _NEGFRESH['done'] = True
    stamp = _game_stamp()
    try:
        if _GAME_MARK.read_text('utf-8').strip() == stamp:
            return
    except OSError:
        pass
    try:
        clear_miss()
    except Exception:                     # noqa: BLE001
        pass
    try:
        SHARED.mkdir(parents=True, exist_ok=True)
        _GAME_MARK.write_text(stamp, 'utf-8')
    except OSError:
        pass


def _miss():
    """「这个 agent/设计级层在容器里不存在」的负缓存（跨进程持久化）。

    没有它时：某张卡的 agent 级 f01 不存在 → 每次预览都再跑一次 cue4parse（约 2 秒）
    去确认它确实不存在，一帧预览白等 4 秒（2026-11-28 实测 compose_layers 4.0 s，
    profile 全耗在 subprocess.run）。缓存键就是导出时用的 `<设计>_<agent>_<槽>` 名字。
    游戏资源一换会自动整体作废（`_ensure_negcache_fresh()`）；想手动强制重试：
    `preview.clear_miss()`。
    """
    global _MISS
    _ensure_negcache_fresh()
    if _MISS is None:
        try:
            _MISS = set(json.loads(_MISS_FILE.read_text('utf-8')))
        except (OSError, ValueError):
            _MISS = set()
    return _MISS


def _miss_add(name):
    m = _miss()
    if name in m:
        return
    m.add(name)
    try:
        SHARED.mkdir(parents=True, exist_ok=True)
        _MISS_FILE.write_text(json.dumps(sorted(m), ensure_ascii=False), 'utf-8')
    except OSError:
        pass


def clear_miss():
    """清空负缓存（换了游戏版本 / 补了资源后用）：资产缺图 + 整张卡无层 + 批量扫描标记，一起清。"""
    global _MISS, _EMPTY
    _MISS = set()
    _EMPTY = set()
    for f in (_MISS_FILE, _EMPTY_FILE):
        try:
            f.unlink()
        except OSError:
            pass
    try:
        for p in SHARED.glob('*.scanned'):      # B 方案的「这一期已扫过」标记
            p.unlink()
    except OSError:
        pass


def _empty():
    """「这张卡在容器里根本没有卡面层」的负缓存（跨进程持久化，键是卡号）。

    2026-11-28 加：`fetch_orig` 以前只在导出到东西时才写 `.done`，空结果**每帧都重扫**
    一遍 cue4parse（实测 3.4 s；Legendary 那批新卡 `175937…` 就是，容器里只有 `0100_0_*` 通用件）。
    现在空结果也记一份，第二次起直接返回 `{}`。
    """
    global _EMPTY
    _ensure_negcache_fresh()
    if _EMPTY is None:
        try:
            _EMPTY = set(str(x) for x in json.loads(_EMPTY_FILE.read_text('utf-8')))
        except (OSError, ValueError):
            _EMPTY = set()
    return _EMPTY


def _empty_add(card_id):
    m = _empty()
    cid = str(card_id)
    if cid in m:
        return
    m.add(cid)
    try:
        ORIG.mkdir(parents=True, exist_ok=True)
        _EMPTY_FILE.write_text(json.dumps(sorted(m), ensure_ascii=False), 'utf-8')
    except OSError:
        pass


_AGENT_SLOTS = ('f01', 'f04', 'm01', 'b02')   # 一次批量扫描要留的槽（b02 = 原生小图背景）


def _batch_marker(prefix):
    return SHARED / ('%s.scanned' % prefix)


def _batch_scan(prefix, slots=_AGENT_SLOTS):
    """B 方案（2026-11-28）：**每个 `<设计>_<agent>`（或 `<设计>_0`）只扫一次** cue4parse。

    以前 f04 / f01 / m01 各扫一遍，每遍都要把 15 个 pak 过一遍（实测 3.4 s）→ 首次看一个新期次要 10+ s。
    现在一次 `-p "*Variation2022/<prefix>_*"` 把所有层导到临时目录，只把需要的槽拷回 SHARED 根，
    再写一个 `<prefix>.scanned` 标记；之后同一期的任何槽都直接读文件或读 `_miss`。

    返回 True = 这一批扫描已经做过（不管有没有文件）；False = 没扫成（无 key / cue4parse 不在 / 退出码非 0），
    调用方可以退回老的单槽导出。
    """
    import shutil

    marker = _batch_marker(prefix)
    if marker.is_file():
        return True
    key = _key()
    if not key:
        return False
    exe = CUE / 'cue4parse.exe'
    if not exe.is_file():
        return False
    SHARED.mkdir(parents=True, exist_ok=True)
    tmp = SHARED / ('_tmp_' + prefix)
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True, exist_ok=True)
    cmd = [str(exe), '-i', str(ROOT / 'game'), '-k', key, *cue_env.args(),
           '-p', '*Variation2022/%s_*' % prefix, '-o', str(tmp), '-f', 'png', '-y']
    hidden = _hide_own_mods()
    rc = -1
    try:
        rc = subprocess.run(cmd, cwd=str(CUE), capture_output=True, timeout=180,
                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)).returncode
    finally:
        _restore_mods(hidden)
    if rc != 0:
        shutil.rmtree(tmp, ignore_errors=True)
        return False
    try:
        for slot in slots:
            name = '%s_%s' % (prefix, slot)
            # 2026-11-29 修「漏用文件」：设计级的 f01/m01 真实文件名**带代表卡号**
            # （`0400_0_f01_70368744185175_.png`、`0500_0_m01_87960930356659_.png`），
            # 以前只认精确名 `0400_0_f01.png` → 拷不进来，还被判成「容器里没有」写进 _miss，
            # 之后永远不再扫（`_miss` 短路）。这里改成前缀匹配，精确名优先，`_max` 是放大对照图不要。
            found = [p for p in tmp.rglob(name + '*.png') if not p.stem.endswith('_max')]
            found.sort(key=lambda p: (p.stem != name, p.name))
            dest = SHARED / (name + '.png')
            if found:
                try:
                    dest.write_bytes(found[0].read_bytes())
                except OSError:
                    pass
            elif not dest.is_file():
                _miss_add(name)
        try:
            marker.write_text('ok', 'utf-8')
        except OSError:
            pass
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return True


# ---------------------------------------------------------------- C 方案：合并导出（2026-11-28）
#
# 单卡冷启动原本要 2~3 个 cue4parse 进程（卡级 ~2.4 s、agent 级 ~4.3 s、设计级 ~5.3 s），
# 而每个进程的固定成本都在「扫 15 个容器 / 46.9 GB 的 TOC」上——导 1 张图 4.3 s、导 11 张 5.3 s。
# 合并成一个进程（-p 可重复）实测 5.2 s 就能把三层 14 张全拿到，且只剩一个可杀掉的进程。

class BundleCancelled(RuntimeError):
    """合并导出被主动取消（换卡/退出时 terminate），调用方应静默丢弃这次结果。"""


_BUNDLE = {'proc': None, 'gen': 0}
_BUNDLE_LOCK = threading.Lock()


def bundle_busy():
    proc = _BUNDLE['proc']
    return proc is not None and proc.poll() is None


def cancel_bundle():
    """杀掉正在跑的合并导出（界面换卡时用）。返回 True = 确实终止了一个进程。"""
    _BUNDLE['gen'] += 1
    proc = _BUNDLE['proc']
    if proc is None or proc.poll() is not None:
        return False
    try:
        proc.terminate()
    except OSError:
        return False
    return True


def _bundle_names(card_id):
    """返回 (设计码, agent)：和 agent_asset()/shared_asset() 的命名规则同源。"""
    b = (int(card_id) >> 40) & 0xFF
    return '0%x0%x' % (b >> 4, b & 0xF), (int(card_id) >> 28) & 0xFFF


def _fan_out(tmp, cid):
    """合并导出的临时目录 → 缓存：含卡号的文件进 `orig-cache\\<卡号>\\`，agent/设计级进 `_shared\\`。

    命名按调用方的约定归一：agent 级 `0501_278_f01.png`、设计级 `0501_0_f01.png`
    （原始导出可能带 `_<例子卡号>_` 后缀，`shared_asset()` 只认不带后缀的名字）。
    """
    design, agent = _bundle_names(cid)
    cid_s = str(cid)
    folder = ORIG / cid_s
    folder.mkdir(parents=True, exist_ok=True)
    shared = {}
    for png in tmp.rglob('*.png'):
        n = png.name.lower()
        if n.endswith('_max.png'):          # `_max` 是放大的对照图，别当正片
            continue
        if cid_s in n:
            dest = folder / png.name
            if not dest.is_file():
                try:
                    dest.write_bytes(png.read_bytes())
                except OSError:
                    pass
        m = re.match(r'^(0[0-9a-f]{3})_(\d+)_(f01|f04|m01)', n)
        if m:
            shared['%s_%s_%s.png' % (m.group(1), m.group(2), m.group(3))] = png
    SHARED.mkdir(parents=True, exist_ok=True)
    for name, src in shared.items():
        dest = SHARED / name
        if dest.is_file():
            continue
        try:
            dest.write_bytes(src.read_bytes())
        except OSError:
            pass
    return _collect(folder)


def fetch_bundle(card_id, hide_mods=True, quiet=True):
    """一次 cue4parse 把「卡级 + 本期 agent 级 + 设计级」三层一起导出并扇出到缓存。

    返回和 `fetch_orig()` 一样的 {槽位: 路径}；被取消时抛 `BundleCancelled`。
    三层都已缓存时直接返回，不开进程。
    """
    import shutil

    cid = int(card_id)
    design, agent = _bundle_names(cid)
    folder = ORIG / str(cid)
    done = (folder / '.done').is_file()
    agent_ok = _batch_marker('%s_%s' % (design, agent)).is_file()
    design_ok = agent == 0 or _batch_marker('%s_0' % design).is_file()
    if done and agent_ok and design_ok:
        return _collect(folder)
    if not done and str(cid) in _empty() and agent_ok and design_ok:
        return {}
    key = _key()
    if not key:
        raise RuntimeError('skill 手册里找不到 AES key')
    exe = CUE / 'cue4parse.exe'
    if not exe.is_file():
        raise RuntimeError('cue4parse 不存在：%s' % exe)

    pats = ['*Thumbnail/Player/*%s_*' % cid]
    scanned = []                         # 这次真正扫了的期次前缀（只给它们写 .scanned）
    for prefix, cached in (('%s_%s' % (design, agent), agent_ok), ('%s_0' % design, design_ok)):
        if cached or prefix in scanned:  # 已缓存就只导卡级（2.3 s 而不是 4.2 s）
            continue
        pat = '*Variation2022/%s_*' % prefix
        if pat not in pats:
            pats.append(pat)
            scanned.append(prefix)
    tmp = SHARED / ('_tmp_bundle_%s' % cid)
    SHARED.mkdir(parents=True, exist_ok=True)
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True, exist_ok=True)
    cmd = [str(exe), '-i', str(ROOT / 'game'), '-k', key, *cue_env.args()]
    for pat in pats:
        cmd += ['-p', pat]
    cmd += ['-o', str(tmp), '-f', 'png', '-y']

    started = time.time()
    with _BUNDLE_LOCK:
        proc = None
        gen = _BUNDLE['gen']
        hidden = _hide_own_mods() if hide_mods else []
        try:
            if _BUNDLE['gen'] != gen:      # 等锁期间已被更新的请求取消：别白起一个进程
                raise BundleCancelled('合并导出已取消')
            proc = subprocess.Popen(cmd, cwd=str(CUE), stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL,
                                    creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            _BUNDLE['proc'] = proc
            try:
                proc.wait(timeout=180)
            except subprocess.TimeoutExpired:
                proc.kill()
                raise RuntimeError('cue4parse 超时（180 s）')
        finally:
            if _BUNDLE['proc'] is proc:
                _BUNDLE['proc'] = None
            _restore_mods(hidden)
    if _BUNDLE['gen'] != gen:
        shutil.rmtree(tmp, ignore_errors=True)
        raise BundleCancelled('合并导出已取消')
    if proc is None or proc.returncode != 0:
        shutil.rmtree(tmp, ignore_errors=True)
        raise RuntimeError('cue4parse 退出码 %s' % (None if proc is None else proc.returncode))
    try:
        found = _fan_out(tmp, cid)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if found:
        try:
            (folder / '.done').write_text('ok', 'utf-8')
        except OSError:
            pass
    else:
        _empty_add(cid)
    for prefix in scanned:
        try:
            _batch_marker(prefix).write_text('ok', 'utf-8')
        except OSError:
            pass
    if not quiet:
        print('  合并导出 %.1fs，%d 个文件' % (time.time() - started, len(found)))
    return found


def shared_asset(card_id, slot):
    """设计级共享底图：`<设计>_0_<槽>_<例子卡号>_`（每张卡没有自己的 f01/m01 时用它）。

    例：`0600_0_m01_…` 是 highlight 的红色斜纹共享底，`0000_0_f01_…` 是普卡的球场固定底。
    """
    from pathlib import Path as _P

    b = (int(card_id) >> 40) & 0xFF
    design = '0%x0%x' % (b >> 4, b & 0xF)
    dest = SHARED / ('%s_0_%s.png' % (design, slot))
    if dest.is_file():
        return dest
    miss_key = '%s_0_%s' % (design, slot)
    if miss_key in _miss():
        return None
    if _batch_scan('%s_0' % design):          # B：一个设计只扫一次
        return dest if dest.is_file() else None
    key = _key()
    if not key:
        return None
    SHARED.mkdir(parents=True, exist_ok=True)
    cmd = [str(CUE / 'cue4parse.exe'), '-i', str(ROOT / 'game'), '-k', key, *cue_env.args(),
           '-p', '*Variation2022/%s_0_%s*' % (design, slot), '-o', str(SHARED),
           '-f', 'png', '-y']
    hidden = _hide_own_mods()
    rc = -1
    try:
        rc = subprocess.run(cmd, cwd=str(CUE), capture_output=True, timeout=180,
                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)).returncode
    finally:
        _restore_mods(hidden)
    found = [p for p in SHARED.rglob('%s_0_%s*.png' % (design, slot))
             if not p.stem.endswith('_max')]     # `_max` 是放大的对照图，别当底图
    if not found:
        if rc == 0:                     # 只有「跑成功但确实没有」才记缺图，超时/报错不记
            _miss_add(miss_key)
        return None
    dest.write_bytes(found[0].read_bytes())
    return dest


def _collect(folder):
    """按文件名把导出的 PNG 归到槽位。名字形如 0501_f01_89133456301399_.png / 89133456301399_l.png。"""
    out = {}
    if not folder.is_dir():
        return out
    for png in folder.rglob('*.png'):
        if png.stem.endswith('_max'):
            continue                     # `_max` 是放大的对照图，别当正片用
        n = png.name.lower()
        if '_f01_' in n:
            out['f01'] = png
        elif '_f09_' in n:
            out['f09'] = png
        elif '_m01_' in n:
            out['m01'] = png
        elif n.endswith('_l.png'):
            out['_l'] = png
        elif n.endswith('_.png'):
            out['_'] = png
    return out


# ---------------------------------------------------------------- 合成

def _open(img):
    from PIL import Image
    return img if isinstance(img, Image.Image) else Image.open(str(img))


def _is_black_path(path):
    try:
        from PIL import Image, ImageStat
        im = Image.open(path).convert('RGBA')
        n = im.width * im.height
        if sum(im.getchannel('A').histogram()[:16]) / n > 0.05:
            return False
        return ImageStat.Stat(im.convert('L')).mean[0] < 12
    except Exception:
        return False


def _cover(img, size):
    from PIL import Image, ImageOps
    return ImageOps.fit(img.convert('RGBA'), size, Image.LANCZOS)


_M01_ORIENT = None
_M01_HASH = {}


def m01_orientation(card_id, path):
    """m01 是上半张还是下半张：`top`（默认）/ `bottom`。

    `m01-orientation.json` 可用三种键：卡号、`"0501/256"`、m01 的 SHA1。
    标 `bottom` 的纹理在 `_mirror_bg()` 里会把旋转副本放上面、原图放下面。
    """
    global _M01_ORIENT
    if _M01_ORIENT is None:
        try:
            _M01_ORIENT = json.loads((HERE / 'm01-orientation.json').read_text('utf-8'))
        except (OSError, ValueError):
            _M01_ORIENT = {}
    keys = []
    if card_id is not None:
        try:
            i = int(card_id)
            b = (i >> 40) & 0xFF
            keys.append(str(i))
            keys.append('0%x0%x/%d' % (b >> 4, b & 0xF, (i >> 28) & 0xFFF))
        except (TypeError, ValueError):
            keys.append(str(card_id))
    if path is not None:
        try:
            import hashlib
            p = str(path)
            h = _M01_HASH.get(p)
            if h is None:
                h = hashlib.sha1(Path(p).read_bytes()).hexdigest()
                _M01_HASH[p] = h
            keys.append(h)
        except (OSError, TypeError):
            pass
    for k in keys:
        v = _M01_ORIENT.get(k)
        if isinstance(v, str) and v.strip().lower() in ('bottom', 'lower', 'down', '下半张'):
            return 'bottom'
    return 'top'


def _mirror_bg(image, size, bottom=False):
    """m01 只是背景的**半张**：把自身旋转 180° 接到另一半，拼成整张底纹再缩放。

    默认当成**上半张**（原图在上、旋转副本在下）；有些纹理本身是**下半张**
    （如 0501 agent 256/258 的齿轮），要反过来（旋转副本在上、原图在下），
    否则整张背景会上下颠倒——由 `m01-orientation.json` 按卡号/agent/SHA1 标。
    """
    from PIL import Image
    img = _open(image).convert('RGBA')
    w, h = img.size
    full = Image.new('RGBA', (w, h * 2), (0, 0, 0, 255))
    if bottom:
        full.paste(img.transpose(Image.ROTATE_180), (0, 0))
        full.paste(img, (0, h))
    else:
        full.paste(img, (0, 0))
        full.paste(img.transpose(Image.ROTATE_180), (0, h))
    return full.resize(size, Image.LANCZOS)


def agent_asset(card_id, slot):
    """设计变体级底图：`<设计>_<agent>_<槽>`（没有卡号后缀）。

    实测 Kepa（0600/1266）的 `0600_1266_f01` 就是 **Arsenal 红色泡泡底**，`m01` 是同图的 180×120 版。
    """
    b = (int(card_id) >> 40) & 0xFF
    design = '0%x0%x' % (b >> 4, b & 0xF)
    agent = (int(card_id) >> 28) & 0xFFF
    if agent >= 4000:
        # 工坊/自制卡的 agent 是 4xxx，容器里没有任何 `<设计>_4xxx_*` 官方期次资源；
        # 每次预览都去扫一遍 cue4parse 要 2~3 秒（80 张卡、11 个 agent），直接判定没有（2026-11-29）
        return None
    name = '%s_%s_%s' % (design, agent, slot)
    dest = SHARED / (name + '.png')
    if dest.is_file():
        return dest
    if name in _miss():                 # 上次确认过容器里没这层，别再花 2 秒去问一遍
        return None
    if _batch_scan('%s_%s' % (design, agent)):   # B：一个期次只扫一次（f01/f04/m01/b02 一起拿）
        if dest.is_file():
            return dest
        # 扫描做过但没有这个槽：可能是旧的 `.scanned` 标记（当时还没把 b02 收进批次），
        # 也可能是容器里确实没有 → 落到下面单槽再导一次确认，没有才进 _miss
    key = _key()
    if not key:
        return None
    SHARED.mkdir(parents=True, exist_ok=True)
    cmd = [str(CUE / 'cue4parse.exe'), '-i', str(ROOT / 'game'), '-k', key, *cue_env.args(),
           '-p', '*Variation2022/%s*' % name, '-o', str(SHARED), '-f', 'png', '-y']
    hidden = _hide_own_mods()
    rc = -1
    try:
        rc = subprocess.run(cmd, cwd=str(CUE), capture_output=True, timeout=180,
                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)).returncode
    finally:
        _restore_mods(hidden)
    found = [p for p in SHARED.rglob(name + '*.png') if not p.stem.endswith('_max')]
    found.sort(key=lambda p: (p.stem != name, p.name))
    if not found:
        if rc == 0:                     # 只有「跑成功但确实没有」才记缺图，超时/报错不记
            _miss_add(name)
        return None
    dest.write_bytes(found[0].read_bytes())
    return dest


def _is_dark(path):
    """f01 有时是纯黑占位层（0501 就是这样）。

    2026-11-29 v1.9.6：判据从「只看 R 通道均值」改成**亮度**（`L`）。
    旧写法会把「蓝/绿为主但 R 很低」的层误判成黑——实测 `89132382660721` 的卡级 f01 是
    双色纯蓝图 `(11,40,217)/(5,21,202)`，R 均值 8.6 就被当成黑层跳掉了。
    """
    try:
        im = _open(path).convert('L')
        from PIL import ImageStat
        return ImageStat.Stat(im).mean[0] < 12
    except Exception:                       # noqa: BLE001
        return True


HALF_BG = True           # True = 没有每卡底纹时，agent/设计级 m01 只铺上半张（下缘羽化），不 cover 铺满（2026-11-28 起默认开）
SKIP_STATIC_BG = False   # True = 预览不铺静态底图（配合「动态图时关闭静态背景」）

# 按卡种配置「开动效时是否关掉静态背景」——手填文件：本目录 skip-static-bg.json
SKIP_STATIC_FILE = HERE / 'skip-static-bg.json'
SKIP_STATIC_DEFAULT = {
    'Standard': False, 'Legendary': False, 'Trending-POTW': False, 'Trending-POTM': False,
    'Trending-POTS': False, 'Trending-POTD': True, 'Featured': False, 'Epic': True,
    'Epic-BigTime': False, 'Highlight': False, 'Highlight-ShowTime': True,
}
_SKIP_MEM = {'key': None, 'table': None, 'default': False}


def _skip_table():
    """读 skip-static-bg.json（按 mtime/size 自动重载）；坏了就用内置默认。"""
    try:
        st = SKIP_STATIC_FILE.stat()
        key = (round(st.st_mtime, 2), st.st_size)
    except OSError:
        key = None
    if _SKIP_MEM['key'] == key and _SKIP_MEM['table'] is not None:
        return _SKIP_MEM['table'], _SKIP_MEM['default']
    table = dict(SKIP_STATIC_DEFAULT)
    default = False
    try:
        data = json.loads(SKIP_STATIC_FILE.read_text('utf-8'))
        default = bool(data.get('default', False))
        for k, v in (data.get('types') or {}).items():
            if isinstance(v, bool):
                table[str(k)] = v
    except (OSError, ValueError):
        pass
    _SKIP_MEM.update(key=key, table=table, default=default)
    return table, default


def skip_static_for(card_type, fallback=None):
    """这个卡种开动效时要不要关静态底：True=关（动效铺满），False=保留静态底。

    优先读 `skip-static-bg.json` 的 `types`，没写的卡种用它的 `default`；
    文件不存在时才用 `fallback`（调用方自己的默认）。
    """
    table, default = _skip_table()
    t = card_type or ''
    if t in table:
        return bool(table[t])
    return bool(default if fallback is None else fallback)


def overlay_asset(card_id):
    """设计级花纹 `f04`（agent 级优先，其次设计默认）。

    实测：精选（0400）的绿色折角块、普卡/高光（0600）的红绿笔刷都在这层，
    它是**叠在底图上的半透明设计层**（用户 2026-11-28：精选背景 = 底图 + 联赛名/图标那套叠加）。
    """
    for fn in (agent_asset, shared_asset):
        try:
            p = fn(card_id, 'f04')
        except Exception:              # noqa: BLE001
            p = None
        if p and not _is_dark(p):
            return p
    return None


def _opaque_ratio(path):
    """不透明像素占比（alpha>=128）。用来区分「整张底图」和「框/花纹叠加层」。"""
    try:
        a = _open(path).convert('RGBA').getchannel('A')
        hist = a.histogram()
        return sum(hist[128:]) / float(sum(hist) or 1)
    except Exception:                 # noqa: BLE001
        return 0.0


_EPIC_BG = {}


def epic_design_bg(card_id):
    """Epic / BigTime（0x50 / 0x51）的**设计级整卡面 f04**：`<设计>_0_f04`。

    这两族很多卡的每卡 f01 是纯黑占位层（如 0501 的 1082 B 黑图），真正的共享静态底其实是
    设计级 f04（240×340 整张设计：0500 = 绿金 EPIC 框、0501 = BIG TIME 齿轮）。
    2026-11-28 用户指出「Epic 有共享静态背景、BT 也一样」，实测确认。
    """
    if not card_id:
        return None
    key = str(card_id)
    if key in _EPIC_BG:
        return _EPIC_BG[key]
    out = None
    try:
        b = (int(card_id) >> 40) & 0xFF
        if b in (0x50, 0x51):
            try:
                p = shared_asset(card_id, 'f04')     # 只取设计级；agent 级由 epic_agent_f04() 负责
            except Exception:          # noqa: BLE001
                p = None
            if p and not _is_dark(p) and not _is_stub_texture(p) and _opaque_ratio(p) >= 0.60:
                # 2026-11-29：加了不透明占比门槛。`0500_0_f04` 只有 36% 不透明、**中心 alpha=0**
                # ——它其实是金框叠加层，不是底图；以前当成「整卡面」贴上去，中间就是深色画布，
                # 看起来正是「静态背景不加载」。现在让 0500 落到 `_design_bg()`（底图 f01 + 花纹 f04）
                out = p
    except (TypeError, ValueError):
        out = None
    _EPIC_BG[key] = out
    return out


def _is_stub_texture(path):
    """占位/桩图判定：`0501_291_f04` 只有 3 KB、几乎全透明；`f01` 黑占位则是纯黑。
    只有覆盖率足够的才算“真素材”。"""
    try:
        im = _open(path).convert('RGBA')
        a = im.getchannel('A')
        hist = a.histogram()
        opaque = sum(hist[128:]) / float(sum(hist) or 1)
        return opaque < 0.30
    except Exception:                 # noqa: BLE001
        return True


# 没有自己的 f04 时要不要用设计级 `<设计>_0_f04` 兜底——手填文件：
# 本目录 design-fallback.json（按设计码，改完保存即生效）
DESIGN_FALLBACK_FILE = HERE / 'design-fallback.json'
DESIGN_FALLBACK_DEFAULT = {
    '0500': True,     # Epic：0500_0_f04 是通用 EPIC 底，保留
    '0501': False,    # BigTime：0501_0_f04 是 agent 0 那一期，不借给别的期（290 那类留深色）
}
_DESIGN_FB_MEM = {'key': None, 'table': None, 'default': False}


def _design_fallback_table():
    try:
        st = DESIGN_FALLBACK_FILE.stat()
        key = (round(st.st_mtime, 2), st.st_size)
    except OSError:
        key = None
    if _DESIGN_FB_MEM['key'] == key and _DESIGN_FB_MEM['table'] is not None:
        return _DESIGN_FB_MEM['table'], _DESIGN_FB_MEM['default']
    table = dict(DESIGN_FALLBACK_DEFAULT)
    default = False
    try:
        data = json.loads(DESIGN_FALLBACK_FILE.read_text('utf-8'))
        default = bool(data.get('default', False))
        for k, v in (data.get('designs') or {}).items():
            if isinstance(v, bool):
                table[str(k)] = v
    except (OSError, ValueError):
        pass
    _DESIGN_FB_MEM.update(key=key, table=table, default=default)
    return table, default


def agent_of(card_id):
    """卡号里的 agent（12 bit，十进制）；`0501_0_*` 就是 agent 0 那一期。"""
    try:
        return (int(card_id) >> 28) & 0xFFF
    except (TypeError, ValueError):
        return 0


def design_code_of(card_id):
    try:
        b = (int(card_id) >> 40) & 0xFF
        return '0%x0%x' % (b >> 4, b & 0xF)
    except (TypeError, ValueError):
        return ''


def _allow_design_fallback(card_id):
    table, default = _design_fallback_table()
    return bool(table.get(design_code_of(card_id), default))


_AGENT_F04 = {}


def epic_agent_f04(card_id):
    """agent 级整卡面 `<设计>_<agent>_f04`（每期一套，40 = 齿轮、291 = 3 KB 桩图）。"""
    if not card_id:
        return None
    key = str(card_id)
    if key in _AGENT_F04:
        return _AGENT_F04[key]
    out = None
    try:
        p = agent_asset(card_id, 'f04')
        if p and not _is_stub_texture(p) and not _is_dark(p):
            out = p
    except Exception:                 # noqa: BLE001
        out = None
    _AGENT_F04[key] = out
    return out


_FRAME_STILL = {}


def _is_agent_layer(layer):
    """`0501_283_f02_v` = agent 级；`0501_0_f05_v` / `0501_b08_v` = 设计级。"""
    return bool(re.match(r'^\d{4}_\d+_', layer or '')) and not re.match(r'^\d{4}_0_', layer or '')


def anim_bg_still(card_id, agent_only=False):
    """Epic / BigTime 的卡面底可能是**动态层（f02/f05 的某一帧）**，不是静态 png。

    2026-11-28 用游戏内截图核对（89136409091415）：背景的金色同心圆 = `0501_283_f02_v` 的一帧，
    不是 `0501_0_f04` 的齿轮、也不是 m01（m01 只是列表/横版图）。
    这里解一帧存到 `frames/anim-still/<层名>.png` 当静态底。
    `agent_only=True` 时只要 agent 级的那一层（Epic 这类没有 agent 级动画的卡会返回 None，
    好让设计级 f04 先顶上）。
    """
    if not card_id:
        return None
    key = (str(card_id), bool(agent_only))
    if key in _FRAME_STILL:
        return _FRAME_STILL[key]
    out = None
    try:
        b = (int(card_id) >> 40) & 0xFF
        if b in (0x50, 0x51):
            import anim_preview as ap
            layer = ap.background_layer(int(card_id))
            if layer and agent_only and not _is_agent_layer(layer):
                layer = None
            if layer:
                frames, _cached = ap.frames(layer)
                if frames:
                    d = HERE / 'frames' / 'anim-still'
                    d.mkdir(parents=True, exist_ok=True)
                    p = d / (layer + '.png')
                    if not p.is_file():
                        frames[0].save(p)
                    out = p
    except Exception:                 # noqa: BLE001
        out = None
    _FRAME_STILL[key] = out
    return out


def _apply_overlay(canvas, card_id, size):
    """把设计级花纹 f04 叠到底图上（没有就什么都不做）。"""
    import face

    p = overlay_asset(card_id)
    if not p:
        return False
    try:
        canvas.alpha_composite(face.bg_canvas(_open(p), size))
        return True
    except Exception:                  # noqa: BLE001
        return False


_DESIGN = {}


def design_layer(card_id, slot):
    """小图背景可用的设计层：每卡 → agent 级 → 设计默认；f01 跳过纯黑占位层。

    2026-11-28 用户要求「小图背景默认 m01，m01 缺失就用 f01」：
    `m01` 是卡面**上半张**的设计底纹（每卡 180×120；agent/设计级是整张），
    小图预览/出包把它 cover 进 180×180，作为 `_` 透明区的底。
    结果按 (卡号, 槽位) 记内存缓存，避免拖拽/切选项时反复跑 cue4parse。
    """
    key = (str(card_id), slot)
    if key in _DESIGN:
        return _DESIGN[key]
    found = None
    per = fetch_orig(card_id).get(slot)
    if per and not (slot == 'f01' and _is_dark(per)):
        found = per
    if found is None:
        for fn in (agent_asset, shared_asset):
            try:
                p = fn(card_id, slot)
            except Exception:          # noqa: BLE001
                p = None
            if p and not (slot == 'f01' and _is_dark(p)):
                found = p
                break
    _DESIGN[key] = found
    return found


# b02 里的「小图背景」原生窗口：240×340 画布右上那块 140×141（各设计/期次 bbox 完全一致）
B02_WINDOW = (89, 11, 229, 152)


def b02_asset(card_id):
    """原生列表小图背景：`<设计>_<agent>_b02`（240×340，设计级共享）。"""
    return design_layer(card_id, 'b02')


def small_bg_b02(card_id, size=(180, 180)):
    """原生小图背景 = `b02` 的右上窗口 `(89,11)-(229,152)` 铺满 `size`。

    2026-11-29 用户口径：`b02`（240×340）才是列表小图的原生背景，`m01`（180×120）是横版
    （466×342）的头像背景。b02 整张 cover 只会剩 24% 面积、其余透明，所以按**固定窗口**裁切
    （0501_0/0501_278/0400_0/0400_1/0400_43 实测 bbox 完全一致），裁出来基本是一块不透明整版。
    返回 PIL.Image；这张卡没有 b02 时返回 None。
    """
    from PIL import Image

    p = b02_asset(card_id)
    if not p:
        return None
    im = _open(p).convert('RGBA')
    if im.size != CANVAS:
        im = im.resize(CANVAS, Image.LANCZOS)
    return _cover(im.crop(B02_WINDOW), size)


# ---------------------------------------------------------------- 横版列表卡（3:2）

# 官方横版卡就是 **180×120（3:2）** 的小卡：`m01` 背景、`m06` 框、`m02` 都是这个尺寸；
# 「466×342」是量游戏内列表 tile 得到的（1.36:1，含 tile 边距），**不是卡面比例**。
# 2026-11-29 用户定：横版按官方 3:2，**预览就是原生 180×120（1:1）**。
LAND_UNIT = (180, 120)          # 官方横版小卡尺寸（所有 m* 层都是这个）
# 预览画布 = **原生 180×120 的 1.5 倍（270×180）**：坐标/字号常量仍按 180×120 写，渲染时统一
# 乘 1.5（`sx=w/180`），所以版式与原生完全同比例，只是**素材级**重绘一遍（字/图标/框都不是
# 事后放大，边缘更干净）。GUI 上仍标注「原生 180×120」。用户 2026-11-29 定。
LAND = (270, 180)
# 人物方框（180×120 坐标）：官方 `_`（180×180 方图）在小卡里只显示成**右侧 112×112 的方框**
# （作者工具 `portrait_kit\compose.py` 的 stock 布局说明），四周各留 4px：x 64–176、y 4–116。
LAND_BOX = (64, 4, 176, 116)


def land_window(size=LAND):
    """横版卡「右侧人物方框」的像素矩形 `(x0, y0, x1, y1)`：把 `LAND_BOX` 按画布等比放大。"""
    w, h = size
    uw, uh = LAND_UNIT
    x0, y0, x1, y1 = LAND_BOX
    return (int(round(x0 * w / float(uw))), int(round(y0 * h / float(uh))),
            int(round(x1 * w / float(uw))), int(round(y1 * h / float(uh))))


LAND_BG_COLOR = (16, 20, 24, 255)   # 横版画布底色（没有背景层时留这个深色）


def _flat(img, size=LAND, color=LAND_BG_COLOR):
    """把半透明图压成**不透明**画布（m01 实测 alpha 有 254 的像素，直接贴会露底）。"""
    from PIL import Image
    out = Image.new('RGBA', size, color)
    if img is not None:
        im = _open(img)
        out.alpha_composite(im if im.size == size else _cover(im, size))
    return out


_LAND_BG = {}               # 横版背景画布缓存（拖动时每帧都要，别重复解码 240×340 的 m01）
_LAND_BG_MAX = 8


def land_bg(card_id, size=LAND):
    """横版卡背景 = `m01`（每卡 → agent → 设计默认），缺失依次退 b02 窗口 / f01。

    `m01`（180×120、100% 不透明）就是横版小卡/列表卡的**背景图**，`_` 只占它右边那个
    方框（见 `ef27-card-face` §3.6.1）；这里把 m01 等比铺满画布（3:2），并压成不透明。
    结果按 `(卡号, 尺寸)` 缓存——背景只跟设计/期次走，拖动时不会变。
    """
    ck = (str(card_id), tuple(size))
    hit = _LAND_BG.get(ck)
    if hit is not None:
        return hit
    out = _land_bg_compute(card_id, size)
    if out is not None:
        if len(_LAND_BG) >= _LAND_BG_MAX:
            _LAND_BG.clear()
        _LAND_BG[ck] = out
    return out


def _land_bg_compute(card_id, size=LAND):
    p = design_layer(card_id, 'm01')
    if p:
        return _flat(p, size)
    b = small_bg_b02(card_id, size)
    if b is not None:
        return _flat(b, size)
    p = design_layer(card_id, 'f01')
    if p:
        return _flat(p, size)
    return None


# ---------------------------------------------------------------- 横版框 m06
#
# 实测（2026-11-29，cue4parse 导出全库 `*_m06*`）：m06 是**设计级/变体级共享的 180×120**，
# 不是每卡一张，而且各设计差别很大：
#   0100 / 0400 / 0500 / 0501 / 0600 / 0601 → 半透明框（alpha>200 占 10~14%），可叠；
#   0300 → **100% 不透明纯白**（当遮罩/上色模板用的，直接叠会盖住整张卡）；
#   0301 / 0302 → 全透明空图；0300_0_m06 是 360×240 的半透明放大版。
# 用户 2026-11-29 定：**只叠半透明的，纯白和空图跳过**。
FRAME_ALPHA_MIN = 0.02      # 低于这个 = 空图
FRAME_ALPHA_MAX = 0.70      # 高于这个 = 纯色遮罩（0300 那种）
_LAND_FRAME = {}


def _frame_ok(path):
    """这张 m06 能不能当"框"叠：半透明（alpha>200 的像素占 2%~70%）。"""
    try:
        from PIL import Image
        im = Image.open(str(path)).convert('RGBA')
        hist = im.getchannel('A').histogram()
        n = float(im.width * im.height)
        ratio = sum(hist[200:]) / n
        return FRAME_ALPHA_MIN <= ratio <= FRAME_ALPHA_MAX
    except Exception:                       # noqa: BLE001
        return False


def _design_frame(design):
    """设计级 `<设计>_m06`（不带 agent、不带卡号）；走 `_shared` 缓存 + 缺图负缓存。"""
    name = '%s_m06' % design
    dest = SHARED / (name + '.png')
    if dest.is_file():
        return dest
    if name in _miss():
        return None
    key = _key()
    if not key:
        return None
    SHARED.mkdir(parents=True, exist_ok=True)
    cmd = [str(CUE / 'cue4parse.exe'), '-i', str(ROOT / 'game'), '-k', key, *cue_env.args(),
           '-p', '*Variation2022/%s*' % name, '-o', str(SHARED), '-f', 'png', '-y']
    hidden = _hide_own_mods()
    rc = -1
    try:
        rc = subprocess.run(cmd, cwd=str(CUE), capture_output=True, timeout=180,
                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)).returncode
    finally:
        _restore_mods(hidden)
    found = [p for p in SHARED.rglob(name + '.png') if not p.stem.endswith('_max')]
    if not found:
        if rc == 0:
            _miss_add(name)
        return None
    try:
        dest.write_bytes(found[0].read_bytes())
    except OSError:
        return found[0]
    return dest


def land_frame(card_id):
    """横版框：`<设计>_m06` → `<设计>_<agent>_m06`；只要半透明的（纯白/空图跳过）。

    先试设计级：9 个设计码里有 6 个（0100/0400/0500/0501/0600/0601）是半透明框，
    0300 是纯白遮罩、0301/0302 是空图 → 会被 `_frame_ok` 挡掉；只有设计级用不了才去找变体级。
    """
    key = str(card_id)
    if key in _LAND_FRAME:
        return _LAND_FRAME[key]
    found = None
    try:
        b = (int(card_id) >> 40) & 0xFF
        p = _design_frame('0%x0%x' % (b >> 4, b & 0xF))
        if p and _frame_ok(p):
            found = p
        if found is None:
            p = agent_asset(card_id, 'm06')
            if p and _frame_ok(p):
                found = p
    except Exception:                       # noqa: BLE001
        found = None
    _LAND_FRAME[key] = found
    return found


def _blend(canvas, im, x, y):
    """把 `im` 叠到 canvas 的 (x,y)，**超出边界自动裁**（拖动/放大后人像会出框）。"""
    if im.mode != 'RGBA':                   # 替换图是 RGB(JPG) 时 alpha_composite 会报 images do not match
        im = im.convert('RGBA')
    x, y = int(round(x)), int(round(y))
    sx, sy = max(0, -x), max(0, -y)
    dx, dy = max(0, x), max(0, y)
    w = min(im.width - sx, canvas.width - dx)
    h = min(im.height - sy, canvas.height - dy)
    if w <= 0 or h <= 0:
        return
    canvas.alpha_composite(im.crop((sx, sy, sx + w, sy + h)), (dx, dy))

def land_preview(card_id, image=None, size=LAND, bg=None, row=None, text=True, frame=True,
                 layout=None, fill=False):
    """横版列表卡（官方 180×120，1:1）预览：`m01` 背景 + 右侧人物方框 + `m06` 框 + OVR/位置/队徽。

    `image` 给**替换后**的 `_`（不给就用原版）；`bg` 可指定背景（PIL 图/路径/颜色元组），
    不给走 `land_bg()`（m01 → b02 → f01）。`frame=False` 不叠 m06。
    `text=False` 只出图不写字（纯观感对照）。卡片展示信息走 `render.card_row()`，也可用 `row=` 注入。

    比例：官方横版卡是 180×120（3:2），`_`（180×180 方图）只显示在右侧 112×112 的方框里
    （`LAND_BOX`）；m06 同为 180×120，直接按同一比例铺满，不变形。
    `fill=True`：自制/工坊卡那套——`_` **非等比拉满**整块 180×120（游戏里会有纵向拉伸），
    m06 框与 OVR/位置/队徽文字照官方逻辑继续叠。
    """
    from PIL import Image
    import face as _face

    if image is None:
        image = fetch_orig(card_id).get('_')
    # fill=True（自制/工坊卡）：`_` 非等比拉满整块横版，没有背景层可铺，跳过 land_bg 的容器查询
    back = None if fill else (bg if bg is not None else land_bg(card_id, size))
    if fill:
        canvas = Image.new('RGBA', size, (12, 14, 20, 255))
    elif isinstance(back, tuple):
        rgba = back if len(back) == 4 else (back[0], back[1], back[2], 255)
        canvas = Image.new('RGBA', size, rgba)
    else:
        canvas = _flat(back, size)
    if image is not None and fill:
        # 拉满 + 拖拽/缩放（自制卡横版和官方一样能拖：layout['land'] 优先，退回 layout['_']）
        src = _face.source_image(image)
        lay = (layout or {}).get('land') or (layout or {}).get('_') or {}
        zoom = max(0.05, float(lay.get('zoom', 1.0) or 1.0))
        dx = float(lay.get('dx', 0) or 0)
        dy = float(lay.get('dy', 0) or 0)
        W, H = size
        w = max(1, int(round(W * zoom)))
        h = max(1, int(round(src.height * (w / float(src.width)))))
        head = src.resize((w, h), Image.LANCZOS)
        _blend(canvas, head, (W - w) / 2.0 + dx * W / 180.0, (H - h) / 2.0 + dy * H / 180.0)
    elif image is not None:
        x0, y0, x1, y1 = land_window(size)
        bw, bh = x1 - x0, y1 - y0
        # 布局：和小图 `_` **共用同一个 layout['_']**（zoom/dx/dy 都是 180 空间单位），
        # 因为横版人像用的就是同一张 `_` 纹理——在横版里拖/缩，等于改 `_` 的取景。
        # 独立坐标系：优先用横版自己的 layout[''land'']；没有才退回小图的 _（兼容旧调用）
        lay = (layout or {}).get('land') or (layout or {}).get('_') or {}
        zoom = max(0.05, float(lay.get('zoom', 1.0) or 1.0))
        dx = float(lay.get('dx', 0) or 0)
        dy = float(lay.get('dy', 0) or 0)
        # 拖动时每帧都会进来：源图走 `face.source_image()`（解码一次 + 预缩 480），
        # 别在这里 `Image.open`——1024² 的替换图每帧要 17 ms，2048² 要 52 ms（2026-11-29 实测）
        src = _face.source_image(image)
        w = max(1, int(round(bw * zoom)))
        h = max(1, int(round(src.height * (w / float(src.width)))))
        head = src.resize((w, h), Image.LANCZOS)
        # **必须裁到方框内**：人像放大/拖动后超出 112×112 的部分不能盖到卡面其他区域
        box = Image.new('RGBA', (bw, bh), (0, 0, 0, 0))
        _blend(box, head, (bw - w) / 2.0 + dx * bw / 180.0,
               (bh - h) / 2.0 + dy * bh / 180.0)
        canvas.alpha_composite(box, (x0, y0))
    if frame:
        fp = land_frame(card_id)
        if fp:
            im = _open(fp).convert('RGBA')
            canvas.alpha_composite(im if im.size == size else im.resize(size, Image.LANCZOS))
    if not text:
        return canvas
    import cardface
    import render as _r
    info = row if row is not None else _r.card_row(card_id)
    bw = max(10, int(round(cardface.LAND_BADGE[2] * size[0] / 180.0)))
    badge = None
    try:
        if info.get('club') not in (None, '', '0'):
            badge = _r.emblem(info['club'])
            if badge is not None:
                badge = badge.resize((bw, bw), Image.LANCZOS)
    except Exception:                          # noqa: BLE001
        badge = None
    if badge is None and info.get('nt'):
        try:
            raw = _r.flag(info.get('nation'))
            badge = _r.flag_badge(raw, bw) if raw is not None else None
        except Exception:                      # noqa: BLE001
            badge = None
    # 横版彩色卡框（T_MiniCardFrame*）：含增能底板外面的花纹，画在底板之上、文字之下
    try:
        overlay = cardface.land_frame_overlay(info.get('type'), size,
                                              row=_r.frame_row(card_id),
                                              flat=_r.frame_flat(card_id),
                                              boosters=bool(info.get('boosters')))
    except Exception:                          # noqa: BLE001
        overlay = None
    out = cardface.decorate_land(canvas, info.get('type'), size, info, badge=badge,
                                 boosters=bool(info.get('boosters')), overlay=overlay)
    # 增能图标：和竖版同一套逻辑/素材（原生 104px `CmnIconBooster_*`），只换几何
    try:
        out = _r.draw_boosters(out, info, size, slots=cardface.LAND_SLOTS,
                               unit=cardface.LAND, single_dx=cardface.LAND_SINGLE_DX)
    except Exception:                          # noqa: BLE001
        pass
    return out


def _shared_bg(canvas, card_id, size):
    """**本期（agent）自己的**底图：`<设计>_<agent>_f01` → `<设计>_<agent>_m01`。

    这是本卡所属期次自己的底纹，不是别期的图，所以**不受 `design-fallback.json` 约束**。
    2026-11-28 修：以前整段 `_shared_bg` 被 `_allow_design_fallback()` 挡住，
    而那份表只列了 0500，导致 POTM/POTS/Featured/Highlight 等卡种只要没有每卡 f01
    就退成纯深色（「静态背景加载不出来」）。

    注意：agent 级的 m01 是**完整一张**（如 Kepa 的 Arsenal 泡泡底），直接铺，
    不能再按"上半张 + 旋转 180"去拼——拼了会重复一遍花纹（2026-11-28 用户指出）。
    只有每卡自己的 m01（0501 Messi 那种）才是半张；`HALF_BG=True` 时 m01 按宽度铺上半张、下缘羽化。
    """
    import face

    for slot, use in (('f01', 'f01'), ('m01', 'm01')):
        p = agent_asset(card_id, slot)
        if p:
            if slot == 'f01' and not _is_dark(p):
                canvas.alpha_composite(face.bg_canvas(_open(p), size), (0, 0))
                return True
            if slot == 'm01':
                canvas.alpha_composite(face.bg_canvas(_open(p), size, half=HALF_BG), (0, 0))
                return True
    return False


_EPIC_PERIOD_BG = {}

# 「本期 f01 是纯黑占位」时的策略：本目录 `black-f01.json`（改完保存即生效）。
# 2026-11-29 用户要求：**读到纯黑 f01 就直接跳过、不再往下找**，而且纯黑层不进渲染。
BLACK_F01_FILE = HERE / 'black-f01.json'
_BLACK_F01_MEM = {'key': None, 'mode': 'stop', 'types': frozenset()}


def black_f01_policy():
    """返回 `(mode, types)`：
    - `mode='stop'`（默认）：本期 f01 是纯黑占位 → 判定这一期没有静态底，直接留深色，**不再往下借**
      （不试 f04 / m01 / 设计级 / 动效帧）；
    - `mode='continue'`：只跳过这一层，继续按原链找；
    - `types` 非空时只对这些卡种生效（如 `["Epic"]`）。
    """
    try:
        st = BLACK_F01_FILE.stat()
        key = (round(st.st_mtime, 2), st.st_size)
    except OSError:
        key = None
    if _BLACK_F01_MEM['key'] == key:
        return _BLACK_F01_MEM['mode'], _BLACK_F01_MEM['types']
    mode, types = 'stop', frozenset()
    try:
        data = json.loads(BLACK_F01_FILE.read_text('utf-8'))
        mode = str(data.get('mode') or 'stop').strip().lower()
        types = frozenset(str(t) for t in (data.get('types') or []))
    except (OSError, ValueError):
        pass
    _BLACK_F01_MEM.update(key=key, mode=mode, types=types)
    return mode, types


def is_black_f01(path):
    """纯黑 f01 占位层：导出后就是 1,082 B、RGB 全 0（`0500_316_f01` 那种）。
    先按大小快速判（不解码），大小不对再解码算均值。"""
    if not path:
        return False
    try:
        if os.path.getsize(str(path)) <= 1200:
            return True
    except OSError:
        return False
    return _is_dark(path)


def black_f01_stop(card_id, card_type=None):
    """本期 f01 是纯黑占位、且策略为 stop 时返回 True（调用方应直接留深色，不再往下找）。

    2026-11-29 追加：**自制卡**（agent≥4000）没有官方静态底，立绘只有抠图时也算「没有底」——
    否则它还会去借设计级 `0500_0_f01`，和官方「纯黑 f01」的处理不一致。
    （自制卡的整卡面模式走的是 `orig['f01']`，在调用本函数之前就已经贴上了，不受影响。）
    """
    if not card_id:
        return False
    mode, types = black_f01_policy()
    if mode != 'stop':
        return False
    if types and str(card_type or '') not in types:
        return False
    try:
        f = agent_asset(card_id, 'f01')
    except Exception:                        # noqa: BLE001
        return False
    if f is None and agent_of(card_id) >= 4000:
        return True                          # 自制卡：没有官方本期底
    return is_black_f01(f)

# Epic 静态底「截一帧动效 f02 当兜底」的开关：本目录 `epic-anim-still.json`（改完保存即生效）。
# 2026-11-29 用户要求先禁用（默认 false）；true 时才在「本期 f01 是黑占位/缺失」时解一帧 f02。
ANIM_STILL_FILE = HERE / 'epic-anim-still.json'
_ANIM_STILL_MEM = {'key': None, 'on': False}


def anim_still_enabled():
    """要不要用「动效 f02 解一帧」当 Epic 静态底（`epic-anim-still.json` 的 `enabled`，默认 false）。"""
    try:
        st = ANIM_STILL_FILE.stat()
        key = (round(st.st_mtime, 2), st.st_size)
    except OSError:
        key = None
    if _ANIM_STILL_MEM['key'] == key:
        return _ANIM_STILL_MEM['on']
    on = False
    try:
        data = json.loads(ANIM_STILL_FILE.read_text('utf-8'))
        on = bool(data.get('enabled', False))
    except (OSError, ValueError):
        on = False
    _ANIM_STILL_MEM.update(key=key, on=on)
    return on


def _size_is(path, size):
    try:
        return _open(path).size == tuple(size)
    except Exception:                        # noqa: BLE001
        return False


def epic_period_bg(card_id):
    """Epic(0x50) **本期自己的**静态底：`<设计>_<agent>_f01` → 动效层 f02 解一帧。

    2026-11-29 加：新签版权那批 Epic 是**统一设计**——一套图被一整批卡共用，实测：
      - `0500_315` / `0500_319` 的 `f01` 是 176 KB 真底（两者 md5 完全相同，边缘绿、角落深）；
      - `0500_316` / `0500_318` 的 `f01` 是 1082 B 纯黑占位（md5 也完全相同），真美术只在动效层
        `0500_316_f02_v`（解出的帧 100% 不透明）。
    原来 `compose_layers()` 把**设计级** `0500_0_f04` 排在本期 `f01` 前面，而那一层只有 36% 不透明、
    中心 alpha=0（是金框，不是底图）→ 中间的深色画布一直露着，预览看起来就是「静态背景不加载」。
    这里把本期自己的底提到设计级之前；BigTime(0x51) 不动，保持原链路。

    动效帧按**层名**缓存（`frames/anim-still/<层名>.png`），一整批卡只解一次（首次约 2 s，需 ffmpeg）。
    """
    if not card_id:
        return None
    key = (str(card_id), anim_still_enabled())    # 开关一变就重新判定，不吃旧缓存
    if key in _EPIC_PERIOD_BG:
        return _EPIC_PERIOD_BG[key]
    out = None
    try:
        if ((int(card_id) >> 40) & 0xFF) != 0x50:
            out = None
        else:
            f = agent_asset(card_id, 'f01')
            if f and _size_is(f, CANVAS) and not _is_dark(f):
                out = f
            elif agent_of(card_id) >= 4000:
                # 自制/工坊卡没有官方动效层，别去借设计级 `_0_f02_v`（会白解 2 秒、还拿错底）
                out = None
            elif anim_still_enabled():
                out = anim_bg_still(card_id, agent_only=True)
            else:
                out = None          # 开关关着：不截帧，交给后面的设计级 f01 + 花纹兜底
                # 不再用 `b02` 兜底：`0500_316_b02` 有 76% 全透明、中心 alpha=0，
                # 它是小卡片（180×180）的叠加层，不是 240×340 的底图（2026-11-29 实测）
    except Exception:                        # noqa: BLE001
        out = None
    _EPIC_PERIOD_BG[key] = out
    return out


def _design_bg(canvas, card_id, size):
    """**借设计级**底图（agent 0 那一期的 `<设计>_0_f01` / `_0_m01`）。

    这才是 `design-fallback.json` 该管的范围——借别期的图会带出「这不是这一期」的花纹
    （290 那类），所以由那张表按设计码逐个放行。命中后调用方会再叠一层设计花纹
    `_apply_overlay()`（与以前 0500 的行为一致）。
    """
    import face

    if not _allow_design_fallback(card_id):
        return False
    f = shared_asset(card_id, 'f01')
    if f and not _is_dark(f):
        canvas.alpha_composite(face.bg_canvas(_open(f), size), (0, 0))
        return True
    m = shared_asset(card_id, 'm01')
    if m:
        canvas.alpha_composite(face.bg_canvas(_open(m), size, half=HALF_BG), (0, 0))
        return True
    return False


STADIUM = HERE / 'frames' / 'shared' / '0600_0_f01.png'


def _stadium_bg():
    """普卡固定底（球场看台）：设计默认的 `0600_0_f01_<例子卡号>_`。"""
    found = sorted((HERE / 'frames' / 'shared').glob('0600_0_f01*.png'))
    return found[0] if found else None


def _standard_canvas(card_id, orig, overrides, size):
    """普卡版式 = 共享静态底 + `_` 直接当头像层 + 名字条/星级/e 标志。

    用户 2026-11-28 对照截图说明：普卡的「小头像」就是 `_`（有些卡的头像圈、彩色弧线、
    六边形底纹已经烘在 `_` 里），大图也是这些已有元素组合出来的，**不要自己画圆、也不要加白圈**。
    """
    import face
    from PIL import Image

    canvas = Image.new('RGBA', size, (24, 26, 34, 255))
    bg = shared_asset(card_id, 'f01')
    if not (bg and not _is_dark(bg)):
        bg = _stadium_bg()
    if bg:
        canvas.paste(face.bg_canvas(_open(bg), size), (0, 0))
    photo = overrides.get('_') or orig.get('_')
    if photo:
        side = int(0.52 * size[0])
        img = face.bg_canvas(_open(photo), (side, side))
        # 头像在卡面右上：圆心 ~ (0.68W, 0.26H)
        canvas.alpha_composite(img, (int(0.68 * size[0]) - side // 2,
                                     int(0.26 * size[1]) - side // 2))
    return canvas


# f09 里烘好的日期文字所在条带（240×340 下实测 x77..162 / y217..241，读过的 191 张都在这）
DATE_BAND = (0.29, 0.62, 0.70, 0.735)
_DATE_BASE = {}          # (卡号, f09 路径, 尺寸) -> 擦掉旧日期的底图


def _strip_baked_date(img):
    """擦掉 f09 上烘好的旧日期。

    - 「纯日期」f09（不透明像素全在日期带内，绝大多数卡）→ 整条带清空，连
      描边/抗锯齿一起擦掉，免得新日期周围留一圈旧字灰边；
    - 「贴纸 + 日期」f09（如 `89129966765504`，美术铺到日期带外）→ 只清带里
      「近中性、够亮」的日期字，贴纸美术保留。
    """
    from PIL import Image

    im = img.convert('RGBA')
    if im.size != CANVAS:
        im = im.resize(CANVAS, Image.LANCZOS)
    w, h = im.size
    x0, y0 = int(DATE_BAND[0] * w), int(DATE_BAND[1] * h)
    x1, y1 = int(DATE_BAND[2] * w), int(DATE_BAND[3] * h)
    px = im.load()
    # 先看带外有没有不透明像素
    outside = 0
    for y in range(h):
        if y0 <= y < y1:
            continue
        for x in range(w):
            if px[x, y][3] > 8:
                outside += 1
                if outside > 32:
                    break
        if outside > 32:
            break
    for y in range(y0, y1):
        for x in range(x0, x1):
            r, g, b, a = px[x, y]
            if a <= 8:
                continue
            if outside == 0:
                px[x, y] = (r, g, b, 0)          # 纯日期层：整条带都清
                continue
            lum = 0.299 * r + 0.587 * g + 0.114 * b
            if lum > 110 and max(r, g, b) - min(r, g, b) < 60:
                px[x, y] = (r, g, b, 0)          # 贴纸层：只清白色日期字
    return im


def date_f09(orig, overrides, text, size=CANVAS, card_id=None):
    """合成「日期角标」层：f09 原美术（旧日期擦掉）+ 新日期文字。

    2026-11-29 用户报「用日期输入框会让原图日期角标消失 / 替换失败」：
    以前 `DATE_TEXT` 一有值就整层跳过 f09，像 `89129966765504` 这种
    f09 = 大贴纸 + 日期（bbox 14,115~235,261，85% 像素在日期带外）的卡，
    贴纸会整块消失、只剩一行日期。现在只擦日期带里的白色字，其余美术保留。
    用户自己换过 f09 的（`overrides['f09']`）不擦，直接把日期画上去。
    擦完的底图按 (卡号, 路径, 尺寸) 缓存——拖动大图时每帧都会来取。
    """
    import render as _render
    from PIL import Image

    overrides = overrides or {}
    src = overrides.get('f09')
    if src is not None:
        base = _open(src).convert('RGBA')
        if base.size != size:
            base = base.resize(size, Image.LANCZOS)
    elif orig.get('f09'):
        key = (str(card_id or ''), str(orig['f09']), size)
        base = _DATE_BASE.get(key)
        if base is None:
            base = _strip_baked_date(_open(orig['f09']))
            if base.size != size:
                base = base.resize(size, Image.LANCZOS)
            if len(_DATE_BASE) > 64:
                _DATE_BASE.clear()
            _DATE_BASE[key] = base
    else:
        base = Image.new('RGBA', size, (0, 0, 0, 0))
    db = _render.draw_date_badge(text, size)
    if db is not None:
        base = base.copy()
        base.alpha_composite(db)
    return base


def compose_layers(orig, overrides, size=CANVAS, text=True, card_id=None, full=False, layout=None,
                   date=True, row=None, skip_bg_fallback=False):
    """底纹 → 人物 → 角标 →（完全渲染：卡框/OVR/位置/队徽/星级）→ 文字。

    orig/overrides 都是 {槽位: 图路径或 PIL.Image}。替换图走 `face.prepare()`（与出包同一函数），
    所以预览就是写进容器的那张像素；原版层已经是游戏里的最终画布，直接叠，不再二次构图。
    `row=` 透传给 `render.render()`（加卡器预览的那张卡还没进 gameplayers）。
    """
    import face
    from PIL import Image
    # 普卡（type code 0x00）才是「固定底 + 方形照片框」那套版式；
    # 不能按「有没有 `_l`」判——POTW(0300)/POTM(0301) 的 f01 是整张卡面、本来就没有 `_l`，
    # 按旧条件会被误判成普卡（2026-11-28 用户反馈）
    if card_id and full and _is_standard_card(card_id) and not (overrides.get('_l') or orig.get('_l')):
        import render
        # 普卡版式没有日期角标层（名字条会盖住 y222~239 这一带），别画成半截鬼影
        return render.render(_standard_canvas(card_id, orig, overrides, size), card_id,
                             size, layout='std', date=False, row=row)
    canvas = Image.new('RGBA', size, (18, 20, 26, 255))

    if skip_bg_fallback:
        # 本工坊卡没填 f01 时，不要借设计/agent 的 f04/m01 当底图：
        # 那些层可能是整卡舞台/花纹，会把空底纹预览整个盖住。
        canvas = Image.new('RGBA', size, (0, 0, 0, 0))
    elif SKIP_STATIC_BG:
        # 动态背景开着并且勾了「动态图时关闭静态背景」：底图整段跳过，画布留成非透明深色，
        # 由调用方（GUI 的 anim composite）把动效帧铺上去。卡框/文字仍由 render 画。
        canvas = Image.new('RGBA', size, (12, 14, 20, 255))
    else:
        # 用户换的 f01 一律照用；**原版 f01 若是纯黑占位层**（0501 常见，1 KB、meanL=0）就跳过，
        # 否则整张卡变黑、开动效时看着像「静态背景没了」——2026-11-28 用户反馈两张 BT 梅西就是这样。
        bg = overrides.get('f01')
        if bg:
            canvas.paste(face.bg_canvas(_open(bg), size), (0, 0))
        elif orig.get('f01') and not _is_dark(orig['f01']):
            canvas.paste(face.bg_canvas(_open(orig['f01']), size), (0, 0))
        elif card_id and black_f01_stop(card_id, (row or {}).get('type')):
            # 本期 f01 是纯黑占位（1 KB）→ 判定这一期**没有静态底**：直接留深色，不再往下借
            # （2026-11-29 用户要求：读到纯黑 f01 就跳过、不再往下找，纯黑层也不进渲染）
            canvas.paste(Image.new('RGBA', size, (12, 14, 20, 255)), (0, 0))
        elif card_id and epic_agent_f04(card_id):
            # 每期（agent）自己的整卡面 f04 —— 40 那期就是齿轮，和设计级 f04 不是同一张（sha1 不同）
            canvas.paste(face.bg_canvas(_open(epic_agent_f04(card_id)), size), (0, 0))
        elif card_id and epic_period_bg(card_id):
            # 本期自己的静态底（f01 → f02 解一帧）。新签版权那批「统一设计」Epic 靠这条，
            # 必须排在设计级 0500_0_f04 前面，否则会被通用金框（中心透明）盖掉（2026-11-29）
            _pb = epic_period_bg(card_id)
            canvas.paste(face.bg_canvas(_open(_pb), size), (0, 0))
            if '_0_f01' in _pb.stem:
                # 借的是设计级（agent 0）底图 → 补一层设计花纹，和 `_design_bg()` 保持一致
                _apply_overlay(canvas, card_id, size)
        elif card_id and _allow_design_fallback(card_id) and epic_design_bg(card_id):
            # 设计级 `<设计>_0_f04`：只在 agent 0（或显式打开 AGENT_FALLBACK_TO_DESIGN）时用
            canvas.paste(face.bg_canvas(_open(epic_design_bg(card_id)), size), (0, 0))
        elif card_id and _design_bg(canvas, card_id, size):
            # 借了设计级（agent 0）的**底图 f01**，补一层设计花纹 f04 才完整。
            # 2026-11-29 起排在 `_shared_bg` 之前：Epic 没有本期底时宁可拿设计级底图 + 金框，
            # 也不要先吃 agent 级 m01（那只是 180×120 的列表底，拉伸了像糊图）
            _apply_overlay(canvas, card_id, size)
        elif card_id and _shared_bg(canvas, card_id, size):
            # 本期自己的 agent 级底纹：已经是这张卡所属期次的美术，不需要再叠设计花纹
            pass
        elif card_id:
            # 这一期没有自己的静态底：留深色，不借 agent 0 / 别期的图（290 那类）
            canvas.paste(Image.new('RGBA', size, (12, 14, 20, 255)), (0, 0))
        else:
            _gradient(canvas, size)

    # 人物层：**换过的 `_l` 和原版 `_l` 走同一条 `face.portrait_canvas`**（1.02 倍 + 上移 2.5% +
    # 拖动/缩放）。2026-11-29 用户要求「大图不换图也能拖」，所以原版也吃 `layout['_l']`；
    # 默认 layout（zoom 1 / dx 0 / dy 0）与旧的原版分支只差 ≤1 px 取整，视觉不可见。
    # `layout=None`（「原版」那一栏 / 动效底座）仍然画未调整的原图。
    person_src = overrides.get('_l') or orig.get('_l')
    if person_src:
        lay = (layout or {}).get('_l') or {}
        canvas.alpha_composite(face.portrait_canvas(
            _open(person_src), size, zoom=lay.get('zoom', 1.0),
            dx=lay.get('dx', 0), dy=lay.get('dy', 0)))

    # 日期角标：GUI 填了就用自绘的（见 render.draw_date_badge）。**不再整层跳过 f09**：
    # 有些卡的 f09 是「大贴纸 + 日期」（如 89129966765504，bbox 14,115~235,261、85% 像素在
    # 日期带外），整层跳过会让贴纸消失、只剩一行日期。现在只擦旧日期文字、保留其余美术。
    # `date=False` 是「原版」那一栏：永远保留原样（不改 f09、不叠自绘）。
    import render as _render
    date_on = bool(date and _render.DATE_TEXT)
    if date_on:
        canvas.alpha_composite(date_f09(orig, overrides, _render.DATE_TEXT, size, card_id=card_id))
    else:
        extra = overrides.get('f09') or orig.get('f09')
        if extra:
            canvas.alpha_composite(_open(extra).convert('RGBA').resize(size, Image.LANCZOS))

    if card_id and full:
        import render
        # 日期已经在上面合成进画布了（f09 层），这里别再画第二遍
        return render.render(canvas, card_id, size, date=False, row=row)
    if text and card_id:
        info = card_info(card_id)
        canvas = compose_card.draw_text(canvas, info)
    return canvas


_INFO = {}


def _is_standard_card(card_id):
    """普卡 = 卡号高位字节 0x00（只有 `_` 小图，没有 `_l`/设计层）。"""
    try:
        return ((int(card_id) >> 40) & 0xFF) == 0x00
    except (TypeError, ValueError):
        return False


def person_mask(card_id, size=CANVAS, image=None, layout=None):
    """人物在卡面上的**实际**位置/尺寸的 alpha 遮罩（240×340）。

    必须和 `compose_layers` 里画人物的变换完全一致，否则动效层会从人物边缘"漏"进来，
    看起来像没贴身的描边 / 旧人物轮廓的影子。
    - `image=None`：原版 `_l`（和 compose_layers 里原版那条分支同一套 1.02 倍 + 上移 2.5%）；
    - 传 `image`（+`layout`）：**换过的** `_l`。换图/拖动大图后必须用这一份，
      否则动效仍按原人物轮廓合成，旧人物的轮廓会以阴影形式留在画面上（T12）。
    """
    from PIL import Image

    if image is not None:
        import face
        lay = (layout or {}).get('_l') or {}
        layer = face.portrait_canvas(image, size, zoom=lay.get('zoom', 1.0),
                                     dx=lay.get('dx', 0), dy=lay.get('dy', 0))
        return layer.getchannel('A')

    p = fetch_orig(card_id).get('_l')
    if not p:
        return None
    import face
    # 与 `compose_layers` 的原版分支**同一条变换**（默认 layout）：差 1 px 就会让动效
    # 从人物边缘漏进来，头肩出现一圈"没贴身"的重影。
    return face.portrait_canvas(p, size).getchannel('A')


def card_info(card_id):
    """compose_card.card_info 每次都会整库复制一份存档，这里按卡缓存一次。"""
    key = str(card_id)
    if key not in _INFO:
        _INFO[key] = compose_card.card_info(key)
    return _INFO[key]


def _gradient(canvas, size):
    from PIL import Image
    w, h = size
    px = Image.new('RGBA', size)
    data = px.load()
    for y in range(h):
        for x in range(0, w, 4):
            t = (x / float(w) + y / float(h)) / 2.0
            c = (int(30 + 60 * t), int(34 + 40 * t), int(50 + 30 * t), 255)
            for dx in range(4):
                if x + dx < w:
                    data[x + dx, y] = c
    canvas.paste(px, (0, 0))


def _place_person(canvas, img):
    """人物层：整卡画布就整张叠；纯抠图则按整高、贴底、居中。"""
    if img.size == canvas.size:
        canvas.alpha_composite(img.convert('RGBA'))
        return
    h = canvas.height
    w = max(1, round(img.width * h / float(img.height)))
    canvas.alpha_composite(img.convert('RGBA').resize((w, h), Image.LANCZOS),
                           ((canvas.width - w) // 2, 0))


def pair_of(before, after, out_size=CANVAS, out=None):
    """把「原版 / 新版」两张卡面拼成并排对比图。

    `compare()` 和 GUI 的大图拖动实时预览共用同一套几何（间距 12、顶部 26 + 两个标签），
    改这里就等于两边一起改。
    """
    from PIL import Image, ImageDraw

    gap, top = 12, 26
    pair = Image.new('RGBA', (out_size[0] * 2 + gap, out_size[1] + top), (24, 26, 32, 255))
    pair.alpha_composite(before.convert('RGBA'), (0, top))
    pair.alpha_composite(after.convert('RGBA'), (out_size[0] + gap, top))
    d = ImageDraw.Draw(pair)
    font = _font(15)
    d.text((6, 4), '原版', font=font, fill=(180, 184, 196, 255))
    d.text((out_size[0] + gap + 6, 4), '新版', font=font, fill=(120, 230, 160, 255))
    if out:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        pair.save(out)
    return pair


def compare(card_id, overrides=None, out=None, out_size=CANVAS, full=True, layout=None):
    """出「原版 / 新版」并排对比图。返回 (before, after, 对比图)。"""
    overrides = overrides or {}
    orig = fetch_orig(card_id)
    if orig.get('f01') and _is_black_path(orig['f01']):
        orig = dict(orig)
        orig['f01'] = None            # 纯黑 f01 不用，退回渐变底
    # 「原版」那一栏不换 f09、不叠自绘日期；但**预览开关（关静态底等）两边同时生效**。
    before = compose_layers(orig, {}, out_size, text=True, card_id=card_id, full=full, date=False)
    after = compose_layers(orig, overrides, out_size, text=True, card_id=card_id, full=full,
                           layout=layout)
    pair = pair_of(before, after, out_size, out)
    return before, after, pair


def _font(size):
    from PIL import ImageFont
    for name in ('msyhbd.ttc', 'msyhl.ttc', 'arial.ttf'):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def small_preview(card_id, image=None, out=None, layout=None, fill=None):
    """180×180 列表小图预览：新图/原版 `_` 都走同一个 `face.small_canvas`，fill 照样垫底。

    2026-11-28：以前 image=None 时直接 resize 原版 `_`，选了「m01 底纹」小图也不变
    （看着像没渲染）。现在没换图也把 fill 烘进去，选背景立刻可见。
    """
    import face
    if image is None:
        orig = fetch_orig(card_id)
        image = orig.get('_')
        if not image:
            return None
    lay = (layout or {}).get('_') or {}
    img = face.small_canvas(image, fill=fill, zoom=lay.get('zoom', 1.0),
                            dx=lay.get('dx', 0), dy=lay.get('dy', 0),
                            fill_zoom=lay.get('fill_zoom', 1.0),
                            fill_dx=lay.get('fill_dx', 0), fill_dy=lay.get('fill_dy', 0))
    if out:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        img.save(out)
    return img


def main():
    ap = argparse.ArgumentParser(description='卡面对比预览')
    ap.add_argument('card_id')
    ap.add_argument('--bg')
    ap.add_argument('--portrait')
    ap.add_argument('--small')
    ap.add_argument('--extra')
    ap.add_argument('--out')
    ap.add_argument('--fetch-only', action='store_true')
    ap.add_argument('--land', action='store_true', help='顺带出横版卡 180×120 预览（land_180.png）')
    ap.add_argument('--plain', action='store_true', help='不套卡框/文字，只看层叠加')
    args = ap.parse_args()

    try:
        print(layers.describe(args.card_id))
    except layers.UnknownCard as exc:
        raise SystemExit(str(exc))
    print()

    if args.fetch_only:
        found = fetch_orig(args.card_id, quiet=False)
        for k in ('f01', 'f09', '_l', '_'):
            print('  %-4s %s' % (k, found.get(k).name if found.get(k) else '-'))
        return 0

    overrides = {}
    for slot, value in (('f01', args.bg), ('_l', args.portrait), ('f09', args.extra)):
        if value:
            if not Path(value).is_file():
                raise SystemExit('找不到图片：%s' % value)
            overrides[slot] = value

    out = Path(args.out) if args.out else HERE / 'cards' / args.card_id
    before, after, pair = compare(args.card_id, overrides, out / 'compare.png', full=not args.plain)
    print('  对比图:', out / 'compare.png')
    if args.small:
        p = small_preview(args.card_id, args.small, out / 'small_180.png')
        print('  小图预览:', out / 'small_180.png')
    if args.land:
        p = out / 'land_180.png'
        p.parent.mkdir(parents=True, exist_ok=True)
        land_preview(args.card_id, overrides.get('_') or args.small).save(p)
        print('  横版预览:', p)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
