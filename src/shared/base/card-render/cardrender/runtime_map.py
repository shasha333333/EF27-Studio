# -*- coding: utf-8 -*-
r"""运行时映射表：只读提取游戏 CPK 的 filenameConvTable.csv。

顺序：基础包 game\cpk\dt200_console_all.cpk，再按文件名顺序读
game\ProgramData\KONAMI\eFootball\ST\Download\dt*.cpk；后者覆盖前者。
任一 CPK 的大小/mtime_ns 变化或包增删都会触发重建；结果缓存到本地。
读取失败时回退到同目录内置 anim-map.csv，并保留 fallback 原因供界面提示。
"""
import csv
import io
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONV_MEMBER = 'common/etc/playercard/filenameConvTable.csv'
BASE_CPK = Path('game') / 'cpk' / 'dt200_console_all.cpk'
DOWNLOAD_DIR = Path('game') / 'ProgramData' / 'KONAMI' / 'eFootball' / 'ST' / 'Download'
CACHE_ENV = 'EF27_CARD_ANIM_MAP_CACHE'
SCHEMA = 1
_STATE = None


def game_root():
    env = (os.environ.get('EF27_GAME_ROOT') or '').strip().strip('"')
    if env:
        return Path(env)
    try:
        import cue_env
        return Path(cue_env.game_root())
    except Exception:
        raise RuntimeError('找不到游戏根目录：设置 EF27_GAME_ROOT 或在 Studio 根目录写 root-path.txt')


def source_files(game_root_path=None):
    root = Path(game_root_path) if game_root_path else game_root()
    out = []
    base = root / BASE_CPK
    if base.is_file():
        out.append(('dt200', base))
    download = root / DOWNLOAD_DIR
    if download.is_dir():
        for p in sorted(download.glob('dt*.cpk'), key=lambda x: x.name):
            if p.is_file():
                out.append((p.stem, p))
    return out


def signature(game_root_path=None):
    files = source_files(game_root_path)
    if not files or files[0][0] != 'dt200':
        raise RuntimeError('缺少基础包：%s' % (Path(game_root_path or game_root()) / BASE_CPK))
    return [[label, p.name, p.stat().st_size, p.stat().st_mtime_ns] for label, p in files]


def _native_cpk(game_root_path=None):
    root = Path(game_root_path) if game_root_path else game_root()
    rt = root / 'runtime'
    if rt.is_dir() and str(rt) not in sys.path:
        sys.path.insert(0, str(rt))
    import native_cpk
    return native_cpk


def _parse_rows(raw):
    text = raw.decode('utf-8-sig', 'replace') if isinstance(raw, (bytes, bytearray)) else str(raw)
    rows = {}
    try:
        reader = csv.DictReader(io.StringIO(text))
        for r in reader:
            before = (r.get('before') or '').strip()
            after = (r.get('after') or '').strip()
            if before and after:
                rows[before] = after
        if rows:
            return rows
    except Exception:
        pass
    # 兼容没有标准表头的两列 CSV
    for line in text.splitlines():
        if not line.strip() or ',' not in line:
            continue
        before, after = line.split(',', 1)
        before, after = before.strip(), after.strip()
        if before and after and before != 'before':
            rows[before] = after
    return rows


def extract_rows(game_root_path=None):
    root = Path(game_root_path) if game_root_path else game_root()
    nc = _native_cpk(root)
    files = source_files(root)
    if not files or files[0][0] != 'dt200':
        raise RuntimeError('缺少基础包：%s' % (root / BASE_CPK))
    merged = {}
    for label, p in files:
        try:
            data = p.read_bytes()
            cont = nc.Cpk(data)
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError('%s 读取失败：%s' % (p.name, exc))
        try:
            blob = cont.read(CONV_MEMBER)
        except KeyError:
            if label == 'dt200':
                raise RuntimeError('dt200 中没有 %s' % CONV_MEMBER)
            continue
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError('%s 读取 %s 失败：%s' % (p.name, CONV_MEMBER, exc))
        try:
            plain = nc.unwrap(blob)
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError('%s 解包 conv 表失败：%s' % (p.name, exc))
        table = _parse_rows(plain)
        if not table and label == 'dt200':
            raise RuntimeError('dt200 的 conv 表为空')
        merged.update(table)
    if not merged:
        raise RuntimeError('没有任何 CPK 提供 conv 映射')
    return merged


