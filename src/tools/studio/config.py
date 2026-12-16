# -*- coding: utf-8 -*-
"""加载并校验 Studio 配置、依赖清单和工具 release.json。"""
import json
import os
import re
import shlex
import subprocess
from pathlib import Path

from common import ConfigError, STUDIO_ROOT  # noqa: F401

_PLACEHOLDER_RE = re.compile(r'\{[^{}]*\}')


def _load_json(path, label):
    try:
        with open(path, encoding='utf-8') as fh:
            return json.load(fh)
    except OSError as exc:
        raise ConfigError('读不了%s：%s（%s）' % (label, path, exc))
    except ValueError as exc:
        raise ConfigError('%s 不是合法 JSON：%s（%s）' % (label, path, exc))


class StudioConfig:
    def __init__(self, studio_root=None):
        self.studio_root = Path(studio_root or STUDIO_ROOT)
        self.file = self.studio_root / 'config' / 'studio.toml'
        self.release_file = self.studio_root / 'config' / 'release.json'
        self.release_example = self.studio_root / 'config' / 'release.example.json'
        self.author = ''
        self.edition_version = ''
        self._release_doc = None
        self._release_path = None
        if not self.file.is_file():
            raise ConfigError('缺少 Studio 配置：%s（可从 config/studio.example.toml 复制创建）' % self.file)
        try:
            import tomllib
            with open(self.file, 'rb') as fh:
                doc = tomllib.load(fh)
        except Exception as exc:  # noqa: BLE001
            raise ConfigError('Studio 配置无法解析：%s（%s）' % (self.file, exc))
        raw = doc.get('paths') if isinstance(doc, dict) else None
        if not isinstance(raw, dict) or not raw:
            raise ConfigError('Studio 配置缺少 [paths] 表：%s' % self.file)
        for key, value in raw.items():
            if not isinstance(key, str) or not key or not isinstance(value, str) or not value.strip():
                raise ConfigError('Studio 配置 paths.%s 必须是非空字符串' % key)
        if 'game_root' not in raw:
            raise ConfigError('Studio 配置缺少 paths.game_root')
        game_root = raw['game_root'].strip().strip('"').strip("'")
        if not os.path.isabs(game_root):
            raise ConfigError('Studio 配置 paths.game_root 必须是绝对路径：%r' % game_root)
        self.game_root = os.path.normpath(game_root)
        self._raw = dict(raw)
        self._paths = {}
        for key, value in raw.items():
            full_key = 'paths.' + key
            if key == 'game_root':
                text = self.game_root
            else:
                text = value.replace('{game_root}', self.game_root)
                text = text.replace('{studio_root}', str(self.studio_root))
                remain = _PLACEHOLDER_RE.search(text)
                if remain:
                    raise ConfigError('Studio 配置 paths.%s 含不支持的占位符：%s' % (key, remain.group(0)))
                text = text.strip().strip('"').strip("'")
                if not os.path.isabs(text):
                    raise ConfigError('Studio 配置 paths.%s 必须是绝对路径或使用 {game_root}：%r' % (key, text))
                text = os.path.normpath(text)
            self._paths[full_key] = text
        self._load_release_config()
        self._sync_edition_version()

    def _load_release_config(self):
        for path in (self.release_file, self.release_example):
            if not path.is_file():
                continue
            try:
                doc = json.loads(path.read_text(encoding='utf-8'))
            except (OSError, ValueError) as exc:
                raise ConfigError('读不了发布配置：%s（%s）' % (path, exc))
            if not isinstance(doc, dict):
                raise ConfigError('发布配置必须是对象：%s' % path)
            for key in ('author', 'edition_version'):
                if key in doc and not isinstance(doc[key], str):
                    raise ConfigError('发布配置的 %s 必须是字符串：%s' % (key, path))
            self._release_doc = dict(doc)
            self._release_path = path
            self.author = doc.get('author', '')
            self.edition_version = doc.get('edition_version', '')
            return

    def _write_release_config(self):
        if not isinstance(self._release_doc, dict):
            return
        doc = dict(self._release_doc)
        doc['edition_version'] = self.edition_version
        tmp = self.release_file.with_name(self.release_file.name + '.tmp')
        tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        os.replace(tmp, self.release_file)

    def _sync_edition_version(self):
        """从游戏根 growth-update.json 同步养成版版本号，并维护本地发布配置。"""
        if self._release_path is None:
            return
        update = Path(self.path('paths.game_root')) / 'growth-update.json'
        try:
            doc = json.loads(update.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return
        version = doc.get('version') if isinstance(doc, dict) else None
        if not isinstance(version, str) or not version.strip():
            return
        version = version.strip()
        changed = version != self.edition_version
        if not changed and self.release_file.is_file():
            return
        self.edition_version = version
        self._release_doc['edition_version'] = version
        self._write_release_config()

    def path(self, key):
        if key not in self._paths:
            raise ConfigError('Studio 配置缺少 %s（%s）' % (key, self.file))
        return self._paths[key]

    def keys(self):
        return sorted(self._paths)

    def render(self, text, *, version=None, output=None, tool_name=None):
        if not isinstance(text, str):
            raise ConfigError('模板必须是字符串')
        value = text.replace('{game_root}', self.game_root)
        value = value.replace('{studio_root}', str(self.studio_root))
        if '{edition_version}' in value:
            if not self.edition_version:
                raise ConfigError('发布配置缺少 edition_version')
            value = value.replace('{edition_version}', str(self.edition_version))
        if '{author}' in value:
            if not self.author:
                raise ConfigError('发布配置缺少 author')
            value = value.replace('{author}', str(self.author))
        if '{tool_name}' in value:
            if tool_name is None or not str(tool_name).strip():
                raise ConfigError('release.json 缺少 name（模板需要 tool_name）')
            value = value.replace('{tool_name}', str(tool_name))
        if '{version}' in value:
            if version is None:
                raise ConfigError('模板需要 version 但没有提供：%s' % text)
            value = value.replace('{version}', str(version))
        if '{output}' in value:
            if output is None:
                raise ConfigError('模板需要 output 但没有提供：%s' % text)
            value = value.replace('{output}', str(output))
        remain = _PLACEHOLDER_RE.search(value)
        if remain:
            raise ConfigError('模板含不支持的占位符 %s：%s' % (remain.group(0), text))
        return value

    def command(self, template, *, version=None, output=None, tool_name=None):
        """把命令模板解析成 argv。占位符先按 token 替换，避免路径空格破坏参数。"""
        if not isinstance(template, str) or not template.strip():
            raise ConfigError('命令模板必须是非空字符串')
        try:
            tokens = shlex.split(template, posix=True)
        except ValueError as exc:
            raise ConfigError('命令模板无法解析：%s（%s）' % (template, exc))
        if not tokens:
            raise ConfigError('命令模板为空')
        argv = [self.render(tok, version=version, output=output, tool_name=tool_name) for tok in tokens]
        if argv and argv[0].lower() in ('python', 'python.exe'):
            argv[0] = self.path('paths.python')
        return argv


def load_dependencies(studio_root=None):
    root = Path(studio_root or STUDIO_ROOT)
    path = root / 'config' / 'dependencies.json'
    doc = _load_json(path, '依赖清单')
    if not isinstance(doc, dict) or not isinstance(doc.get('dependencies'), dict):
        raise ConfigError('依赖清单格式错误（缺少 dependencies 对象）：%s' % path)
    return doc


def _validate_release_spec(spec, release_path):
    if not isinstance(spec, dict):
        raise ConfigError('release.json 必须是对象：%s' % release_path)
    if not isinstance(spec.get('id'), str) or not spec.get('id'):
        raise ConfigError('%s 缺少 id' % release_path)
    if 'name' in spec and spec.get('name') is not None and not isinstance(spec.get('name'), str):
        raise ConfigError('%s 的 name 必须是字符串' % release_path)
    for key in ('version', 'package_root', 'entry'):
        if key in spec and spec.get(key) is not None and not isinstance(spec.get(key), str):
            raise ConfigError('%s 的 %s 必须是字符串' % (release_path, key))
    if 'version_check' in spec and spec.get('version_check') is not None:
        vc = spec.get('version_check')
        if not isinstance(vc, dict) or not isinstance(vc.get('command'), str) \
                or not isinstance(vc.get('expected'), str):
            raise ConfigError('%s 的 version_check 必须包含 command/expected 字符串' % release_path)
    config = spec.get('config')
    if not isinstance(config, list):
        raise ConfigError('%s 的 config 必须是数组' % release_path)
    for i, entry in enumerate(config):
        if not isinstance(entry, dict) or not isinstance(entry.get('file'), str):
            raise ConfigError('%s 的 config[%d] 缺少 file' % (release_path, i))
        fields = entry.get('fields')
        if not isinstance(fields, dict) or not fields or not all(
                isinstance(k, str) and isinstance(v, str) and v.startswith('paths.') for k, v in fields.items()):
            raise ConfigError('%s 的 config[%d].fields 必须是 {字段: paths.*}' % (release_path, i))
        fmt = entry.get('format', 'json' if entry['file'].lower().endswith('.json') else 'text_line')
        if fmt not in ('text_line', 'json'):
            raise ConfigError('%s 的 config[%d].format 不支持：%s' % (release_path, i, fmt))
        if entry.get('relative_to') is not None and not isinstance(entry.get('relative_to'), str):
            raise ConfigError('%s 的 config[%d].relative_to 必须是字符串' % (release_path, i))
        env = entry.get('env', [])
        if not isinstance(env, list):
            raise ConfigError('%s 的 config[%d].env 必须是数组' % (release_path, i))
        for j, item in enumerate(env):
            if not isinstance(item, dict) or not isinstance(item.get('name'), str) or not isinstance(item.get('key'), str):
                raise ConfigError('%s 的 config[%d].env[%d] 需要 name/key' % (release_path, i, j))
            if item.get('resolve') not in (None, 'cue_tool'):
                raise ConfigError('%s 的 config[%d].env[%d].resolve 不支持：%s'
                                  % (release_path, i, j, item.get('resolve')))
    deps = spec.get('dependencies')
    if not isinstance(deps, list) or not all(isinstance(d, str) for d in deps):
        raise ConfigError('%s 的 dependencies 必须是依赖 ID 数组' % release_path)
    for key in ('shared_base', 'game_paths'):
        vals = spec.get(key, [])
        if not isinstance(vals, list) or not all(isinstance(v, str) for v in vals):
            raise ConfigError('%s 的 %s 必须是字符串数组' % (release_path, key))
    for key in spec.get('game_paths', []):
        if not key.startswith('paths.'):
            raise ConfigError('%s 的 game_paths 必须引用 paths.* 键：%s' % (release_path, key))
    doctor = spec.get('doctor')
    if doctor is not None:
        if not isinstance(doctor, dict) or not isinstance(doctor.get('command'), str):
            raise ConfigError('%s 的 doctor 必须是 null 或包含 command 的对象' % release_path)
    vs = spec.get('version_sources', [])
    if not isinstance(vs, list):
        raise ConfigError('%s 的 version_sources 必须是数组' % release_path)
    for i, src in enumerate(vs):
        if not isinstance(src, dict) or not isinstance(src.get('file'), str) or not isinstance(src.get('pattern'), str):
            raise ConfigError('%s 的 version_sources[%d] 需要 file/pattern' % (release_path, i))
        try:
            re.compile(src['pattern'])
        except re.error as exc:
            raise ConfigError('%s 的 version_sources[%d] 正则无效：%s' % (release_path, i, exc))
    forbidden = spec.get('forbidden', [])
    if not isinstance(forbidden, list) or not all(isinstance(p, str) for p in forbidden):
        raise ConfigError('%s 的 forbidden 必须是字符串数组' % release_path)
    return config


def load_tool(studio_root=None, tool_id=None):
    """按 id 找工具目录和 release.json；返回 (tool_dir, spec, release_path)。"""
    root = Path(studio_root or STUDIO_ROOT)
    tools_dir = root / 'src' / 'tools'
    if not tools_dir.is_dir():
        raise ConfigError('工具目录不存在：%s' % tools_dir)
    if tool_id is None:
        raise ConfigError('必须指定工具 ID')
    for release_path in sorted(tools_dir.glob('*/release.json')):
        spec = _load_json(release_path, 'release.json')
        if not isinstance(spec, dict) or spec.get('id') != tool_id:
            continue
        _validate_release_spec(spec, release_path)
        return release_path.parent, spec, release_path
    raise ConfigError('找不到工具 %s 的 release.json（在 %s 下）' % (tool_id, tools_dir))


def child_env(cfg, spec, *, inject_config_env=False):
    env = os.environ.copy()
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    if inject_config_env:
        for entry in spec.get('config', []):
            for item in entry.get('env', []):
                env[item['name']] = cfg.path(item['key'])
    return env


def run_command(argv, *, cwd, env, timeout=900):
    return subprocess.run(
        argv, cwd=str(cwd), env=env, capture_output=True, text=True,
        encoding='utf-8', errors='replace', timeout=timeout)
