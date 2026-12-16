# -*- coding: utf-8 -*-
"""Studio Doctor：只读环境检查。退出码 0/1/2/3，规则见 docs/Studio管理接口.md。"""
import json
import os
from pathlib import Path

from common import ConfigError, redact
from config import StudioConfig, child_env, load_dependencies, load_tool, run_command
from dependencies import check_dependencies


def _item(check_id, status, message, details=None):
    if details is None:
        details = {}
    return {'id': check_id, 'status': status, 'message': message, 'details': details}


def _same_path(a, b):
    return os.path.normcase(os.path.normpath(str(a))) == os.path.normcase(os.path.normpath(str(b)))


def _config_env_value(item):
    value = (os.environ.get(item['name']) or '').strip().strip('"')
    if not value:
        return None
    if item.get('resolve') == 'cue_tool':
        p = Path(value)
        if p.suffix.lower() != '.exe':
            value = str(p / 'cue4parse.exe')
    return value


def _config_checks(cfg, tool_dir, spec):
    checks = []
    for entry in spec.get('config', []):
        rel_file = entry['file']
        file_path = (tool_dir / rel_file).resolve()
        fields = entry['fields']
        fmt = entry.get('format', 'json' if rel_file.lower().endswith('.json') else 'text_line')
        source_file = 'file:%s' % rel_file
        data = None
        file_error = None
        if not file_path.is_file():
            file_error = '配置文件不存在：%s' % file_path
        else:
            try:
                if fmt == 'text_line':
                    if len(fields) != 1:
                        raise ConfigError('%s 的 text_line 字段只能有一个' % rel_file)
                    lines = [ln.strip() for ln in file_path.read_text(encoding='utf-8', errors='replace').splitlines()
                             if ln.strip()]
                    data = next(iter(fields))
                    data = {data: (lines[0].strip('"').strip("'") if lines else '')}
                else:
                    data = json.loads(file_path.read_text(encoding='utf-8'))
                    if not isinstance(data, dict):
                        raise ValueError('JSON 顶层不是对象')
            except ConfigError:
                raise
            except Exception as exc:  # noqa: BLE001
                file_error = '配置文件无法解析：%s（%s）' % (file_path, redact(exc))

        for field, studio_key in fields.items():
            expected = cfg.path(studio_key)
            details = {'source': source_file, 'field': field, 'studio_key': studio_key,
                       'expected': expected, 'actual': None, 'format': fmt}
            if file_error:
                checks.append(_item('config.%s.%s' % (rel_file, field), 'warn',
                                    '%s；%s 未核对' % (file_error, field),
                                    dict(details, reason='missing_or_invalid')))
                continue
            actual = data.get(field) if isinstance(data, dict) else None
            details['actual'] = actual
            if actual is None or not str(actual).strip():
                checks.append(_item('config.%s.%s' % (rel_file, field), 'warn',
                                    '配置项缺失：%s 的 %s 没有值' % (source_file, field), details))
                continue
            actual_text = str(actual).strip().strip('"').strip("'")
            ok_match = False
            rel_to = entry.get('relative_to')
            if rel_to and not os.path.isabs(actual_text):
                base = cfg.path(rel_to)
                expected_rel = os.path.relpath(expected, base)
                details['expected_relative'] = expected_rel
                ok_match = _same_path(actual_text, expected_rel)
                expected_show = '%s（相对 %s）' % (expected_rel, rel_to)
            else:
                ok_match = _same_path(actual_text, expected)
                expected_show = expected
            if ok_match:
                checks.append(_item('config.%s.%s' % (rel_file, field), 'ok',
                                    '配置一致：%s 的 %s = %s' % (source_file, field, actual_text),
                                    details))
            else:
                checks.append(_item('config.%s.%s' % (rel_file, field), 'warn',
                                    '配置不一致：来源 %s 的 %s=%s；Studio 配置 %s=%s'
                                    % (source_file, field, actual_text, studio_key, expected_show),
                                    details))

        for item in entry.get('env', []):
            value = _config_env_value(item)
            if value is None:
                continue
            expected = cfg.path(item['key'])
            source = 'env:%s' % item['name']
            details = {'source': source, 'studio_key': item['key'], 'expected': expected,
                       'actual': value, 'field': item['name']}
            if _same_path(value, expected):
                checks.append(_item('config.env.%s' % item['name'], 'ok',
                                    '配置一致：%s = %s' % (source, value), details))
            else:
                checks.append(_item('config.env.%s' % item['name'], 'warn',
                                    '配置不一致：来源 %s 的 %s=%s；Studio 配置 %s=%s'
                                    % (source, item['name'], value, item['key'], expected),
                                    details))
    return checks


