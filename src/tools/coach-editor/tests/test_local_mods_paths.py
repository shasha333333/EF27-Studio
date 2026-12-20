import importlib.util
import ntpath
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


VENDOR = Path(__file__).resolve().parents[1] / 'app' / 'vendor'


class LocalModsPathTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.game_dir = tempfile.TemporaryDirectory()
        cls.game_root = Path(cls.game_dir.name)
        (cls.game_root / 'game' / 'cpk').mkdir(parents=True)
        (cls.game_root / 'data').mkdir()
        cls.env = patch.dict(os.environ, {'EF27_GAME_ROOT': str(cls.game_root)})
        cls.env.start()
        sys.path.insert(0, str(VENDOR))
        spec = importlib.util.spec_from_file_location(
            'coach_editor_local_mods_path_test', VENDOR / 'local_mods.py')
        cls.local_mods = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.local_mods)

    @classmethod
    def tearDownClass(cls):
        sys.path.remove(str(VENDOR))
        cls.env.stop()
        cls.game_dir.cleanup()

    def test_path_on_game_drive_is_relative(self):
        path = os.path.join(str(self.game_root), 'data', 'backup.bin')
        self.assertEqual(self.local_mods._root_relative(path),
                         os.path.join('data', 'backup.bin'))

    def test_path_on_another_drive_stays_absolute(self):
        path = 'E:\\coach-editor\\backup.bin'
        root = 'D:\\EF27'
        with patch.object(self.local_mods, 'ROOT', root):
            with patch.object(self.local_mods.os.path, 'relpath', side_effect=ntpath.relpath):
                self.assertEqual(self.local_mods._root_relative(path), os.path.abspath(path))


if __name__ == '__main__':
    unittest.main()
