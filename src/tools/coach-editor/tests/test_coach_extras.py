import struct
import sys
import tempfile
import unittest
from pathlib import Path


APP = Path(__file__).resolve().parents[1] / 'app'
sys.path.insert(0, str(APP))
import extra_boosters  # noqa: E402


def build_file(records):
    body = b''
    for kind, bid, payload in records:
        body += struct.pack('<II', kind, bid) + bytes(payload)
    header = b'PCTEAM01' + struct.pack('<II', 1, len(records))
    header += struct.pack('<Q', extra_boosters._fnv1a64(body))
    return header + body


def payload(**cells):
    data = bytearray(32)
    for index, value in cells.items():
        data[int(index)] = value & 0xff
    return data


class ExtraBoosterTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.path = self.root / 'data' / 'client' / 'pc-team-effects.bin'
        self.path.parent.mkdir(parents=True)
        self.original = build_file([
            (1, 445, payload()),
            (3, 720, payload(**{'11': 2})),
            (3, 930, payload(**{'3': 2})),
        ])
        self.path.write_bytes(self.original)

    def tearDown(self):
        self._tmp.cleanup()

    def test_read_returns_attached_rows(self):
        self.assertEqual(extra_boosters.read(self.root), {
            720: [(11, 2)],
            930: [(3, 2)],
        })

    def test_update_rewrites_checksum_and_is_reread(self):
        backup_dir = self.root / 'backups'
        backup = extra_boosters.update(self.root, 930, 11, 3, backup_dir=backup_dir)
        self.assertEqual(Path(backup).read_bytes(), self.original)
        data = self.path.read_bytes()
        self.assertEqual(extra_boosters.read(self.root), {
            720: [(11, 2)],
            930: [(11, 3)],
        })
        self.assertEqual(struct.unpack_from('<Q', data, 16)[0],
                         extra_boosters._fnv1a64(data[24:]))
        self.assertEqual(len(data), len(self.original))
        # unrelated row untouched
        self.assertEqual(data[24 + 40:24 + 80], self.original[24 + 40:24 + 80])

    def test_update_refuses_to_add_row_for_unattached_booster(self):
        with self.assertRaises(ValueError):
            extra_boosters.update(self.root, 512, 3, 2)
        self.assertEqual(self.path.read_bytes(), self.original)

    def test_read_rereads_not_cached(self):
        self.assertEqual(extra_boosters.read(self.root)[930], [(3, 2)])
        self.path.write_bytes(build_file([(3, 930, payload(**{'11': 2}))]))
        self.assertEqual(extra_boosters.read(self.root), {930: [(11, 2)]})

    def test_missing_file_is_no_extras(self):
        self.path.unlink()
        self.assertEqual(extra_boosters.read(self.root), {})

    def test_pc_attribute_order(self):
        self.assertEqual(extra_boosters.ATTRIBUTES[3], '紧密控球')
        self.assertEqual(extra_boosters.ATTRIBUTES[11], '加速')


if __name__ == '__main__':
    unittest.main()
