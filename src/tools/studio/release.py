# -*- coding: utf-8 -*-
"""Studio Release：从干净工作树构建、校验、发布 ZIP 和解压输出、打 tag。"""
import os
import re
import shutil
import tempfile
import zipfile
from copy import copy
from pathlib import Path

from common import ConfigError, redact, STUDIO_ROOT
from config import StudioConfig, child_env, load_tool, run_command
from doctor import run_doctor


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

    def _verify_extracted(self, staging, zip_path):
        """把 ZIP 解压到短名 staging 中，校验通过后返回解压出的顶层条目及包根。"""
        staging = Path(staging).resolve()
        existing = {p.name.casefold() for p in staging.iterdir()}
        if not zip_path.is_file() or not zipfile.is_zipfile(zip_path):
            raise ReleaseError('最终 ZIP 无效：%s' % zip_path)
        with zipfile.ZipFile(zip_path) as zf:
            for info in zf.infolist():
                name = info.filename
                p = Path(name)
                if name.startswith(('/', '\\')) or '..' in p.parts or (p.drive and p.drive != ''):
                    raise ReleaseError('ZIP 内含不安全路径：%s' % name)
                if p.parts and p.parts[0].casefold() in existing:
                    raise ReleaseError('ZIP 顶层条目与 staging 冲突：%s' % p.parts[0])
            for info in zf.infolist():
                extract_info = copy(info)
                # ZipExtFile skips CRC comparison when the expected CRC is None.
                extract_info.CRC = None
                zf.extract(extract_info, staging)
        pkg_rel = self.cfg.render(self.spec['package_root'], version=self.version,
                                  tool_name=self.spec.get('name'))
        pkg_root = (staging / pkg_rel).resolve()
        try:
            common_dir = os.path.commonpath([str(pkg_root), str(staging)])
        except ValueError:
            common_dir = ''
        if os.path.normcase(common_dir) != os.path.normcase(str(staging)) or not pkg_root.is_dir():
            raise ReleaseError('ZIP 解压后找不到 package_root：%s' % pkg_rel)
        entry = self.cfg.render(self.spec['entry'], version=self.version,
                                tool_name=self.spec.get('name'))
        if not (pkg_root / entry).is_file():
            raise ReleaseError('包内入口文件不存在：%s' % entry)
        env = child_env(self.cfg, self.spec, inject_config_env=True)
        env['PYTHONIOENCODING'] = 'utf-8'
        vc = self.spec['version_check']
        argv = self.cfg.command(vc['command'], version=self.version,
                                tool_name=self.spec.get('name'))
        proc = run_command(argv, cwd=pkg_root, env=env)
        out = (proc.stdout or '') + (proc.stderr or '')
        expected = self.cfg.render(vc['expected'], version=self.version,
                                   tool_name=self.spec.get('name'))
        if proc.returncode != 0 or expected not in out:
            raise ReleaseError('包内版本检查失败（退出码 %s）：期望包含 %r；输出：%s'
                               % (proc.returncode, expected, redact(out)[-1200:]))
        script = Path(__file__).with_name('pack_verify.py')
        argv2 = [self.cfg.path('paths.python'), '-B', str(script),
                 '--release-json', str(self.release_path), '--version', self.version]
        proc2 = run_command(argv2, cwd=pkg_root, env=env)
        if proc2.returncode != 0:
            raise ReleaseError('包内校验失败（退出码 %s）：%s'
                               % (proc2.returncode, redact(((proc2.stdout or '') + (proc2.stderr or ''))[-1200:])))
        extracted = sorted((p for p in staging.iterdir() if p.name.casefold() not in existing),
                           key=lambda p: p.name)
        return extracted, pkg_root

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
        pkg_rel = self.cfg.render(self.spec['package_root'], version=self.version,
                                  tool_name=self.spec.get('name'))
        archive_name = Path(self.cfg.render(pack['output'], version=self.version, output='.',
                                            tool_name=self.spec.get('name'))).name
        archive_dir = self.dist_root / '压缩包目录' / self.tool_id
        archive_path = archive_dir / archive_name
        unpack_parent = self.dist_root / self.tool_id
        expected_unpacked = unpack_parent / Path(pkg_rel).parts[0]
        tag = '%s-v%s' % (self.tool_id, self.version)
        if archive_path.exists():
            raise ReleaseError('正式发行位置已存在：%s（拒绝覆盖）' % archive_path)
        if expected_unpacked.exists():
            raise ReleaseError('正式发行位置已存在：%s（拒绝覆盖）' % expected_unpacked)
        if self._tag_exists(tag):
            raise ReleaseError('目标 git tag 已存在：%s' % tag)
        self.tag = tag
        self.archive_path = archive_path
        self.unpacked_dir = expected_unpacked
        self.dist_root.mkdir(parents=True, exist_ok=True)
        # staging 名称必须短：发行内容里有接近 Windows 260 字符上限的路径。
        staging = Path(tempfile.mkdtemp(prefix='s', dir=str(self.dist_root))).resolve()
        self.staging_dir = staging
        keep_staging = False
        try:
            self.echo('staging：%s' % staging)
            zip_path = self._pack(staging)
            self._prune_staging(staging, zip_path)
            extracted, pkg_root = self._verify_extracted(staging, zip_path)
            if not extracted:
                raise ReleaseError('ZIP 解压后没有输出：%s' % zip_path)
            archive_path = archive_dir / zip_path.name
            unpacked_dir = unpack_parent / pkg_root.relative_to(staging)
            if archive_path.exists():
                raise ReleaseError('正式发行位置已存在：%s（拒绝覆盖）' % archive_path)
            for item in extracted:
                dst = unpack_parent / item.name
                if dst.exists():
                    raise ReleaseError('正式发行位置已存在：%s（拒绝覆盖）' % dst)
            self.unpacked_dir = unpacked_dir
            moves = []
            try:
                archive_dir.mkdir(parents=True, exist_ok=True)
                unpack_parent.mkdir(parents=True, exist_ok=True)
                os.rename(zip_path, archive_path)
                moves.append((zip_path, archive_path))
                for item in extracted:
                    dst = unpack_parent / item.name
                    os.rename(item, dst)
                    moves.append((item, dst))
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
            self.echo('解压输出：%s' % unpacked_dir)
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
            self.unpacked_dir = unpacked_dir
            self._cleanup_staging(staging)
        except Exception:
            if not keep_staging:
                self._cleanup_staging(staging)
            raise
        self.echo('发版完成：%s v%s  tag=%s  commit=%s' % (self.tool_id, self.version, tag, self.commit))
        return {'zip': str(archive_path), 'unpacked_dir': str(unpacked_dir),
                'tag': tag, 'commit': self.commit}
