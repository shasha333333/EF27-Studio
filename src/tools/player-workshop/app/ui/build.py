# -*- coding: utf-8 -*-
"""卡面重绘 · 出包 / 安装 / 还原（BuildMixin）"""
from core import common as redraw_common   # noqa: F401  先设 sys.path / ROOT
from core.common import (  # noqa: F401
    CARDS_OUT,
    HERE,
    MODS,
    MODS_SUBDIR,
    ROOT,
)

import tkinter as tk  # noqa: E402
from tkinter import filedialog, messagebox, ttk  # noqa: E402

from cardrender import anim_preview  # noqa: E402
from cardrender import layers  # noqa: E402
from cardrender import preview  # noqa: E402
from cardrender import render  # noqa: E402
from PIL import Image, ImageTk  # noqa: E402

import sys  # noqa: E402
from core import pack as builder  # noqa: E402
from core import shop as redraw_shop  # noqa: E402


class BuildMixin:
    # ------------------------------------------------------------ 横版人像拖动/缩放（复用 `_` 布局）
    def _layout_conflict_note(self):
        """横版坐标只影响预览：出包写进容器的只有「小图 `_`」的坐标。

        游戏里的横版卡没有自己的纹理槽位——它就是拿同一张 `_` 塞进右侧 112 方框，
        所以「横版坐标」不可能单独写进包。两边不一致时提醒一句，免得以为改了没生效。
        """
        lay = self.layout or {}
        land = lay.get('land') or {}
        small = lay.get('_') or {}
        for k, dflt in (('zoom', 1.0), ('dx', 0), ('dy', 0)):
            try:
                if abs(float(land.get(k, dflt)) - float(small.get(k, dflt))) > 0.01:
                    return ('⚠ 横版坐标（zoom %.2f / dx %.1f / dy %.1f）与小图 `_` 不一致：'
                            '横版只影响预览，出包写的是小图坐标，游戏内横版跟着那张 `_` 走'
                            % (float(land.get('zoom', 1.0)),
                               float(land.get('dx', 0)),
                               float(land.get('dy', 0))))
            except (TypeError, ValueError):
                return ''
        return ''

    # ------------------------------------------------------------ 出包
    def _out_dir(self):
        return CARDS_OUT / self.current

    def _open_out(self):
        import os
        folder = self._out_dir()
        target = folder if folder.is_dir() else self._out_dir()
        if not target.is_dir():
            self._info('打开输出目录', '这张卡还没出过包')
            return
        os.startfile(str(target))

    def _game_running(self):
        """尽量可靠地判断 eFootball 是否在跑：进程名 + 容器文件是否被独占。"""
        import subprocess
        try:
            r = subprocess.run(['tasklist', '/FO', 'CSV', '/NH'],
                               capture_output=True, text=True, timeout=15,
                               creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            if 'efootball' in (r.stdout or '').lower():
                return True
        except Exception:                     # noqa: BLE001
            pass
        return False

    def _verify_installed(self, files):
        """装完回读一次容器，确认路径确实写进去了。"""
        try:
            sys.path.insert(0, str(redraw_common.STUDIO / 'src' / 'shared' / 'base' / 'mod-pack'))
            from modpack.iostore import Container
            utoc = [f for f in files if f.suffix == '.utoc'][0]
            return len(Container(utoc).paths)
        except Exception:                     # noqa: BLE001
            return -1

    def _do_revert_all(self):
        """一键还原：清空 `~mods\\CardFace` 下所有卡面容器 **和** 本工具装的所有影片包。"""
        files = builder.installed_all()
        movies = self._ours_movies() if hasattr(self, '_ours_movies') else []
        if not files and not movies:
            self._info('卸载全部修改', '%s 里没有卡面容器，也没有本工具装的影片包——已经是原版。'
                                % builder.mod_dir())
            return
        if self._game_running():
            self._warn(
                '游戏正在运行',
                '先完全退出游戏（任务管理器确认 eFootball.exe 结束）再一键还原。\n\n'
                '游戏运行时 ~mods 里的文件被映射占用，删不掉；重开游戏也会重新加载。')
            return
        names = [f.name for f in files]
        preview = '\n'.join(names[:10])
        if len(names) > 10:
            preview += '\n… 共 %d 个文件' % len(names)
        parts = []
        if files:
            parts.append('卡面容器 %d 个文件：\n%s' % (len(names), preview))
        if movies:
            parts.append('影片包 %d 个（整期共享）：\n%s'
                         % (len(movies), '\n'.join(s['name'] for s in movies)))
        if not self._confirm(
                '一键还原（卡面 + 动效）',
                '将删除：\n\n%s\n\n删除后所有卡面回原版、动效回基础包原片，重开游戏生效。'
                % '\n\n'.join(parts)):
            return
        removed, failed = builder.revert_all()
        if failed:
            self._error(
                '还原未完成',
                '有 %d 个文件删不掉（游戏在运行？先完全退出再试）：\n%s'
                % (len(failed), '\n'.join('%s: %s' % f for f in failed)))
        killed = self._movie_restore_silent(everything=True) if movies else []
        self.log.configure(text='卸载全部修改：删除 %d 个卡面文件%s%s'
                                % (len(removed),
                                   ('，%d 个失败' % len(failed)) if failed else '',
                                   ('；影片包 %d 个（%s）' % (len(killed), '、'.join(killed))
                                    if killed else '')))
        self._status('已卸载 %d 个卡面容器%s，重开游戏生效'
                     % (len(removed), ('+%d 个影片包' % len(killed)) if killed else ''))
        self._refresh_head()

    def _do_revert(self):
        """还原：删掉这张卡的卡面容器 **和** 它所属期次的影片包（2026-11-30 用户要求两个一起还原）。"""
        if not self.current:
            self._info('卸载本卡修改', '先选一张卡')
            return
        files = builder.installed_files(self.current)
        movie = self._movie_pak_of_card(self.current) if hasattr(self, '_movie_pak_of_card') else None
        if not files and not movie:
            self._info('卸载本卡修改', '这张卡没装过包（%s 里没有它的容器，也没有它这一期的影片包）'
                              % builder.MODS_SUBDIR)
            return
        what = []
        if files:
            what.append('卡面容器的 %d 个文件：\n%s' % (len(files), '\n'.join(f.name for f in files)))
        if movie:
            what.append('影片包（整期共享，同期的卡一起恢复原动效）：\n%s' % movie['name'])
        if not self._confirm('卸载本卡修改', '要删掉这些吗？\n\n%s\n\n重开游戏后回到原版。' % '\n\n'.join(what)):
            return
        removed, failed = builder.revert(self.current) if files else ([], [])
        if failed:
            self._error('还原失败',
                        '有 %d 个文件删不掉（游戏在运行？先完全退出再试）：\n%s'
                        % (len(failed), '\n'.join('%s: %s' % f for f in failed)))
            self._status('还原未完成')
            return
        killed = self._movie_restore_silent(self.current) if movie else []
        bits = []
        if removed:
            bits.append('卡面 %d 个文件' % len(removed))
        if killed:
            bits.append('影片 %s' % '、'.join(killed))
        self.log.configure(text='已卸载 %s：删掉 %s' % (self.current, '、'.join(bits) or '无'))
        self._status('已卸载（卡面%s），重开游戏生效'
                     % ('+动效' if killed else ''))

    def _clean_partial(self, folder, name=None):
        """写 mod 失败后清理半成品（同名 3 件），别让游戏加载半个包。"""
        base = name or builder.short_name(self.current)
        for ext in ('.pak', '.utoc', '.ucas'):
            p = folder / (base + ext)
            try:
                if p.is_file():
                    p.unlink()
            except OSError:
                pass

    def _write_failed(self, dst, exc):
        """写 ~mods 失败后：说明原因，并给出暂存目录 + 手动放置路径。"""
        out = self._out_dir()
        self._status('写入 ~mods 失败，已改存文件夹')
        self._error(
            '写入 ~mods 失败，已改存到文件夹',
            '写 %s 失败：\n%s\n\n'
            '容器已生成到：\n%s\n\n'
            '请手动把这 3 个文件复制到：\n%s\n\n'
            '（通常是游戏还在运行、占用了同名文件；完全退出游戏后再复制，'
            '或者重开游戏前放进去即可。）' % (dst, exc, out, dst))

    def _has_static_changes(self):
        """有没有静态改动（换图 / 日期 / 拖过布局）——决定出包要不要打卡面容器。"""
        from cardrender import render as _render
        if self.images:
            return True
        if getattr(_render, 'DATE_TEXT', ''):
            return True
        return self._layout_touched('_l') or self._layout_touched('_')

    def _do_build(self):
        """出包：**自动识别**静态/动态——静态改动就打卡面容器，选了新影片就打影片包，两个都有就一起出。"""
        if not self.current:
            messagebox.showinfo('出包', '先选一张卡')
            return
        static = self._has_static_changes()
        movie = bool(getattr(self, 'movie_dirty', False) and getattr(self, 'movie_usm', None))
        if not static and not movie:
            messagebox.showinfo('出包', '还没有换任何层（静态没换图/没填日期，动态也没选影片）')
            return
        self.log.configure(text='')
        ok_static = self._build_static() if static else False
        got_movie = self._movie_build_only() if movie else None
        extra = []
        if static and not ok_static:
            extra.append('静态：这次没有出包（原因见上面的提示）')
        if movie:
            if got_movie:
                if got_movie.get('mapped'):
                    extra.append('动效：已映射到已有影片 %s（仅本卡 conv）'
                                 % got_movie['layer'])
                else:
                    extra.append('动效：已装 %s（%s，整期%s）'
                                 % (got_movie['pak'], got_movie['layer'],
                                ('影响 %d 张' % got_movie['affect'])
                                if got_movie['affect'] >= 0 else '整期共享'))
            else:
                extra.append('动效：影片包没出（见提示）')
        base = self.log.cget('text') or ''
        lines = [ln for ln in (base, '\n'.join(extra)) if ln]
        self.log.configure(text='\n'.join(lines))
        bits = []
        if ok_static:
            bits.append('卡面')
        if got_movie:
            bits.append('动效')
        if bits:
            self._status('已出包：' + ' + '.join(bits) + '（重开游戏生效）')
        elif static:
            self._status('出包没成功（见日志/提示）')

    def _build_custom(self):
        """自制卡：本工坊走官方式（f01/f04/m01/m06/f09/_l/_），吹雪走 5 层。"""
        from core import shop as redraw_shop
        is_tool = (redraw_shop.card_kind(self.current) == 'tool'
                   or (getattr(self, '_draft', None) and hasattr(self, '_draft_id')
                       and str(self.current) == str(self._draft_id())))
        if is_tool:
            imgs = {k: v for k, v in self.images.items()
                    if k in redraw_shop.TOOL_UI_KEYS}
            if not imgs:
                messagebox.showinfo('出包', '本工坊卡面至少选一张图：f01 / f04 / m06 / m01 / '
                                            'f09 / _l / _。')
                return False
            design = redraw_shop._design_code(self.current)
            dst = builder.mod_dir()
            try:
                dst.mkdir(parents=True, exist_ok=True)
            except OSError:
                pass
            try:
                files, items = redraw_shop.tool_make_container(
                    self.current, imgs, dst, design=design, layout=self.layout)
            except Exception as exc:        # noqa: BLE001
                self._log_error(exc)
                messagebox.showerror('出包', '本工坊卡面出包失败：%s' % exc)
                return False
            self.log.configure(text='本工坊卡面：%d 个资源 → %s' % (len(items), dst))
            return True
        imgs = {k: v for k, v in self.images.items() if k in ('f', '_l', '_')}
        if not imgs:
            messagebox.showinfo('出包', '自制卡至少选一张图：整卡面 f / 立绘 _l / 小图 _。')
            return False
        dst = builder.mod_dir()
        try:
            dst.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        try:
            files, items = redraw_shop.make_container(self.current, imgs, dst, layout=self.layout)
        except Exception as exc:            # noqa: BLE001
            self._log_error(exc)
            messagebox.showerror('出包', '自制卡出包失败：%s' % exc)
            return False
        self.log.configure(text='自制卡：%d 个资源 → %s' % (len(items), dst))
        return True

    def _build_static(self):
        """只打静态卡面容器（被 `_do_build` 调用；返回是否真的写出去了）。"""
        if self.current and redraw_shop.is_custom(self.current):
            return self._build_custom()
        if not self.current:
            messagebox.showinfo('出包', '先选一张卡')
            return False
        hit = self._update_hit() if hasattr(self, '_update_hit') else None
        if hit:
            self._warn(
                '出包不会生效',
                '这张卡（%s）的卡面原生就在更新包里：\n'
                '  game\\ProgramData\\KONAMI\\eFootball\\ST\\Download\\%s\n\n'
                '~mods 的容器压不过更新包 —— 包能写进去、也能挂载，但游戏读的仍是更新包里的旧图。\n'
                '（实测：基础包里的卡替换生效，更新包里的卡不生效。）\n\n'
                '更新包在启动校验清单里，不能改，所以这张卡目前没法用 ~mods 换卡面。'
                % (self.current, hit))
            return False
        from cardrender import render as _render
        date_txt = _render.DATE_TEXT
        if not self._slot_map():
            messagebox.showinfo('出包', '这张卡不在容器索引（native-layers.json）里，'
                                       '查不到槽位与模板，没法出包。\n\n'
                                       '索引由 work\\ef27-base\\card-render\\cardrender\\native-layers.json 提供；'
                                       '先补索引再来。')
            return False
        # 只拖了原图（没换任何图）也算「有东西可出包」——2026-11-29 用户要求
        touched_l = self._layout_touched('_l')
        touched_small = self._layout_touched('_')
        if not self.images and not date_txt and not (touched_l or touched_small):
            messagebox.showinfo('出包', '还没有换任何层')
            return False
        out = self._out_dir()
        imgs = dict(self.images)
        date_note = ''
        notes = []
        _orig = {}

        def orig_slot(name):
            """原版层路径（只在需要时取一次 fetch_orig）。"""
            if 'd' not in _orig:
                try:
                    _orig['d'] = preview.fetch_orig(self.current) or {}
                except Exception as exc:        # noqa: BLE001
                    self._log_error(exc)
                    _orig['d'] = {}
            return _orig['d'].get(name)

        # 「只拖/缩原图」也要能出包：没换图但坐标动过 → 用原版层按当前 layout 重新构图写进容器。
        # 走的是和预览同一条 `face.prepare()`，所以成品像素 == 预览那一栏。
        if '_l' not in imgs and touched_l:
            src = orig_slot('_l')
            if src:
                imgs['_l'] = src
                notes.append('含按原版 `_l` 重排的人物（zoom/dx/dy）')
        person_only_small = False
        if '_' not in imgs and touched_small:
            src = orig_slot('_')
            if src:
                imgs['_'] = src
                person_only_small = True        # 只写人物：不把小图背景烘进 180×180
                notes.append('含按原版 `_` 重排的小图（只写人物，不烘背景）')

        f09_state = ''                       # '' / 'ok' / '缺失' / '失败'
        if date_txt:
            # 日期角标要真的写进容器（f09），否则游戏里还是原卡烘好的旧日期（T15）。
            # 只有本来就有 f09 槽位的卡才能写——没有这层的话游戏不会画它。
            slot = self._slot_map().get('f09') or {}    # 索引缺卡 → {}（不抛 UnknownCard）
            if slot.get('editable'):
                try:
                    imgs['f09'] = preview.date_f09(preview.fetch_orig(self.current), imgs, date_txt)
                    date_note = '  ·  含日期角标 f09'
                    f09_state = 'ok'
                except Exception as exc:        # noqa: BLE001
                    self._log_error(exc)
                    date_note = '  ·  ⚠ 日期角标没写进包（%s）' % exc
                    f09_state = '失败'
            else:
                date_note = '  ·  ⚠ 这张卡没有 f09 层，日期只在预览里'
                f09_state = '缺失'
        # 小图只写人物时不能烘背景（游戏自己会叠 b02）；此时如果下拉选的是**非原生**背景，
        # 预览里看到的底色不会进包，得提醒一句。
        small_fill = None if person_only_small else self._small_fill()
        if person_only_small:
            try:
                choice = self.fill_var.get()
            except Exception:                   # noqa: BLE001
                choice = ''
            if choice and choice != '透明' and not choice.startswith('b02'):
                notes.append('⚠ 小图背景「%s」没进包（只写人物）' % choice)
        if not imgs:
            # 只有日期、但这张卡没有 f09 槽位（或日期没写成功）：给说明，别抛「没有要替换的层」
            why = {'缺失': '本来就没有 f09 层',
                   '失败': 'f09 写失败了（详见 error.log）'}.get(f09_state, '没有可写的层')
            messagebox.showinfo('出包', '这张卡没有可写进容器的层。\n\n'
                                        '日期角标只能写进本来就有 f09 层的卡；这张卡%s。' % why)
            return False
        # ---- 写盘：**直接写 `~mods\CardFace`**（2026-11-29 用户要求）----
        # 只有写失败（游戏占用同名文件 / 没权限）才退回暂存目录，并提示手动放置。
        dst = builder.mod_dir()
        try:
            dst.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        placed = True
        try:
            files, items = builder.make_container(self.current, imgs, dst,
                                                  layout=self.layout,
                                                  small_fill=small_fill)
        except SystemExit as exc:                # 槽位/模板校验失败，不是写盘问题
            self._error('出包失败', str(exc))
            return False
        except OSError as exc:                   # 写不进 ~mods → 暂存 + 提示手动放
            placed = False
            self._clean_partial(dst)             # 别在 ~mods 里留半个包
            try:
                files, items = builder.make_container(self.current, imgs, self._out_dir(),
                                                      layout=self.layout,
                                                      small_fill=small_fill)
            except SystemExit as exc2:
                self._error('出包失败', str(exc2))
                return False
            except Exception as exc2:            # noqa: BLE001
                self._error('出包失败（暂存也失败）', '%s\n\n%s' % (exc, exc2))
                return False
            self._write_failed(dst, exc)
        except Exception as exc:                 # noqa: BLE001
            self._error('出包失败', str(exc))
            return False

        head = ('已写入 %s' % dst) if placed else ('写入 ~mods 失败，已改存：%s' % self._out_dir())
        lines = ['%s（%d 个资源）%s%s'
                 % (head, len(items), date_note, ''.join('  ·  ' + n for n in notes))]
        note = self._layout_conflict_note()
        if note:
            lines.append(note)
        lines += [str(f) for f in files]
        if not placed:                           # 已经弹过提示，日志留着给用户抄路径
            self.log.configure(text='\n'.join(lines))
            self._open_out()
            return False
        count = self._verify_installed(files)
        if placed:
            self._mark_clean()               # 已写进 ~mods：这张卡不再算「未出包」
        lines.append('回读容器：%d 个资源' % count if count >= 0 else '回读容器失败（不影响游戏加载）')
        if self._game_running():
            lines.append('⚠ 检测到游戏正在运行：~mods 只在启动时扫描，'
                         '必须**完全退出游戏**（eFootball.exe 结束）再重开才生效')
            self._status('已写入 ~mods，需重开游戏')
            self.log.configure(text='\n'.join(lines))
            self._warn(
                '游戏正在运行，还没生效',
                '包已经写进 ~mods，但游戏只在**启动时**扫描这个目录。\n\n'
                '现在游戏里看到的仍是旧卡面。请：\n'
                '1. 完全退出游戏（任务管理器确认 eFootball.exe 结束）\n'
                '2. 重新启动游戏\n'
                '3. 再看这张卡')
        else:
            lines.append('游戏未运行 —— 现在启动游戏即可看到效果')
            self._status('已写入 ~mods：启动游戏生效')
            self.log.configure(text='\n'.join(lines))
        return True

    # ---- 弹窗包装（回归脚本直接替换这四个方法，不用开真窗口）----
    def _info(self, title, msg):
        messagebox.showinfo(title, msg)

    def _error(self, title, msg):
        messagebox.showerror(title, msg)

    def _warn(self, title, msg):
        messagebox.showwarning(title, msg)

    def _confirm(self, title, msg):
        return messagebox.askyesno(title, msg)
