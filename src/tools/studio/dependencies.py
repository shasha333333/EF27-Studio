# -*- coding: utf-8 -*-
"""统一依赖检查：定义来自 config/dependencies.json，工具只声明 ID。"""
import fnmatch
import hashlib
import os
import re
from pathlib import Path

from common import ConfigError, redact, sha256_file
from config import child_env, run_command


def _item(dep_id, status, message, *, expected=None, actual=None, source=None):
    details = {'dependency': dep_id, 'expected': expected, 'actual': actual}
    if source:
        details['source'] = source
    return {'id': 'dependency.' + dep_id, 'status': status, 'message': message, 'details': details}


def _tail(text, limit=800):
    text = redact(text or '').strip()
    return text[-limit:]


def _excluded(rel, excludes):
    if not excludes:
        return False
    parts = rel.split('/')
    for pat in excludes:
        if any(fnmatch.fnmatchcase(part, pat) for part in parts):
            return True
        if fnmatch.fnmatchcase(rel, pat):
            return True
    return False


def hash_data_path(path, excludes=None):
    """文件直接 SHA256；目录按相对路径排序 + 每个文件 SHA256 合成一个哈希。"""
    path = Path(path)
    if path.is_file():
        return sha256_file(path)
    h = hashlib.sha256()
    for p in sorted(path.rglob('*')):
        if not p.is_file():
            continue
        rel = p.relative_to(path).as_posix()
        if _excluded(rel, excludes or []):
            continue
        h.update(rel.encode('utf-8'))
        h.update(b'\0')
        h.update(sha256_file(p).encode('ascii'))
        h.update(b'\n')
    return h.hexdigest()