def _fallback_path():
    return HERE / 'anim-map.csv'


def _read_fallback():
    try:
        with open(_fallback_path(), encoding='utf-8-sig') as fh:
            rows = _parse_rows(fh.read())
    except OSError:
        return {}
    return rows


def _cache_path():
    env = (os.environ.get(CACHE_ENV) or '').strip().strip('"')
    if env:
        return Path(env)
    return HERE.parent / 'cache' / 'anim-map-runtime.json'


def _read_cache(path, sig):
    try:
        with open(path, encoding='utf-8') as fh:
            doc = json.load(fh)
    except (OSError, ValueError):
        return None
    if not isinstance(doc, dict) or doc.get('schema') != SCHEMA:
        return None
    if doc.get('signature') != sig or not isinstance(doc.get('rows'), dict):
        return None
    return {str(k): str(v) for k, v in doc['rows'].items()}


def _write_cache(path, sig, rows):
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + '.tmp')
        tmp.write_text(json.dumps({'schema': SCHEMA, 'signature': sig, 'rows': rows},
                                  ensure_ascii=False), encoding='utf-8')
        os.replace(tmp, path)
    except OSError:
        pass


def _fallback_state(root, cache, reason, sig=None, start=None):
    rows = _read_fallback()
    return {
        'rows': rows,
        'source': 'fallback',
        'fallback': True,
        'reason': str(reason),
        'signature': sig,
        'cache_hit': False,
        'cache_path': str(cache),
        'game_root': str(root),
        'elapsed': (time.perf_counter() - start) if start is not None else 0.0,
    }


def get_table(game_root_path=None, cache_path=None, force=False):
    """返回 {rows, source, fallback, reason, signature, cache_hit, ...}。"""
    global _STATE
    start = time.perf_counter()
    try:
        root = Path(game_root_path) if game_root_path else game_root()
    except Exception as exc:  # noqa: BLE001
        try:
            cache = Path(cache_path) if cache_path else _cache_path()
        except Exception:  # noqa: BLE001
            cache = Path('')
        state = _fallback_state(Path(os.environ.get('EF27_GAME_ROOT') or ''), cache, exc, start=start)
        _STATE = state
        return state
    cache = Path(cache_path) if cache_path else _cache_path()
    if not force and _STATE is not None and _STATE.get('game_root') == str(root) \
            and _STATE.get('cache_path') == str(cache):
        try:
            sig = signature(root)
        except Exception as exc:  # noqa: BLE001
            if _STATE.get('fallback') and _STATE.get('signature') is None:
                return _STATE
            state = _fallback_state(root, cache, exc, start=start)
            _STATE = state
            return state
        if _STATE.get('signature') == sig:
            return _STATE
    else:
        try:
            sig = signature(root)
        except Exception as exc:  # noqa: BLE001
            state = _fallback_state(root, cache, exc, start=start)
            _STATE = state
            return state
    cached = None if force else _read_cache(cache, sig)
    if cached is not None:
        state = {
            'rows': cached, 'source': 'runtime', 'fallback': False, 'reason': None,
            'signature': sig, 'cache_hit': True, 'cache_path': str(cache),
            'game_root': str(root), 'elapsed': time.perf_counter() - start,
        }
        _STATE = state
        return state
    try:
        rows = extract_rows(root)
    except Exception as exc:  # noqa: BLE001
        state = _fallback_state(root, cache, exc, sig=sig, start=start)
        _STATE = state
        return state
    _write_cache(cache, sig, rows)
    state = {
        'rows': rows, 'source': 'runtime', 'fallback': False, 'reason': None,
        'signature': sig, 'cache_hit': False, 'cache_path': str(cache),
        'game_root': str(root), 'elapsed': time.perf_counter() - start,
    }
    _STATE = state
    return state


def warm_up():
    return get_table()


def reset():
    global _STATE
    _STATE = None


def status_text(state=None):
    st = state or _STATE
    if st is None:
        st = get_table()
    if st.get('fallback'):
        return '正在使用旧表（%s）' % (st.get('reason') or '运行时映射读取失败')
    return '运行时映射：%d 条' % len(st.get('rows') or {})
