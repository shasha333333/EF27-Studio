# -*- coding: utf-8 -*-
r"""Smoke-test the new 替换心有灵犀 window (read-only DB shim, no writes)."""
import sqlite3
import sys
import tkinter as tk
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TRIANS = ROOT / 'Trians' / 'efb27-player-editor'
if not (TRIANS / 'editor.py').is_file():
    raise SystemExit('缺少 %s（V3 没有 Trians 目录，不回退旧环境）' % TRIANS)
sys.path.insert(0, str(TRIANS))
import editor  # noqa: E402


def readonly(path, mode="ro", *, timeout=3):
    return sqlite3.connect("file:" + str(path).replace("\\", "/") + "?immutable=1",
                           uri=True, timeout=timeout)


editor.database = readonly

root = tk.Tk()
root.withdraw()
app = editor.Editor.__new__(editor.Editor)
app.root = root
app.path = editor.SOURCE
try:
    app.open_coach_links()
    root.update_idletasks()
    root.update()
    print("window built OK")
finally:
    root.destroy()
