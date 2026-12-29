import importlib.util
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch


APP = Path(__file__).resolve().parents[1] / 'app'


class Value:
    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value


class Status:
    def __init__(self):
        self.value = None

    def set(self, value):
        self.value = value


class CoachEditorSlotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old_store = sys.modules.get('coach_store')
        cls.store = types.ModuleType('coach_store')
        sys.modules['coach_store'] = cls.store
        cls.app_path_was_present = str(APP) in sys.path
        spec = importlib.util.spec_from_file_location(
            'coach_editor_slots_test', APP / 'coach_editor.py')
        cls.editor_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.editor_module)

    @classmethod
    def tearDownClass(cls):
        if cls.old_store is None:
            sys.modules.pop('coach_store', None)
        else:
            sys.modules['coach_store'] = cls.old_store
        if not cls.app_path_was_present and str(APP) in sys.path:
            sys.path.remove(str(APP))

    def make_editor(self, ability_ids):
        editor = types.SimpleNamespace(
            current={'key': (10, 20), 'name': 'Test Coach', 'ability_id': ability_ids},
            status=Status(),
        )

        def combo_id(var, ids, texts):
            try:
                return ids[texts.index(var.get())]
            except ValueError:
                return None

        editor._need_coach = lambda: editor.current
        editor._combo_id = combo_id
        return editor

    def test_saves_one_changed_slot_and_preserves_unselected_slots(self):
        editor = self.make_editor([101, 202, 303, 404])
        slots = ((0, Value('Booster 999'), '增能 1'),
                 (1, Value('（缺失）编号 0'), '增能 2'))
        ids = [101, 202, 303, 404, 999]
        texts = ['Booster %d' % value for value in ids]

        with patch.object(self.store, 'set_slots', create=True,
                          return_value=({}, 'backup.bak')) as save:
            self.editor_module.App._save_slots(editor, slots, ids, texts, '增能')

        save.assert_called_once_with((10, 20), {0: 999})
        self.assertIn('增能 1=999', editor.status.value)

    def test_saves_two_changed_slots_together(self):
        editor = self.make_editor([101, 202, 303, 404])
        slots = ((0, Value('Booster 999'), '增能 1'),
                 (1, Value('Booster 888'), '增能 2'))
        ids = [101, 202, 303, 404, 888, 999]
        texts = ['Booster %d' % value for value in ids]

        with patch.object(self.store, 'set_slots', create=True,
                          return_value=({}, 'backup.bak')) as save:
            self.editor_module.App._save_slots(editor, slots, ids, texts, '增能')

        save.assert_called_once_with((10, 20), {0: 999, 1: 888})

    def test_slot_saver_accepts_three_entries_for_future_layouts(self):
        editor = self.make_editor([101, 202, 303, 404, 505])
        slots = ((0, Value('Booster 999'), '增能 1'),
                 (1, Value('Booster 888'), '增能 2'),
                 (4, Value('Booster 777'), '增能 3'))
        ids = [101, 202, 303, 404, 505, 777, 888, 999]
        texts = ['Booster %d' % value for value in ids]

        with patch.object(self.store, 'set_slots', create=True,
                          return_value=({}, 'backup.bak')) as save:
            self.editor_module.App._save_slots(editor, slots, ids, texts, '增能')

        save.assert_called_once_with((10, 20), {0: 999, 1: 888, 4: 777})

    def test_store_batch_update_preserves_other_slots(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            save_path = root / 'data' / 'gateway' / 'my-team.sqlite3'
            save_path.parent.mkdir(parents=True)
            save_path.touch()
            fake_modules = {
                name: types.ModuleType(name)
                for name in ('native_cpk', 'coach_link_edit', 'local_mods', 'save_backup')
            }
            original_path = list(sys.path)
            with patch.dict(os.environ, {'EF27_GAME_ROOT': str(root),
                                         'EF27_COACH_EDITOR_ROOT': str(root)}):
                with patch.dict(sys.modules, fake_modules):
                    spec = importlib.util.spec_from_file_location(
                        'coach_store_slots_test', APP / 'coach_store.py')
                    store_module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(store_module)
            sys.path[:] = original_path

            doc = {'ability_id': [101, 202, 303, 404, 505]}

            def update(_key, mutate, _tag):
                mutate(doc)
                return doc, 'backup.bak'

            with patch.object(store_module, '_update_coach', side_effect=update) as save:
                _doc, backup = store_module.set_slots((10, 20), {0: 999, 2: 888, 4: 777})

            self.assertEqual(doc['ability_id'], [999, 202, 888, 404, 777])
            self.assertEqual(backup, 'backup.bak')
            save.assert_called_once()


if __name__ == '__main__':
    unittest.main()
