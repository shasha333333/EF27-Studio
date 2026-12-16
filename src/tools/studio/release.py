# -*- coding: utf-8 -*-
"""Studio Release：从干净工作树构建、校验 staging、移动到正式发行目录、打 tag。"""
import json
import os
import platform
import re
import shutil
import tempfile
import time
import zipfile
from pathlib import Path

from common import ConfigError, redact, STUDIO_ROOT, sha256_file
from config import StudioConfig, child_env, load_dependencies, load_tool, run_command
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
        self.deps_doc = load_dependencies(self.studio_root)
        self.version = str(self.spec['version'])
        self.commit = None
        self.tag = None
        self.final_dir = None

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

    def _pack(self, staging):
        commands = self.spec.get('commands')
        pack = commands.get('pack') if isinstance(commands, dict) else None
        if not isinstance(pack, dict) or not isinstance(pack.get('command'), str) \
                or not isinstance(pack.get('output'), str):
            raise ConfigError('release.json 的 commands.pack 需要 command/output')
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

    def _write_sha(self, zip_path):
        digest = sha256_file(zip_path)
        sha_path = zip_path.with_name(zip_path.name + '.sha256')
        sha_path.write_text('%s  %s\n' % (digest, zip_path.name), encoding='utf-8')
        return sha_path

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

    def _manifest_dependencies(self, doctor_result):
        table = self.deps_doc.get('dependencies', {})
        out = []
        for item in doctor_result.get('checks', []):
            dep_id = item.get('id', '')
            if not dep_id.startswith('dependency.'):
                continue
            dep_id = dep_id[len('dependency.'):]
            defn = table.get(dep_id, {})
            kind = defn.get('kind')
            actual = (item.get('details') or {}).get('actual') or {}
            entry = {'id': dep_id, 'kind': kind}
            if kind in ('python', 'python_package'):
                entry['version'] = actual.get('version')
            elif kind in ('file', 'data'):
                entry['sha256'] = actual.get('sha256')
            out.append(entry)
        return out

    def _write_manifest(self, staging, zip_path, sha_path, doctor_result):
        files = []
        for p in sorted(staging.rglob('*')):
            if not p.is_file():
                continue
            rel = p.relative_to(staging).as_posix()
            if rel == 'release-manifest.json':
                continue
            files.append({'path': rel, 'size': p.stat().st_size, 'sha256': sha256_file(p)})
        doc = {
            'format': 'ef27-studio-release-manifest-v1',
            'tool_id': self.tool_id,
            'version': self.version,
            'git_commit': self.commit,
            'worktree_status': 'clean',
            'build_environment': {
                'platform': platform.platform(),
                'python_version': platform.python_version(),
                'python_executable': self.cfg.path('paths.python'),
            },
            'dependencies': self._manifest_dependencies(doctor_result),
            'files': files,
        }
        path = staging / 'release-manifest.json'
        path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        return path

    def _validate_staging(self, staging, zip_path, sha_path, manifest_path):
        if not zip_path.is_file() or not zipfile.is_zipfile(zip_path):
            raise ReleaseError('最终 ZIP 无效：%s' % zip_path)
        with zipfile.ZipFile(zip_path) as zf:
            bad = zf.testzip()
            if bad:
                raise ReleaseError('最终 ZIP CRC 校验失败：%s' % bad)
        if not sha_path.is_file():
            raise ReleaseError('缺少 .sha256 文件：%s' % sha_path)
        first = sha_path.read_text(encoding='utf-8').strip().split()
        if not first or first[0].lower() != sha256_file(zip_path).lower():
            raise ReleaseError('.sha256 文件与最终 ZIP 不一致：%s' % sha_path)
        if not manifest_path.is_file():
            raise ReleaseError('缺少 release-manifest.json')
        try:
            manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
        except ValueError as exc:
            raise ReleaseError('release-manifest.json 无法解析：%s' % exc)
        if not isinstance(manifest, dict) or not isinstance(manifest.get('files'), list):
            raise ReleaseError('release-manifest.json 缺少 files 清单')
        listed = {}
        for entry in manifest['files']:
            if not isinstance(entry, dict) or not isinstance(entry.get('path'), str):
                raise ReleaseError('release-manifest.json 的 files 条目格式错误')
            if entry['path'] == 'release-manifest.json':
                raise ReleaseError('manifest 自身不应出现在 files 清单/hash 中')
            listed[entry['path']] = entry.get('sha256')
        actual = {}
        for p in staging.rglob('*'):
            if p.is_file() and p.relative_to(staging).as_posix() != 'release-manifest.json':
                actual[p.relative_to(staging).as_posix()] = sha256_file(p)
        if set(listed) != set(actual):
            raise ReleaseError('manifest 文件清单与 staging 实际文件不一致')
        for rel, digest in listed.items():
            if str(digest).lower() != actual[rel].lower():
                raise ReleaseError('manifest 中文件 SHA256 不一致：%s' % rel)
        return manifest

    def _verify_extracted(self, staging, zip_path, manifest_path):
        extract = Path(tempfile.mkdtemp(prefix='ef27-release-verify-'))
        try:
            with zipfile.ZipFile(zip_path) as zf:
                for info in zf.infolist():
                    name = info.filename
                    p = Path(name)
                    if name.startswith(('/', '\\')) or '..' in p.parts or (p.drive and p.drive != ''):
                        raise ReleaseError('ZIP 内含不安全路径：%s' % name)
                zf.extractall(extract)
            pkg_rel = self.cfg.render(self.spec['package_root'], version=self.version,
                                      tool_name=self.spec.get('name'))
            pkg_root = (extract / pkg_rel).resolve()
            try:
                common = os.path.commonpath([str(pkg_root), str(extract.resolve())])
            except ValueError:
                common = ''
            if os.path.normcase(common) != os.path.normcase(str(extract.resolve())) or not pkg_root.is_dir():
                raise ReleaseError('ZIP 解压后找不到 package_root：%s' % pkg_rel)
            entry = self.cfg.render(self.spec['entry'], version=self.version,
                                    tool_name=self.spec.get('name'))
            if not (pkg_root / entry).is_file():
                raise ReleaseError('包内入口文件不存在：%s' % entry)
            env = child_env(self.cfg, self.spec, inject_config_env=True)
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
        finally:
            shutil.rmtree(extract, ignore_errors=True)

    def _cleanup_staging(self, staging):
        if staging and Path(staging).exists():
            shutil.rmtree(staging, ignore_errors=True)

    def run(self):
        self._check_clean_tree()
        doctor_result = self._doctor_preflight()
        self._check_version_sources()
        final_dir = self.dist_root / ('%s-v%s' % (self.tool_id, self.version))
        tag = '%s-v%s' % (self.tool_id, self.version)
        if final_dir.exists():
            raise ReleaseError('正式发行目录已存在：%s（拒绝覆盖）' % final_dir)
        if self._tag_exists(tag):
            raise ReleaseError('目标 git tag 已存在：%s' % tag)
        self.final_dir = final_dir
        self.tag = tag
        self.dist_root.mkdir(parents=True, exist_ok=True)
        # staging 名称必须短：发行内容里有接近 Windows 260 字符上限的路径。
        staging = Path(tempfile.mkdtemp(prefix='s', dir=str(self.dist_root)))
        self.staging_dir = staging
        moved = False
        try:
            self.echo('staging：%s' % staging)
            zip_path = self._pack(staging)
            self._prune_staging(staging, zip_path)
            sha_path = self._write_sha(zip_path)
            manifest_path = self._write_manifest(staging, zip_path, sha_path, doctor_result)
            self._verify_extracted(staging, zip_path, manifest_path)
            self._validate_staging(staging, zip_path, sha_path, manifest_path)
            if final_dir.exists():
                raise ReleaseError('正式发行目录在构建期间已出现：%s' % final_dir)
            os.rename(staging, final_dir)
            moved = True
            self.echo('正式目录：%s' % final_dir)
            try:
                r = self._create_tag(tag, self.commit)
                if r.returncode != 0:
                    raise ReleaseError('git tag 创建失败：%s' % redact((r.stdout or '') + (r.stderr or '')))
            except Exception as tag_exc:  # noqa: BLE001
                try:
                    os.rename(final_dir, staging)
                except OSError as rb_exc:
                    raise ReleaseError(
                        '发版失败：git tag 创建失败，且正式目录回滚失败。\n'
                        '正式目录残留：%s\nstaging 目标：%s\ntag：%s（目标 commit %s）\n'
                        '人工恢复：确认后把正式目录移回 staging 或删除正式目录，并检查 tag 状态。\n'
                        'tag 原因：%s\n回滚原因：%s'
                        % (final_dir, staging, tag, self.commit, redact(tag_exc), redact(rb_exc))
                    ) from tag_exc
                raise ReleaseError('发版失败：git tag 创建失败；正式目录已撤回 staging：%s（%s）'
                                   % (staging, redact(tag_exc))) from tag_exc
        except Exception:
            if not moved:
                self._cleanup_staging(staging)
            raise
        self.echo('发版完成：%s v%s  tag=%s  commit=%s' % (self.tool_id, self.version, tag, self.commit))
        return {'final_dir': str(final_dir), 'tag': tag, 'commit': self.commit,
                'zip': str(final_dir / zip_path.name), 'sha256': str(final_dir / sha_path.name),
                'manifest': str(final_dir / manifest_path.name)}
