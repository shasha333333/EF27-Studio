# -*- coding: utf-8 -*-
"""卡面重绘 · 动效影片（整期共享）—— 换动效的入口（MovieMixin）

- 逻辑在 `work\\ef27-base\\movie-pack\\movielib.py`（与 `cli.py` 共用一份），这里只做界面与确认。
- 事实：影片按「设计码 + 期次」共享，**单卡换不了**（见 `ef27-card-face` §8.14）；
  换一次 = 这一期所有卡一起变（界面上会把影响张数写清楚）。
- 出包格式已在游戏内验收；装进 `~mods` 后重开游戏生效，删包即回滚。
"""
import threading
from pathlib import Path

from core import common as redraw_common   # noqa: F401  先设 sys.path / ROOT
from core.common import ACCENT, FG, MUTED, OK, WARN  # noqa: F401

import tkinter as tk  # noqa: E402
from tkinter import filedialog, messagebox, ttk  # noqa: E402

ROOT = redraw_common.ROOT

MOVIE_SLOT_DEFAULT = 'f02'        # 影片库默认只看 f02（主体动效）；'全部'=不按槽位滤
MOVIE_FILTER_DEFAULT = ''         # 名字/包名搜索框的默认内容

_MOVIE_IMPORT_ERROR = None
try:
    import sys as _sys
    _sys.path.insert(0, str(redraw_common.STUDIO / 'src' / 'shared' / 'base' / 'movie-pack'))
    import movielib as ml
except Exception as _exc:                      # noqa: BLE001
    ml = None
    _MOVIE_IMPORT_ERROR = _exc


def slot_of(name):                       # 槽位归类（逻辑在 movielib，GUI 里给个安全兜底）
    return ml.slot_of(name) if ml else None


