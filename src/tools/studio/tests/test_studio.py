# -*- coding: utf-8 -*-
"""Studio 最小测试：doctor 退出码/配置对比/脱敏，release 和包内校验。"""
import json
import os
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
import dependencies  # noqa: E402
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
    fx.version = new_version


class Fixture:
    def __init__(self, root, *, doctor_cmd=None, config_entries=None, forbidden=None,
                 bad_pack=False, bad_crc=False, unsafe_path=False,
                 version_sources=True, deps=None, version='1.0'):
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
        extra = ''
        if bad_pack:
            extra += "    z.writestr('%s/root-path.txt', 'bad')\n" % root_name
        if unsafe_path:
            extra += "    z.writestr('../outside.txt', 'bad')\n"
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
        spec = {
            'id': 'demo',
            'version': version,
            'package_root': 'demo-pkg-{version}',
            'entry': 'main.py',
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
        self.dist = self.root / 'dist'


class DoctorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_null_doctor_warn_and_exit_codes(self):
        Fixture(self.root)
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
                Fixture(root, doctor_cmd='python -c "import sys; sys.exit(%d)"' % code)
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
        fx = Fixture(root, config_entries=[config_entry])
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
            Fixture(root,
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

    def test_file_dependency_accepts_any_declared_sha256_and_legacy_string(self):
        root = self.root / 'file-dependency'
        fx = Fixture(root)
        dep_path = fx.game / 'native_cpk.pyd'
        dep_path.write_bytes(b'author-updated-native-cpk')
        studio_file = root / 'config' / 'studio.toml'
        studio_file.write_text(studio_file.read_text(encoding='utf-8')
                               + "native_cpk = '%s'\n" % str(dep_path), encoding='utf-8')
        actual_sha = common.sha256_file(dep_path)
        cfg = studio_config.StudioConfig(root)
        definition = {'kind': 'file', 'studio_key': 'paths.native_cpk',
                      'file': 'native_cpk.pyd', 'sha256': ['0' * 64, actual_sha]}
        accepted = dependencies.check_dependency(cfg, 'native_cpk', definition)
        self.assertEqual(accepted['status'], 'ok')

        legacy = dependencies.check_dependency(
            cfg, 'native_cpk', dict(definition, sha256=actual_sha))
        self.assertEqual(legacy['status'], 'ok')

        rejected = dependencies.check_dependency(
            cfg, 'native_cpk', dict(definition, sha256=['0' * 64]))
        self.assertEqual(rejected['status'], 'fail')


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
        self.assertEqual(Path(result['zip']), archive)
        self.assertIsNone(result['unpacked_dir'])
        self.assertTrue(archive.is_file())
        self.assertFalse((fx.dist / 'demo').exists())
        with zipfile.ZipFile(archive) as zf:
            self.assertEqual(zf.namelist(), ['demo-pkg-1.0/main.py'])
        files = sorted(p.relative_to(fx.dist).as_posix()
                       for p in fx.dist.rglob('*') if p.is_file())
        self.assertEqual(files, ['压缩包目录/demo/demo-1.0.zip'])
        self.assertFalse((self.root / '.git').exists())

    def test_multiple_versions_accumulate_under_tool_dirs(self):
        fx = Fixture(self.root)
        release.ReleaseRunner(self.root, 'demo', dist_root=fx.dist, echo=lambda _s: None).run()
        bump_version(fx, '1.1')
        release.ReleaseRunner(self.root, 'demo', dist_root=fx.dist, echo=lambda _s: None).run()
        archives = fx.dist / '压缩包目录' / 'demo'
        self.assertEqual(sorted(p.name for p in archives.iterdir()),
                         ['demo-1.0.zip', 'demo-1.1.zip'])
        self.assertFalse((fx.dist / 'demo').exists())
        self.assertFalse((self.root / '.git').exists())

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
        self.assertFalse((fx.dist / 'demo').exists())

    def test_package_validation_failure_blocks_release(self):
        fx = Fixture(self.root, bad_pack=True)
        runner = release.ReleaseRunner(self.root, 'demo', dist_root=fx.dist, echo=lambda _s: None)
        with self.assertRaises(release.ReleaseError) as cm:
            runner.run()
        self.assertIn('ZIP 内含禁用项', str(cm.exception))
        self.assertFalse((fx.dist / '压缩包目录' / 'demo' / 'demo-1.0.zip').exists())
        self.assertFalse((fx.dist / 'demo').exists())
        self.assertFalse(Path(runner.staging_dir).exists())

    def test_unsafe_zip_path_blocks_release_without_extracting(self):
        fx = Fixture(self.root, unsafe_path=True)
        runner = release.ReleaseRunner(self.root, 'demo', dist_root=fx.dist, echo=lambda _s: None)
        with self.assertRaises(release.ReleaseError) as cm:
            runner.run()
        self.assertIn('不安全路径', str(cm.exception))
        self.assertFalse((fx.dist / '压缩包目录' / 'demo' / 'demo-1.0.zip').exists())
        self.assertFalse((self.root / 'outside.txt').exists())

    def test_release_ignores_zip_crc_mismatch(self):
        fx = Fixture(self.root, bad_crc=True)
        result = release.ReleaseRunner(self.root, 'demo', dist_root=fx.dist,
                                       echo=lambda _s: None).run()
        archive = Path(result['zip'])
        with zipfile.ZipFile(archive) as zf:
            self.assertEqual(zf.testzip(), 'demo-pkg-1.0/main.py')
        self.assertIsNone(result['unpacked_dir'])

    def test_version_source_mismatch_blocks_release(self):
        fx = Fixture(self.root, version_sources=False)
        (fx.tool_dir / 'main.py').write_text("VERSION = '1.1'\nprint('v' + VERSION)\n",
                                             encoding='utf-8')
        spec_path = fx.tool_dir / 'release.json'
        spec = json.loads(spec_path.read_text(encoding='utf-8'))
        spec['version_sources'] = [{'file': 'main.py', 'pattern': "^VERSION\\s*=\\s*'([^']+)'"}]
        spec_path.write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding='utf-8')
        runner = release.ReleaseRunner(self.root, 'demo', dist_root=fx.dist, echo=lambda _s: None)
        with self.assertRaises(release.ReleaseError) as cm:
            runner.run()
        self.assertIn('版本来源不一致', str(cm.exception))
        self.assertFalse((fx.dist / '压缩包目录' / 'demo' / 'demo-1.0.zip').exists())
        self.assertFalse((fx.dist / 'demo' / 'demo-pkg-1.0').exists())


if __name__ == '__main__':
    unittest.main()
