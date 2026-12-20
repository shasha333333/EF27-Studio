# -*- coding: utf-8 -*-
"""球员工坊 GUI —— 工坊外壳 + **内嵌**的卡面重绘界面 + 草稿卡 / 批量删卡 / 备份回滚。

主窗口 = 左栏三块 + 右侧内容区（页面切换）：
  左 1  「新建球员…」+ 草稿摘要（编辑这张 / 身份设置 / 确认出卡 / 丢弃）
  左 2  目标预览（Person 默认原画 / 未命中占位 / 无图状态）+ 可折叠「卡面横版」
  左 3  「选择卡」：搜索 / 筛选 / 卡表 / 计数
  右    内容区在 **向导页**（`ui/newplayer.py`，三步）与 **草稿编辑页**（数据 / 建模 / 卡面）
        之间切换；真卡也在同一编辑页里改，两边不共用状态。

**草稿流程（2026-12-13 起）**：
  向导检索 person + 身份策略 → 数据页/建模页/卡面页编辑同一份内存 Draft
  → 「确认出卡」交给 `lab.commit` 统一事务（校验 → dry-run → staging → 写入 → 发布 → 自检/补偿）。

卡面那套来自本目录复制的 `redraw_*.py` / `ui_layout.py` / `redraw_shop.py`，
唯一改动是 `ui_layout.build_ui(app, parent=None)` 支持嵌进 Frame、`redraw_panels._build_ui(parent)`
转传、`_update_title` 钩子（详见同目录 `README.md`）。

用法：双击 `打开球员工坊.cmd`。写入类操作要**完全退出游戏与网关**。
"""
import json
import os
import random
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

from core import common as redraw_common
from core.common import BG, LOGS, MUTED, WARN, TOOL_CARD_EDIT_ONLY

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from core import pack as builder
from core import cards as redraw_cards
from core import shop as shop
from ui import app as redraw_ui
from ui import layout as ui_layout

HERE = Path(__file__).resolve().parent
ROOT = redraw_common.ROOT
CARD_LAB = HERE / 'lab' / 'cli.py'      # 本项目自带，不再指向 work\ef27-card-lab
FACE_PACK = redraw_common.STUDIO / 'src' / 'shared' / 'base' / 'libs' / 'facepack.py'
PY = sys.executable

# ---------------------------------------------------------------- 草稿卡的原画别名
# 草稿卡（还没出卡的新卡号）在 cpk/存档/原画快照里都不存在，
# 读层时把「草稿号」映射到「模板号」，卡面页的槽位/大图/横版才能正常显示与编辑。
_ART_ALIAS = {}
_ORIG_LOAD_ART = shop.load_art
_TARGET_PH = {}          # 目标预览占位图缓存（新建 / 缺图 / 空）


def _target_placeholder(kind):
    """画一张左栏占位图（新建 Person / 已存在但无图 / 空）。不依赖字体文件。"""
    if kind in _TARGET_PH:
        return _TARGET_PH[kind]
    from PIL import Image, ImageDraw
    width, height = 88, 112
    img = Image.new('RGBA', (width, height), (28, 31, 39, 255))
    draw = ImageDraw.Draw(img)
    cx, cy = width // 2, height // 2 - 12
    color = (110, 116, 132)
    draw.ellipse([cx - 16, cy - 32, cx + 16, cy], outline=color, width=2)
    draw.arc([cx - 26, cy + 6, cx + 26, cy + 58], 200, 340, fill=color, width=2)
    if kind == 'missing':
        draw.text((cx - 4, height - 26), '?', fill=(224, 163, 58))
    _TARGET_PH[kind] = img
    return img


def _load_art(card_id, names=None):
    """草稿号 → 别名号；快照没原画时退回 cardrender 的 fetch_orig（官方卡走这条）。"""
    target = _ART_ALIAS.get(str(card_id), card_id)
    art = _ORIG_LOAD_ART(target, names)
    if art:
        return art
    out = {}
    try:
        from PIL import Image
        from cardrender import preview as _pv
        orig = _pv.fetch_orig(int(target)) or {}
        for key, src in (('_l', '_l'), ('f', 'f01'), ('_', '_')):
            path = orig.get(src)
            if not path:
                continue
            with Image.open(path) as im:
                out[key] = im.convert('RGBA')
    except Exception:                     # noqa: BLE001
        return art
    return out


shop.load_art = _load_art
VERSION = '0.13'
# 设计（卡号 style 段）：EPIC = 0500，BT = 0501
DESIGNS = [('EPIC 0500', 0x50), ('BT 0501', 0x51), ('ST 0601', 0x61)]
# 自制卡 agent 号段：每出一张取区间里第一个没用过的

# 只读的存档 / cpk 视图直接 import 后端（`cardlab.py show --json` 的进程版本）：
# 选一张卡就读一次 cpk，走子进程要 0.5~1 秒，直接调用便宜得多。
if str(HERE / 'lab') not in sys.path:
    sys.path.insert(0, str(HERE / 'lab'))
import store as lab  # noqa: E402  （列备份 / 属性 / OVR 预演；本项目的 app/lab/store.py）
import faces as lab_faces  # noqa: E402  （头模 / 外观只读索引：faces 命令的进程版本）
import draft as lab_draft  # noqa: E402  （统一内存草稿：预填 / 校验 / 参数组装）
import commit as lab_commit  # noqa: E402  （统一生成事务：唯一写盘入口）
import backups as lab_backups  # noqa: E402  （备份体检 / 保留标记 / 删除保护）
import textutil  # noqa: E402  （名字自动 ASCII 化）
from ui import fields_editor as fields_ui  # noqa: E402  （草稿字段编辑器，数据页用）
from ui import modelpage as model_ui     # noqa: E402  （建模区域：头模 / 外观 / 11 项建模参数）
from ui import newplayer as newplayer_ui  # noqa: E402  （三步新建球员向导）
from ui import sidebar as sidebar_ui     # noqa: E402  （改版侧栏：搜索 / 筛选 / 卡表）

ATTRS = [
    ('offensive_awareness', '进攻意识'), ('defensive_awareness', '防守意识'),
    ('dribbling', '盘球'), ('ball_control', '控球'), ('tight_possession', '紧逼控球'),
    ('finishing', '射门'), ('low_pass', '低传'), ('lofted_pass', '高传'),
    ('heading', '头球'), ('ball_winning', '抢球'), ('aggression', '侵略性'),
    ('defensive_engagement', '防守参与'), ('set_piece_taking', '定位球'), ('curl', '弧度'),
    ('speed', '速度'), ('acceleration', '加速'), ('kicking_power', '踢球力量'),
    ('jump', '跳跃'), ('physical_contact', '身体接触'), ('balance', '平衡'),
    ('stamina', '体力'),
    ('gk_awareness', '门将意识'), ('gk_catching', '门将接球'), ('gk_clearing', '门将解围'),
    ('gk_reflexes', '门将反应'), ('gk_reach', '门将覆盖'),
]
GK_KEYS = {k for k, _ in ATTRS if k.startswith('gk_')}
OUTFIELD = [(k, t) for k, t in ATTRS if k not in GK_KEYS]
LABEL_OF = dict(ATTRS)     # 属性 key → 中文名（对话框/提示用）

# ---------------------------------------------------------------- 随机填充
# 位置模板只给「该位置最吃」的几项定区间，其余按 BASE 走；目的是几秒钟造出一张
# 数值合理的测试卡（OVR 70~90），不是还原真实球员。
BASE_RANGE = (45, 70)
GK_BASE = (35, 45)
ARCHETYPES = {
    '前锋 CF': {'finishing': (75, 92), 'offensive_awareness': (75, 90),
               'ball_control': (70, 86), 'dribbling': (68, 85),
               'tight_possession': (65, 82), 'heading': (65, 85),
               'physical_contact': (60, 80), 'speed': (70, 88),
               'acceleration': (72, 90), 'kicking_power': (70, 88),
               'balance': (60, 78), 'jump': (60, 80), 'stamina': (60, 80),
               'low_pass': (60, 75), 'curl': (55, 75), 'set_piece_taking': (45, 70)},
    '边锋 WF': {'speed': (78, 92), 'acceleration': (80, 93), 'dribbling': (75, 90),
               'curl': (65, 82), 'finishing': (68, 85), 'tight_possession': (70, 85),
               'ball_control': (70, 85), 'stamina': (55, 75),
               'offensive_awareness': (65, 82), 'low_pass': (60, 78)},
    '中场 CM': {'low_pass': (75, 90), 'lofted_pass': (72, 88), 'ball_control': (75, 88),
               'tight_possession': (72, 86), 'dribbling': (68, 84),
               'offensive_awareness': (68, 84), 'defensive_awareness': (60, 78),
               'stamina': (70, 88), 'set_piece_taking': (60, 80), 'curl': (60, 78)},
    '后腰 DM': {'ball_winning': (75, 90), 'defensive_awareness': (72, 86),
               'defensive_engagement': (68, 84), 'physical_contact': (72, 88),
               'aggression': (65, 85), 'stamina': (72, 88), 'low_pass': (62, 78),
               'heading': (62, 80), 'ball_control': (60, 78)},
    '后卫 DF': {'defensive_awareness': (72, 88), 'ball_winning': (72, 88),
               'heading': (68, 86), 'physical_contact': (72, 88), 'jump': (68, 86),
               'aggression': (65, 85), 'defensive_engagement': (65, 82),
               'speed': (60, 78), 'stamina': (65, 82)},
    '门将 GK': {'gk_awareness': (78, 92), 'gk_catching': (78, 92),
               'gk_clearing': (75, 90), 'gk_reflexes': (78, 93), 'gk_reach': (75, 92),
               'jump': (60, 80), 'physical_contact': (55, 75),
               'kicking_power': (60, 80), 'balance': (50, 70), 'low_pass': (45, 65)},
}

SURNAME = ['MARCO', 'LUCA', 'DIEGO', 'KAI', 'NOAH', 'ANDRE', 'TOMAS', 'ELIAS',
           'SAMIR', 'YUTO', 'MIN-JAE', 'RAFA', 'OSCAR', 'IVAN', 'LEO', 'ADAM']
GIVEN = ['SILVA', 'ROSSI', 'SATO', 'KIM', 'COSTA', 'NILS', 'FERRA', 'DIAZ',
         'VEGA', 'MANE', 'KOVAC', 'HOLM', 'VALE', 'REIS', 'BLAKE', 'ZANE']


def random_name():
    return '%s %s' % (random.choice(SURNAME), random.choice(GIVEN))


def random_attrs(archetype='前锋 CF'):
    """按位置模板随机一套 26 项属性（门将 5 项非门将卡压到 40 附近）。"""
    spec = ARCHETYPES.get(archetype) or {}
    gk_card = archetype.startswith('门将')
    out = {}
    for key, _label in ATTRS:
        lo, hi = spec.get(key) or (GK_BASE if key in GK_KEYS else BASE_RANGE)
        if not gk_card and key in GK_KEYS:
            lo, hi = 38, 43          # 非门将卡的门将项游戏里本来恒 40，别乱给
        out[key] = random.randint(lo, hi)
    return out


def _cli(args):
    cmd = [PY, '-B'] + [str(a) for a in args]
    flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
    env = dict(os.environ)
    env.setdefault('PYTHONIOENCODING', 'utf-8')
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8',
                           errors='replace', creationflags=flags, env=env)
    except OSError as exc:
        return False, '', str(exc)
    return p.returncode == 0, p.stdout, p.stderr


def _game_running():
    """统一用 store 的判定（socket + 进程；模拟模式的边界校验也只在 store 里）。"""
    try:
        return lab.game_running()
    except Exception:                     # noqa: BLE001
        return False


def _apply_extra_styles(root):
    """数据页用到的 ttk.Entry / ttk.Spinbox 深色化（卡面重绘那边没这两种控件）。

    `ui_layout.apply_style` 只配了 `.` 的 foreground，Spinbox 的输入区还是**白底**，
    白底 + 浅色字 = 数字几乎看不见（2026-12-11 截图发现）。
    """
    colors = ui_layout.UI_COLORS
    style = ttk.Style(root)
    flat = dict(bordercolor=colors['border'], lightcolor=colors['field'],
                darkcolor=colors['field'])
    style.configure('TEntry', fieldbackground=colors['field'], foreground=colors['text'],
                    insertcolor=colors['text'], padding=(4, 2), **flat)
    style.map('TEntry', fieldbackground=[('readonly', colors['field'])],
              bordercolor=[('focus', colors['accent'])],
              foreground=[('disabled', colors['muted'])])
    style.configure('TSpinbox', fieldbackground=colors['field'],
                    background=colors['field'], foreground=colors['text'],
                    arrowcolor=colors['muted'], insertcolor=colors['text'],
                    padding=(4, 2), **flat)
    style.map('TSpinbox', fieldbackground=[('readonly', colors['field'])],
              background=[('active', colors['hover'])],
              arrowcolor=[('active', colors['text'])],
              bordercolor=[('focus', colors['accent'])],
              foreground=[('disabled', colors['muted'])])


def _mb(n):
    return '%.1f MB' % (n / 1048576.0)


def _text_widget(parent, **kw):
    """深色日志框（tk.Text 默认白底，跟主题对不上）。"""
    kw.setdefault('bg', ui_layout.PANEL)
    kw.setdefault('fg', ui_layout.FG)
    kw.setdefault('insertbackground', ui_layout.FG)
    kw.setdefault('relief', 'flat')
    kw.setdefault('wrap', 'none')
    return tk.Text(parent, **kw)


