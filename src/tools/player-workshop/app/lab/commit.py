# -*- coding: utf-8 -*-
r"""统一生成事务：把内存 Draft 变成真正的球员卡（**唯一写盘入口**）。

流程（与 2026-12-13 用户确认的一致）：

    T1 校验      lab.validate_draft + 游戏退出检查（不写盘）
    T2 dry-run   add --scratch --dry-run --json，校验 card/person/agent/style 与草稿一致
    T3 预置卡面  cache\staging\<card>\：有图走 shop.make_container，无图走 facepack 来源卡
    T4 正式生成  add --scratch（与 T2 同一组参数，只去掉 --dry-run）→ CLI 内部：组件/cpk/存档/球队/agent 登记
    T5 发布卡面  把 staging 的 pak/utoc/ucas 提交到 ~mods\CardFace（同名先备份，失败可精确恢复）
    T6 自检      store.verify_components + 卡号/person/agent/style/卡面完整性

失败补偿：
    · T1/T2  没有任何写入
    · T3    删 staging
    · T4    CLI 自己回滚（它先删组件，再 apply）
    · T5/T6 删本次已发布的卡面 → 恢复同名备份 → `工坊CLI remove` 撤销这次生成的卡（cpk+存档+组件）

`store.remove_many` **不删 ~mods**，所以卡面必须由本模块自己精确补偿。
"""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
APP = HERE.parent
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))

import draft as D                    # noqa: E402
import store                         # noqa: E402
from core import pack as builder     # noqa: E402
from core import shop                # noqa: E402

ROOT = Path(store.ROOT)
PROJ = Path(store.PROJ)
CLI = HERE / 'cli.py'
FACE_PACK = Path(store.STUDIO) / 'src' / 'shared' / 'base' / 'libs' / 'facepack.py'
STAGING_ROOT = PROJ / 'cache' / 'staging'
LOG_DIR = PROJ / 'cache' / 'logs'
EXTS = ('.pak', '.utoc', '.ucas')
IMAGE_KEYS = {'_', '_b', '_m', '_l', 'f',
              'f01', 'f04', 'f09', 'm01', 'm06'}


class CommitError(RuntimeError):
    pass


# ---------------------------------------------------------------- 基础命令

def _python():
    cand = ROOT / 'python' / 'python.exe'
    if cand.is_file():
        return str(cand)
    return sys.executable or 'python'


def _run(args, timeout=900):
    env = dict(os.environ)
    env.setdefault('PYTHONIOENCODING', 'utf-8')
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
    return subprocess.run([_python(), '-B'] + [str(a) for a in args],
                          capture_output=True, text=True, encoding='utf-8',
                          errors='replace', cwd=str(ROOT), env=env,
                          creationflags=flags, timeout=timeout)


def _cli(args, timeout=900):
    """跑工坊CLI（add / remove）。返回 (ok, stdout, stderr)。"""
    proc = _run([CLI] + list(args), timeout=timeout)
    return proc.returncode == 0, proc.stdout or '', proc.stderr or ''


def _json_line(text):
    for line in reversed((text or '').splitlines()):
        s = line.strip()
        if s.startswith('{'):
            try:
                return json.loads(s)
            except ValueError:
                continue
    return None


def _art_name(card_id):
    return builder.short_name(int(card_id))


# ---------------------------------------------------------------- 日志

class _Log(object):
    def __init__(self, card_id):
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        self.stamp = time.strftime('%Y%m%d-%H%M%S')
        self.path = LOG_DIR / ('commit-%s-%s.log' % (card_id or 0, self.stamp))
        self.lines = []

    def rebind(self, card_id):
        self.path = LOG_DIR / ('commit-%s-%s.log' % (card_id, self.stamp))

    def add(self, stage, text):
        self.lines.append('[%s] %s  %s' % (time.strftime('%H:%M:%S'), stage, text))

    def flush(self):
        try:
            self.path.write_text('\n'.join(self.lines) + '\n', encoding='utf-8')
        except OSError:
            pass


# ---------------------------------------------------------------- T3 / T5

def _check_art_files(files):
    names = {Path(f).suffix for f in files}
    if names != set(EXTS) or len(files) != 3:
        raise CommitError('卡面容器不完整（要 .pak/.utoc/.ucas 三件）：%s'
                          % ', '.join(Path(f).name for f in files or []))
    for f in files:
        if not Path(f).is_file() or Path(f).stat().st_size <= 0:
            raise CommitError('卡面容器是空文件：%s' % f)