def check_dependency(cfg, dep_id, defn):
    """检查一个依赖，返回 doctor 检查项；定义缺字段属于配置错误。"""
    if not isinstance(defn, dict):
        raise ConfigError('依赖 %s 的定义不是对象' % dep_id)
    kind = defn.get('kind')
    env = child_env(cfg, {}, inject_config_env=False)
    if kind == 'python':
        key = defn.get('studio_key')
        expected = defn.get('version')
        if not isinstance(key, str) or not isinstance(expected, str):
            raise ConfigError('依赖 %s 需要 studio_key 与 version' % dep_id)
        exe = cfg.path(key)
        expected_info = {'version': expected}
        if not os.path.isfile(exe):
            return _item(dep_id, 'fail', '依赖缺失：python（%s）' % exe,
                         expected=expected_info, actual=None, source=exe)
        try:
            proc = run_command([exe, '--version'], cwd=cfg.studio_root, env=env, timeout=120)
        except Exception as exc:  # noqa: BLE001
            return _item(dep_id, 'fail', '依赖 python 检查执行失败：%s' % redact(exc),
                         expected=expected_info, actual=None, source=exe)
        out = (proc.stdout or '') + (proc.stderr or '')
        m = re.search(r'(\d+\.\d+(?:\.\d+)?)', out)
        actual = m.group(1) if m else None
        info = {'version': actual, 'path': exe}
        if proc.returncode != 0 or not actual:
            return _item(dep_id, 'fail', '依赖 python 版本检查失败：%s' % _tail(out),
                         expected=expected_info, actual=info, source=exe)
        if actual != expected:
            return _item(dep_id, 'fail', '依赖版本不一致：python 期望 %s 实际 %s' % (expected, actual),
                         expected=expected_info, actual=info, source=exe)
        return _item(dep_id, 'ok', '依赖 OK：python=%s' % actual,
                     expected=expected_info, actual=info, source=exe)

    if kind == 'python_package':
        module = defn.get('module')
        expected = defn.get('version')
        if not isinstance(module, str) or not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_.]*', module) \
                or not isinstance(expected, str):
            raise ConfigError('依赖 %s 需要 module 与 version' % dep_id)
        py_key = defn.get('python_key', 'paths.python')
        exe = cfg.path(py_key)
        expected_info = {'version': expected}
        if not os.path.isfile(exe):
            return _item(dep_id, 'fail', '依赖 python 可执行文件缺失（无法检查 %s）：%s' % (module, exe),
                         expected=expected_info, actual=None, source=exe)
        code = ("import importlib,sys; m=importlib.import_module(%r); "
                "print(getattr(m, '__version__', ''))" % module)
        try:
            proc = run_command([exe, '-B', '-c', code], cwd=cfg.studio_root, env=env, timeout=120)
        except Exception as exc:  # noqa: BLE001
            return _item(dep_id, 'fail', '依赖 %s 检查执行失败：%s' % (dep_id, redact(exc)),
                         expected=expected_info, actual=None, source=exe)
        out = (proc.stdout or '').strip()
        actual = out.splitlines()[-1].strip() if out else None
        info = {'version': actual or None}
        if proc.returncode != 0 or not actual:
            msg = '依赖缺失或版本无法读取：%s（%s）' % (dep_id, _tail(proc.stderr or proc.stdout))
            return _item(dep_id, 'fail', msg, expected=expected_info, actual=info, source=module)
        if actual != expected:
            return _item(dep_id, 'fail', '依赖版本不一致：%s 期望 %s 实际 %s' % (dep_id, expected, actual),
                         expected=expected_info, actual=info, source=module)
        return _item(dep_id, 'ok', '依赖 OK：%s=%s' % (dep_id, actual),
                     expected=expected_info, actual=info, source=module)

    if kind == 'file':
        key = defn.get('studio_key')
        expected_sha = defn.get('sha256')
        expected_name = defn.get('file')
        if not isinstance(key, str):
            raise ConfigError('依赖 %s 需要 studio_key 与 sha256' % dep_id)
        expected_shas = expected_sha if isinstance(expected_sha, list) else [expected_sha]
        if not expected_shas or any(not isinstance(value, str)
                                    or not re.fullmatch(r'[0-9a-fA-F]{64}', value)
                                    for value in expected_shas):
            raise ConfigError('依赖 %s 的 sha256 格式错误' % dep_id)
        expected_shas = [value.lower() for value in expected_shas]
        path = cfg.path(key)
        expected_info = {'sha256': expected_shas if isinstance(expected_sha, list)
                         else expected_shas[0]}
        if isinstance(expected_name, str) and expected_name:
            expected_info['file'] = expected_name
        if not os.path.isfile(path):
            return _item(dep_id, 'fail', '依赖缺失：%s（%s）' % (dep_id, path),
                         expected=expected_info, actual=None, source=path)
        info = {'path': path}
        if isinstance(expected_name, str) and expected_name and \
                os.path.basename(path).casefold() != expected_name.casefold():
            info['file'] = os.path.basename(path)
            return _item(dep_id, 'fail', '依赖文件名不一致：%s 期望 %s 实际 %s'
                         % (dep_id, expected_name, os.path.basename(path)),
                         expected=expected_info, actual=info, source=path)
        actual = sha256_file(path)
        info = {'path': path, 'sha256': actual}
        if actual.lower() not in expected_shas:
            return _item(dep_id, 'fail', '依赖 SHA256 不一致：%s（%s）' % (dep_id, path),
                         expected=expected_info, actual=info, source=path)
        return _item(dep_id, 'ok', '依赖 OK：%s sha256=%s' % (dep_id, actual[:16] + '…'),
                     expected=expected_info, actual=info, source=path)

    if kind == 'base':
        base_key = defn.get('base_key', 'paths.shared_base')
        rel = defn.get('file')
        if not isinstance(rel, str) or not rel:
            raise ConfigError('共享底座资源 %s 需要 file' % dep_id)
        path = Path(cfg.path(base_key)) / rel
        actual = {'path': str(path)}
        expected_info = {'path': rel, 'base_key': base_key}
        if not path.exists():
            return _item(dep_id, 'fail', '共享底座资源缺失：%s（%s）' % (dep_id, path),
                         expected=expected_info, actual=actual, source=str(path))
        return _item(dep_id, 'ok', '共享底座 OK：%s（%s）' % (dep_id, path),
                     expected=expected_info, actual=actual, source=str(path))

    if kind == 'data':
        base_key = defn.get('base_key', 'paths.shared_base')
        rel = defn.get('file')
        expected_sha = defn.get('sha256')
        if not isinstance(rel, str) or not isinstance(expected_sha, str) \
                or not re.fullmatch(r'[0-9a-fA-F]{64}', expected_sha):
            raise ConfigError('数据资源 %s 需要 file 与 sha256' % dep_id)
        expected_sha = expected_sha.lower()
        path = Path(cfg.path(base_key)) / rel
        expected_info = {'sha256': expected_sha, 'path': rel, 'mode': defn.get('mode', 'manual')}
        if not path.exists():
            return _item(dep_id, 'fail', '数据资源缺失：%s（%s）' % (dep_id, path),
                         expected=expected_info, actual=None, source=str(path))
        actual_sha = hash_data_path(path, defn.get('exclude') or [])
        info = {'path': str(path), 'sha256': actual_sha, 'mode': defn.get('mode', 'manual')}
        if actual_sha.lower() != expected_sha:
            return _item(dep_id, 'warn',
                         '数据资源 hash 变化：%s（%s）；请确认文件变更并更新清单期望值'
                         % (dep_id, path),
                         expected=expected_info, actual=info, source=str(path))
        return _item(dep_id, 'ok', '数据资源 OK：%s sha256=%s' % (dep_id, actual_sha[:16] + '…'),
                     expected=expected_info, actual=info, source=str(path))

    raise ConfigError('依赖 %s 的 kind 不支持：%r' % (dep_id, kind))


def check_dependencies(cfg, deps_doc, dep_ids):
    table = deps_doc.get('dependencies', {})
    items = []
    for dep_id in dep_ids:
        if dep_id not in table:
            raise ConfigError('依赖清单缺少依赖 ID：%s' % dep_id)
        items.append(check_dependency(cfg, dep_id, table[dep_id]))
    return items