# ---------------------------------------------------------------- 批量删卡 / 卸卡面
class BatchDialog(tk.Toplevel):
    """批量：勾选卡 → 卸卡面 / 删卡。

    卡表自己带勾选（不依赖主界面的多选），所以主界面单选逻辑一点没动；
    默认勾上主界面当前选中的那张。

    「统一改属性」一节**隐藏**（不是你要的功能，2026-12-11 撤掉；后端
    `cardlab.py batch` / `store.update_many` 还留着没删，要恢复只需把那一节接回来）。
    """

    def __init__(self, app):
        super().__init__(app.root)      # Toplevel 的 master 要控件；传 App 外壳会 AttributeError
        self.app = app
        self.title('批量删卡 / 卸卡面')
        self.geometry('900x620')
        self.transient(app.root)
        self.rows = {}                 # iid -> card
        self.checked = set()
        self._busy = False
        # 只列「自制卡」（= components 里的卡）：批量操作绝不能扫到官方卡
        self._tool_ids = set(self.app._tool_card_ids())
        if self.app.current and str(self.app.current) in self._tool_ids:
            self.checked.add(str(self.app.current))

        top = ttk.Frame(self, padding=(10, 10, 10, 0))
        top.pack(fill='x')
        self.count_var = tk.StringVar(value='')
        ttk.Label(top, textvariable=self.count_var, foreground=MUTED).pack(side='left')
        self.filter_var = tk.StringVar()
        self.filter_var.trace_add('write', lambda *a: self._fill())
        ttk.Entry(top, textvariable=self.filter_var, width=18).pack(side='right')
        ttk.Label(top, text='过滤：').pack(side='right')

        # 底部区（工具行 + 日志）必须先 pack：pack 是按顺序分空间的，
        # 先放 body 的话它会把下面全部吃光，按钮和日志就都看不见了。
        bottom = ttk.Frame(self, padding=(10, 6, 10, 10))
        bottom.pack(side='bottom', fill='x')
        tools = ttk.Frame(bottom)
        tools.pack(fill='x')
        ttk.Button(tools, text='全选', command=lambda: self._check_all(True)).pack(side='left')
        ttk.Button(tools, text='全不选', command=lambda: self._check_all(False)).pack(
            side='left', padx=6)
        ttk.Button(tools, text='反选', command=self._invert).pack(side='left')
        self.text = _text_widget(bottom, height=8)
        self.text.pack(fill='x', pady=(6, 0))

        body = ttk.Frame(self, padding=10)
        body.pack(fill='both', expand=True)
        # 先 pack 右边（固定宽度），左表再吃剩下的：反了的话表会把右边的按钮挤没
        right = ttk.LabelFrame(body, text='动作', padding=10)
        right.pack(side='right', fill='y')
        left = ttk.Frame(body)
        left.pack(side='left', fill='both', expand=True, padx=(0, 10))

        self.tree = ttk.Treeview(left, columns=('sel', 'id', 'name', 'ovr', 'pos', 'state'),
                                 show='headings', selectmode='browse')
        for col, text, width in (('sel', '选', 32), ('id', '卡号', 128), ('name', '名字', 170),
                                 ('ovr', 'OVR', 44), ('pos', '位置', 52),
                                 ('state', '状态', 120)):
            self.tree.heading(col, text=text)
            self.tree.column(col, width=width, anchor='w' if col not in ('sel', 'ovr') else 'center')
        vsb = ttk.Scrollbar(left, orient='vertical', command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side='left', fill='both', expand=True)
        vsb.pack(side='left', fill='y')
        self.tree.bind('<Button-1>', self._on_click)

        self.b_revert = ttk.Button(right, text='卸卡面（删 ~mods 容器）',
                                   command=self._revert_faces)
        self.b_revert.pack(fill='x')
        self.b_remove = ttk.Button(right, text='删卡（cpk + 存档）', style='Danger.TButton',
                                   command=self._remove)
        self.b_remove.pack(fill='x', pady=(8, 0))
        ttk.Label(right, text='删卡不会自动删卡面容器，\n要清干净就两个都点。',
                  foreground=MUTED, justify='left').pack(anchor='w', pady=(8, 0))

        self._fill()

    # ------------------------------------------------------------ 卡表
    def _state_of(self, cid):
        st = (self.app._status_map or {}).get(cid) or {}
        if not st:
            return '?'
        missing = [name for key, name in (('in_cpk', 'cpk'), ('in_managed', '定义'),
                                          ('in_team', '实例'))
                   if not st.get(key)]
        if st.get('face_files') != 3:
            missing.append('卡面')
        return '正常' if not missing else '缺 ' + '/'.join(missing)

    def _fill(self):
        keyword = (self.filter_var.get() or '').strip().lower()
        self.tree.delete(*self.tree.get_children())
        self.rows = {}
        shown = 0
        for c in self.app.cards:
            if str(c['id']) not in self._tool_ids:
                continue
            if keyword:
                hay = ' '.join((str(c.get('name') or '').lower(), str(c['id']),
                                str(c.get('position') or '').lower()))
                if keyword not in hay:
                    continue
            iid = str(c['id'])
            self.rows[iid] = c
            self.tree.insert('', 'end', iid=iid,
                             values=('☑' if iid in self.checked else '☐', c['id'], c.get('name'),
                                     c.get('ovr'), c.get('position') or '', self._state_of(c['id'])))
            shown += 1
        self._refresh_count(shown)

    def _refresh_count(self, shown=None):
        if shown is None:
            shown = len(self.rows)
        self.count_var.set('共 %d 张，已勾 %d 张' % (shown, len(self.checked)))

    def _toggle(self, iid):
        if iid in self.checked:
            self.checked.discard(iid)
        else:
            self.checked.add(iid)
        if self.tree.exists(iid):
            values = list(self.tree.item(iid, 'values'))
            values[0] = '☑' if iid in self.checked else '☐'
            self.tree.item(iid, values=values)
        self._refresh_count()

    def _on_click(self, event):
        if self.tree.identify_region(event.x, event.y) != 'cell':
            return
        if self.tree.identify_column(event.x) != '#1':
            return
        iid = self.tree.identify_row(event.y)
        if iid:
            self._toggle(iid)
            return 'break'
        return None

    def _check_all(self, on):
        for iid in self.rows:
            if on:
                self.checked.add(iid)
            else:
                self.checked.discard(iid)
        self._fill()

    def _invert(self):
        for iid in list(self.rows):
            if iid in self.checked:
                self.checked.discard(iid)
            else:
                self.checked.add(iid)
        self._fill()

    # ------------------------------------------------------------ 动作
    def _set_busy(self, on):
        self._busy = on
        for w in (self.b_revert, self.b_remove):
            try:
                w.configure(state='disabled' if on else 'normal')
            except tk.TclError:
                pass

    def _log(self, line=''):
        self.text.insert('end', str(line).rstrip() + '\n')
        self.text.see('end')

    def _guard(self):
        if _game_running():
            messagebox.showwarning('游戏在跑', '请先完全退出游戏与网关。', parent=self)
            return False
        if not self.checked:
            messagebox.showinfo('先勾卡', '在左边「选」列点一下勾上要处理的卡。', parent=self)
            return False
        if self._busy:
            return False
        return True

    def _revert_faces(self):
        if not self._guard():
            return
        ids = sorted(int(x) for x in self.checked)
        if not messagebox.askyesno('卸卡面', '删掉这 %d 张卡的卡面容器（~mods\\CardFace）？'
                                   % len(ids), parent=self):
            return
        self._set_busy(True)
        threading.Thread(target=self._run_revert, args=(ids,), daemon=True).start()

    def _run_revert(self, ids):
        for cid in ids:
            ok, out, err = _cli([FACE_PACK, '--card', cid, '--revert'])
            self.after(0, lambda c=cid, o=out, e=err, k=ok: self._log(
                '%d 卸卡面：%s %s' % (c, 'OK' if k else '失败', (e or '').strip())))
        self.after(0, lambda: (self._set_busy(False), self.app.refresh_cards(), self._fill()))

    def _remove(self):
        if not self._guard():
            return
        ids = sorted(int(x) for x in self.checked)
        if not messagebox.askyesno(
                '删卡', '从 cpk 与存档里删掉这 %d 张卡？\n\n%s\n\n删完卡面容器要另点「卸卡面」。'
                % (len(ids), '\n'.join(str(x) for x in ids[:12])
                   + ('\n…' if len(ids) > 12 else '')), parent=self):
            return
        self._set_busy(True)
        self._log('$ cardlab remove-many %s' % ' '.join(str(x) for x in ids))
        threading.Thread(target=self._run_remove, args=(ids,), daemon=True).start()

    def _run_remove(self, ids):
        ok, out, err = _cli([CARD_LAB, 'remove-many'] + [str(x) for x in ids])
        self.after(0, lambda: self._remove_done(ok, out, err, ids))

    def _remove_done(self, ok, out, err, ids):
        self._set_busy(False)
        for line in (out or '').splitlines():
            self._log(line)
        if err:
            self._log('! ' + err.strip())
        self._log('结果：%s（%d 张）' % ('成功' if ok else '失败', len(ids)))
        self.checked = set()
        self.app._status_map = {}
        self.app.refresh_cards()
        self._tool_ids = set(self.app._tool_card_ids())
        self._fill()


# ---------------------------------------------------------------- 备份 / 回滚
class BackupDialog(tk.Toplevel):
    """备份清单 + 单次回滚 + 轮转。"""

    def __init__(self, app):
        super().__init__(app.root)      # Toplevel 的 master 要控件；传 App 外壳会 AttributeError
        self.app = app
        self.title('备份 / 回滚')
        self.geometry('1080x620')
        self.transient(app.root)
        self.pairs = []

        head = ttk.Frame(self, padding=(10, 10, 10, 0))
        head.pack(fill='x')
        self.head_var = tk.StringVar(value='')
        ttk.Label(head, textvariable=self.head_var, foreground=MUTED,
                  justify='left', wraplength=860).pack(anchor='w')

        body = ttk.Frame(self, padding=10)
        body.pack(fill='both', expand=True)
        cols = ('stamp', 'at', 'op', 'cpk', 'save', 'size', 'pin', 'note')
        self.tree = ttk.Treeview(body, columns=cols, show='headings', height=12)
        for col, text, width in (('stamp', '时间戳', 130), ('at', '时间', 140),
                                 ('op', '操作', 80), ('cpk', 'cpk', 40),
                                 ('save', '存档', 40), ('size', '占用', 72),
                                 ('pin', '保留', 90), ('note', '备注', 180)):
            self.tree.heading(col, text=text)
            self.tree.column(col, width=width, anchor='w')
        vsb = ttk.Scrollbar(body, orient='vertical', command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side='left', fill='both', expand=True)
        vsb.pack(side='left', fill='y')

        btns = ttk.Frame(self, padding=(10, 0, 10, 4))
        btns.pack(fill='x')
        self.b_backup = ttk.Button(btns, text='立即备份', command=self._backup_now)
        self.b_backup.pack(side='left')
        self.b_rollback = ttk.Button(btns, text='回滚到这一份', style='Danger.TButton',
                                     command=self._rollback)
        self.b_rollback.pack(side='left', padx=(8, 0))
        self.b_prune = ttk.Button(btns, text='整理（留基线 + 最新 2）', command=self._prune)
        self.b_prune.pack(side='left', padx=8)
        ttk.Button(btns, text='刷新', command=self.refresh).pack(side='left')
        ttk.Button(btns, text='打开目录', command=self._open_dir).pack(side='left', padx=8)

        btns2 = ttk.Frame(self, padding=(10, 0, 10, 4))
        btns2.pack(fill='x')
        self.b_audit = ttk.Button(btns2, text='核验选中（只读）', command=self._audit_selected)
        self.b_audit.pack(side='left')
        self.b_pin = ttk.Button(btns2, text='长期保留', command=self._pin_selected)
        self.b_pin.pack(side='left', padx=6)
        self.b_unpin = ttk.Button(btns2, text='解除保留', command=self._unpin_selected)
        self.b_unpin.pack(side='left')
        self.b_delete = ttk.Button(btns2, text='删除选中备份…', style='Danger.TButton',
                                   command=self._delete_selected)
        self.b_delete.pack(side='left', padx=8)
        ttk.Label(btns2, text='受保护的备份删除会被业务层拒绝；删除前会重新核验 cpk/save',
                  foreground=MUTED).pack(side='left', padx=6)

        self.text = _text_widget(self, height=9)
        self.text.pack(fill='x', padx=10, pady=(0, 10))
        self.refresh()

    def log(self, line=''):
        self.text.insert('end', str(line).rstrip() + '\n')
        self.text.see('end')

    def _set_busy(self, on):
        for w in (self.b_backup, self.b_rollback, self.b_prune,
                  self.b_audit, self.b_pin, self.b_unpin, self.b_delete):
            try:
                w.configure(state='disabled' if on else 'normal')
            except tk.TclError:
                pass

    def refresh(self):
        self.pairs = lab.backup_pairs()
        self.tree.delete(*self.tree.get_children())
        for i, p in enumerate(self.pairs):
            notes = []
            if i == 0:
                notes.append('最新')
            if i == len(self.pairs) - 1:
                notes.append('基线')
            if p['approx']:
                notes.append('存档近似配对')
            pin = lab_backups.pin_info(p['stamp'])
            self.tree.insert('', 'end', iid=p['stamp'],
                             values=(p['stamp'], p['at'], p['op'] or '-',
                                     '有' if p['cpk'] else '-',
                                     '有' if p['save'] else '-',
                                     _mb(p['size']),
                                     (pin or {}).get('reason') or '—',
                                     ' '.join(notes)))
        try:
            st = lab.status()
            live = (st.get('on_disk') or '')[:16]
            same = st.get('copies_consistent')
            self.head_var.set('live 包 %s  哈希 %s  三份副本一致：%s  游戏在跑：%s\n'
                              '共 %d 份备份（%s）；回滚 = 把 cpk 与存档一起还原到那一份之前。'
                              % (st.get('live'), live, '是' if same else '否',
                                 '是（写入会被拒绝）' if _game_running() else '否',
                                 len(self.pairs),
                                 _mb(sum(p['size'] for p in self.pairs))))
        except Exception as exc:              # noqa: BLE001
            self.head_var.set('读 live 状态失败：%s' % exc)
        if self.pairs:
            self.tree.selection_set(self.pairs[0]['stamp'])

    def _selected(self):
        sel = self.tree.selection()
        return next((p for p in self.pairs if p['stamp'] == (sel[0] if sel else '')), None)

    # ---------------------------------------------------------------- 体检 / 保留 / 删除
    def _audit_selected(self):
        pair = self._selected()
        if not pair:
            messagebox.showinfo('先选一份', '在上表里点一行。', parent=self)
            return
        self.log('核验 %s（解析 cpk + 存档，可能要几秒）…' % pair['stamp'])
        threading.Thread(target=self._run_audit, args=(pair['stamp'],), daemon=True).start()

    def _run_audit(self, stamp):
        try:
            res = lab_backups.verify(stamp)
        except Exception as exc:              # noqa: BLE001
            res = {'ok': False, 'errors': [str(exc)], 'stamp': stamp}
        self.after(0, lambda: self._audit_done(res))

    def _audit_done(self, res):
        cpk = res.get('cpk') or {}
        save = res.get('save') or {}
        if res.get('ok'):
            self.log('  通过：cpk players=%s 外观=%s VD残尾=%s / save managed=%s'
                     % (cpk.get('players'), cpk.get('appearance'), cpk.get('vd_tail'),
                        save.get('managed')))
        else:
            self.log('  失败：' + '；'.join(res.get('errors') or []))
        if res.get('protected'):
            self.log('  该份受保护：%s' % ((res.get('pin') or {}).get('reason') or '长期保留'))

    def _pin_selected(self):
        pair = self._selected()
        if not pair:
            messagebox.showinfo('先选一份', '在上表里点一行。', parent=self)
            return
        if not messagebox.askyesno(
                '长期保留', '给 %s 加长期保留标记？\n\n标记后 backup-delete / 界面删除都会拒绝。'
                % pair['stamp'], parent=self):
            return
        info = lab_backups.pin(pair['stamp'], '长期保留')
        self.log('已标记保留：%s（%s）' % (pair['stamp'], info['reason']))
        self.refresh()

    def _unpin_selected(self):
        pair = self._selected()
        if not pair:
            messagebox.showinfo('先选一份', '在上表里点一行。', parent=self)
            return
        if not lab_backups.pin_info(pair['stamp']):
            self.log('%s 没有保留标记。' % pair['stamp'])
            return
        if not messagebox.askyesno(
                '解除保留', '解除 %s 的长期保留？\n\n解除不会删除，只是之后允许删除。'
                % pair['stamp'], parent=self):
            return
        lab_backups.unpin(pair['stamp'])
        self.log('已解除保留：%s' % pair['stamp'])
        self.refresh()

    def _delete_selected(self):
        pair = self._selected()
        if not pair:
            messagebox.showinfo('先选一份', '在上表里点一行。', parent=self)
            return
        plan = lab_backups.delete(pair['stamp'], dry_run=True)
        if plan.get('error'):
            messagebox.showerror('不能删除', plan['error'], parent=self)
            self.log('拒绝删除 %s：%s' % (pair['stamp'], plan['error']))
            return
        check = plan.get('verify') or {}
        cpk = check.get('cpk') or {}
        save = check.get('save') or {}
        if not messagebox.askyesno(
                '删除备份',
                '删除 %s（%s）？\n\n'
                '· 核验：通过（players=%s / 外观=%s / managed=%s）\n'
                '· 文件：%s\n· 释放：%s\n\n'
                '只删这一对；回滚和轮转逻辑不变。'
                % (pair['stamp'], pair['at'], cpk.get('players'), cpk.get('appearance'),
                   save.get('managed'),
                   '\n  '.join(os.path.basename(f) for f in plan['files']),
                   _mb(plan['freed'])), parent=self):
            return
        threading.Thread(target=self._run_delete, args=(pair['stamp'],), daemon=True).start()

    def _run_delete(self, stamp):
        try:
            plan = lab_backups.delete(stamp, dry_run=False)
        except Exception as exc:              # noqa: BLE001
            plan = {'ok': False, 'error': str(exc), 'files': []}
        self.after(0, lambda: self._delete_done(plan))

    def _delete_done(self, plan):
        if plan.get('ok'):
            self.log('已删除 %s（%d 个文件，%s）'
                     % (plan['stamp'], len(plan.get('removed') or []),
                        _mb(plan.get('freed') or 0)))
        else:
            self.log('删除失败：%s' % plan.get('error'))
        self.refresh()

    def _backup_now(self):
        self._set_busy(True)
        self.log('正在备份 cpk + 存档…')
        threading.Thread(target=self._run_backup, daemon=True).start()

    def _run_backup(self):
        try:
            pair = lab.backup_now('manual')
            line = '已备份 %s（%s）' % (pair['stamp'], _mb(pair['size']))
        except Exception as exc:              # noqa: BLE001
            line = '备份失败：%s' % exc
        self.after(0, lambda: (self._set_busy(False), self.log(line), self.refresh()))

    def _rollback(self):
        pair = self._selected()
        if not pair:
            messagebox.showinfo('先选一份', '在上表里点一行（默认最新一份）。', parent=self)
            return
        if _game_running():
            messagebox.showwarning('游戏在跑', '请先完全退出游戏与网关。', parent=self)
            return
        try:
            plan = lab.rollback(stamp=pair['stamp'], dry_run=True)
        except Exception as exc:              # noqa: BLE001
            messagebox.showerror('回滚预检失败', str(exc), parent=self)
            return
        detail = '\n'.join('· ' + line for line in plan['changes']) or '（没有差异）'
        if not messagebox.askyesno(
                '确认回滚',
                '把 cpk 与存档一起还原到 %s 之前？\n\n%s\n\n'
                '· 回滚前会先把「现在」自动备份一份（还能再滚回来）\n'
                '· 卡面容器（~mods\\CardFace）不在回滚范围内' % (pair['at'], detail),
                parent=self):
            return
        self._set_busy(True)
        self.log('$ cardlab rollback --stamp %s' % pair['stamp'])
        threading.Thread(target=self._run_rollback, args=(pair['stamp'],), daemon=True).start()

    def _run_rollback(self, stamp):
        ok, out, err = _cli([CARD_LAB, 'rollback', '--stamp', stamp])
        self.after(0, lambda: self._rollback_done(ok, out, err))

    def _rollback_done(self, ok, out, err):
        self._set_busy(False)
        for line in (out or '').splitlines():
            self.log(line)
        if err:
            self.log('! ' + err.strip())
        self.log('结果：%s' % ('回滚完成' if ok else '回滚失败/自检有问题'))
        self.log('')
        lab_draft.refresh()               # 回滚换掉了 cpk → 表缓存必须失效
        self.app.refresh_cards()
        self.refresh()

    def _prune(self):
        try:
            res = lab.prune_backups(dry_run=True)
        except Exception as exc:              # noqa: BLE001
            messagebox.showerror('轮转预检失败', str(exc), parent=self)
            return
        if not res['drop']:
            messagebox.showinfo('不需要整理', '保留 %s，没有多余备份。' % '、'.join(res['keep']),
                                parent=self)
            return
        if not messagebox.askyesno(
                '整理备份',
                '保留 %s\n删除 %d 份（省 %s）：\n%s'
                % ('、'.join(res['keep']), len(res['drop']), _mb(res['freed']),
                   '\n'.join('· ' + s for s in res['drop'])), parent=self):
            return
        self._set_busy(True)
        threading.Thread(target=self._run_prune, daemon=True).start()

    def _run_prune(self):
        ok, out, err = _cli([CARD_LAB, 'backup-prune', '--apply'])
        self.after(0, lambda: self._prune_done(ok, out, err))

    def _prune_done(self, ok, out, err):
        self._set_busy(False)
        for line in (out or '').splitlines():
            self.log(line)
        if err:
            self.log('! ' + err.strip())
        self.refresh()

    def _open_dir(self):
        try:
            os.startfile(lab.BACKUP_DIR)      # noqa: S606
        except OSError as exc:
            self.log('打不开目录：%s' % exc)