def _stage_art(draft, card_id, staging):
    """T3：卡面资源只写到 staging，不碰 ~mods。返回 (files, source)。"""
    staging.mkdir(parents=True, exist_ok=True)
    images = draft.images or {}
    if images:
        keys = set(images)
        bad = keys - IMAGE_KEYS
        if bad:
            raise CommitError('卡面图层的键不认识：%s' % '、'.join(sorted(bad)))
        if keys & set(shop.TOOL_UI_KEYS):
            files, _items = shop.tool_make_container(
                card_id, images, staging, design=shop._design_code(card_id),
                layout=draft.layout or {})
        else:
            files, _items = shop.make_container(card_id, images, staging,
                                                layout=draft.layout or {})
        return [Path(f) for f in files], 'user-images'
    src = draft.save_from or (draft.prefill or {}).get('from_card')
    if not src:
        raise CommitError('没有卡面来源：既没有用户图片，也没有存档/预填充来源卡')
    proc = _run([FACE_PACK, '--card', str(card_id), '--from', str(int(src)),
                 '--out', str(staging)])
    if proc.returncode != 0:
        raise CommitError('facepack 失败：%s'
                          % (proc.stderr or proc.stdout or '')[-400:])
    files = sorted(staging.glob('%s.*' % _art_name(card_id)))
    return files, 'facepack:%d' % int(src)


def _publish(files, target_dir, backup_dir, moved, backups):
    """T5：逐个移动；同名目标先备份（不直接删）。"""
    target_dir.mkdir(parents=True, exist_ok=True)
    for src in files:
        src = Path(src)
        dest = target_dir / src.name
        if dest.exists():
            backup_dir.mkdir(parents=True, exist_ok=True)
            bak = backup_dir / dest.name
            shutil.copy2(dest, bak)
            backups[dest] = bak
        shutil.move(str(src), str(dest))
        moved.append(dest)


def _undo_publish(moved, backups):
    """逆序撤销发布：删掉本次移入的，恢复同名备份。返回错误列表。"""
    errors = []
    for dest in reversed(list(moved)):
        try:
            if Path(dest).exists():
                Path(dest).unlink()
        except OSError as exc:
            errors.append('删不掉 %s：%s' % (dest, exc))
    for dest, bak in backups.items():
        try:
            if Path(bak).exists():
                shutil.copy2(bak, dest)
        except OSError as exc:
            errors.append('恢复 %s 失败：%s' % (dest, exc))
    return errors


# ---------------------------------------------------------------- 主流程

