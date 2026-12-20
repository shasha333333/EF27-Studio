# -*- coding: utf-8 -*-
"""Studio 最小测试：doctor 退出码/配置对比/脱敏，release 成功、tag 失败回滚、包内校验失败。"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

STUDIO_DIR = Path(__file__).resolve().parents[1]
if str(STUDIO_DIR) not in sys.path:
    sys.path.insert(0, str(STUDIO_DIR))

import common  # noqa: E402
import config as studio_config  # noqa: E402
import doctor  # noqa: E402
import release  # noqa: E402


PACK_TEMPLATE = """# -*- coding: utf-8 -*-
import argparse, zipfile
from pathlib import Path
VERSION = '@VERSION@'
ap = argparse.ArgumentParser()
ap.add_argument('--out', required=True)
a = ap.parse_args()
out = Path(a.out)
out.mkdir(parents=True, exist_ok=True)
(out / 'build').mkdir(parents=True, exist_ok=True)
(out / 'build' / 'junk.txt').write_text('temporary build output', encoding='utf-8')
main = "VERSION = '@VERSION@'\\nprint('v' + VERSION)\\n"
with zipfile.ZipFile(out / '@ZIPNAME@', 'w', zipfile.ZIP_DEFLATED) as z:
    z.writestr('@ROOT@/main.py', main)
@EXTRA@
@POSTPACK@
"""


def write_json(path, doc):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding='utf-8')


def git(root, *args):
    return subprocess.run(['git', '-C', str(root), *args], capture_output=True, text=True,
                          encoding='utf-8', errors='replace')


def bump_version(fx, new_version):
    old_version = fx.version
    for name in ('main.py', 'pack.py'):
        path = fx.tool_dir / name
        path.write_text(path.read_text(encoding='utf-8').replace(old_version, new_version),
                        encoding='utf-8')
    spec_path = fx.tool_dir / 'release.json'
    spec = json.loads(spec_path.read_text(encoding='utf-8'))
    spec['version'] = new_version
    write_json(spec_path, spec)
    git(fx.root, 'add', '-A')
    git(fx.root, 'commit', '-q', '-m', 'bump version to ' + new_version)
    fx.version = new_version


class Fixture:
    def __init__(self, root, *, doctor_cmd=None, config_entries=None, forbidden=None,
                 bad_pack=False, bad_crc=False, version_sources=True, deps=None,
                 with_git=True, version='1.0', localized_version_output=False):
        self.root = Path(root)
        self.version = version
        self.game = self.root / 'game'
        self.game.mkdir(parents=True, exist_ok=True)
        (self.root / 'config').mkdir(parents=True, exist_ok=True)
        py = sys.executable.replace('\\', '\\\\')
        (self.root / 'config' / 'studio.toml').write_text(
            "[paths]\ngame_root = '%s'\npython = '%s'\n"
            % (str(self.game).replace('\\', '\\\\'), py), encoding='utf-8')
        write_json(self.root / 'config' / 'dependencies.json',
                   {'format': 'ef27-studio-dependencies-v1', 'dependencies': deps or {}})
        self.tool_dir = self.root / 'src' / 'tools' / 'demo'
        self.tool_dir.mkdir(parents=True, exist_ok=True)
        (self.tool_dir / 'main.py').write_text(
            "VERSION = '%s'\nprint('v' + VERSION)\n" % version, encoding='utf-8')
        root_name = 'demo-pkg-%s' % version
        extra = "    z.writestr('%s/root-path.txt', 'bad')\n" % root_name if bad_pack else ''
        postpack = ''
        if bad_crc:
            postpack = """archive = out / 'demo-%s.zip'