class FacesDialog(tk.Toplevel):
    """头模 / 外观参数（只读）：这个人的头模清单 + 外观组合 + 每套 107 个字段。

    2026-12-13 用户定：**先只做参数**（不画头模）；可视化预览见 README 待办。
    这里不写 cpk / 存档 / ~mods，只是把 `工坊CLI.cmd faces` 的结果摆出来。

    数据来源见 lab/faces.py：官方 pc3600 + 工坊 PCWorkshop_Models 的
    `SK_<person><组>v<agent>_Face`（可带同名 HairStrands），以及 cpk 里
    PlayerAppearance.bin 的 64 B 块（按 +8..64 去重得到「几套外观」）。
    """

    def __init__(self, app, person=None):
        super().__init__(app.root)
        self.app = app
        self.title('头模 / 外观参数（只读）')
        self.geometry('1020x680')
        self.transient(app.root)
        self.det = None
        self._fields = {}             # 外观 key -> 107 字段
        self._face_rows = {}          # iid -> 头模 entry
        self._var_rows = {}           # iid -> 外观 variant

        top = ttk.Frame(self, padding=(10, 10, 10, 0))
        top.pack(fill='x')
        ttk.Label(top, text='person', style='Muted.TLabel').pack(side='left')
        self.person_var = tk.StringVar(value='' if person is None else str(person))
        entry = ttk.Entry(top, textvariable=self.person_var, width=16)
        entry.pack(side='left', padx=(4, 6))
        entry.bind('<Return>', lambda e: self.load())
        ttk.Button(top, text='查询', command=self.load).pack(side='left')
        self.status_var = tk.StringVar(value='填 person 号（或从主界面个人卡下拉选）后点「查询」')
        ttk.Label(top, textvariable=self.status_var, foreground=MUTED).pack(side='left', padx=10)

        # 底部（字段 + 按钮）先 pack，否则 body 会把空间吃光
        bottom = ttk.Frame(self, padding=(10, 6, 10, 10))
        bottom.pack(side='bottom', fill='x')
        btns = ttk.Frame(bottom)
        btns.pack(fill='x')
        ttk.Button(btns, text='复制资源名', command=lambda: self._copy('face')).pack(side='left')
        ttk.Button(btns, text='复制代表卡号', command=lambda: self._copy('card')).pack(
            side='left', padx=6)
        ttk.Button(btns, text='复制字段', command=lambda: self._copy('fields')).pack(side='left')
        ttk.Button(btns, text='关闭', command=self.destroy).pack(side='right')
        ttk.Label(bottom, text='外观字段（107 个；选中右侧一行看；复制字段 = 当前这套）',
                  style='Muted.TLabel').pack(anchor='w', pady=(6, 2))
        self.fields_text = _text_widget(bottom, height=10)
        scroll = ttk.Scrollbar(bottom, orient='vertical', command=self.fields_text.yview)
        self.fields_text.configure(yscrollcommand=scroll.set)
        self.fields_text.pack(side='left', fill='both', expand=True)
        scroll.pack(side='left', fill='y')

        body = ttk.Frame(self, padding=10)
        body.pack(fill='both', expand=True)

        left = ttk.LabelFrame(body, text='头模（RealFace；同一个人可以有多份）', padding=6)
        left.pack(side='left', fill='both', expand=True)
        self.face_tree = ttk.Treeview(left, columns=('g', 'a', 'src', 'hair', 'built'),
                                      show='headings', height=14, selectmode='browse')
        for col, text, width in (('g', '组', 56), ('a', 'agent', 60), ('src', '来源', 64),
                                 ('hair', '发丝', 46), ('built', '已打', 46)):
            self.face_tree.heading(col, text=text)
            self.face_tree.column(col, width=width, anchor='center')
        fs = ttk.Scrollbar(left, orient='vertical', command=self.face_tree.yview)
        self.face_tree.configure(yscrollcommand=fs.set)
        self.face_tree.pack(side='left', fill='both', expand=True)
        fs.pack(side='left', fill='y')

        right = ttk.LabelFrame(body, text='外观（PlayerAppearance 64 B，按 +8..64 去重）', padding=6)
        right.pack(side='left', fill='both', expand=True, padx=(10, 0))
        self.var_tree = ttk.Treeview(right, columns=('n', 'key', 'cnt', 'design', 'rep'),
                                     show='headings', height=14, selectmode='browse')
        for col, text, width in (('n', '#', 30), ('key', '指纹', 78), ('cnt', '张数', 44),
                                 ('design', '设计', 150), ('rep', '代表卡号', 128)):
            self.var_tree.heading(col, text=text)
            self.var_tree.column(col, width=width,
                                 anchor='center' if col in ('n', 'cnt') else 'w')
        vs = ttk.Scrollbar(right, orient='vertical', command=self.var_tree.yview)
        self.var_tree.configure(yscrollcommand=vs.set)
        self.var_tree.pack(side='left', fill='both', expand=True)
        vs.pack(side='left', fill='y')
        self.var_tree.bind('<<TreeviewSelect>>', lambda e: self._show_fields())

        if person is not None:
            self.after(60, self.load)

    # ---------------------------------------------------------------- 数据
    def load(self):
        if not self.winfo_exists():        # 对话框已关（after 回调晚到）
            return
        raw = (self.person_var.get() or '').strip()
        if not raw.isdigit():
            self.status_var.set('person 要是数字（先用主界面的官方卡下拉 / find 确认）')
            return
        self.status_var.set('读 cpk 和脸模索引…（第一次约 2 秒）')
        self.update_idletasks()
        try:
            self.det = lab_faces.detail(int(raw))
        except Exception as exc:                       # noqa: BLE001  别让对话框炸掉主界面
            self.status_var.set('失败：%s' % exc)
            return
        self._fill()

    def _fill(self):
        det = self.det
        self.face_tree.delete(*self.face_tree.get_children())
        self.var_tree.delete(*self.var_tree.get_children())
        self._face_rows.clear()
        self._var_rows.clear()
        self._fields.clear()
        self.fields_text.configure(state='normal')
        self.fields_text.delete('1.0', 'end')
        self.fields_text.configure(state='disabled')

        for f in det['faces']:
            iid = self.face_tree.insert('', 'end', values=(
                f['group'], '%04d' % f['agent'],
                '官方' if f['source'] == 'official' else '工坊',
                '有' if f['hair'] else '', '有' if f['built'] else ''))
            self._face_rows[iid] = f

        for n, v in enumerate(det['appearance'], 1):
            iid = self.var_tree.insert('', 'end', values=(
                n, v['key'], v['count'], ','.join(v['designs']), v['representative']))
            self._var_rows[iid] = v

        fc = det['face_count']
        idx = det['index']
        state = '缓存' if idx['cached'] else '已重建'
        self.status_var.set(
            'person %d %s · %d 张卡 · 头模 %d（官方 %d / 工坊 %d / 带发丝 %d / 已打 %d）'
            ' · 外观 %d 种 · 索引%s%s'
            % (det['person'], det['name'] or '?', det['cards'], len(det['faces']),
               fc['official'], fc['workshop'], fc['hair'], fc['built'],
               len(det['appearance']), state,
               ('（有错误：%s）' % '；'.join(idx['errors'])) if idx['errors'] else ''))
        if not det['faces']:
            self.fields_text.configure(state='normal')
            self.fields_text.insert('end', '这个人在官方/工坊包里都没有真脸资源（SK_<person>..._Face）\n'
                                           '→ 出卡只有默认脸；要真脸只能走 GLB 自制头模\n')
            self.fields_text.configure(state='disabled')

    def _selected_variant(self):
        sel = self.var_tree.selection()
        return self._var_rows.get(sel[0]) if sel else None

    def _selected_face(self):
        sel = self.face_tree.selection()
        return self._face_rows.get(sel[0]) if sel else None

    def _show_fields(self):
        v = self._selected_variant()
        if not v:
            return
        key = v['key']
        if key not in self._fields:
            try:
                self._fields[key] = lab_faces.appearance_fields(self.det['person'], key)
            except Exception as exc:                   # noqa: BLE001
                self._fields[key] = {'error': str(exc)}
        fields = self._fields[key]
        self.fields_text.configure(state='normal')
        self.fields_text.delete('1.0', 'end')
        if 'error' in fields:
            self.fields_text.insert('end', '读不到：%s\n' % fields['error'])
        else:
            for name in sorted(fields):
                self.fields_text.insert('end', '%-30s %s\n' % (name, fields[name]))
        self.fields_text.configure(state='disabled')

    # ---------------------------------------------------------------- 复制
    def _copy(self, kind):
        text = ''
        if kind == 'face':
            f = self._selected_face()
            text = f['name'] if f else ''
        elif kind == 'card':
            v = self._selected_variant()
            text = str(v['representative']) if v else ''
        else:
            text = self.fields_text.get('1.0', 'end').strip()
        if not text:
            self.status_var.set('先选中一行（头模 / 外观）再复制')
            return
        self.clipboard_clear()
        self.clipboard_append(text)
        self.status_var.set('已复制到剪贴板')