def run(draft, progress=None, allow_no_face=False):
    """执行一次完整生成。`progress(stage, text)` 用于 GUI 状态行。"""
    if store.SIMULATION:
        raise CommitError('模拟模式禁止 commit：卡面/发布链（shop/facepack/~mods）尚未隔离，'
                          '批次 3 接入后才允许在模拟里跑生成')
    steps = []
    log = _Log(getattr(draft, 'agent', 0))

    def say(stage, text):
        steps.append({'stage': stage, 'text': text})
        log.add(stage, text)
        if progress is not None:
            try:
                progress(stage, text)
            except Exception:                 # noqa: BLE001  GUI 回调坏了不能影响事务
                pass

    result = {'ok': False, 'card_id': None, 'person': None, 'agent': None,
              'style': None, 'steps': steps, 'error': None, 'log': None,
              'staging': None, 'art': None, 'verify': []}
    staging = None
    moved = []
    backups = {}
    created = False
    card_id = None

    try:
        # ---------------- T1 校验
        if store.game_running():
            raise CommitError('游戏或网关仍在运行（8086 可达），请先完全退出')
        check = D.validate_draft(draft)
        for warn in (check.get('warnings') or [])[:20]:
            say('T1', '警告：%s' % warn)
        if check.get('errors'):
            raise CommitError('校验失败：' + '；'.join(check['errors'][:6]))
        resolved = check.get('resolved') or D.resolve_identity(draft)
        card_id = int(resolved['card_id'])
        person = int(resolved['person'])
        agent = int(resolved['agent'])
        style = int(draft.style)
        if draft.images:
            bad = set(draft.images) - IMAGE_KEYS
            if bad:
                raise CommitError('卡面图层键不认识：%s' % '、'.join(sorted(bad)))
        say('T1', '校验通过：card=%d person=%d agent=%d style=0x%02X'
            % (card_id, person, agent, style))
        log.rebind(card_id)
        log.add('T1', 'log -> %s' % log.path)

        # ---------------- T2 dry-run（与正式提交同一组参数）
        args_dry = D.add_args(draft, dry_run=True, resolved=resolved)
        ok, out, err = _cli(args_dry)
        got = _json_line(out)
        if not ok or not got:
            raise CommitError('dry-run 失败：%s' % ((err or out or '')[-500:]))
        for key, expect in (('card_id', card_id), ('person', person),
                            ('agent', agent), ('style', style)):
            actual = got.get(key)
            if actual is None or int(actual) != expect:
                raise CommitError('dry-run 结果不一致：%s 期望 %s，实际 %s'
                                  % (key, expect, actual))
        say('T2', 'dry-run 通过（card=%d，person=%d）' % (card_id, person))

        # ---------------- T3 预置卡面（没有图层/来源时允许跳过）
        files = []
        has_face = bool(draft.images or draft.save_from
                        or (draft.prefill or {}).get('from_card'))
        if has_face:
            stamp = time.strftime('%H%M%S')
            staging = STAGING_ROOT / ('commit-%d-%s' % (card_id, stamp))
            try:
                files, art_source = _stage_art(draft, card_id, staging)
                _check_art_files(files)
            except Exception as exc:
                shutil.rmtree(staging, ignore_errors=True)
                if allow_no_face and not draft.images:
                    files = []
                    staging = None
                    say('T3', '跳过卡面预置：来源卡面不可用（%s）'
                        % str(exc).replace('\n', ' ')[:160])
                else:
                    raise
            if files:
                result['staging'] = str(staging)
                result['art'] = {'source': art_source, 'files': [str(f) for f in files]}
                say('T3', '卡面预置完成：%d 件（%s）' % (len(files), art_source))
        elif allow_no_face:
            say('T3', '跳过卡面预置：草稿没有用户图层，也没有来源卡')
        else:
            raise CommitError('没有卡面来源：既没有用户图片，也没有存档/预填充来源卡')

        # ---------------- T4 正式生成
        args_run = D.add_args(draft, dry_run=False, resolved=resolved)
        ok, out, err = _cli(args_run)
        made = _json_line(out)
        if not ok or not made:
            raise CommitError('正式生成失败：%s' % ((err or out or '')[-700:]))
        if int(made.get('card_id', -1)) != card_id or int(made.get('person', -1)) != person:
            raise CommitError('生成结果不一致：card=%s person=%s（期望 %s/%s）'
                              % (made.get('card_id'), made.get('person'), card_id, person))
        created = True
        say('T4', '已写入 cpk/存档/球队：card=%d' % card_id)

        # ---------------- T5 发布卡面
        if files:
            if store.game_running():
                raise CommitError('发布卡面前发现游戏又启动了，已取消发布')
            backup_dir = staging / 'backup'
            _publish(files, builder.mod_dir(), backup_dir, moved, backups)
            say('T5', '卡面已发布：%d 件 -> %s' % (len(moved), builder.mod_dir()))
        else:
            say('T5', '跳过卡面发布：本次没有生成卡面文件')

        # ---------------- T6 自检
        check_rows = store.verify_components()
        bad = [text for text, okflag in check_rows if not okflag]
        result['verify'] = check_rows
        if bad:
            raise CommitError('组件自检失败：' + '；'.join(bad[:4]))
        view = store.card_view(card_id)
        if not view.get('in_cpk') or int(view.get('person') or -1) != person \
                or int(view.get('agent') or -1) != agent \
                or int(view.get('style') or -1) != style:
            raise CommitError('生成后的卡视图不一致：%s' % {
                'in_cpk': view.get('in_cpk'), 'person': view.get('person'),
                'agent': view.get('agent'), 'style': view.get('style')})
        if files:
            if not all((builder.mod_dir() / (_art_name(card_id) + ext)).is_file()
                       for ext in EXTS):
                raise CommitError('~mods 里的卡面资源不完整')
            say('T6', '自检通过：%d 项组件 + 卡视图 + 卡面三件' % len(check_rows))
        else:
            say('T6', '自检通过：%d 项组件 + 卡视图（无卡面包）' % len(check_rows))

        if staging is not None:
            shutil.rmtree(staging, ignore_errors=True)
        result.update(ok=True, card_id=card_id, person=person, agent=agent,
                      style=style, staging=None, error=None)
        log.add('OK', '生成完成 card=%d' % card_id)
        log.flush()
        result['log'] = str(log.path)
        return result

    except Exception as exc:                  # noqa: BLE001  事务边界：这里统一补偿
        err_text = str(exc)
        result['error'] = err_text
        say('FAIL', err_text)
        undo = []

        # 1) 撤卡面（只撤本次发布的）
        if moved:
            try:
                undo += _undo_publish(moved, backups)
            except Exception as exc2:         # noqa: BLE001
                undo.append('撤卡面异常：%s' % exc2)
            if not undo:
                say('补偿', '已移除本次发布的 %d 个卡面文件' % len(moved))

        # 2) 撤球员数据（CLI remove：cpk + 存档 + 组件）
        if created and card_id:
            try:
                ok, out, err = _cli(['remove', str(card_id)])
                if ok:
                    say('补偿', '已撤销生成卡 %d（cpk + 存档 + 组件）' % card_id)
                else:
                    undo.append('remove 失败：%s' % ((err or out or '')[-300:]))
            except Exception as exc2:         # noqa: BLE001
                undo.append('remove 异常：%s' % exc2)

        # 3) T3 失败时暂存不留
        if staging is not None and not created and not moved:
            shutil.rmtree(staging, ignore_errors=True)
        result['compensation_errors'] = undo
        if undo:
            say('补偿', '补偿未完全成功：' + '；'.join(undo[:4]))
        log.add('FAIL', err_text)
        log.add('FAIL', 'compensation_errors=%s' % (undo,))
        log.flush()
        result['log'] = str(log.path)
        return result
