# -*- coding: utf-8 -*-
"""Studio Release：从干净工作树构建、校验并发布 ZIP、打 tag。"""
import os
import re
import shutil
import tempfile
import zipfile
from pathlib import Path

from common import ConfigError, redact, STUDIO_ROOT
from config import StudioConfig, child_env, load_tool, run_command
from doctor import run_doctor
from pack_verify import forbidden_hit


class ReleaseError(RuntimeError):
    pass


class ReleaseRunner:
    def __init__(self, studio_root=None, tool_id='add-card', *, dist_root=None, echo=None):
        self.studio_root = Path(studio_root or STUDIO_ROOT)
        self.tool_id = tool_id
        self.dist_root = Path(dist_root) if dist_root else self.studio_root / 'dist'
        self.echo = echo or (lambda text: print(redact(text)))
        self.cfg = StudioConfig(self.studio_root)
        self.tool_dir, self.spec, self.release_path = load_tool(self.studio_root, tool_id)
        self.version = str(self.spec['version'])
        self.commit = None
        self.tag = None
        self.archive_path = None
        self.unpacked_dir = None

    def _git(self, *args):
        import subprocess
        return subprocess.run(
            ['git', '-C', str(self.studio_root), *args], capture_output=True, text=True,
            encoding='utf-8', errors='replace')

    def _create_tag(self, tag, commit):
        return self._git('tag', tag, commit)

    def _tag_exists(self, tag):
        return self._git('rev-parse', '-q', '--verify', 'refs/tags/' + tag).returncode == 0

    def _check_clean_tree(self):
        r = self._git('status', '--porcelain=v1')
        if r.returncode != 0:
            raise ReleaseError('git 状态检查失败：%s' % redact((r.stdout or '') + (r.stderr or '')))
        if (r.stdout or '').strip():
            raise ReleaseError('工作树不干净，拒绝发版：\n%s' % redact((r.stdout or '').strip()))
        r = self._git('rev-parse', 'HEAD')
        if r.returncode != 0 or not (r.stdout or '').strip():
            raise ReleaseError('读取当前 git commit 失败：%s' % redact((r.stdout or '') + (r.stderr or '')))
        self.commit = (r.stdout or '').strip()

    def _check_version_sources(self):
        problems = []
        for src in self.spec.get('version_sources', []):
            path = self.tool_dir / src['file']
            try:
                text = path.read_text(encoding='utf-8')
            except OSError as exc:
                problems.append('%s 读取失败：%s' % (src['file'], exc))
                continue
            matches = re.findall(src['pattern'], text, flags=re.M)
            vals = []
            for m in matches:
                vals.append(m[0] if isinstance(m, tuple) else m)
            if len(vals) != 1:
                problems.append('%s 匹配到 %d 个版本值（应为 1 个）' % (src['file'], len(vals)))
            elif str(vals[0]) != self.version:
                problems.append('%s 版本=%s，release.json=%s' % (src['file'], vals[0], self.version))
        if problems:
            raise ReleaseError('版本来源不一致（release.json / 工具版本源）：' + '；'.join(problems))

    def _doctor_preflight(self):
        result = run_doctor(self.studio_root, self.tool_id, strict=False)
        bad = [c for c in result['checks'] if c['status'] in ('fail', 'error')]
        if result.get('exit_code') != 0 or bad:
            detail = '；'.join('[%s] %s' % (c['status'], c['message']) for c in bad) or result.get('overall')
            raise ReleaseError('Doctor 预检失败：%s' % redact(detail))
        self.echo('Doctor 预检通过（WARN 不阻断）：%s' % result.get('overall'))
        return result

    def _pack_options(self):
        commands = self.spec.get('commands')
        pack = commands.get('pack') if isinstance(commands, dict) else None
        if not isinstance(pack, dict) or not isinstance(pack.get('command'), str) \
                or not isinstance(pack.get('output'), str):
            raise ConfigError('release.json 的 commands.pack 需要 command/output')
        return pack

    def _pack(self, staging):
        pack = self._pack_options()
        out_template = pack['output']
        out_rendered = self.cfg.render(out_template, version=self.version, output=str(staging),
                                       tool_name=self.spec.get('name'))
        out_path = Path(out_rendered)
        if not out_path.is_absolute():
            out_path = (staging / out_path).resolve()
        if out_path.exists():
            raise ReleaseError('打包前输出位置已存在同名文件（拒绝覆盖/删除）：%s' % out_path)
        argv = self.cfg.command(pack['command'], version=self.version, output=str(staging),
                                tool_name=self.spec.get('name'))
        env = child_env(self.cfg, self.spec, inject_config_env=True)
        proc = run_command(argv, cwd=self.tool_dir, env=env)
        if proc.returncode != 0:
            raise ReleaseError('打包命令失败（退出码 %s）：%s'
                               % (proc.returncode, redact(((proc.stdout or '') + (proc.stderr or ''))[-1200:])))
        if not out_path.is_file():
            raise ReleaseError('打包命令成功，但声明的输出不存在：%s' % out_path)
        try:
            common = os.path.commonpath([str(out_path.resolve()), str(staging.resolve())])
            inside = os.path.normcase(common) == os.path.normcase(str(staging.resolve()))
        except ValueError:
            inside = False
        if not inside:
            dst = staging / out_path.name
            if dst.exists():
                raise ReleaseError('staging 内已存在同名 ZIP：%s' % dst)
            shutil.copy2(out_path, dst)
            out_path = dst
        return out_path

    def _prune_staging(self, staging, zip_path):
        """staging 只保留声明的最终 ZIP（及其父目录），丢弃打包产生的构建目录等临时产物。"""
        staging = Path(staging).resolve()
        zip_abs = Path(zip_path).resolve()
        if not zip_abs.is_file():
            raise ReleaseError('最终 ZIP 不存在，无法清理 staging：%s' % zip_abs)
        try:
            common_dir = os.path.commonpath([str(zip_abs), str(staging)])
        except ValueError:
            common_dir = ''
        if os.path.normcase(common_dir) != os.path.normcase(str(staging)):
            raise ReleaseError('最终 ZIP 不在 staging 内：%s' % zip_abs)
        keep_dirs = set()
        p = zip_abs.parent
        while True:
            keep_dirs.add(p)
            if p == staging or p.parent == p:
                break
            p = p.parent

        def prune(directory):
            for child in list(directory.iterdir()):
                resolved = child.resolve()
                if resolved == zip_abs:
                    continue
                if resolved.is_dir() and resolved in keep_dirs:
                    prune(resolved)
                elif resolved.is_dir():
                    shutil.rmtree(child)
                else:
                    child.unlink()

        prune(staging)

    def _verify_archive(self, zip_path):
        """只读取 ZIP 目录项，校验路径、包入口和禁用项，不解压或运行包内代码。"""
        if not zip_path.is_file() or not zipfile.is_zipfile(zip_path):
            raise ReleaseError('最终 ZIP 无效：%s' % zip_path)

        pkg_rel = self.cfg.render(self.spec['package_root'], version=self.version,
                                  tool_name=self.spec.get('name'))
        entry = self.cfg.render(self.spec['entry'], version=self.version,
                                tool_name=self.spec.get('name'))
        pkg_path = Path(pkg_rel)
        entry_path = Path(entry)
        if (not pkg_rel or pkg_path.is_absolute() or pkg_path.drive or '..' in pkg_path.parts
                or not entry or entry_path.is_absolute() or entry_path.drive or '..' in entry_path.parts):
            raise ReleaseError('release.json 的 package_root/entry 必须是安全相对路径')
        pkg_parts = tuple(part.casefold() for part in pkg_path.parts)
        entry_parts = pkg_parts + tuple(part.casefold() for part in entry_path.parts)
        files = set()
        forbidden = self.spec.get('forbidden', []) or []
        with zipfile.ZipFile(zip_path) as zf:
            for info in zf.infolist():
                name = info.filename
                p = Path(name)
                if name.startswith(('/', '\\')) or '..' in p.parts or (p.drive and p.drive != ''):
                    raise ReleaseError('ZIP 内含不安全路径：%s' % name)
                if forbidden_hit(name, forbidden):
                    raise ReleaseError('ZIP 内含禁用项：%s' % name)
                if not info.is_dir():
                    files.add(tuple(part.casefold() for part in p.parts))
        if not pkg_parts or not entry_path.parts:
            raise ReleaseError('release.json 的 package_root/entry 不能为空')
        if not any(parts[:len(pkg_parts)] == pkg_parts for parts in files):
            raise ReleaseError('ZIP 内找不到 package_root：%s' % pkg_rel)
        if entry_parts not in files:
            raise ReleaseError('ZIP 内入口文件不存在：%s' % entry)

    def _rollback_moves(self, moves):
        problems = []
        for src, dst in reversed(moves):
            try:
                os.rename(dst, src)
            except OSError as exc:
                problems.append('%s（%s）' % (dst, redact(exc)))
        return problems

    def _cleanup_staging(self, staging):
        if staging and Path(staging).exists():
            shutil.rmtree(staging, ignore_errors=True)

    def run(self):
        self._check_clean_tree()
        self._doctor_preflight()
        self._check_version_sources()
        pack = self._pack_options()
        archive_name = Path(self.cfg.render(pack['output'], version=self.version, output='.',
                                            tool_name=self.spec.get('name'))).name
        archive_dir = self.dist_root / '压缩包目录' / self.tool_id
        archive_path = archive_dir / archive_name
        tag = '%s-v%s' % (self.tool_id, self.version)
        if archive_path.exists():
            raise ReleaseError('正式发行位置已存在：%s（拒绝覆盖）' % archive_path)
        if self._tag_exists(tag):
            raise ReleaseError('目标 git tag 已存在：%s' % tag)
        self.tag = tag
        self.archive_path = archive_path
        self.dist_root.mkdir(parents=True, exist_ok=True)
        # staging 名称必须短：发行内容里有接近 Windows 260 字符上限的路径。
        staging = Path(tempfile.mkdtemp(prefix='s', dir=str(self.dist_root))).resolve()
        self.staging_dir = staging
        keep_staging = False
        try:
            self.echo('staging：%s' % staging)
            zip_path = self._pack(staging)
            self._prune_staging(staging, zip_path)
            self._verify_archive(zip_path)
            archive_path = archive_dir / zip_path.name
            if archive_path.exists():
                raise ReleaseError('正式发行位置已存在：%s（拒绝覆盖）' % archive_path)
            moves = []
            try:
                archive_dir.mkdir(parents=True, exist_ok=True)
                os.rename(zip_path, archive_path)
                moves.append((zip_path, archive_path))
            except Exception as publish_exc:  # noqa: BLE001
                problems = self._rollback_moves(moves)
                if problems:
                    keep_staging = True
                    raise ReleaseError(
                        '发版失败：正式输出发布不完整，且回滚失败。\n'
                        '未能回滚的正式输出：%s\nstaging 目标：%s\n'
                        '发布原因：%s\n回滚原因：%s'
                        % ('；'.join(problems), staging, redact(publish_exc), '；'.join(problems))
                    ) from publish_exc
                raise ReleaseError('发版失败：发布正式输出失败，已回滚：%s'
                                   % redact(publish_exc)) from publish_exc
            self.echo('压缩包：%s' % archive_path)
            try:
                r = self._create_tag(tag, self.commit)
                if r.returncode != 0:
                    raise ReleaseError('git tag 创建失败：%s' % redact((r.stdout or '') + (r.stderr or '')))
            except Exception as tag_exc:  # noqa: BLE001
                problems = self._rollback_moves(moves)
                keep_staging = True
                if problems:
                    raise ReleaseError(
                        '发版失败：git tag 创建失败，且正式输出回滚失败。\n'
                        '未能回滚的正式输出：%s\nstaging 目标：%s\ntag：%s（目标 commit %s）\n'
                        '人工恢复：确认后把残留正式输出移回 staging 或删除，并检查 tag 状态。\n'
                        'tag 原因：%s\n回滚原因：%s'
                        % ('；'.join(problems), staging, tag, self.commit,
                           redact(tag_exc), '；'.join(problems))
                    ) from tag_exc
                raise ReleaseError('发版失败：git tag 创建失败；正式输出已撤回 staging：%s（%s）'
                                   % (staging, redact(tag_exc))) from tag_exc
            self.archive_path = archive_path
            self._cleanup_staging(staging)
        except Exception:
            if not keep_staging:
                self._cleanup_staging(staging)
            raise
        self.echo('发版完成：%s v%s  tag=%s  commit=%s' % (self.tool_id, self.version, tag, self.commit))
        return {'zip': str(archive_path), 'unpacked_dir': None,
                'tag': tag, 'commit': self.commit}