def _doctor_check(cfg, tool_dir, spec):
    doc = spec.get('doctor')
    if doc is None:
        return [_item('tool.doctor', 'skip', '专属检查：未配置，未执行',
                      {'configured': False, 'executed': False})]
    argv = cfg.command(doc['command'], version=spec.get('version'))
    env = child_env(cfg, spec, inject_config_env=False)
    try:
        proc = run_command(argv, cwd=tool_dir, env=env)
    except Exception as exc:  # noqa: BLE001
        return [_item('tool.doctor', 'error', '专属检查执行错误：%s' % redact(exc),
                      {'configured': True, 'executed': True, 'exit_code': None})]
    out = ((proc.stdout or '') + (proc.stderr or ''))
    tail = redact(out)[-2000:]
    details = {'configured': True, 'executed': True, 'exit_code': proc.returncode, 'output': tail}
    if proc.returncode == 0:
        return [_item('tool.doctor', 'ok', '专属检查通过', details)]
    if proc.returncode == 10:
        return [_item('tool.doctor', 'warn', '专属检查：WARN', details)]
    if proc.returncode == 20:
        return [_item('tool.doctor', 'fail', '专属检查：FAIL', details)]
    return [_item('tool.doctor', 'error',
                  '专属检查执行错误（退出码 %s，约定 0/10/20）' % proc.returncode, details)]


def run_doctor(studio_root, tool_id=None, strict=False):
    cfg = StudioConfig(studio_root)
    checks = []
    try:
        checks.append(_item('studio.config', 'ok',
                            'Studio 配置可解析：%s' % cfg.file,
                            {'keys': cfg.keys()}))
        game_root = cfg.path('paths.game_root')
        if os.path.isdir(game_root):
            checks.append(_item('studio.game_root', 'ok', '游戏根目录存在：%s' % game_root,
                                {'path': game_root}))
        else:
            checks.append(_item('studio.game_root', 'fail', '游戏根目录不存在：%s' % game_root,
                                {'path': game_root}))
    except ConfigError:
        raise

    if tool_id is not None:
        tool_dir, spec, release_path = load_tool(studio_root, tool_id)
        deps_doc = load_dependencies(studio_root)
        checks.extend(check_dependencies(cfg, deps_doc, spec.get('dependencies', [])))
        checks.extend(check_dependencies(cfg, deps_doc, spec.get('shared_base', [])))
        for key in spec.get('game_paths', []):
            path = cfg.path(key)
            if os.path.exists(path):
                checks.append(_item('game_path.' + key, 'ok',
                                    '游戏路径存在：%s = %s' % (key, path),
                                    {'key': key, 'path': path}))
            else:
                checks.append(_item('game_path.' + key, 'fail',
                                    '游戏路径不存在：%s = %s' % (key, path),
                                    {'key': key, 'path': path}))
        checks.extend(_config_checks(cfg, tool_dir, spec))
        checks.extend(_doctor_check(cfg, tool_dir, spec))

    summary = {'ok': 0, 'warn': 0, 'fail': 0, 'error': 0, 'skip': 0,
               'not_executed': 0, 'total': len(checks)}
    for item in checks:
        summary[item['status']] = summary.get(item['status'], 0) + 1
        if item.get('details', {}).get('executed') is False:
            summary['not_executed'] += 1
    statuses = [i['status'] for i in checks]
    if 'error' in statuses:
        overall, exit_code = 'error', 3
    elif 'fail' in statuses:
        overall, exit_code = 'fail', 2
    elif 'warn' in statuses:
        overall, exit_code = 'warn', (1 if strict else 0)
    else:
        overall, exit_code = 'ok', 0
    return {
        'tool': tool_id,
        'strict': bool(strict),
        'overall': overall,
        'exit_code': exit_code,
        'checks': checks,
        'summary': summary,
    }


def format_doctor_text(result):
    lines = []
    for item in result.get('checks', []):
        lines.append('[%s] %s' % (item['status'].upper(), item['message']))
    lines.append('OVERALL: %s (exit %s)' % (result.get('overall'), result.get('exit_code')))
    lines.append('SUMMARY: ok={ok} warn={warn} fail={fail} error={error} skip={skip} not_executed={not_executed}'
                 .format(**result.get('summary', {})))
    return '\n'.join(redact(line) for line in lines)
