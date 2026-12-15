"""还原 expand_test.py 的改动：拷回 utoc 备份 + 把 ucas 截断回原长度。"""

import json
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
STATE = os.path.join(HERE, "..", "_data", "pc1000", "expand-test", "restore.json")
UTOC = os.path.join(ROOT, "game", "pak", "pc1000_console_win.utoc")
UCAS = os.path.join(ROOT, "game", "pak", "pc1000_console_win.ucas")

st = json.load(open(STATE, encoding="utf-8"))
size = os.path.getsize(UCAS)
if size < st["ucas_orig_size"]:
    raise SystemExit("ucas 比记录还小（%d < %d），不处理" % (size, st["ucas_orig_size"]))
shutil.copy2(st["utoc_backup"], UTOC)
with open(UCAS, "r+b") as f:
    f.truncate(st["ucas_orig_size"])
os.remove(STATE)
print("已还原：utoc 拷回，ucas %d -> %d 字节（卡 %s）" % (size, st["ucas_orig_size"], st["card"]))