class App(redraw_ui.App):
    """工坊外壳：顶栏 + 页签；「卡面」页里就是卡面重绘那套界面。"""

    # ---------------------------------------------------------------- 界面
    def _build_ui(self):
        root = self.root
        root.title('球员工坊 v%s' % VERSION)
        root.geometry('1460x900')
        root.minsize(1200, 760)
        root.configure(bg=BG)
        root.protocol('WM_DELETE_WINDOW', self._on_close)   # 写盘时关窗口先拦一下

        ui_layout.apply_style(root)
        _apply_extra_styles(root)
        scale = max(root.winfo_fpixels('1i') / 96.0, 1.0)

        # ---- 顶栏（改版：品牌 + 常用动作 + 游戏状态 + 帮助）
        top = tk.Frame(root, bg=ui_layout.PANEL, height=58)
        top.pack(side='top', fill='x')
        top.pack_propagate(False)
        mark = tk.Label(top, text='球', width=2, height=1, bg=ui_layout.ACCENT,
                        fg=ui_layout.C['accent_fg'], font=('Microsoft YaHei UI', 15, 'bold'))
        mark.pack(side='left', padx=(14, 8))
        brand = tk.Frame(top, bg=ui_layout.PANEL)
        brand.pack(side='left')
        tk.Label(brand, text='球员工坊', bg=ui_layout.PANEL, fg=ui_layout.FG,
                 font=('Microsoft YaHei UI', 10, 'bold')).pack(anchor='w')
        tk.Label(brand, text='PLAYER WORKSHOP · EF27', bg=ui_layout.PANEL,
                 fg=ui_layout.MUTED, font=('Microsoft YaHei UI', 7)).pack(anchor='w')
        ttk.Separator(top, orient='vertical').pack(side='left', fill='y', padx=12, pady=12)
        ttk.Button(top, text='↻ 刷新卡表', command=self.refresh_cards).pack(side='left', padx=(0, 6))
        ttk.Button(top, text='头模 / 外观', command=self.open_faces).pack(side='left', padx=6)
        ttk.Button(top, text='备份管理', command=self.open_backups).pack(side='left', padx=6)
        ttk.Button(top, text='批量删卡…', command=self.open_batch).pack(side='left', padx=6)
        self.game_var = tk.StringVar(value='')
        tk.Label(top, textvariable=self.game_var, bg=ui_layout.PANEL,
                 fg=ui_layout.WARN if hasattr(ui_layout, 'WARN') else '#f0b14a').pack(side='right', padx=(0, 8))
        ttk.Button(top, text='?', width=3, command=self._show_help).pack(side='right', padx=10)

        body = ttk.Frame(root)
        body.pack(fill='both', expand=True, padx=8, pady=8)

        # ---- 左栏：球员库
        sidebar = tk.Frame(body, bg=ui_layout.PANEL, highlightthickness=1,
                           highlightbackground=ui_layout.BORDER,
                           width=int(ui_layout.LEFT_WIDTH * scale))
        sidebar.pack(side='left', fill='y')
        sidebar.pack_propagate(False)
        left_host = ttk.Frame(sidebar)
        left_host.pack(fill='both', expand=True)

        right_host = ttk.Frame(body)
        right_host.pack(side='left', fill='both', expand=True, padx=(8, 0))

        # ---- 右侧：球员头部 + 页签 + 底部草稿栏
        self._build_workspace_header(right_host)

        footer = ttk.Frame(right_host, padding=(0, 6, 0, 0))
        footer.pack(side='bottom', fill='x')
        frow = ttk.Frame(footer)
        frow.pack(fill='x')
        self.draft_state_var = tk.StringVar(value='草稿干净')
        self.draft_mode_var = tk.StringVar(value='未选择球员')
        tk.Label(frow, textvariable=self.draft_state_var, bg=ui_layout.BG,
                 fg=ui_layout.ACCENT, font=('Microsoft YaHei UI', 9, 'bold')).pack(side='left')
        ttk.Label(frow, text=' · ', foreground=ui_layout.MUTED).pack(side='left')
        ttk.Label(frow, textvariable=self.draft_mode_var, style='Muted.TLabel').pack(side='left')
        self.footer_primary = ttk.Button(frow, text='应用数据修改', style='Accent.TButton',
                                         command=self._footer_primary)
        self.footer_primary.pack(side='right')
        self.footer_discard = ttk.Button(frow, text='放弃改动', command=self._footer_discard)
        self.footer_discard.pack(side='right', padx=(0, 6))
        self.add_var = tk.StringVar(value='')
        self.hint_label = ttk.Label(footer, textvariable=self.add_var, foreground=MUTED,
                                    justify='left')
        self.hint_label.pack(fill='x', pady=(4, 0))
        self.hint_label.bind('<Configure>', lambda e: self.hint_label.configure(
            wraplength=max(e.width - 8, 200)))

        # 右侧内容区：一个栈，在「向导页」和「草稿编辑页（数据/建模/卡面）」之间切换。
        # 2026-12-13 用户定：单窗口，不再弹独立向导窗口。
        self.right_stack = ttk.Frame(right_host)
        self.right_stack.pack(fill='both', expand=True)
        self.nb = ttk.Notebook(self.right_stack)
        self.nb.pack(fill='both', expand=True)
        self.tab_data = ttk.Frame(self.nb, padding=10)
        self.tab_model = ttk.Frame(self.nb, padding=10)
        self.tab_face = ttk.Frame(self.nb)
        self.nb.add(self.tab_data, text='数据  39')
        self.nb.add(self.tab_model, text='建模 / 外观  107')
        self.nb.add(self.tab_face, text='卡面  资源')
        self._build_data_tab(self.tab_data)
        self.model_page = model_ui.ModelPage(self.tab_model, on_change=self._on_model_change)
        self.model_page.pack(fill='both', expand=True)
        self.wizard_page = newplayer_ui.WizardPage(self.right_stack, self)
        self._right_mode = 'edit'

        self._upd = None
        self._upd_cid = None
        self._status_map = {}
        self._build_left_stack_v2(left_host, scale)
        face_head = ttk.Frame(self.tab_face, padding=(12, 10, 12, 0))
        face_head.pack(fill='x')
        ttk.Label(face_head, text='卡面工坊',
                  font=('Microsoft YaHei UI', 11, 'bold')).pack(side='left')
        ttk.Label(face_head, text='选图 / 预览 / 出包到 ~mods · 沿用原卡面流程',
                  style='Muted.TLabel').pack(side='left', padx=10)
        ui_layout.build_right(self, self.tab_face, scale)
        self.tree.bind('<<TreeviewSelect>>', lambda e: self._land_show('card'), add='+')
        self._sync_game_state()
        self._refresh_header()
        self._refresh_draft_bar()
        # 2026-12-13 第二批整改：启动默认进入“首页/新建球员”向导。
        self.root.after_idle(self.show_wizard)

    def _show_help(self):
        messagebox.showinfo(
            '球员工坊',
            '球员工坊 v%s\n\n'
            '· 左侧球员库：搜索/筛选/新建球员/打开草稿\n'
            '· 右侧：数据 / 建模与外观 / 卡面\n'
            '· 写入类操作前请完全退出游戏和网关\n'
            '· 卡面页保留原有选图、预览、出包流程' % VERSION)

    def _build_workspace_header(self, parent):
        head = ttk.Frame(parent)
        head.pack(side='top', fill='x', pady=(0, 6))
        crumb = ttk.Frame(head)
        crumb.pack(fill='x')
        ttk.Label(crumb, text='工坊', style='Muted.TLabel').pack(side='left')
        ttk.Label(crumb, text='  ·  球员库  ·  ', style='Muted.TLabel').pack(side='left')
        self.h_crumb = tk.StringVar(value='球员详情')
        ttk.Label(crumb, textvariable=self.h_crumb).pack(side='left')
        row = ttk.Frame(head)
        row.pack(fill='x', pady=(4, 0))
        self.h_monogram = tk.Label(row, text='—', width=3, height=1, bg=ui_layout.C['field'],
                                   fg=ui_layout.ACCENT, font=('Microsoft YaHei UI', 18, 'bold'))
        self.h_monogram.pack(side='left', padx=(0, 10))
        title = ttk.Frame(row)
        title.pack(side='left', fill='x', expand=True)
        self.h_name = tk.StringVar(value='球员详情')
        tk.Label(title, textvariable=self.h_name, bg=ui_layout.BG, fg=ui_layout.FG,
                 font=('Microsoft YaHei UI', 15, 'bold')).pack(anchor='w')
        self.h_sub = tk.StringVar(value='')
        ttk.Label(title, textvariable=self.h_sub, style='Muted.TLabel').pack(anchor='w')
        self.h_tags = tk.StringVar(value='')
        ttk.Label(title, textvariable=self.h_tags, style='Muted.TLabel').pack(anchor='w')
        right = ttk.Frame(row)
        right.pack(side='right')
        self.h_ovr = tk.StringVar(value='—')
        tk.Label(right, textvariable=self.h_ovr, bg=ui_layout.BG, fg=ui_layout.ACCENT,
                 font=('Microsoft YaHei UI', 18, 'bold')).pack(side='left', padx=(0, 10))
        ttk.Button(right, text='删卡', command=self.delete_card).pack(side='left', padx=3)
        ttk.Button(right, text='卸卡面', command=self.uninstall_face).pack(side='left', padx=3)

    def _refresh_header(self):
        if not hasattr(self, 'h_name'):
            return
        draft = getattr(self, '_draft', None)
        cid = getattr(self, 'current', None)
        name = pid = type_text = pos = ovr = tags = ''
        if draft is not None and str(cid) == str(self._draft_id()):
            name = draft.name or '（未命名草稿）'
            pid = str(self._draft_id())
            type_text = self._design_label(draft.style)
            pos = (draft.record or {}).get('position')
            pos = lab_draft.fields.POSITION_NAMES.get(pos, '') if pos is not None else ''
            ovr = getattr(draft, 'ovr', '') or '—'
            tags = '草稿 · 未出卡'
        elif cid:
            card = next((c for c in self.cards if c['id'] == str(cid)), {})
            cd = getattr(self, '_card_draft', None)
            name = card.get('name') or getattr(cd, 'name', '') or '—'
            pid = str(cid)
            type_text = card.get('tlabel') or getattr(cd, 'design_name', '') or ''
            pos = card.get('position') or ''
            if not pos and cd is not None:
                p = (cd.record or {}).get('position')
                pos = lab_draft.fields.POSITION_NAMES.get(p, '') if p is not None else ''
            ovr = card.get('ovr') or '—'
            tag_bits = []
            if card.get('replace'):
                tag_bits.append(card['replace'])
            if card.get('layers'):
                tag_bits.append('%s 层卡面' % card['layers'])
            tags = ' · '.join(tag_bits)
        else:
            name = '球员详情'
        self.h_name.set(name)
        self.h_crumb.set(name)
        self.h_sub.set(' · '.join(x for x in (pid, type_text, pos) if x))
        self.h_tags.set(tags)
        self.h_ovr.set(str(ovr))
        self.h_monogram.configure(text=(name[:1] or '—').upper())
        try:
            if draft is not None and str(cid) == str(self._draft_id()):
                self.identity_meta_var.set(
                    '设计 %s · Agent %s · Person %s · VD 设计名 %s · Subtype %s'
                    % (self._design_label(draft.style), draft.agent or '—',
                       draft.person_final or '—', draft.design_name or '—',
                       draft.subtype or '—'))
            elif cid and getattr(self, '_card_draft', None) is not None:
                cd = self._card_draft
                self.identity_meta_var.set(
                    '设计 %s · Agent %s · Person %s · VD 设计名 %s · Subtype %s'
                    % (self._design_label(cd.style), cd.agent or '—',
                       cd.person_final or '—', cd.design_name or '—',
                       cd.subtype or '—'))
            else:
                self.identity_meta_var.set('')
        except Exception:                 # noqa: BLE001
            pass

    def _refresh_draft_bar(self):
        if not hasattr(self, 'footer_primary'):
            return
        draft = getattr(self, '_draft', None)
        card_draft = getattr(self, '_card_draft', None)
        if draft is not None and self._draft_active():
            dirty = bool(getattr(draft, 'dirty', False))
            self.draft_state_var.set('存在未提交改动' if dirty else '草稿干净')
            self.draft_mode_var.set('新建草稿 · 内存中')
            self.footer_primary.configure(text='确认出卡')
        else:
            dirty = bool(card_draft is not None and getattr(card_draft, 'dirty', False))
            self.draft_state_var.set('存在未提交改动' if dirty else '草稿干净')
            self.draft_mode_var.set('真卡编辑缓冲' if card_draft is not None else '未选择球员')
            self.footer_primary.configure(text='应用数据修改')

    def _footer_primary(self):
        if getattr(self, '_draft', None) is not None and self._draft_active():
            self.commit_draft()
        else:
            self.apply_data()

    def _footer_discard(self):
        if getattr(self, '_draft', None) is not None and self._draft_active():
            self.discard_draft()
        else:
            self._sync_data()
            self._status('已重新读取存档值')

    def _nav_draft(self):
        if getattr(self, '_draft', None) is None:
            messagebox.showinfo('草稿', '还没有草稿。点「新建球员」开始。')
            return
        self.select_draft()

    def _build_left_stack_v2(self, host, scale):
        """改版侧栏：导航头 + 搜索/筛选/卡表；旧目标预览保留为隐藏控件。"""
        self._off_labels = []
        self._off_persons = []
        self._new_face_path = None
        self._sim_job = None
        self._land_source = 'card'
        self._land_key = None
        self._land_job = None
        self._land_photo = None
        self._land_cache = {}
        self._adding = False
        self._draft = None
        self._card_draft = None

        wrap = ttk.Frame(host)
        wrap.pack(fill='both', expand=True)

        head = ttk.Frame(wrap, padding=(12, 10, 10, 6))
        head.pack(side='top', fill='x')
        title_row = ttk.Frame(head)
        title_row.pack(fill='x')
        ttk.Label(title_row, text='球员库', font=('Microsoft YaHei UI', 11, 'bold')).pack(side='left')
        self._library_count_var = tk.StringVar(value='')
        ttk.Label(title_row, textvariable=self._library_count_var,
                  style='Muted.TLabel').pack(side='left', padx=8)
        ttk.Button(title_row, text='↻', width=2, command=self.refresh_cards).pack(side='right')
        nav = ttk.Frame(head)
        nav.pack(fill='x', pady=(8, 0))
        ttk.Button(nav, text='▤ 球员列表', command=self.refresh_cards).pack(
            side='left', fill='x', expand=True)
        ttk.Button(nav, text='◷ 草稿', command=self._nav_draft).pack(
            side='left', fill='x', expand=True, padx=4)
        ttk.Button(nav, text='＋ 新建球员', style='Accent.TButton',
                   command=self.show_wizard).pack(side='left', fill='x', expand=True)

        # 兼容旧变量/隐藏草稿入口
        self._designs = lab_draft.design_choices() or list(DESIGNS)
        default_label = next((label for label, st in self._designs if st == 0x50),
                             self._designs[0][0])
        self.design_var = tk.StringVar(value=default_label)
        self.agent_var = tk.StringVar()
        self.face_var = tk.StringVar(value='未选')
        self.sim_var = tk.StringVar(value='')
        draft_box = ttk.Frame(wrap)
        self.draft_var = tk.StringVar(value='')
        ttk.Label(draft_box, textvariable=self.draft_var, style='Muted.TLabel').pack(anchor='w')
        self._draft_row = ttk.Frame(draft_box)
        self.b_draft_edit = ttk.Button(self._draft_row, text='编辑这张', width=8,
                                       state='disabled', command=self.select_draft)
        self.b_draft_edit.pack(side='left')
        self.b_draft_config = ttk.Button(self._draft_row, text='身份设置', width=8,
                                         state='disabled', command=self.open_new_player)
        self.b_draft_config.pack(side='left', padx=4)
        self.b_draft_commit = ttk.Button(self._draft_row, text='确认出卡', width=8,
                                         style='Accent.TButton', state='disabled',
                                         command=self.commit_draft)
        self.b_draft_commit.pack(side='left', padx=4)
        self.b_draft_discard = ttk.Button(self._draft_row, text='丢弃', width=6,
                                          state='disabled', command=self.discard_draft)
        self.b_draft_discard.pack(side='left')
        self.b_add = None

        # 旧目标预览（保留控件给向导/刷新逻辑，不显示）
        mid = ttk.Frame(wrap)
        head2 = ttk.Frame(mid)
        head2.pack(fill='x')
        self.target_head = head2
        ttk.Label(head2, text='目标预览', style='Muted.TLabel').pack(side='left')
        self.target_state = tk.StringVar(value='')
        ttk.Label(head2, textvariable=self.target_state, style='Muted.TLabel').pack(side='right')
        self.land_open = tk.BooleanVar(value=False)
        self.b_land = ttk.Button(head2, text='▸卡面', width=6, command=self._toggle_land)
        self.b_land.pack(side='right', padx=(0, 6))
        self.target_body = ttk.Frame(mid)
        self.target_body.pack(fill='x', pady=(2, 0))
        self.target_prev = tk.Label(self.target_body, bg=ui_layout.PANEL, bd=0)
        self.target_prev.pack(side='left')
        tinfo = ttk.Frame(self.target_body)
        tinfo.pack(side='left', fill='x', expand=True, padx=(6, 0))
        self.target_person = tk.StringVar(value='')
        self.target_name = tk.StringVar(value='')
        self.target_note = tk.StringVar(value='')
        ttk.Label(tinfo, textvariable=self.target_person).pack(anchor='w')
        ttk.Label(tinfo, textvariable=self.target_name, wraplength=180,
                  justify='left').pack(anchor='w', pady=(1, 2))
        ttk.Label(tinfo, textvariable=self.target_note, style='Muted.TLabel',
                  wraplength=180, justify='left').pack(anchor='w')
        self.land_body = ttk.Frame(mid)
        self.land_var = tk.StringVar(value='')
        ttk.Label(self.land_body, textvariable=self.land_var,
                  style='Muted.TLabel').pack(anchor='w')
        self.land_prev = tk.Label(self.land_body, bg=ui_layout.PANEL, bd=0)
        self.land_prev.pack(anchor='w', pady=(2, 0))

        sidebar_ui.build_left(self, wrap, scale)
        self._draft_ui()
        self.refresh_target()

    # ---------------------------------------------------------------- 左栏三块
    def _build_left_stack(self, host, scale):
        """左栏（第二批整改）：导航首页 + 球员列表。

        旧的设计/agent/person/名字/头像/模拟卡号/目标预览不再显示在左栏；
        目标预览控件保留（不 pack）以兼容既有刷新方法，右侧卡面页预览不受影响。
        """
        self._off_labels = []
        self._off_persons = []
        self._new_face_path = None
        self._sim_job = None
        self._land_source = 'card'
        self._land_key = None
        self._land_job = None
        self._land_photo = None
        self._land_cache = {}
        self._adding = False
        self._draft = None
        self._card_draft = None

        width = int(ui_layout.LEFT_WIDTH * scale)
        wrap = ttk.Frame(host, width=width)
        wrap.pack(side='left', fill='y')
        wrap.pack_propagate(False)          # 三块都别把左栏撑宽

        # ---- 块 1：导航（2026-12-13 第二批整改：左栏只留导航 + 球员列表）
        top = ttk.Frame(wrap, padding=(12, 10, 6, 6))
        top.pack(side='top', fill='x')
        ttk.Label(top, text='导航', style='Muted.TLabel').pack(anchor='w')
        self.b_home = ttk.Button(top, text='首页', style='Accent.TButton',
                                 command=self.show_wizard)
        self.b_home.pack(fill='x', pady=(4, 2))
        ttk.Label(top, text='首页 = 新建球员向导；点下方球员进入详情编辑',
                  style='Muted.TLabel', wraplength=width - 22,
                  justify='left').pack(anchor='w')

        # 旧左栏创建控件的兼容变量：不再建控件，避免其他模块 AttributeError。
        self._designs = lab_draft.design_choices() or list(DESIGNS)
        default_label = next((label for label, st in self._designs if st == 0x50),
                             self._designs[0][0])
        self.design_var = tk.StringVar(value=default_label)
        self.agent_var = tk.StringVar()
        self.face_var = tk.StringVar(value='未选')
        self.sim_var = tk.StringVar(value='')

        # 旧草稿区保留为“隐藏控件”，只用于兼容既有状态刷新/提交入口，不放进左栏。
        # 右侧编辑页底部仍有「确认出卡」；批次 1 不改变写盘入口。
        draft_box = ttk.LabelFrame(wrap, text='草稿（隐藏）', padding=(6, 3))
        self.draft_var = tk.StringVar(value='')
        ttk.Label(draft_box, textvariable=self.draft_var, style='Muted.TLabel').pack(anchor='w')
        self._draft_row = ttk.Frame(draft_box)
        self.b_draft_edit = ttk.Button(self._draft_row, text='编辑这张', width=8,
                                       state='disabled', command=self.select_draft)
        self.b_draft_edit.pack(side='left')
        self.b_draft_config = ttk.Button(self._draft_row, text='身份设置', width=8,
                                         state='disabled', command=self.open_new_player)
        self.b_draft_config.pack(side='left', padx=4)
        self.b_draft_commit = ttk.Button(self._draft_row, text='确认出卡', width=8,
                                         style='Accent.TButton', state='disabled',
                                         command=self.commit_draft)
        self.b_draft_commit.pack(side='left', padx=4)
        self.b_draft_discard = ttk.Button(self._draft_row, text='丢弃', width=6,
                                          state='disabled', command=self.discard_draft)
        self.b_draft_discard.pack(side='left')
        self.b_add = None

        # ---- 块 2：目标预览（保留控件给向导/后续；2026-12-13 第二批整改后
        # 左栏视觉上只留导航 + 球员列表，所以这里不 pack 进左栏）。
        mid = ttk.Frame(wrap, padding=(12, 2, 6, 4))
        head = ttk.Frame(mid)
        head.pack(fill='x')
        self.target_head = head
        ttk.Label(head, text='目标预览', style='Muted.TLabel').pack(side='left')
        self.target_state = tk.StringVar(value='')
        ttk.Label(head, textvariable=self.target_state, style='Muted.TLabel').pack(side='right')
        self.land_open = tk.BooleanVar(value=False)
        self.b_land = ttk.Button(head, text='▸卡面', width=6, command=self._toggle_land)
        self.b_land.pack(side='right', padx=(0, 6))

        self.target_body = ttk.Frame(mid)
        self.target_body.pack(fill='x', pady=(2, 0))
        self.target_prev = tk.Label(self.target_body, bg=ui_layout.PANEL, bd=0)
        self.target_prev.pack(side='left')
        tinfo = ttk.Frame(self.target_body)
        tinfo.pack(side='left', fill='x', expand=True, padx=(6, 0))
        self.target_person = tk.StringVar(value='')
        self.target_name = tk.StringVar(value='')
        self.target_note = tk.StringVar(value='')
        ttk.Label(tinfo, textvariable=self.target_person).pack(anchor='w')
        ttk.Label(tinfo, textvariable=self.target_name, wraplength=180,
                  justify='left').pack(anchor='w', pady=(1, 2))
        ttk.Label(tinfo, textvariable=self.target_note, style='Muted.TLabel',
                  wraplength=180, justify='left').pack(anchor='w')

        self.land_body = ttk.Frame(mid)
        self.land_var = tk.StringVar(value='')
        ttk.Label(self.land_body, textvariable=self.land_var,
                  style='Muted.TLabel').pack(anchor='w')
        self.land_prev = tk.Label(self.land_body, bg=ui_layout.PANEL, bd=0)
        self.land_prev.pack(anchor='w', pady=(2, 0))

        # ---- 块 3：球员列表（搜索/筛选/卡表）
        lower = ttk.Frame(wrap)
        lower.pack(side='top', fill='both', expand=True)
        ui_layout.build_left(self, lower, scale)
        # 左栏“球员列表”默认显示全部存档卡，而不是只看 3 个自制组件
        self.scope_var.set('全部')
        self._paint_scope()
        self.tree.bind('<Enter>', lambda e: self._land_show('card'), add='+')
        self._draft_ui()
        self.refresh_target()

    # ---------------------------------------------------------------- 设计 / 官方卡 / 模拟号

    def _design_style(self):
        name = (self.design_var.get() or '').strip()
        for label, style in getattr(self, '_designs', DESIGNS):
            if name == label:
                return style
        return next(iter(getattr(self, '_designs', DESIGNS)), ('', 0x50))[1]

    def _design_label(self, style=None, card=None):
        """两用：传设计码（0~255）→ 设计名；传卡号 → 走基类（卡面顶部「设计码」）。"""
        if style is None:
            style = self._design_style()
        if card is not None or int(style) > 0xFF:
            return super()._design_label(style, card)
        style = int(style)
        for label, st in getattr(self, '_designs', DESIGNS):
            if st == style:
                return label
        return '设计 %02d%02d' % (style >> 4, style & 0xF)

    def _official_cards(self):
        """官方卡（agent<4000）= 可选 person 的来源。"""
        return [c for c in self.cards if not c.get('custom')]

    def _load_official(self):
        items = self._official_cards()
        self._off_labels = []
        self._off_persons = []
        for c in items:
            cid = int(c['id'])
            person = lab.split_id(cid)['person']
            label = '%s · %s · %d' % (c.get('name') or '?', cid, person)
            self._off_labels.append(label)
            self._off_persons.append(person)

    def _sel_person(self):
        """当前编辑对象对应的 person（左栏旧 person 输入已移除）。"""
        if self._draft:
            return self._draft.person_final or self._draft.search.get('person')
        cid = getattr(self, 'current', None)
        if cid:
            try:
                return lab.split_id(int(cid))['person']
            except (TypeError, ValueError):
                return None
        return None

    def _pick_person_card(self):
        """当前预览对应的卡号（左栏旧 person 框已移除，供残留预览调用保底）。"""
        if self._draft:
            return self._draft.art_from or self._draft.data_from
        cid = getattr(self, 'current', None)
        try:
            return int(cid) if cid else None
        except (TypeError, ValueError):
            return None

    def _queue_sim_update(self):
        if getattr(self, '_sim_job', None):
            try:
                self.root.after_cancel(self._sim_job)
            except Exception:                 # noqa: BLE001
                pass
        self._sim_job = self.root.after(300, self._on_pick_change)

    def _compose_sim(self):
        """设计(style) + agent + person → 模拟卡号（零基线，不再依赖工坊模板卡）。"""
        style = self._design_style()
        raw_person = self._sel_person()
        if raw_person is None:
            return None, 'person：从下拉选一张卡，或直接填数字'
        if not 0 <= raw_person <= 0x0FFFFFFF:
            return None, 'person 超范围（0~268435455）'
        raw_agent = (self.agent_var.get() or '').strip()
        if raw_agent:
            if not raw_agent.isdigit():
                return None, 'agent 要填数字'
            agent = int(raw_agent)
        else:
            try:
                agent = lab_draft.free_agent()
            except Exception as exc:          # noqa: BLE001
                return None, 'agent 没空号：%s' % exc
        if not lab.AGENT_LO <= agent <= lab.AGENT_HI:
            return None, ('agent 只能用本工坊号段 %d..%d' % lab.AGENT_RANGE)
        cid = lab.make_id(style, agent, raw_person)
        return {'id': cid, 'style': style, 'agent': agent, 'person': raw_person}, ''

    def _on_pick_change(self):
        self._sim_job = None
        info, hint = self._compose_sim()
        if info is None:
            self.sim_var.set(hint)
            return
        self.sim_var.set('模拟卡号 %s · %s(style 0x%02X) · agent %d · person %d'
                         % (info['id'], self._design_label(info['style']), info['style'],
                            info['agent'], info['person']))
        self._land_show('pick')

    # ---------------------------------------------------------------- 目标预览（Person）
    def _toggle_land(self, force=None):
        show = (not self.land_open.get()) if force is None else bool(force)
        self.land_open.set(show)
        if show:
            self.land_body.pack(fill='x', pady=(2, 0))
        else:
            self.land_body.pack_forget()
        self.b_land.configure(text=('▾卡面' if show else '▸卡面'))

    def _target_card(self, draft, person):
        """检索命中的代表卡：先按"同设计 OVR 最高"规则，再退回该 person 任意有存档的卡。"""
        try:
            card = lab_draft.representative_card(person, draft.style)
        except Exception:                     # noqa: BLE001
            card = None
        if card:
            return int(card)
        cards = list((draft.search or {}).get('cards') or [])
        cards.sort(key=lambda c: (-(c.get('ovr') or 0), c.get('card_id') or 0))
        for item in cards:
            if item.get('in_save'):
                return int(item['card_id'])
        return None

    def _target_art(self, card_id):
        """读默认原画（复用 shop.load_art 的缓存/索引），等比缩放到左栏尺寸。"""
        try:
            art = shop.load_art(int(card_id)) or {}
        except Exception:                     # noqa: BLE001
            return None
        img = art.get('_l') or art.get('f') or art.get('_') or art.get('_m')
        if img is None:
            return None
        try:
            thumb = img.copy()
            thumb.thumbnail((88, 112))
            return thumb
        except Exception:                     # noqa: BLE001
            return None

    def _show_target_photo(self, img):
        from PIL import ImageTk
        self._target_photo = ImageTk.PhotoImage(img)
        self.target_prev.configure(image=self._target_photo,
                                   width=img.size[0], height=img.size[1])

    def _set_target(self, kind, person, name, note, art=None):
        try:
            img = art if art is not None else _target_placeholder(kind)
            self._show_target_photo(img)
        except Exception:                     # noqa: BLE001  图片坏了也不能影响主窗口
            try:
                self.target_prev.configure(image='', width=88, height=112)
            except Exception:                 # noqa: BLE001
                pass
        self.target_person.set(('Person %s' % person) if person else '')
        self.target_name.set(name or '')
        self.target_note.set(note or '')

    def _show_target_head(self):
        if not self.target_head.winfo_manager():
            if self.target_body.winfo_manager():
                self.target_head.pack(fill='x', before=self.target_body)
            else:
                self.target_head.pack(fill='x')

    def _clear_target(self):
        """丢弃草稿：清空目标预览（不依赖 current 还停在哪个真卡上）。"""
        self._target_key = None
        self._target_coarse = None
        self.target_state.set('—')
        self._set_target('empty', '', '', '没有草稿：点「新建球员…」')
        self._show_target_head()
        if not self.target_body.winfo_manager():
            self.target_body.pack(fill='x', pady=(2, 0))

    def refresh_target(self):
        """目标预览：只看 `draft.search`（命中/未命中），**不看 person.mode**。

        A 命中且有图 → Person 默认原画；B 未命中 → 统一占位图；
        C 命中但无图 → 独立"已存在但暂无图片"；编辑真卡时不显示草稿目标。
        """
        draft = getattr(self, '_draft', None)
        cur = str(getattr(self, 'current', '') or '')
        active = bool(draft) and bool(cur) and cur == str(self._draft_id())
        in_wizard = getattr(self, '_right_mode', 'edit') == 'wizard'
        if cur and not active and not in_wizard:
            # 编辑真卡（或草稿不在当前选择上）：把位置让给"卡面横版"
            if self.target_state.get() != '编辑真卡':
                self._target_key = None
                self._target_coarse = None
                self.target_state.set('编辑真卡')
                self._set_target('empty', '', '',
                                 '当前在编辑真卡；目标预览只在新建流程里显示')
            self.target_body.pack_forget()
            self.target_head.pack_forget()     # 真卡模式整块让给"卡面横版"（恢复原预览）
            self._toggle_land(True)
            return
        if draft is None:
            self._target_key = None
            self._target_coarse = None
            self.target_state.set('—')
            self._set_target('empty', '', '', '没有草稿：点「新建球员…」')
            self._show_target_head()
            if not self.target_body.winfo_manager():
                self.target_body.pack(fill='x', pady=(2, 0))
            return

        search = draft.search or {}
        self._show_target_head()
        if not self.target_body.winfo_manager():
            if self.land_body.winfo_manager():
                self.target_body.pack(fill='x', pady=(2, 0), before=self.land_body)
            else:
                self.target_body.pack(fill='x', pady=(2, 0))

        person = search.get('person')
        name = search.get('name') or ''
        coarse = (bool(search.get('hit')), person, int(draft.style))
        if getattr(self, '_target_coarse', None) == coarse and self._target_key is not None:
            return                          # 只切了 reuse/new / agent：预览不动
        self._target_coarse = coarse

        if not search.get('hit') or not person:
            self._target_key = ('new',)
            self.target_state.set('未命中')
            self._set_target('new', '', '', '新建 Person · 暂无已有 Person')
            return

        card = self._target_card(draft, person)
        art = self._target_art(card) if card else None
        self._target_key = ('hit', person, card)
        if art is None:
            self.target_state.set('已存在 · 无图')
            self._set_target('missing', person, name,
                             'Person 已存在，但暂无默认图片')
        else:
            self.target_state.set('已存在 Person')
            self._set_target('hit', person, name,
                             '检索命中 · 默认原画（卡 %s）' % card, art=art)

    # ---------------------------------------------------------------- 横版预览（共享）
    def _land_show(self, source):
        """共享预览：`source` = 'pick'（person 来源卡）/ 'draft'（草稿）/ 'card'（卡表）。

        光标进哪一侧就把预览切到哪一侧的当前选择（`<Enter>` 与选择变化都触发）。
        """
        self._land_source = source
        if source == 'pick':
            cid = self._pick_person_card()
        elif source == 'draft':
            cid = self._draft_id() if self._draft else None
        else:
            cid = self.current
        if not cid:
            return
        lay = ((self._layouts or {}).get(str(cid)) or {}).get('land') or {}
        key = (source, str(cid), round(float(lay.get('zoom', 1) or 1), 3),
               round(float(lay.get('dx', 0) or 0), 1), round(float(lay.get('dy', 0) or 0), 1))
        if key == self._land_key:
            return
        if self._land_job:
            try:
                self.root.after_cancel(self._land_job)
            except Exception:             # noqa: BLE001
                pass
        self._land_job = self.root.after(60, lambda: self._draw_left_land(key, source, cid))

    def _draw_left_land(self, key, source, cid):
        """渲染并贴上左栏横版预览。

        渲染逻辑照搬卡面重绘：自制卡走 `redraw_shop.land_preview(..., layout=self.layout)`，
        显示按 1.5× 最近邻放大（和右栏「横版 180×120（1.5× 渲染）」一致）。
        """
        self._land_job = None
        try:
            if source == 'pick':
                img = shop.land_preview({}, int(cid), layout=self._layout_default())
            elif source == 'draft':
                imgs = dict(self.images or {})
                if imgs:                       # 只给了立绘时，先按布局补出 f/_ 再出横版
                    try:
                        derived = shop.derive_cached(imgs, self.layout)
                        if derived:
                            imgs = dict(derived)
                    except Exception:          # noqa: BLE001
                        pass
                img = shop.land_preview(imgs, int(cid), layout=self.layout)
            else:
                img = self._land_image()
                if img is None:
                    img = shop.land_preview({}, int(cid), layout=self._layout_default())
        except Exception as exc:          # noqa: BLE001
            self.land_var.set('渲染失败')
            self._status('横版预览失败：%s' % exc)
            return
        if img is None:
            self.land_var.set('无卡面资源')
            return
        from PIL import Image, ImageTk
        if img.size != (270, 180):
            img = img.resize((270, 180), Image.NEAREST)
        self._land_photo = ImageTk.PhotoImage(img)
        self.land_prev.configure(image=self._land_photo)
        self._land_key = key
        self.land_var.set('%s · %s' % (self._name_of(str(cid)), cid))

        # ---------------------------------------------------------------- 草稿卡（模拟卡号）
    def _draft_active(self):
        return bool(self._draft) and str(getattr(self, 'current', '')) == str(self._draft_id())

    def _draft_id(self):
        d = self._draft
        if not d or not d.agent or d.person_final is None:
            return 0
        return lab.make_id(d.style, d.agent, d.person_final)

    def _sync_art_alias(self):
        """草稿的卡面预览必须和 T3 放置来源一致：
        `draft.card_face_source()`（save_from 优先，其次 prefill.from_card）→ `_ART_ALIAS`。

        `shop.load_art()` 读的是“卡号对应的原画”；草稿号是模拟号、容器里没有它，
        所以不建别名时预览读不到来源卡，和真正写进容器的卡面不一致。
        """
        d = self._draft
        cid = str(self._draft_id()) if d else ''
        if not cid or cid == '0':
            return
        try:
            kind, src = lab_draft.card_face_source(d)
        except Exception:                 # noqa: BLE001
            return
        if kind == 'card' and src:
            _ART_ALIAS[cid] = int(src)
        else:
            _ART_ALIAS.pop(cid, None)

    def _pick_new_face(self):
        path = filedialog.askopenfilename(
            title='选头像/立绘', filetypes=[('图片', '*.png *.jpg *.jpeg *.webp')])
        if path:
            self._new_face_path = path
            self.face_var.set('头像：%s' % os.path.basename(path))

    def _draft_ui(self):
        """草稿区文字/按钮随草稿有无变化（没草稿时收起按钮行，省高度）。"""
        d = self._draft
        if d:
            source = ('数据来源卡 %s' % d.prefill.get('from_card')
                      if d.prefill and d.prefill.get('from_card') else '数据来源：默认档')
            self.draft_var.set('模拟卡号 %s\n%s · %s · agent %s · person %s\n%s（还没出卡）'
                               % (self._draft_id(), d.name, self._design_label(d.style),
                                  d.agent, d.person_final, source))
        else:
            self.draft_var.set('空：点「新建球员…」开始（检索 person → 身份策略）')
        for w in (self.b_draft_edit, self.b_draft_config,
                  self.b_draft_commit, self.b_draft_discard):
            try:
                w.configure(state='normal' if d else 'disabled')
            except tk.TclError:
                pass
        try:
            if d and not self._draft_row.winfo_manager():
                self._draft_row.pack(fill='x', pady=(4, 0))
            elif not d:
                self._draft_row.pack_forget()
        except Exception:                 # noqa: BLE001
            pass

    def select_draft(self):
        """把草稿切成当前卡（卡面页读的是来源卡的原画，见 `_ART_ALIAS`）。"""
        if not self._draft or self._adding:
            return
        self.show_edit()
        self._toggle_land(False)          # 草稿：左栏看目标预览，卡面横版在「卡面」页
        d = self._draft
        cid = str(self._draft_id())
        self.current = cid
        self.images = dict(d.images or {})
        self.layout = d.layout or self._layouts.get(cid) or self._layout_default()
        self._layouts[cid] = self.layout
        try:
            from cardrender import render as _render
            self._ctype = _render.card_type(int(cid))
        except Exception:                 # noqa: BLE001
            self._ctype = 'Standard'
        try:
            self._apply_type_options(self._ctype)
        except Exception:                 # noqa: BLE001
            pass
        self._slot_kind = 'custom'
        for fn in ('_build_slot_rows', '_refresh_slots', '_refresh_head',
                   '_movie_refresh', '_refresh_date_controls'):
            try:
                getattr(self, fn)()
            except Exception:             # noqa: BLE001
                pass
        self._set_build_btn(True)
        self._sync_art_alias()
        self._request()
        self._sync_data()
        self._land_show('draft')
        self._status('草稿：%s（模拟卡号 %s）—— 数据页改字段，生成链路下一步接入'
                     % (d.name, self._draft_id()))
        self.refresh_target()

    def _draft_capture(self):
        """把界面上的改动收进草稿（名字/短名/26 属性/图层/布局），不写盘。"""
        d = self._draft
        if not d or not self._draft_active():
            return
        try:
            name = self.name_var.get().strip()
            short = self.short_var.get().strip()
            if name:
                if name != d.name and not short:
                    # 名字改了、短名留空 → 跟着名字走
                    short = name.upper()[:20]
                    try:
                        self.short_var.set(short)
                    except tk.TclError:
                        pass
                d.name = name
            if short:
                d.short = short
            d.abilities = {key: int(val) for key, val in self._entry_attrs().items()}
        except Exception:                 # noqa: BLE001
            pass
        d.images = dict(self.images or {})
        d.layout = self.layout
        d.dirty = True

    def commit_draft(self):
        """确认出卡：交给 lab.commit 统一事务（唯一写盘入口）。"""
        d = self._draft
        if not d or self._adding:
            return
        self._draft_capture()
        if _game_running():
            messagebox.showwarning('游戏在跑', '请先完全退出游戏与网关。')
            return
        check = lab_draft.validate_draft(d)
        if check.get('errors'):
            messagebox.showerror('还不能生成', '\n'.join(check['errors'][:8]))
            return
        # 校验是纯的；提交前明确把身份预览落回草稿（仍不占号/不登记）。
        resolved = check.get('resolved') or {}
        if resolved:
            d.agent = int(resolved['agent'])
            d.person_final = int(resolved['person'])
            if resolved.get('person_mode'):
                d.person_mode = resolved['person_mode']
        else:
            resolved = lab_draft.resolve_identity(d)
        warn = '\n'.join(('· ' + w) for w in (check.get('warnings') or [])[:6])
        if not messagebox.askyesno(
                '生成球员',
                '把草稿写成真卡？\n\n'
                '· 名字：%s\n· 卡号：%s · person %s · agent %s\n'
                '· 会写 cpk + 存档 + 球队 + 卡面（~mods）\n'
                '· 失败会自动回滚本次事务\n%s'
                % (d.name, self._draft_id(), resolved.get('person'), resolved.get('agent'),
                   ('\n提醒：\n' + warn) if warn else '')):
            return
        self._adding = True
        self._commit_progress = []
        self._commit_result = None
        self._commit_draft_ref = d
        if self.b_add is not None:
            self.b_add.configure(state='disabled')
        self.b_draft_commit.configure(state='disabled')
        self.b_draft_config.configure(state='disabled')
        self.add_var.set('生成中：T1 校验…')
        threading.Thread(target=self._run_commit, args=(d,), daemon=True).start()
        self.root.after(300, self._poll_commit)

    def _run_commit(self, draft):
        try:
            res = lab_commit.run(
                draft, progress=lambda stage, text: self._commit_progress.append((stage, text)))
        except Exception as exc:              # noqa: BLE001  事务外异常也要回到 GUI
            res = {'ok': False, 'error': str(exc), 'steps': []}
        self._commit_result = res

    def _poll_commit(self):
        if not self._adding:
            return
        if self._commit_progress:
            stage, text = self._commit_progress[-1]
            self.add_var.set('生成中 %s · %s' % (stage, text))
        if self._commit_result is None:
            self.root.after(300, self._poll_commit)
            return
        self._commit_done(self._commit_result)

    def _commit_done(self, res):
        self._adding = False
        for btn in (self.b_add, self.b_draft_commit, self.b_draft_config):
            if btn is None:
                continue
            try:
                btn.configure(state='normal')
            except tk.TclError:
                pass
        if not res.get('ok'):
            self.add_var.set('生成失败：%s' % (res.get('error') or '未知错误'))
            messagebox.showerror(
                '生成失败（已回滚）',
                '%s\n\n草稿还在，可以改完再试。\n日志：%s'
                % (res.get('error') or '未知错误', res.get('log') or '—'))
            return
        cid = int(res['card_id'])
        old = getattr(self, '_commit_draft_ref', None)
        old_id = str(self._draft_id()) if self._draft else ''
        _ART_ALIAS.pop(old_id, None)
        _ART_ALIAS.pop(str(cid), None)
        self._draft = None
        self._draft_ui()
        self._clear_target()
        self.add_var.set('已生成卡 %d（person %s · agent %s）'
                         % (cid, res.get('person'), res.get('agent')))
        lab_draft.refresh()               # commit 走子进程写 cpk → 清表缓存再读新卡
        self.refresh_cards()
        self.select_card(cid, 'data')
        messagebox.showinfo(
            '已生成',
            '卡号 %d（person %s · agent %s）\n\n'
            'cpk/存档/球队/卡面都已写入，自检通过。\n日志：%s'
            % (cid, res.get('person'), res.get('agent'), res.get('log') or '—'))

    def discard_draft(self, silent=False):
        """丢弃草稿（只在内存里，没有落盘的东西要清）。"""
        d = self._draft
        if not d:
            return
        if not silent and not messagebox.askyesno(
                '丢弃草稿', '丢掉草稿「%s」（模拟卡号 %s）？\n\n'
                '它还没写进 cpk/存档，丢弃不会有任何残留。' % (d.name, self._draft_id())):
            return
        was_active = self._draft_active()
        if getattr(self, 'wizard_page', None) is not None:
            self.wizard_page.on_draft_discarded()
        self.show_edit()
        _ART_ALIAS.pop(str(self._draft_id()), None)
        self.dirty.discard(str(self._draft_id()))
        self._layouts.pop(str(self._draft_id()), None)
        self._draft = None
        self._hide_draft_editor()
        self._draft_ui()
        self._clear_target()
        self.add_var.set('草稿已丢弃')
        self._refresh_header()
        self._refresh_draft_bar()
        if was_active:
            self.current = None
            self.images = {}
            rows = self.tree.get_children()
            if rows:
                self.tree.selection_set(rows[0])
                self.tree.focus(rows[0])
                self._on_select()
            else:
                self.data_head.set('（在卡表里选一张卡）')
                self.name_var.set('')
                self.short_var.set('')
                for var in self.entries.values():
                    var.set(0)
                self.ovr_var.set('')

    # ---------------------------------------------------------------- 草稿模式的钩子
    def _set_build_btn(self, draft):
        """草稿态：右下角主按钮变「确认出卡」；真卡态恢复「出包到 ~mods」。"""
        try:
            if draft:
                self.build_btn.configure(text='确认出卡（草稿）', command=self.commit_draft)
            else:
                self.build_btn.configure(text='出包到 ~mods', command=self._do_build)
        except Exception:                 # noqa: BLE001
            pass

    def _on_select(self):
        """树里选了真卡：先把草稿的改动收起来，再把主按钮换回「出包」。"""
        prev = getattr(self, 'current', None)
        if self._draft and prev and str(prev) == str(self._draft_id()):
            self._draft_capture()
        sel = self.tree.selection()
        if sel:
            self._set_build_btn(False)
        super()._on_select()
        self._sync_data()
        self.show_edit()          # 选真卡一定回编辑页（不允许留在向导里看真卡）
        self.refresh_target()     # 目标预览切成「编辑真卡」状态
        self._toggle_land(True)   # 真卡：恢复原来的卡面横版预览

    def _name_of(self, cid):
        if self._draft and str(cid) == str(self._draft_id()):
            return '%s（草稿）' % self._draft.name
        return super()._name_of(cid)

    def _ovr_of(self, cid):
        if self._draft and str(cid) == str(self._draft_id()):
            return getattr(self._draft, 'ovr', None) or ''
        return super()._ovr_of(cid)

    def _on_close(self):
        """关窗口前拦住「正在写盘」和「草稿没出卡」。"""
        if getattr(self, '_adding', False):
            if not messagebox.askyesno(
                    '正在出卡',
                    '正在写 cpk/存档，现在退出会让这张卡处于半成品状态。\n\n'
                    '建议等状态行出现「已出卡」再关。仍要退出？'):
                return
        if self._draft and (self._draft_id() or self._draft.name or self._draft.record) \
                and not messagebox.askyesno(
                '草稿没出卡',
                '草稿「%s」（模拟卡号 %s）还没出卡，关掉就丢了。\n\n仍要退出？'
                % (self._draft.name or '未命名', self._draft_id())):
            return
        self.root.destroy()

    def _build_left_extras(self):
        """把左栏「工坊化」：范围改静态说明、可替换换 OVR 区间、加「只看异常」。

        控件是在 `ui_layout.build_left` 里建的（那边要跟卡面重绘共用），所以这里
        用 grid_remove 把工坊用不到的两行换掉，不改上游文件。
        """
        try:
            filt = self.type_box.master
        except Exception:                 # noqa: BLE001
            return
        # 范围行（row=1：标题 + 「官方卡 | 自制卡」两个键）整行撤掉；
        # 范围说明改到块 3 那行副标题上（左栏要装三块，省一行是一行）。
        for w in filt.grid_slaves(row=1):
            w.grid_remove()
        self._set_scope_caption('范围：自制卡（本工具做的卡）')
        # 可替换行（row=3）：只留右边的「重置筛选」，左边两格改 OVR 区间
        for w in list(filt.grid_slaves(row=3)):
            try:
                col = int(w.grid_info().get('column', 0))
            except (TypeError, ValueError):
                col = 0
            if col in (0, 1):
                w.grid_remove()
        self.ovr_min_var = tk.IntVar(value=0)
        self.ovr_max_var = tk.IntVar(value=180)
        ovr = ttk.Frame(filt)
        ovr.grid(row=3, column=0, columnspan=2, sticky='w', pady=2)
        ttk.Label(ovr, text='OVR', style='Muted.TLabel').pack(side='left', padx=(0, 6))
        for var in (self.ovr_min_var, self.ovr_max_var):
            sp = ttk.Spinbox(ovr, from_=0, to=180, width=4, justify='center',
                             textvariable=var, command=self._refill)
            sp.pack(side='left')
            sp.bind('<KeyRelease>', lambda e: self._refill())
            sp.bind('<FocusOut>', lambda e: self._refill())
            if var is self.ovr_min_var:
                ttk.Label(ovr, text='~', style='Muted.TLabel').pack(side='left', padx=3)
        # 「只看异常」：缺 cpk 记录 / 缺存档定义 / 缺实例 / 卡面三件不齐。
        # 和「只看已修改」挤同一行（两个 checkbox），省一行给卡表。
        self.only_broken = tk.BooleanVar(value=False)
        try:
            self.only_dirty_chk.grid_configure(columnspan=2)
        except Exception:                 # noqa: BLE001
            pass
        ttk.Checkbutton(filt, text='只看异常', variable=self.only_broken,
                        command=self._refill).grid(row=4, column=2, columnspan=2,
                                                   sticky='w', pady=(4, 2))

    def _set_scope_caption(self, text):
        """块 3 的副标题改写成范围说明（原「存档内、有卡面资源的卡」）。"""
        try:
            left = self.search.master
        except Exception:                 # noqa: BLE001
            return
        for w in left.winfo_children():
            try:
                if w.winfo_class() == 'TLabel' and '有卡面资源' in str(w.cget('text')):
                    w.configure(text=text)
                    return
            except tk.TclError:
                continue

    def _build_data_tab(self, parent):
        head = ttk.Frame(parent)
        head.pack(fill='x')
        self.data_head = tk.StringVar(value='（在卡表里选一张卡）')
        ttk.Label(head, textvariable=self.data_head, foreground=MUTED,
                  justify='left').pack(side='left', anchor='w')
        self.ovr_var = tk.StringVar(value='')
        ttk.Label(head, textvariable=self.ovr_var, foreground=WARN).pack(side='right')
        self.identity_meta_var = tk.StringVar(value='')

        scroll = fields_ui.ScrollFrame(parent, height=1)
        scroll.pack(fill='both', expand=True, pady=(6, 0))
        body = ttk.Frame(scroll.body)
        body.pack(fill='both', expand=True)
        body.columnconfigure(0, weight=3)
        body.columnconfigure(1, weight=2)
        left = ttk.Frame(body)
        left.grid(row=0, column=0, sticky='nsew', padx=(0, 8))
        right = ttk.Frame(body)
        right.grid(row=0, column=1, sticky='nsew')
        left.columnconfigure(0, weight=1)
        right.columnconfigure(0, weight=1)

        bar = ttk.Frame(left)
        bar.pack(fill='x', pady=(0, 6))
        ttk.Label(bar, text='球员数据', font=('Microsoft YaHei UI', 11, 'bold')).pack(side='left')
        ttk.Button(bar, text='丢弃改动', command=self._footer_discard).pack(side='right')
        ttk.Button(bar, text='校验草稿', command=self._validate_ui).pack(side='right', padx=(0, 6))

        idbox = ttk.LabelFrame(left, text='球员身份与设计', padding=8)
        idbox.pack(fill='x', pady=(0, 8))
        form = ttk.Frame(idbox)
        form.pack(fill='x')
        ttk.Label(form, text='球员名称').grid(row=0, column=0, sticky='w')
        self.name_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.name_var, width=26).grid(row=0, column=1, padx=4)
        ttk.Label(form, text='短名').grid(row=0, column=2, sticky='w', padx=(12, 0))
        self.short_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.short_var, width=18).grid(row=0, column=3, padx=4)
        ttk.Button(form, text='随机名', width=7,
                   command=self._random_name).grid(row=0, column=4, padx=(10, 0))
        ttk.Button(form, text='身份设置', width=8,
                   command=self.open_new_player).grid(row=0, column=5, padx=(6, 0))
        ttk.Label(form, textvariable=self.identity_meta_var, style='Muted.TLabel',
                  justify='left', wraplength=520).grid(row=1, column=0, columnspan=6,
                                                       sticky='w', pady=(6, 0))

        box = ttk.LabelFrame(left, text='能力值 · 26 项（40–99）', padding=8)
        box.pack(fill='x', pady=(0, 8))
        self.entries = {}

        def cell(key, label, r, c):
            ttk.Label(box, text=label, width=10).grid(row=r, column=c * 2, sticky='e')
            var = tk.IntVar(value=0)
            var.trace_add('write', lambda *a: self._update_ovr())
            sp = ttk.Spinbox(box, from_=0, to=99, width=5, justify='center',
                             textvariable=var)
            sp.grid(row=r, column=c * 2 + 1, sticky='w', padx=(2, 16), pady=1)
            self.entries[key] = var

        for i, (key, label) in enumerate(OUTFIELD):
            cell(key, label, i // 3, i % 3)
        row = (len(OUTFIELD) + 2) // 3
        ttk.Separator(box, orient='horizontal').grid(row=row, column=0, columnspan=6,
                                                     sticky='ew', pady=4)
        for i, (key, label) in enumerate((a for a in ATTRS if a[0] in GK_KEYS)):
            cell(key, label, row + 1 + i // 3, i % 3)

        tools = ttk.Frame(left)
        tools.pack(fill='x', pady=(0, 8))
        ttk.Label(tools, text='随机填充', style='Muted.TLabel').pack(side='left')
        self.arch_var = tk.StringVar(value='前锋 CF')
        arch = ttk.Combobox(tools, textvariable=self.arch_var, width=10, state='readonly',
                            values=list(ARCHETYPES))
        arch.pack(side='left', padx=(6, 6))
        ttk.Button(tools, text='随机属性', command=self._random_fill).pack(side='left')
        ttk.Button(tools, text='清零', command=self._zero_attrs).pack(side='left', padx=6)
        ttk.Button(tools, text='还原成存档值', command=self._sync_data).pack(side='left')

        rbox = ttk.LabelFrame(left, text='记录字段（39 项）', padding=8)
        rbox.pack(fill='x', pady=(0, 8))
        self.record_editor = fields_ui.RecordEditor(rbox, on_change=self._on_draft_editor_change)
        self.record_editor.pack(fill='x')

        sbox = ttk.LabelFrame(right, text='资料与技能', padding=8)
        sbox.pack(fill='both', expand=True)
        self.side_editor = fields_ui.SideEditor(sbox, on_change=self._on_draft_editor_change)
        self.side_editor.pack(fill='both', expand=True)
        ttk.Label(right, text='位置适性 / 增能槽 / 球员技巧 / Com Skill；修改实时进内存草稿。',
                  style='Muted.TLabel', wraplength=360, justify='left').pack(fill='x', pady=(6, 0))

    def _show_draft_editor(self, draft):
        try:
            for ed in (getattr(self, 'record_editor', None),
                       getattr(self, 'side_editor', None)):
                if ed is not None:
                    ed.load(draft)
        except Exception:                 # noqa: BLE001
            pass

    def _hide_draft_editor(self):
        try:
            for ed in (getattr(self, 'record_editor', None),
                       getattr(self, 'side_editor', None)):
                if ed is not None:
                    ed.load(None)
        except Exception:                 # noqa: BLE001
            pass

    def _validate_ui(self):
        draft = getattr(self, '_draft', None)
        if draft is None or not self._draft_active():
            draft = getattr(self, '_card_draft', None)
        if draft is None:
            messagebox.showinfo('校验草稿', '先选一张卡或新建草稿。')
            return
        res = lab_draft.validate_draft(draft)
        errors = res.get('errors') or []
        warnings = res.get('warnings') or []
        if errors:
            messagebox.showerror('校验未通过', '\n'.join(errors[:10]))
        elif warnings:
            messagebox.showinfo('校验通过（有提醒）', '\n'.join(warnings[:10]))
        else:
            messagebox.showinfo('校验通过', '没有错误或提醒。')

    def _on_draft_editor_change(self, path):
        """字段编辑器实时写进了草稿；位置变化要重算 OVR 预演。"""
        if path.startswith('record.'):
            self._update_ovr()
        self._refresh_draft_bar()
        self._refresh_header()

    def _on_model_change(self, path):
        """建模区域改的是同一份草稿/真卡编辑缓冲，这里只更新状态行。"""
        if self._draft:
            self._status('建模区域：%s 已更新（仅内存草稿，未写盘）' % path)
        elif getattr(self, '_card_draft', None):
            self._status('真卡建模：%s 已更新（仅内存，未写盘）' % path)
        self._refresh_draft_bar()
        self._refresh_header()

    def _update_title(self, dirty):
        extra = ('\u3000\u25cf %d 张未出包' % len(dirty)) if dirty else ''
        try:
            self.root.title('球员工坊 v%s%s' % (VERSION, extra))
        except Exception:                 # noqa: BLE001
            pass

    # ---------------------------------------------------------------- 数据页同步
    def _sync_game_state(self):
        try:
            self.game_var.set('游戏运行中（改动会被拒绝）' if _game_running() else '')
        except Exception:                 # noqa: BLE001
            pass
        self.root.after(4000, self._sync_game_state)

    def _sync_data(self):
        self._sync_data_impl()
        try:
            self._refresh_header()
            self._refresh_draft_bar()
        except Exception:                 # noqa: BLE001
            pass

    def _sync_data_impl(self):
        cid = getattr(self, 'current', None)
        if not cid:
            return
        self._sync_art_alias()
        if self._draft and str(cid) == str(self._draft_id()):
            d = self._draft
            self._card_draft = None
            self.view = {'draft': True, 'card_id': self._draft_id(),
                         'attrs': d.abilities, 'instance': {}, 'payload': {}}
            src = ('数据来源卡 %s' % d.prefill.get('from_card')
                   if d.prefill and d.prefill.get('from_card') else '数据来源：默认档')
            self.data_head.set('草稿（还没出卡）· 卡号 %s · %s · agent %s · person %s · %s'
                               % (self._draft_id(), self._design_label(d.style),
                                  d.agent, d.person_final, src))
            self.name_var.set(d.name or '')
            self.short_var.set(d.short or '')
            for key, var in self.entries.items():
                var.set(int((d.abilities or {}).get(key) or 40))
            self._show_draft_editor(d)
            if getattr(self, 'model_page', None) is not None:
                self.model_page.load(d)
            self._update_ovr()
            return
        self._hide_draft_editor()
        try:
            view = lab.card_view(int(cid))
        except Exception as exc:          # noqa: BLE001
            self.data_head.set('读取卡数据失败：%s' % exc)
            return
        try:
            card_draft = lab_draft.from_card(int(cid))
        except Exception as exc:          # noqa: BLE001
            self._card_draft = None
            self.data_head.set('读取卡编辑数据失败：%s' % exc)
            if getattr(self, 'model_page', None) is not None:
                self.model_page.load(None)
            return
        self._card_draft = card_draft
        self.view = view
        self.view['attrs'] = dict(card_draft.abilities or {})
        shown_name = view.get('name') or ''
        if not shown_name or not shown_name.isascii():
            shown_name = card_draft.name or '(无名)'
        self.data_head.set('%s（%s）   设计 %s   person %d   卡面 %d/3   %s'
                           % (shown_name, view.get('hex', ''),
                              view.get('design', ''), view.get('person', 0),
                              view.get('face_files', 0),
                              '已安装' if view.get('installed') else '未安装/异常'))
        self.name_var.set(card_draft.name or '')
        self.short_var.set(card_draft.short or '')
        for key, var in self.entries.items():
            var.set(int((card_draft.abilities or {}).get(key) or 0))
        self._show_draft_editor(card_draft)
        if getattr(self, 'model_page', None) is not None:
            self.model_page.load(card_draft)
        self._update_ovr()

    def _pos_of(self, cid):
        if self._draft and str(cid) == str(self._draft_id()):
            code = (self._draft.record or {}).get('position')
            return lab_draft.fields.POSITION_NAMES.get(code, '') if code is not None else ''
        if getattr(self, '_card_draft', None) and str(cid) == str(self._card_draft.card_id):
            code = (self._card_draft.record or {}).get('position')
            return lab_draft.fields.POSITION_NAMES.get(code, '') if code is not None else ''
        for c in self.cards:
            if c['id'] == str(cid):
                return c.get('position') or ''
        return ''

    def _entry_attrs(self):
        out = {}
        for key, var in self.entries.items():
            try:
                out[key] = int(var.get())
            except (tk.TclError, ValueError):
                out[key] = 0
        return out

    def _update_ovr(self):
        view = getattr(self, 'view', None)
        if not view:
            self.ovr_var.set('')
            return
        draft = bool(view.get('draft'))
        pos = self._pos_of(self.current) or ''
        attrs = self._entry_attrs()
        guess = lab.predict_ovr(attrs, pos) if pos else None
        cache = (view.get('instance') or {}).get('_overall')
        if draft:
            if guess is not None and self._draft is not None:
                self._draft.ovr = guess
            self.ovr_var.set('草稿预演 %s（%s，±5）'
                             % (guess if guess is not None else '—', pos or '位置缺'))
            return
        if guess is None:
            self.ovr_var.set('OVR 缓存 %s · 预演 —（%s）' % (cache, pos or '位置缺'))
        else:
            self.ovr_var.set('OVR 缓存 %s · 预演 %s（%s，±5）' % (cache, guess, pos))

    def _random_fill(self):
        if not getattr(self, 'view', None):
            messagebox.showinfo('先选一张卡', '在卡表里点一张卡。')
            return
        attrs = random_attrs(self.arch_var.get())
        for key, var in self.entries.items():
            var.set(attrs.get(key, 0))
        self._update_ovr()

    def _random_name(self):
        self.name_var.set(random_name())
        self.short_var.set('')

    def _zero_attrs(self):
        for var in self.entries.values():
            var.set(0)
        self._update_ovr()

    # ---------------------------------------------------------------- 卡表
    def _load_status_map(self):
        """自制卡三态（cpk / 存档定义 / 实例 / 卡面三件），按卡号字符串索引。"""
        try:
            self._status_map = {str(c['card_id']): c for c in lab.cards_overview()}
        except Exception:                 # noqa: BLE001
            self._status_map = {}
        return self._status_map

    def _tool_card_ids(self):
        """「自制卡」= components 里的卡（工坊卡表 / 批量都按这个口径）。"""
        if not self._status_map:
            self._load_status_map()
        if self._status_map:
            return set(self._status_map)
        try:
            return set(redraw_cards.tool_card_ids())
        except Exception:                 # noqa: BLE001
            return set()

    def _can_edit_card(self, card_id):
        """全局开关：只允许修改本工具创建的卡（TOOL_CARD_EDIT_ONLY）。"""
        if not TOOL_CARD_EDIT_ONLY:
            return True
        try:
            return str(int(card_id)) in self._tool_card_ids()
        except (TypeError, ValueError):
            return False

    def refresh_cards(self):
        cid = getattr(self, 'current', None)
        # 卡表范围由 core.cards._scoped() 统一处理（TOOL_CARD_EDIT_ONLY）
        self.cards = redraw_cards.load_cards()
        self._load_status_map()
        try:
            keyword = self._search_text()
        except Exception:                 # noqa: BLE001
            keyword = ''
        self._fill_tree(keyword)
        if cid and self.tree.exists(str(cid)):
            self.tree.selection_set(str(cid))
            self.tree.focus(str(cid))
        self._sync_data()

    def _refill(self):
        self._fill_tree(self._search_text())

    def _extra_filters(self):
        """工坊多出来的两个筛选（OVR 区间 / 只看异常）；返回 (说明, 判定函数或 None)。"""
        bits, preds = [], []
        try:
            lo = int(self.ovr_min_var.get())
        except (AttributeError, tk.TclError, ValueError):
            lo = 0
        try:
            hi = int(self.ovr_max_var.get())
        except (AttributeError, tk.TclError, ValueError):
            hi = 180
        if lo > 0 or hi < 180:
            bits.append('OVR %d~%d' % (lo, hi))

            def by_ovr(card, lo=lo, hi=hi):
                try:
                    return lo <= int(card.get('ovr') or 0) <= hi
                except (TypeError, ValueError):
                    return False
            preds.append(by_ovr)
        if getattr(self, 'only_broken', None) is not None and self.only_broken.get():
            if not self._status_map:
                self._load_status_map()
            if not self._status_map:
                return [], None          # 读不到状态就别筛，免得整张表消失
            bits.append('只看异常')
            bad = {cid for cid, st in (self._status_map or {}).items()
                   if (not st.get('in_cpk') or not st.get('in_managed')
                       or not st.get('in_team') or st.get('face_files') != 3)}
            preds.append(lambda card, bad=bad: card['id'] in bad)
        if not preds:
            return [], None

        def pred(card):
            return all(p(card) for p in preds)
        return bits, pred

    def _fill_tree(self, keyword):
        """在卡面重绘的卡表上再叠工坊的两个筛选（按卡表口径重建计数行）。"""
        bits, pred = self._extra_filters()
        if pred is None:
            return super()._fill_tree(keyword)
        saved, total = self.cards, len(self.cards)
        self.cards = [c for c in saved if pred(c)]
        try:
            super()._fill_tree(keyword)
        finally:
            self.cards = saved
        shown = len(self.tree.get_children())
        tail_bits = []
        tsel = self.type_var.get() if hasattr(self, 'type_var') else '全部'
        psel = self.pos_var.get() if hasattr(self, 'pos_var') else '全部'
        if tsel != '全部':
            tail_bits.append('卡种=%s' % tsel)
        if psel != '全部':
            tail_bits.append('位置=%s' % psel)
        if getattr(self, 'only_dirty', None) is not None and self.only_dirty.get():
            tail_bits.append('只看已修改')
        tail_bits += bits
        kw = (keyword or '').strip()
        if kw:
            tail_bits.append('搜索「%s」' % kw)
        self._count_head = '%d 张（存档内共 %d 张有卡面资源' % (shown, total)
        self._count_tail = ('｜筛选：' + ' '.join(tail_bits)) if tail_bits else ''
        self._refresh_count()

    def select_card(self, cid, tab=None):
        """按卡号选中（新建卡出完后「继续修改这张」用）。"""
        self.refresh_cards()
        iid = str(cid)
        if not self.tree.exists(iid):
            return
        self.tree.selection_set(iid)
        self.tree.focus(iid)
        self.tree.see(iid)
        if self.current != iid:
            self._on_select()
        if tab == 'data':
            self.nb.select(self.tab_data)
            self._sync_data()

    # ---------------------------------------------------------------- 动作
    def open_batch(self):
        BatchDialog(self)

    def open_backups(self):
        BackupDialog(self)

    def open_faces(self):
        """头模 / 外观参数（只读）。带当前 person 打开；已经开着就抬到前面。"""
        dlg = getattr(self, '_faces_dlg', None)
        if dlg is not None and dlg.winfo_exists():
            dlg.lift()
            return
        try:
            person = self._sel_person()
        except Exception:                     # noqa: BLE001  框里填了奇怪东西也不该炸
            person = None
        self._faces_dlg = FacesDialog(self, person=person)

    def open_new_player(self):
        """左栏「新建球员…」/ 草稿「身份设置」→ 右侧切到向导页（同一个草稿）。"""
        self.show_wizard()

    def show_wizard(self):
        """右侧切到向导页：隐藏编辑 Notebook，恢复草稿（没有就建空壳）。"""
        page = getattr(self, 'wizard_page', None)
        if page is None:
            return
        page.open()
        if getattr(self, '_right_mode', 'edit') != 'wizard':
            try:
                self.nb.pack_forget()
                page.pack(fill='both', expand=True)
            except Exception:                 # noqa: BLE001
                pass
            self._right_mode = 'wizard'
        self._toggle_land(False)             # 新建流程里收起"卡面横版"，只留目标预览
        self.refresh_target()
        self._status('新建球员：右侧向导页（同一个内存草稿）')

    def show_edit(self, select=None):
        """右侧切回草稿编辑页（数据/建模/卡面）。"""
        page = getattr(self, 'wizard_page', None)
        if getattr(self, '_right_mode', 'edit') != 'edit':
            try:
                if page is not None:
                    page.pack_forget()
                self.nb.pack(fill='both', expand=True)
            except Exception:                 # noqa: BLE001
                pass
            self._right_mode = 'edit'
        if select == 'data':
            self.nb.select(self.tab_data)
        elif select == 'face':
            self.nb.select(self.tab_face)

    def refresh_draft_summary(self):
        """向导每次改动后立刻同步主窗口的草稿摘要（不写盘、不切页）。"""
        if not self._draft:
            self.refresh_target()
            self._refresh_draft_bar()
            return
        self._draft_ui()
        try:
            self.agent_var.set(str(self._draft.agent or ''))
            self.design_var.set(self._design_label(self._draft.style))
        except Exception:                     # noqa: BLE001
            pass
        self.refresh_target()
        self._refresh_header()
        self._refresh_draft_bar()

    def after_wizard(self, draft):
        """向导关闭/完成：把同一份草稿接回主窗口（不写盘）。"""
        self._draft = draft
        # 块1 选的头像：草稿里还没有就补进去（向导不管图片）
        path = getattr(self, '_new_face_path', None)
        if path and not draft.images:
            try:
                from PIL import Image
                with Image.open(path) as im:
                    draft.images = {'_l': im.convert('RGBA').copy()}
            except OSError:
                pass
        self._draft_ui()
        try:
            self.agent_var.set(str(draft.agent or ''))
            self.design_var.set(self._design_label(draft.style))
        except Exception:                     # noqa: BLE001
            pass
        if not self._draft_id():
            self._status('向导：还没选到 Person/agent，草稿未成形')
            self._refresh_header()
            self._refresh_draft_bar()
            return
        if str(getattr(self, 'current', '')) != str(self._draft_id()):
            self.select_draft()
        else:
            self._sync_data()
        self.refresh_target()
        self._refresh_header()
        self._refresh_draft_bar()
        self._status('向导：%s · 卡号 %s · person %s · agent %s（内存草稿，未写盘）'
                     % (draft.name or '?', self._draft_id(), draft.person_final, draft.agent))

    def apply_data(self):
        view = getattr(self, 'view', None)
        if not view:
            messagebox.showinfo('先选一张卡', '在卡表里点一张卡。')
            return
        if view.get('draft'):
            # 草稿：数据页字段已经实时写进内存草稿；这里只把名字/属性再收一次
            self._draft_capture()
            self._draft_ui()
            self.add_var.set('草稿已暂存：%s（还没写盘）' % self._draft.name)
            messagebox.showinfo('已暂存到草稿',
                                '名字/属性/记录字段/技能都已在草稿里（%s）。\n\n'
                                '还没写 cpk/存档 —— 生成链路下一步接入。'
                                % self._draft.name)
            return
        d = getattr(self, '_card_draft', None)
        if d is None or str(d.card_id) != str(self.current):
            messagebox.showinfo('先选一张卡', '重新在卡表里选一张卡。')
            return
        if not self._can_edit_card(d.card_id):
            messagebox.showinfo('不支持修改',
                                '只支持修改本工具创建的球员卡（全局开关 TOOL_CARD_EDIT_ONLY）。')
            return
        fallback = 'PLAYER%d' % int(getattr(d, 'card_id', 0) or 0)
        name = textutil.ascii_name(self.name_var.get(), fallback)
        short = textutil.ascii_short(self.short_var.get() or name, fallback)
        self.name_var.set(name)
        self.short_var.set(short)
        if name != (d.name or ''):
            d.sources['name'] = 'user'
        if short and short != (d.short or ''):
            d.sources['short'] = 'user'
        d.name = name
        d.short = short or name.upper()[:20]
        d.abilities = {key: int(var.get()) for key, var in self.entries.items()}
        check = lab_draft.validate_draft(d)
        if check.get('errors'):
            messagebox.showerror('还不能保存', '\n'.join(check['errors'][:8]))
            return
        edit = lab_draft.edit_payload(d)
        use_name = d.name if d.sources.get('name') == 'user' else None
        use_short = d.short if d.sources.get('short') == 'user' else None
        if not edit and use_name is None and use_short is None:
            # 无修改：不 dry-run、不写盘、不备份、不轮转（P0-4 契约）
            messagebox.showinfo('没有修改', '数据与外观都没有变化。')
            return
        try:
            plan = lab.update_card(d.card_id, name=use_name, short=use_short, edit=edit,
                                   dry_run=True)
        except Exception as exc:              # noqa: BLE001
            messagebox.showerror('dry-run 失败', str(exc))
            return
        if plan.get('status') == 'up-to-date':
            messagebox.showinfo('没有修改', '数据与外观都没有变化。')
            return
        app_before = plan.get('appearance_before') or {}
        app_after = plan.get('appearance_after') or {}
        app_lines = ['%s: %s -> %s' % (k, app_before.get(k), app_after.get(k))
                     for k in sorted(app_after)[:6]]
        text = ('卡 %d · %s\n\n'
                '变更：\n%s\n\n'
                '目标 CPK SHA：%s\n'
                '外观字段变更：%d 项%s\n'
                '组件：%s\n'
                '备份：确认后自动生成 cpk+存档配对\n'
                % (d.card_id, d.name,
                   '\n'.join('· ' + c for c in plan.get('changes') or []),
                   (plan.get('target') or '')[:16], len(app_after),
                   ('\n  ' + '\n  '.join(app_lines)) if app_lines else '',
                   '是（会同步 edit 元数据）' if plan.get('component') else '否'))
        if not messagebox.askyesno('确认真卡 update（dry-run 通过）', text):
            return
        if _game_running():
            messagebox.showwarning('游戏在跑', '请先完全退出游戏与网关。')
            return
        try:
            res = lab.update_card(d.card_id, name=use_name, short=use_short, edit=edit,
                                  dry_run=False)
        except Exception as exc:              # noqa: BLE001
            messagebox.showerror('真卡 update 失败', str(exc))
            return
        messagebox.showinfo(
            '真卡更新完成',
            '卡 %d\n%s\n\n回读：%s\n组件 edit 同步：%s\n日志/备份：%s'
            % (d.card_id, '\n'.join(res.get('changes') or []),
               'OK' if (res.get('readback') or {}).get('ok') else '未确认',
               '是' if res.get('component_edit_updated') else '否',
               res.get('backup') or '—'))
        lab_draft.refresh()               # 保存后缓存失效，下面重新读最新 cpk
        self.refresh_cards()
        self._sync_data()

    def _need_card(self):
        if self._draft_active():
            messagebox.showinfo('这是草稿', '草稿还没出卡，没有可删的 cpk/存档。\n'
                                        '要放弃它就点草稿区的「丢弃」。')
            return None
        cid = getattr(self, 'current', None)
        if not cid:
            messagebox.showinfo('先选一张卡', '在卡表里点一张卡。')
        return int(cid) if cid else None

    def delete_card(self):
        cid = self._need_card()
        if not cid:
            return
        if not self._can_edit_card(cid):
            messagebox.showinfo('不支持删除',
                                '只支持删除本工具创建的球员卡（全局开关 TOOL_CARD_EDIT_ONLY）。')
            return
        if not messagebox.askyesno('删卡', '从 cpk 与存档删掉 %d？' % cid):
            return
        ok, out, err = _cli([CARD_LAB, 'remove', cid])
        messagebox.showinfo('删卡', (out or err or '')[-500:])
        self.refresh_cards()

    def uninstall_face(self):
        cid = self._need_card()
        if not cid:
            return
        if not self._can_edit_card(cid):
            messagebox.showinfo('不支持卸载',
                                '只支持卸载本工具创建的球员卡面（全局开关 TOOL_CARD_EDIT_ONLY）。')
            return
        if not messagebox.askyesno('卸卡面', '删掉卡 %d 的卡面容器？' % cid):
            return
        ok, out, err = _cli([FACE_PACK, '--card', cid, '--revert'])
        messagebox.showinfo('卸卡面', (out or err or '')[-500:])
        self.refresh_cards()


def _log_callback_error(exc, val, tb):
    """Tk 回调里没接住的异常：写日志 + 弹窗（pythonw 没控制台，不能让它静默）。"""
    import traceback
    text = ''.join(traceback.format_exception(exc, val, tb))
    try:
        LOGS.mkdir(parents=True, exist_ok=True)
        with (LOGS / 'error.log').open('a', encoding='utf-8') as fh:
            fh.write(text + '\n')
    except OSError:
        pass
    try:
        messagebox.showerror('出错了', text[-800:])
    except Exception:                     # noqa: BLE001
        pass


def main():
    root = tk.Tk()
    root.report_callback_exception = _log_callback_error
    try:
        App(root)
    except SystemExit as exc:
        if str(exc):
            messagebox.showerror('球员工坊', str(exc))
        root.destroy()
        raise
    root.mainloop()
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception:                     # noqa: BLE001
        import traceback
        redraw_common.LOGS.mkdir(parents=True, exist_ok=True)
        (redraw_common.LOGS / 'crash.log').write_text(traceback.format_exc(), 'utf-8')
        raise