data = bytearray(archive.read_bytes())
offset = data.index(b'PK\\x01\\x02')
crc = int.from_bytes(data[offset + 16:offset + 20], 'little')
data[offset + 16:offset + 20] = (crc ^ 0xffffffff).to_bytes(4, 'little')
archive.write_bytes(data)
""" % version
        pack_text = (PACK_TEMPLATE.replace('@VERSION@', version)
                      .replace('@ZIPNAME@', 'demo-%s.zip' % version)
                      .replace('@ROOT@', root_name)
                      .replace('@EXTRA@', extra)
                      .replace('@POSTPACK@', postpack))
        (self.tool_dir / 'pack.py').write_text(pack_text, encoding='utf-8')
        version_check = {'command': 'python main.py --version', 'expected': 'v{version}'}
        if localized_version_output:
            version_check = {
                'command': "python -c \"print('卡面重绘 v{version}')\"",
                'expected': '卡面重绘 v{version}',
            }
        spec = {
            'id': 'demo',
            'version': version,
            'package_root': 'demo-pkg-{version}',
            'entry': 'main.py',
            'version_check': version_check,
            'commands': {'pack': {'command': 'python pack.py --out {output}',
                                  'output': '{output}/demo-{version}.zip'}},
            'config': config_entries or [],
            'dependencies': list((deps or {}).keys()),
            'forbidden': forbidden if forbidden is not None else ['root-path.txt'],
            'doctor': ({'command': doctor_cmd} if doctor_cmd is not None else None),
        }
        if version_sources:
            spec['version_sources'] = [
                {'file': 'main.py', 'pattern': "^VERSION\\s*=\\s*'([^']+)'"},
                {'file': 'pack.py', 'pattern': "^VERSION\\s*=\\s*'([^']+)'"},
            ]
        write_json(self.tool_dir / 'release.json', spec)
        if with_git:
            (self.root / '.gitignore').write_text('dist/\n', encoding='utf-8')
            git(self.root, 'init', '-q')
            git(self.root, 'config', 'user.name', 'studio-test')
            git(self.root, 'config', 'user.email', 'studio-test@local')
            git(self.root, 'add', '-A')
            git(self.root, 'commit', '-q', '-m', 'fixture')
        self.dist = self.root / 'dist'


class DoctorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_null_doctor_warn_and_exit_codes(self):
        Fixture(self.root, with_git=False)
        r0 = doctor.run_doctor(self.root, 'demo', strict=False)
        self.assertEqual(r0['exit_code'], 0)
        self.assertEqual(r0['overall'], 'ok')
        item = [c for c in r0['checks'] if c['id'] == 'tool.doctor'][0]
        self.assertEqual(item['status'], 'skip')
        self.assertEqual(item['message'], '专属检查：未配置，未执行')
        self.assertEqual(r0['summary']['skip'], 1)
        r1 = doctor.run_doctor(self.root, 'demo', strict=True)
        self.assertEqual(r1['exit_code'], 0)
        self.assertEqual(r1['overall'], 'ok')

    def test_custom_doctor_exit_codes(self):
        cases = [(0, 'ok', 0), (10, 'warn', 0), (20, 'fail', 2), (5, 'error', 3)]
        for idx, (code, status, exit_code) in enumerate(cases):
            with self.subTest(code=code):
                root = self.root / str(idx)
                root.mkdir()
                Fixture(root, with_git=False, doctor_cmd='python -c "import sys; sys.exit(%d)"' % code)
                result = doctor.run_doctor(root, 'demo', strict=False)
                item = [c for c in result['checks'] if c['id'] == 'tool.doctor'][0]
                self.assertEqual(item['status'], status)
                self.assertEqual(result['exit_code'], exit_code)

    def test_config_value_and_env_mismatch_are_warns(self):
        root = self.root / 'cfg'
        config_entry = {
            'file': 'root-path.txt', 'format': 'text_line',
            'fields': {'game_root': 'paths.game_root'},
            'env': [{'name': 'DEMO_GAME_ROOT_TEST', 'key': 'paths.game_root'}],
        }
        fx = Fixture(root, with_git=False, config_entries=[config_entry])
        (fx.tool_dir / 'root-path.txt').write_text(str(root / 'other-game'), encoding='utf-8')
        os.environ['DEMO_GAME_ROOT_TEST'] = str(root / 'env-game')
        try:
            result = doctor.run_doctor(root, 'demo', strict=False)
        finally:
            os.environ.pop('DEMO_GAME_ROOT_TEST', None)
        warns = [c for c in result['checks'] if c['status'] == 'warn']
        messages = '\n'.join(c['message'] for c in warns)
        self.assertEqual(result['exit_code'], 0)
        self.assertIn('file:root-path.txt', messages)
        self.assertIn('env:DEMO_GAME_ROOT_TEST', messages)
        self.assertIn('配置不一致', messages)

    def test_secret_env_not_in_json_result(self):
        root = self.root / 'secret'
        secret = 'super-secret-token-value-12345'
        os.environ['TEST_SECRET_KEY'] = secret
        try:
            Fixture(root, with_git=False,
                    doctor_cmd='python -c "import os; print(os.environ[\'TEST_SECRET_KEY\'])"')
            result = doctor.run_doctor(root, 'demo', strict=False)
        finally:
            os.environ.pop('TEST_SECRET_KEY', None)
        text = json.dumps(common.redact_obj(result), ensure_ascii=False)
        self.assertNotIn(secret, text)
        self.assertIn('***', text)

    def test_config_error_cli_exit_3(self):
        import cli
        old = cli.STUDIO_ROOT
        try:
            cli.STUDIO_ROOT = self.root / 'missing-root'
            rc = cli.main(['doctor', '--tool', 'demo', '--json'])
        finally:
            cli.STUDIO_ROOT = old
        self.assertEqual(rc, 3)


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_release_success(self):
        fx = Fixture(self.root)
        runner = release.ReleaseRunner(self.root, 'demo', dist_root=fx.dist,
                                       echo=lambda _s: None)
        result = runner.run()
        archive = fx.dist / '压缩包目录' / 'demo' / 'demo-1.0.zip'
        unpacked = fx.dist / 'demo' / 'demo-pkg-1.0'
        self.assertEqual(Path(result['zip']), archive)
        self.assertEqual(Path(result['unpacked_dir']), unpacked)
        self.assertTrue(archive.is_file())
        self.assertTrue((unpacked / 'main.py').is_file())
        self.assertFalse((unpacked / 'build').exists())
        with zipfile.ZipFile(archive) as zf:
            self.assertEqual(zf.namelist(), ['demo-pkg-1.0/main.py'])
        files = sorted(p.relative_to(fx.dist).as_posix()
                       for p in fx.dist.rglob('*') if p.is_file())
        self.assertEqual(files, ['demo/demo-pkg-1.0/main.py', '压缩包目录/demo/demo-1.0.zip'])
        tags = git(self.root, 'tag', '--list', 'demo-v1.0').stdout.strip()
        self.assertEqual(tags, 'demo-v1.0')
        tag_commit = git(self.root, 'rev-list', '-n', '1', 'demo-v1.0').stdout.strip()
        self.assertEqual(tag_commit, runner.commit)

    def test_multiple_versions_accumulate_under_tool_dirs(self):
        fx = Fixture(self.root)
        release.ReleaseRunner(self.root, 'demo', dist_root=fx.dist, echo=lambda _s: None).run()
        bump_version(fx, '1.1')
        release.ReleaseRunner(self.root, 'demo', dist_root=fx.dist, echo=lambda _s: None).run()
        archives = fx.dist / '压缩包目录' / 'demo'
        unpacked = fx.dist / 'demo'
        self.assertEqual(sorted(p.name for p in archives.iterdir()),
                         ['demo-1.0.zip', 'demo-1.1.zip'])
        self.assertEqual(sorted(p.name for p in unpacked.iterdir()),
                         ['demo-pkg-1.0', 'demo-pkg-1.1'])
        self.assertTrue((unpacked / 'demo-pkg-1.0' / 'main.py').is_file())
        self.assertTrue((unpacked / 'demo-pkg-1.1' / 'main.py').is_file())
        self.assertEqual(git(self.root, 'tag', '--list').stdout.split(),
                         ['demo-v1.0', 'demo-v1.1'])

    def test_existing_destination_is_not_overwritten(self):
        fx = Fixture(self.root)
        archive = fx.dist / '压缩包目录' / 'demo' / 'demo-1.0.zip'
        archive.parent.mkdir(parents=True)
        archive.write_bytes(b'existing')
        runner = release.ReleaseRunner(self.root, 'demo', dist_root=fx.dist, echo=lambda _s: None)
        with self.assertRaises(release.ReleaseError) as cm:
            runner.run()
        self.assertIn('已存在', str(cm.exception))
        self.assertEqual(archive.read_bytes(), b'existing')
        self.assertFalse((fx.dist / 'demo' / 'demo-pkg-1.0').exists())

    def test_tag_failure_rolls_back_to_staging(self):
        fx = Fixture(self.root)
        class FailTagRunner(release.ReleaseRunner):
            def _create_tag(self, tag, commit):
                class R:
                    returncode = 1
                    stdout = ''
                    stderr = 'simulated tag failure'
                return R()
        runner = FailTagRunner(self.root, 'demo', dist_root=fx.dist, echo=lambda _s: None)
        with self.assertRaises(release.ReleaseError) as cm:
            runner.run()
        self.assertIn('撤回 staging', str(cm.exception))
        archive = fx.dist / '压缩包目录' / 'demo' / 'demo-1.0.zip'
        unpacked = fx.dist / 'demo' / 'demo-pkg-1.0'
        self.assertFalse(archive.exists())
        self.assertFalse(unpacked.exists())
        staging = Path(runner.staging_dir)
        self.assertTrue(staging.is_dir())
        self.assertTrue((staging / 'demo-1.0.zip').is_file())
        self.assertTrue((staging / 'demo-pkg-1.0' / 'main.py').is_file())
        self.assertFalse((staging / 'build').exists())
        self.assertFalse(git(self.root, 'tag', '--list', 'demo-v1.0').stdout.strip())

    def test_package_validation_failure_blocks_release(self):
        fx = Fixture(self.root, bad_pack=True)
        runner = release.ReleaseRunner(self.root, 'demo', dist_root=fx.dist, echo=lambda _s: None)
        with self.assertRaises(release.ReleaseError) as cm:
            runner.run()
        self.assertIn('包内校验失败', str(cm.exception))
        self.assertFalse((fx.dist / '压缩包目录' / 'demo' / 'demo-1.0.zip').exists())
        self.assertFalse((fx.dist / 'demo' / 'demo-pkg-1.0').exists())
        self.assertFalse(Path(runner.staging_dir).exists())
        self.assertFalse(git(self.root, 'tag', '--list', 'demo-v1.0').stdout.strip())

    def test_release_ignores_zip_crc_mismatch(self):
        fx = Fixture(self.root, bad_crc=True)
        result = release.ReleaseRunner(self.root, 'demo', dist_root=fx.dist,
                                       echo=lambda _s: None).run()
        archive = Path(result['zip'])
        with zipfile.ZipFile(archive) as zf:
            self.assertEqual(zf.testzip(), 'demo-pkg-1.0/main.py')
        self.assertTrue(Path(result['unpacked_dir'], 'main.py').is_file())

    def test_localized_version_check_uses_utf8_output(self):
        fx = Fixture(self.root, localized_version_output=True)
        result = release.ReleaseRunner(self.root, 'demo', dist_root=fx.dist,
                                       echo=lambda _s: None).run()
        self.assertTrue(Path(result['zip']).is_file())

    def test_version_source_mismatch_blocks_release(self):
        fx = Fixture(self.root, version_sources=False)
        (fx.tool_dir / 'main.py').write_text("VERSION = '1.1'\nprint('v' + VERSION)\n",
                                             encoding='utf-8')
        spec_path = fx.tool_dir / 'release.json'
        spec = json.loads(spec_path.read_text(encoding='utf-8'))
        spec['version_sources'] = [{'file': 'main.py', 'pattern': "^VERSION\\s*=\\s*'([^']+)'"}]
        spec_path.write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding='utf-8')
        git(self.root, 'add', '-A')
        git(self.root, 'commit', '-q', '-m', 'add version source')
        runner = release.ReleaseRunner(self.root, 'demo', dist_root=fx.dist, echo=lambda _s: None)
        with self.assertRaises(release.ReleaseError) as cm:
            runner.run()
        self.assertIn('版本来源不一致', str(cm.exception))
        self.assertFalse((fx.dist / '压缩包目录' / 'demo' / 'demo-1.0.zip').exists())
        self.assertFalse((fx.dist / 'demo' / 'demo-pkg-1.0').exists())


if __name__ == '__main__':
    unittest.main()
