# -*- coding: utf-8 -*-
"""改 CoachBooster.bin 里某条增能的 amount（用于验证 cpk 表数据是否真的进游戏）。

用法：
    python -B work/ef27-gateway-clone/patch_booster.py <cpk> <id> <new_amount> [--apply]
记录格式：4 字节 little-endian = id(10位) | amount(5位)<<10 | attribute(5位)<<15
"""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'runtime'))
import native_cpk as nc  # noqa: E402

TABLE = 'common/etc/pesdb/CoachBooster.bin'


def main():
    if len(sys.argv) < 4:
        raise SystemExit(__doc__)
    cpk_path = sys.argv[1]
    target = int(sys.argv[2])
    amount = int(sys.argv[3])
    apply_ = '--apply' in sys.argv
    raw = open(cpk_path, 'rb').read()
    cpk = nc.Cpk(raw)
    blob = nc.unwrap(cpk.read(TABLE))
    hit = None
    for i in range(0, len(blob) - 3, 4):
        v = int.from_bytes(blob[i:i + 4], 'little')
        if (v & 0x3FF) == target:
            hit = i
            print('found id', target, 'amount', (v >> 10) & 31, 'attr', (v >> 15) & 31,
                  'hex', blob[i:i + 4].hex())
            break
    if hit is None:
        raise SystemExit('id not found')
    v = int.from_bytes(blob[hit:hit + 4], 'little')
    v = (v & ~(31 << 10)) | ((amount & 31) << 10)
    new_blob = bytearray(blob)
    new_blob[hit:hit + 4] = v.to_bytes(4, 'little')
    print('new hex', bytes(new_blob[hit:hit + 4]).hex())
    if not apply_:
        print('DRY RUN')
        return
    wrapped = nc.wrap(bytes(new_blob), cpk.read(TABLE))
    out = cpk.replace({TABLE: wrapped})
    open(cpk_path, 'wb').write(out)
    print('written', cpk_path, len(raw), '->', len(out))


if __name__ == '__main__':
    main()