class MovieMixin:
    # ---------------------------------------------------------------- 界面

    def _build_movie_row(self, parent):
        """界面在 `ui_layout.build_movie_row()`。"""
        from ui import layout as ui_layout
        ui_layout.build_movie_row(self, parent)
    def _set_movie_visible(self, show, persist=True, refresh=True):
        """显示/隐藏整块「动效影片」。控件一直建着（状态变量都还在），只是不 pack。

        `persist=True` 时把结果写回 `_data` 之外的 `ui-config.json`，下次启动照旧。
        """
        self.movie_visible = bool(show)
        if self.movie_visible:
            kwargs = {'fill': 'x', 'pady': (12, 0)}
            before = getattr(self, 'movie_row_before', None)
            if before is not None:
                try:
                    if before.winfo_exists():
                        kwargs['before'] = before
                except tk.TclError:
                    pass
            self.movie_row.pack(**kwargs)
        else:
            self.movie_row.pack_forget()
        var = getattr(self, 'movie_block_var', None)
        if var is not None and bool(var.get()) == self.movie_visible:
            var.set(not self.movie_visible)      # 勾选 = 屏蔽（= 隐藏）
        if persist:
            redraw_common.ui_config_set('movie_block', not self.movie_visible)
        if refresh and self.movie_visible:
            self._movie_refresh()

    def _toggle_movie_row(self, _event=None):
        """一键显隐（勾选框 / Ctrl+M）：翻一下并写回配置文件。"""
        self._set_movie_visible(not getattr(self, 'movie_visible', True))
        return 'break'

    def _on_movie_toggle(self):
        var = getattr(self, 'movie_block_var', None)
        block = bool(var.get()) if var is not None else not getattr(self, 'movie_visible', True)
        self._set_movie_visible(not block)

    # ---------------------------------------------------------------- 状态

    def _movie_refresh(self):
        if not getattr(self, 'movie_visible', True):
            return                        # 整块隐藏时不做解析/影响张数统计
        if ml is None:
            self.movie_state.configure(text='影片模块不可用：%s' % _MOVIE_IMPORT_ERROR,
                                       foreground=WARN)
            return
        cid = self.current
        if not cid:
            self.movie_state.configure(text='选卡后显示', foreground=MUTED)
            self.movie_affect.configure(text='')
            return
        try:
            from core import shop as redraw_shop   # noqa: F401  自制卡也走整期影片（2026-12-11 对齐官方功能）
            redraw_shop.is_custom(cid)
        except Exception:                 # noqa: BLE001
            pass
        try:
            r = ml.resolve(cid)
        except Exception as e:                # noqa: BLE001
            self.movie_state.configure(text='解析失败：%s' % e, foreground=WARN)
            self.movie_affect.configure(text='')
            return
        layer = r['real_layer']
        name = ml.movie_file(layer)
        hits = ml.find_movie(layer)
        where = Path(hits[0]['path']).name if hits else '基础包缺失'
        alias = ('　←别名 %s' % r['layer']) if r['alias'] else ''
        self.movie_state.configure(
            text='%s/%s ｜ %s ｜ %s%s' % (r['design'], r['period'], name, where, alias),
            foreground=FG if hits else WARN)
        try:
            inst = [s['name'] for s in ml.status() if name in s['movies']]
        except Exception:                     # noqa: BLE001
            inst = []
        self.movie_affect.configure(
            text=('已装：' + '、'.join(inst)) if inst else '未装（游戏里播的是基础包原片）',
            foreground=ACCENT if inst else MUTED)
        if not hits:
            return                       # 这一期没有动效，不用去读存档
        # 影响张数：按**换算后的层名**统计（f02 常被多期共用），读存档副本，按层名缓存
        n = self._movie_affect_count(r['real_layer'])
        self.movie_affect.configure(
            text=('%s ｜ 影响 %d 张（只换 f02 主体动效，f05 辅助 / f10 流光不动）'
                  % (self.movie_affect.cget('text'), n)) if isinstance(n, int)
            else ('%s ｜ 影响统计失败：%s' % (self.movie_affect.cget('text'), n)) if n
            else self.movie_affect.cget('text'))

    def _movie_preview(self):
        """选好/换好片子后，让**新版预览**直接播它（跟原图那套 usm 预览同一条链路）。

        - 不强开"动态背景"就看不到效果，所以这里直接帮用户打开；
        - `_anim_key` 含影片签名（路径+大小+mtime），清掉即强制重新解码；
        - 新片解码走 `anim_preview.frames_from_file()`，缓存按文件分组，换片不会串帧。
        """
        if not self.current:
            return
        try:
            if not self.anim_on.get():
                self.anim_on.set(True)
                try:
                    self.anim_chk.state(['!disabled'])
                except Exception:             # noqa: BLE001
                    pass
        except Exception:                     # noqa: BLE001
            pass
        self._anim_key = None
        self._anim_raw = []
        self._anim_raw_before = []
        self._anim_pending = None
        self._anim_loading = False
        self._anim_idx = 0
        self._anim_want = True
        try:
            self._start_anim()
        except Exception as e:                # noqa: BLE001
            self._status('动态预览启动失败：%s' % e)

    def _movie_affect_count(self, layer):
        """这一支影片影响几张卡（按换算后的层名；同层被多期共用时都算）。"""
        cache = getattr(self, '_movie_counts', None)
        if cache is None:
            cache = self._movie_counts = {}
        if layer not in cache:
            try:
                cache[layer] = len(ml.affected_by_layer(layer))
            except Exception as e:        # noqa: BLE001  存档副本/查询失败
                cache[layer] = str(e) or '未知错误'
        return cache[layer]

    # ---------------------------------------------------------------- 动作

    def _movie_pick(self):
        if ml is None:
            self._warn('动效影片', '影片模块不可用：%s' % _MOVIE_IMPORT_ERROR)
            return
        self._warn('动效影片',
                   '本工坊卡暂不支持自制动效；请用「库中动态背景」选择已有影片做映射。')
        return
        path = filedialog.askopenfilename(
            title='选一段 USM 影片（240×344 或任意尺寸，游戏按原分辨率播）',
            initialdir=str(redraw_common.STUDIO / 'src' / 'shared' / 'base' / 'movie-pack' / '_data' / 'exports'),
            filetypes=[('USM 影片', '*.usm'), ('全部文件', '*.*')])
        if not path:
            return
        self.movie_usm = path
        self.movie_layer = None
        self.movie_dirty = True            # 选了新片 = 有动态改动，等出包时装
        self._movie_usm_label.configure(text='已选：%s' % path)
        self._movie_preview()

    def _movie_clear(self):
        """清掉已选的动态背景（只清"待装"的选择，不动已经装进 ~mods 的包）。"""
        self.movie_usm = None
        self.movie_layer = None
        self.movie_dirty = False
        try:
            self._movie_usm_label.configure(text='未选影片文件')
        except Exception:                 # noqa: BLE001
            pass
        self._movie_preview()             # 预览回到卡片原本的动效层
        self._status('已清除选中的动态背景（已装的动效包不受影响）')

    def _movie_library(self):
        """打开「影片库」：列出游戏/工坊里**已有的所有 USM**（只扫索引，不预导出）。

        取用某一支时才把它取到本地（`_data\\movies\\`）：基础包/工坊包的原始条目直读；
        压缩条目回落历史解压缓存；都没有才用 cue4parse 兜底。
        """
        if ml is None:
            self._warn('动效影片', '影片模块不可用：%s' % _MOVIE_IMPORT_ERROR)
            return
        try:
            items = ml.catalog()
        except Exception as e:                # noqa: BLE001
            self._error('影片库', '扫描失败：%s' % e)
            return
        if not items:
            self._info('影片库', '没扫到任何 .usm（容器索引为空？）')
            return

        top = tk.Toplevel(self.root)
        top.title('影片库 —— 游戏 / 工坊里已有的 USM（%d 支）' % len(items))
        top.transient(self.root)
        top.grab_set()
        top.geometry('860x480')

        bar = ttk.Frame(top)
        bar.pack(fill='x', padx=10, pady=(10, 4))
        # 槽位下拉：只列**库里真有的**槽位（全部 / f02 / f05 / f10 / b08 / m06 … / 其它）
        slots = sorted({slot_of(e['name']) or '其它' for e in items})
        ttk.Label(bar, text='槽位').pack(side='left')
        slot = tk.StringVar(value=(MOVIE_SLOT_DEFAULT if MOVIE_SLOT_DEFAULT in slots else '全部'))
        slot_box = ttk.Combobox(bar, textvariable=slot, width=8, state='readonly',
                                values=['全部'] + slots)
        slot_box.pack(side='left', padx=(4, 10))
        ttk.Label(bar, text='搜索').pack(side='left')
        kw = tk.StringVar(value=MOVIE_FILTER_DEFAULT)
        ent = ttk.Entry(bar, textvariable=kw, width=22)
        ent.pack(side='left', padx=6)

        def reset():
            slot.set('全部')
            kw.set('')
            refill()

        ttk.Button(bar, text='全部', width=6, command=reset).pack(side='left', padx=(0, 8))
        ttk.Label(bar, text='（库里的片子只当素材；装进 ~mods 的永远是 f02 主体动效）',
                  style='Muted.TLabel').pack(side='left')

        body = ttk.Frame(top)
        body.pack(fill='both', expand=True, padx=10)
        lb = tk.Listbox(body, activestyle='none', exportselection=False)
        sb = ttk.Scrollbar(body, orient='vertical', command=lb.yview)
        lb.configure(yscrollcommand=sb.set)
        lb.pack(side='left', fill='both', expand=True)
        sb.pack(side='right', fill='y')

        shown = []

        def refill(*_a):
            q = kw.get().strip().lower()
            want = slot.get()
            lb.delete(0, 'end')
            shown.clear()
            for e in items:
                if want not in ('', '全部'):
                    mine = slot_of(e['name']) or '其它'
                    if mine != want:
                        continue
                if q and q not in e['name'].lower() and q not in e['where'].lower():
                    continue
                shown.append(e)
                lb.insert('end', '[%s] %-26s %s%s'
                          % (e['tag'], e['name'], e['where'],
                             '  ← 已被覆盖' if e['overridden'] else ''))
            try:                              # 标题跟着过滤结果走（默认 f05 时一眼看出被滤过）
                top.title('影片库 —— 游戏 / 工坊里已有的 USM'
                          '（槽位 %s%s：匹配 %d / 共 %d 支）'
                          % (want or '全部', ('，搜索 %r' % q) if q else '',
                             len(shown), len(items)))
            except Exception:                 # noqa: BLE001
                pass

        kw.trace_add('write', refill)
        slot_box.bind('<<ComboboxSelected>>', refill)
        refill()

        st = ttk.Label(top, text='双击（或选中后回车）= 取用；压缩条目首次取要 1~2 秒',
                       style='Muted.TLabel')
        st.pack(anchor='w', padx=10, pady=(6, 0))

        btns = ttk.Frame(top)
        btns.pack(fill='x', padx=10, pady=8)

        def close():
            try:
                top.grab_release()
            except Exception:                 # noqa: BLE001
                pass
            top.destroy()

        def take(_evt=None):
            sel = lb.curselection()
            if not sel:
                return 'break'
            e = shown[sel[0]]
            st.configure(text='正在取 %s …' % e['name'])
            try:
                top.config(cursor='watch')
                top.update_idletasks()
                got = ml.fetch(e['name'])
            except ml.MovieError as ex:
                top.config(cursor='')
                messagebox.showerror('取片失败', str(ex), parent=top)
                st.configure(text='取片失败：%s' % ex)
                return 'break'
            finally:
                try:
                    top.config(cursor='')
                except Exception:             # noqa: BLE001
                    pass
            self.movie_usm = str(got['path'])
            self.movie_layer = e['name'][:-4] if e['name'].lower().endswith('.usm') else e['name']
            if self.movie_layer.endswith('_v'):
                self.movie_layer = self.movie_layer[:-2]
            self.movie_dirty = True
            self._movie_usm_label.configure(
                text='已选：%s（%s，%d B）' % (got['path'], got['source'], got['size']))
            self.log.configure(text='动效：从库里取了 %s（%s）' % (e['name'], got['source']))
            # 先重算静态底座，再启动影片预览；否则可能拿上一张卡的 _after_img 合成
            self._request()
            self._movie_preview()
            close()
            return 'break'

        lb.bind('<Double-Button-1>', take)
        lb.bind('<Return>', take)
        top.bind('<Escape>', lambda _e: close())
        ttk.Button(btns, text='取用', style='Accent.TButton', command=take).pack(side='right')
        ttk.Button(btns, text='取消', command=close).pack(side='right', padx=6)
        ent.focus_set()

    def _movie_extract(self):
        if ml is None:
            self._warn('动效影片', '影片模块不可用：%s' % _MOVIE_IMPORT_ERROR)
            return
        if not self.current:
            self._warn('动效影片', '先选一张卡')
            return
        try:
            r = ml.resolve(self.current)
        except ml.MovieError as e:
            self._warn('动效影片', str(e))
            return
        default = str(redraw_common.STUDIO / 'src' / 'shared' / 'base' / 'movie-pack' / '_data' / 'exports'
                      / ml.movie_file(r['real_layer']))
        path = filedialog.asksaveasfilename(
            title='导出这一期当前的原片', initialfile=Path(default).name,
            initialdir=str(Path(default).parent), defaultextension='.usm',
            filetypes=[('USM 影片', '*.usm'), ('全部文件', '*.*')])
        if not path:
            return
        try:
            got = ml.extract(self.current, path)
        except ml.MovieError as e:
            self._warn('动效影片', str(e))
            return
        self.log.configure(text='动效：已导出原片 %s（%s，%d B）'
                               % (got['path'], got['source'], got['size']))

    def _movie_apply(self):
        if ml is None:
            self._warn('动效影片', '影片模块不可用：%s' % _MOVIE_IMPORT_ERROR)
            return
        if not self.current:
            self._warn('动效影片', '先选一张卡（用它算出要换哪一期）')
            return
        if not self.movie_usm:
            self._warn('动效影片', '先点「选 USM…」挑一段影片')
            return
        try:
            from core import shop as redraw_shop
            if redraw_shop.card_kind(self.current) == 'tool':
                layer = getattr(self, 'movie_layer', None)
                if not layer:
                    self._warn('动效影片',
                               '本工坊卡暂不支持自制动效。\n'
                               '请点「影片库」选一支游戏里已有的影片，工具只做 conv 映射。')
                    return
                self._movie_map_layer(layer)
                return
        except Exception:                 # noqa: BLE001
            pass
        try:
            r = ml.resolve(self.current)
            name = ml.movie_file(r['real_layer'])
            try:
                n = len(ml.affected_by_layer(r['real_layer']))
                scope = '影响你队里 %d 张（凡是指到这一支 f02 的期次都算）' % n
            except Exception:                 # noqa: BLE001
                scope = '影响所有指到这一支 f02 的卡'
        except ml.MovieError as e:
            self._warn('动效影片', str(e))
            return
        if not self._confirm(
                '替换动效影片（只换 f02 主体动效）',
                '把这一期的**主体动效 f02** 换成你选的影片：\n\n'
                '  期次：%s/%s\n  替换层：%s（f02）\n  新片：%s\n\n'
                '%s（同期的卡一起变，单卡换不了）。\n'
                'f05 辅助动效、f10 卡面流光都不动。\n'
                '包会直接装进 ~mods，重开游戏生效；删这一个包即回滚。\n\n继续？'
                % (r['design'], r['period'], name, Path(self.movie_usm).name, scope)):
            return
        try:
            got = ml.build_pak(self.current, self.movie_usm)
        except ml.MovieError as e:
            self._error('出包失败', str(e))
            return
        try:
            dst = ml.install(got['pak'])
        except OSError as e:
            self._warn('装不进 ~mods',
                       '%s\n\n游戏还开着吗？完全退出游戏后再试。\n\n'
                       '包已出到这里，可手动复制到 ~mods：\n%s' % (e, got['pak']))
            return
        self.movie_dirty = False           # 已装：动态改动清零
        self.log.configure(text='动效：已装 %s（%s → %s，%d B）'
                               % (dst.name, name, Path(self.movie_usm).name, got['size']))
        self._movie_refresh()
        self._movie_preview()          # 预览跟着切到新片（游戏里也已是这一段）
        self._info('动效影片',
                   '已装：%s\n\n重开游戏后，%s/%s 这一期的卡就会播新影片。\n'
                   '要回滚点「卸载动效包」，或删这一个文件：\n%s'
                   % (dst.name, r['design'], r['period'], dst))

    def _movie_map_layer(self, layer):
        """本工坊卡：把 f02 映射到已有影片层，不生成 pak。"""
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'lab'))
        import store
        layer = str(layer)
        if layer.lower().endswith('.usm'):
            layer = layer[:-4]
        if layer.endswith('_v'):
            layer = layer[:-2]
        cid = int(self.current)
        design = '%02x%02x' % ((cid >> 44) & 0xF, (cid >> 40) & 0xF)
        agent = (cid >> 28) & 0xFFF
        k1, k2 = store.conv_agent_keys(design, agent)
        try:
            conv = store.conv_apply(add={k1: layer, k2: layer + '_v'}, dry_run=False)
        except Exception as exc:          # noqa: BLE001
            self._warn('动效映射失败', str(exc))
            return
        comp = next((c for c in store.load_components()
                     if int(c.get('card_id', 0)) == cid), None)
        if comp is not None:
            cur = dict(comp.get('conv') or {})
            cur[k1] = layer
            cur[k2] = layer + '_v'
            comp['conv'] = cur
            store.write_component(comp)
        self.movie_dirty = False
        self.log.configure(text='动效：已映射 %s / %s → %s' % (design, agent, layer))
        self._info('动效影片',
                   '已把 %s_%d_f02 映射到已有影片：\n%s\n\n重开游戏生效；'
                   '没有生成新 pak。' % (design, agent, layer))

    # ------------------------------------------------ 出包/还原时顺带处理影片（2026-11-30）
    def _ours_movies(self):
        """本工具装的影片包列表（`~mods` 里的，含作者包？只返回 ours）。"""
        if ml is None:
            return []
        try:
            return [s for s in ml.status() if s.get('ours')]
        except Exception:                 # noqa: BLE001
            return []

    def _movie_pak_of_card(self, cid=None):
        """这张卡所属期次当前装着的影片包（本工具装的）；没有就 None。"""
        if ml is None:
            return None
        try:
            r = ml.resolve(cid or self.current)
            name = ml.movie_file(r['real_layer'])
            for s in ml.status():
                if s.get('ours') and name in (s.get('movies') or ()):
                    return s
        except Exception:                 # noqa: BLE001
            return None
        return None

    def _movie_build_only(self):
        """右下角「出包」顺带处理动效（只在选了新片时调用，不弹确认）。

        本工坊卡只做已有影片的 conv 映射，不生成/安装新 pak。
        """
        if ml is None or not getattr(self, 'movie_usm', None):
            return None
        try:
            from core import shop as redraw_shop
            if redraw_shop.card_kind(self.current) == 'tool':
                layer = getattr(self, 'movie_layer', None)
                if not layer:
                    self._warn('动效影片',
                               '本工坊卡暂不支持自制动效；请从影片库选已有影片后重试。')
                    return None
                self._movie_map_layer(layer)
                return {'pak': None, 'layer': layer, 'affect': -1, 'size': 0,
                        'mapped': True}
            r = ml.resolve(self.current)
            try:
                n = len(ml.affected_by_layer(r['real_layer']))
            except Exception:             # noqa: BLE001
                n = -1
            got = ml.build_pak(self.current, self.movie_usm)
            dst = ml.install(got['pak'])
        except (ml.MovieError, OSError) as exc:
            self._warn('动效影片没装上', str(exc))
            return None
        self.movie_dirty = False
        self._movie_refresh()
        self._movie_preview()
        return {'pak': dst.name, 'layer': r['real_layer'], 'affect': n,
                'size': got['size']}

    def _movie_restore_silent(self, cid=None, everything=False):
        """还原时顺带删影片包（不弹窗）。`everything=True` = 删本工具装的全部。

        返回删掉的文件名列表。
        """
        if ml is None:
            return []
        killed = []
        if everything:
            try:
                killed = [p.name for p in ml.uninstall_all()]
            except OSError:
                killed = []
        else:
            s = self._movie_pak_of_card(cid)
            if s:
                try:
                    Path(s['path']).unlink()
                    killed = [s['name']]
                except OSError:
                    killed = []
        if killed:
            self.movie_usm = None
            self.movie_layer = None
            self.movie_dirty = False
            try:
                self._movie_usm_label.configure(text='未选影片文件（已还原）')
            except Exception:             # noqa: BLE001
                pass
            self._movie_refresh()
        return killed

    def _movie_list(self):
        if ml is None:
            self._warn('动效影片', '影片模块不可用：%s' % _MOVIE_IMPORT_ERROR)
            return
        try:
            items = ml.status()
        except Exception as e:                # noqa: BLE001
            self._warn('动效影片', '读取 ~mods 失败：%s' % e)
            return
        if not items:
            self._info('已装影片包', '~mods 里没有影片包。')
            return
        lines = []
        for s in items:
            tag = '本工具' if s['ours'] else '作者/其它'
            lines.append('[%s] %s  (%d 条影片)' % (tag, s['name'], len(s['movies'])))
            for n in s['movies'][:4]:
                lines.append('        ' + n)
            if len(s['movies']) > 4:
                lines.append('        … 共 %d 条' % len(s['movies']))
        lines.append('')
        lines.append('「卸载动效包」只删「本工具」的那些（作者包不动）。')
        lines.append('要验是否真挂载：命令行跑 cli.py status --scan。')
        self._info('已装影片包', '\n'.join(lines))

    def _movie_restore(self):
        if ml is None:
            self._warn('动效影片', '影片模块不可用：%s' % _MOVIE_IMPORT_ERROR)
            return
        try:
            ours = [s for s in ml.status() if s['ours']]
        except Exception as e:                # noqa: BLE001
            self._warn('动效影片', '读取 ~mods 失败：%s' % e)
            return
        if not ours:
            self._info('卸载动效包', '没有本工具装的影片包（作者的影片包不会被碰）。')
            return
        names = '、'.join(s['name'] for s in ours)
        if not self._confirm('卸载动效包', '要删掉这些影片包，恢复基础包原片吗？\n\n%s\n\n'
                                       '（游戏请先完全退出，否则文件被占用删不掉）' % names):
            return
        try:
            killed = ml.uninstall_all()
        except OSError as e:
            self._warn('还原失败', '%s\n\n游戏还开着吗？完全退出后再试。' % e)
            return
        self.movie_usm = None              # 已还原：预览回到卡原来的动效层
        self.movie_layer = None
        self.movie_dirty = False
        self._movie_usm_label.configure(text='未选影片文件（已还原）')
        self.log.configure(text='动效：已还原，删掉 %d 个包（%s）'
                               % (len(killed), '、'.join(p.name for p in killed)))
        self._movie_refresh()
        self._movie_preview()
        self._info('卸载动效包', '已删除 %d 个影片包，重开游戏后回到原动效。' % len(killed))
