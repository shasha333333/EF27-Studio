# -*- coding: utf-8 -*-
"""ef27 养成版 · 加卡器 v1.5

把存档模板池 managed_cards 里的官方卡模板，作为新卡加入「我的球队」。
v0.5 起界面分两个数据源：原版（fingerprint=catalogue:…，官方目录卡）/
自制（fingerprint=published-record:…，工坊个人球员记录）。
v0.5.1：修 `gameplayer_id.serial`（不然游戏里「该球员尚未签下」升不了级）、认「解约 = 进仓库」
（warehouse 三态）、状态栏改成 球员/仓库/自制池 口径。
v0.6：自制卡预览出人像（直读工坊容器 → cue4parse 兜底），白底人像自动抠图后套卡框。
v0.7：加卡时可改俱乐部（联赛按该俱乐部多数联赛自动带），记录写在外部 club-edits.json，
      「撤销全部改队」= 连卡一起删（备份 + 级联清理）。**改国籍不做**（实测游戏不读实例 payload 的 _nation_id）。
v0.7.1：改俱乐部**只允许原版卡**（自制卡卡面走工坊资源，改归属卡面不跟着变）；管理类按钮挪到右下角。
界面用 grid 布局（表格可伸缩 + 按钮列/预览列固定），不再有按钮被折叠的问题。
v0.7.2：「卡种」列与下拉改用英文短名（POTW/POTM/POTS/POTD/BigTime/ShowTime，**只改显示层**，
      内部值与存档不变）；修卡框配色（按系列名归一）与上色方向（四角/纵向 UV，旧版 R 通道导致上下颠倒）；
      card-type-codes.json 补齐 0/16/64，修掉 2 张显示 UNKNOWN 的普卡。
v1.0.0：界面整层重做（界面代码在 addcard_ui.py：深色主题、表格 + 预览栏、双击/回车加卡、右键菜单、
      快捷键、「更多」收纳；数据/存档/加卡语义仍在本文件）。版本号由 0.7.2 升到 1.0.0，
      对用户可见的功能与 v0.7.2 相同，没有新增写存档的行为。
v1.0.1：只改显示——「加入并改俱乐部…」对话框的「现联赛」列、对话框底部的联赛提示、
      CLI `--edits` 的联赛字段，统一显示成 `联赛名（id）`（如 `English League（113）` / `英超（113）`）；
      两张表都没有的联赛仍显示裸 id。英文名取自网关 ML_COMPETITION_REGISTRY 导出，硬编码在 `LEAGUE_NAMES`；
      中文名在 `league-zh.json`（勾「中文名」时用，改完重启生效）。版本号改成单一来源 `VERSION`，
      CLI 加 `--version`；没有新增/改动任何写存档行为。
v1.1（2026-11-28，预览大改，仍不动写存档逻辑）：
      - 预览两档精度：「高精度模拟」直接 import 换卡面工具的 `preview.compose_layers` + `render.render`
        （真实底纹/卡框/队徽/星级），结果缓存 `art-cache\\<卡号>_full.png`；「低」仍是单张原画 + `cardface`。
      - 「动态背景」勾选（仅高精度）：`anim_preview` 解 f02/f05（无则 f10 流光）为帧，15 fps 播放。
      - 静态底链路与换卡面工具共用：每卡 f01（黑占位跳过）→ agent f04 → 设计级 f04（`design-fallback.json`
        控制）→ 共享/渐变；m01 只给列表小图。
      - 性能：load_rows 3.7 s→1.5 s、动效帧合成 1.7~3.6 s→0.9 s、播放 12.5 ms/帧→0.2 ms。
      - 配置：`work\\ef27-card-render\\cardrender\\skip-static-bg.json`（按卡种开关静态底）、
        `design-fallback.json`（同目录）。
v1.5（2026-11-28，发行版）：卡面渲染解耦 + 打包。
      - 渲染实现搬到 `work\\ef27-card-render\\cardrender\\`（preview/render/face/compose_card/layers/
        anim_preview/usm/cardface + frames + native-layers.json + anim-map.csv + anim-overrides.json +
        native-card-presets.json），加卡器与换卡面工具都从 `import cardrender as cr` 取；
        旧的 `work\\ef27-card-redraw\\*.py`、`work\\ef27-card-tool\\{cardface,compose_card}.py` 只剩别名垫片。
      - 发行包把 `cardrender\\` 整个带进 `app\\cardrender\\`，高精度预览随包可用；
        动态背景还需要 `ffmpeg`（没有就只出静态高精度）。
      - 环境变量：`EF27_CUE_TOOL`、`EF27_CARD_ORIG/EMBLEMS/ANIM/INDEX/PRESETS/ART_CACHE`、`EF27_FFMPEG`、`EF27_ADD_CARD_KEY`。

v1.5.1（2026-11-28，只改发行包布局，不动代码逻辑）：
      - 发行包根目录只留 打开加卡器.cmd / 诊断.cmd / 使用说明.txt，其余（程序、json、
        cue4parse.exe、workshop_art.py、cardrender/、ffmpeg/、cache/、backups/、logs/）全收进 app/；
        运行时产物也跟着落在 app/，根目录永远干净。
      - 包里 ROOT 改成「从脚本位置往上找 data/gateway/my-team.sqlite3」（打包时打补丁），
        app/ 多一层也能认出游戏根目录；开发目录的 ROOT 仍是 `HERE.parent.parent`。

v1.6（2026-11-28，渲染修复 + 性能）：
      - **静态底修复**：`compose_layers` 里「本期（agent）级 f01/m01」以前被 `_allow_design_fallback()`
        连带挡住（那张表只列 0500），POTM/POTS/Featured/Highlight 等没有每卡 f01 的卡整张退成深色。
        已拆成 `_shared_bg()`（本期自己的，**不看 gate**）＋ `_design_bg()`（借设计级 `_0_f01/m01`，
        受 gate，命中后叠设计花纹）。缓存样本深色 134/336 → 108/340。
      - **性能**：`fetch_orig` 对「容器里根本没有这张卡的层」也落负缓存（`orig-cache\\_empty.json`），
        以前每次预览都重扫 cue4parse（实测 3.4 s，Legendary 那批新卡就是）；
        `game_running(cached=True)` 复用 3 秒（0.34 s → 0.000 s，预览专用，写存档前仍走实时）。
      - 两个手填配置 `skip-static-bg.json` / `design-fallback.json` 就在 `cardrender\\`（与渲染器同目录）。

v1.7（2026-11-29，预览正确性 + 性能；**加卡/存档逻辑未动**）：
      - **预览合并导出**：`preview.fetch_bundle()` 一个 cue4parse 进程导「卡级 + 本期 agent 级 + 设计级」三层，
        需要借期次底的卡 8.8 s → 3.9 s，成品 PNG 逐字节一致；换卡插队（杀掉旧导出、代次令牌），0.8 s 内响应。
      - **卡框颜色**：POTW 按期次表 `cardrender\\potw-agent-colors.json`；POTM 新增
        `cardrender\\potm-agent-colors.json`（43/94 期，其余仍用官方默认行）；Highlight / ShowTime 改青紫渐变。
      - **增能图标**：按原生 category 取 `booster_1..5`（蓝/绿/橙/紫/黄），空槽 `136` 画灰色 `booster_empty`。
      - **Trending 名字抬 -32** 的判据改成「agent ≥ 340 或带增能」（不再按 POTM/POTW 子类特判）。
      - **设计码列**按 `(style, agent)` 数值排序（修掉「4 排到 398 后面」）。
      - `CACHE_VER` p5 → **p8**：以上渲染改动会让旧的高精度缓存自动失效（标题带 `v1.7 · p8`）。

v1.8（2026-11-29，动效解析路径更新；**加卡/存档逻辑未动**）：
      - **换算表补更新包**：`cardrender\anim-map.csv` = 基础包 `dt200` ∪ 更新包 `dt870`（9,862 → **9,900 行**）。
        新期次（ShowTime 555/524、0500 318…）以前查不到映射会回落成 period 0 的片子，现在对了
        （例：van Dijk 555 的主体动效 = `0601_493_f02_v`）。
      - **`native-layers.json` 重建**：38,191 → **39,379** 张卡（+1,188，来自更新包），索引缺卡不再误报。
      - **动效语义定案**：**f02 = 主体动效、f05 = 辅助动效、f10 = 卡面流光**；预览默认看 f02，
        f10 不再当背景（「动态背景」预览因此有 33 张 Epic 从 f05 换成 f02、6 张 Highlight 不再拿 f10 当底）。
      - 索引里的 ManaTexture 层名（`0601_b08_v` 这类）先按换算表翻成**真影片名**再播；读不出来的不进列表。
      - `CACHE_VER` 不动（仍是 **p8**）：这些只影响动效层，静态高精度成品图逐字节不变，没必要让缓存全废。

v0.4 payload 规则（模板优先，参考集补缺）：
- 模板池是养成版富化过的 1 级卡定义：带能力数组、技能、等级上限
  （level_info.level_limit，1 级卡被运行时补到 40）、俱乐部/国籍/增能槽。
- 参考集 verified-card-update.json.gz 只在模板缺字段时补（例如 sell_gp）。
- 旧版直接搬参考集 payload，参考集 level_limit 常为 1 → 进游戏等级 1/1、无成长。
- 补写原生字段：name/name_en/player_name（名字表）、
  _careerplan_base_parameters（1 级无加点 = parameters 副本）。
禁止克隆其它已拥有卡（会造成数据错配）。
"""
import gzip
import difflib
import hashlib
import json
import os
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT_LEVELS = 6          # 往上最多找 6 层（含自己共 7 个位置）：工具放多深都能认出游戏根目录


def _looks_like_root(p):
    """这个目录是不是养成版根目录：以存档为唯一判据。"""
    try:
        return (Path(p) / "data" / "gateway" / "my-team.sqlite3").is_file()
    except OSError:
        return False


def _find_root(start, levels=ROOT_LEVELS):
    """从脚本位置往上找 data\\gateway\\my-team.sqlite3，最多 levels 层；找不到返回 None。"""
    p = Path(start)
    for _ in range(levels + 1):
        if _looks_like_root(p):
            return p
        if p.parent == p:
            break
        p = p.parent
    return None


def _ask_root():
    """6 层内找不到存档时弹窗让用户选游戏根目录；选了就记进 root-path.txt。取消返回 None。"""
    try:
        import tkinter
        from tkinter import filedialog, messagebox
    except Exception:                     # noqa: BLE001  没 tkinter 就跳过
        return None
    win = None
    try:
        win = tkinter.Tk()
        win.withdraw()
        win.attributes("-topmost", True)
        messagebox.showinfo(
            "加卡器需要养成版目录",
            "附近 6 层内没找到存档 data\\gateway\\my-team.sqlite3。\n"
            "请选择养成版根目录（里面应有 data 和 python 两个文件夹）。")
        for _ in range(3):
            d = filedialog.askdirectory(title="选择养成版根目录（含 data\\gateway 与 python）")
            if not d:
                return None
            if _looks_like_root(d):
                return Path(d)
            messagebox.showwarning("加卡器", "这个目录里没有 data\\gateway\\my-team.sqlite3，请再选一次。")
    except Exception:                     # noqa: BLE001
        return None
    finally:
        try:
            if win is not None:
                win.destroy()
        except Exception:                 # noqa: BLE001
            pass
    return None


def _pick_root():
    """游戏根目录：环境变量 → root-path.txt → 6 层内自动找 → 弹窗让用户选 → 兜底 HERE.parent.parent。

    `root-path.txt` 放在脚本旁边（发行包里是 `app\\root-path.txt`），启动器选目录后也会写这份。
    """
    env = os.environ.get("EF27_ADD_CARD_ROOT")
    if env:
        p = Path(env.strip().strip('"'))
        if _looks_like_root(p):
            return p
    hint = HERE / "root-path.txt"
    try:
        raw = hint.read_text(encoding="utf-8", errors="ignore").strip()
    except OSError:
        raw = ""
    if raw:
        p = Path(raw.strip().strip('"'))
        if _looks_like_root(p):
            return p
    found = _find_root(HERE)
    if found:
        return found
    # 只在真正要用的时候弹窗：`--version`/`--help` 这类不该被窗口挡住
    quiet = any(a in ("--version", "-V", "--help", "-h") for a in sys.argv[1:])
    if not quiet:
        picked = _ask_root()
        if picked is not None:
            try:
                hint.write_text(str(picked), encoding="utf-8")
            except OSError:
                pass
            return picked
    raise RuntimeError("找不到游戏根目录：设置 EF27_ADD_CARD_ROOT，或在加卡器目录的 root-path.txt 写入游戏根")


ROOT = _pick_root()
STUDIO = HERE.parents[2]                # EF27-Studio（开发树）；发行包里 app 的上一级
os.environ.setdefault("EF27_GAME_ROOT", str(ROOT))
DB = Path(os.environ.get("EF27_ADD_CARD_DB") or (ROOT / "data" / "gateway" / "my-team.sqlite3"))
PREVIEWS = ROOT / "data" / "gateway" / "growth-card-previews.json"
PRESETS = ROOT / "studio" / "resources" / "native-card-presets.json"
CATALOG = ROOT / "studio" / "resources" / "catalog.json"
BACKUPS = HERE / "backups"
LOG = HERE / "logs" / "app.log"
KEEP_BACKUPS = 10

# 版本号唯一来源：界面标题、CLI `--version`、更新说明都跟着它走。
VERSION = "1.18"
VERSION_DATE = "2026-12-16"
CUE_KEY = ""                 # 发行包打包时由 打包.py 替换；开发环境为空

# 渐进加载开关与批量：False = 只插入首批（便于排查卡顿）
AUTO_LOAD = True
FIRST_BATCH = 200
CHUNK = 1000

DESIGN_FAMILY = {"0000": "Standard", "0100": "Legendary", "0101": "Legendary",
                 "0200": "BigTime", "0300": "Trending", "0301": "Trending",
                 "0302": "Trending", "0303": "Trending", "0400": "Featured",
                 "0401": "Featured", "0500": "Epic", "0501": "BigTime",
                 "0600": "Highlight", "0601": "Highlight"}
# ShowTime 不是独立设计族，而是 0601 里的一部分（见 showtime-designs.json / 预设标题含 "Show Time"）；
# 其余 0601 仍是 Highlight，不能把整族覆盖成 ShowTime

PROGRESSION = ROOT / "studio" / "resources" / "native-progression.json"
TEAM_NAMES = ROOT / "runtime" / "root" / "outputs" / "reference" / "ziru-data" / "team_names.json"
MATCH_TEAMS = ROOT / "runtime" / "root" / "outputs" / "reference" / "ziru-data" / "match_teams.json"
TEAM_ZH = ROOT / "studio" / "pc-resources" / "real-team-names.json"
EXTRA_ZH = HERE / "club-zh-extra.json"   # 补充中文译名（id -> 中文），加队直接改这个文件
EMPTY_LABEL = "N/A"                      # 无俱乐部/无国家队/国家队未知 统一显示

# 中文队名表只有 372 支，缺的常用队用别名兜底（关键词匹配英文名）
CLUB_ALIASES = {
    "巴萨": ("fc barcelona",), "巴塞": ("fc barcelona",), "巴塞罗那": ("fc barcelona",),
    "barca": ("fc barcelona",),
    "曼联": ("manchester united",), "曼彻斯特联": ("manchester united",),
    "manutd": ("manchester united",),
    "阿森纳": ("arsenal fc",), "枪手": ("arsenal fc",),
    "巴黎": ("paris saint-germain",), "巴黎圣日耳曼": ("paris saint-germain",),
    "psg": ("paris saint-germain",),
    "国米": ("internazionale",), "国际米兰": ("internazionale",),
    "ac米兰": ("ac milan",), "多特": ("borussia dortmund",), "多特蒙德": ("borussia dortmund",),
    "阿贾克斯": ("ajax",), "本菲卡": ("sl benfica",), "波尔图": ("fc porto",),
    "曼城": ("manchester b",), "mancity": ("manchester b",),
    "曼彻斯特城": ("manchester b",), "曼彻斯特": ("manchester",),
    "皇马": ("madrid chamartin",), "realmadrid": ("madrid chamartin",),
    "马竞": ("madrid rosas",), "atletico": ("madrid rosas",),
    "拜仁": ("münchen", "munchen"), "bayern": ("münchen", "munchen"),
    "尤文": ("piemonte",), "juve": ("piemonte",),
    "热刺": ("tottenham",), "spurs": ("tottenham",),
}

# 国家队中文名（原生队名只有英文；覆盖 Top 赛区常见队，其余显示英文）
NATION_ZH = {
    1: "爱尔兰", 2: "北爱尔兰", 3: "苏格兰", 4: "威尔士", 5: "英格兰", 6: "葡萄牙",
    7: "西班牙", 8: "法国", 9: "比利时", 10: "荷兰", 11: "瑞士", 12: "意大利",
    13: "捷克", 14: "德国", 15: "丹麦", 16: "挪威", 17: "瑞典", 18: "芬兰",
    19: "波兰", 21: "奥地利", 22: "匈牙利", 23: "斯洛文尼亚", 24: "克罗地亚",
    26: "罗马尼亚", 27: "保加利亚", 28: "希腊", 29: "土耳其", 30: "乌克兰",
    32: "摩洛哥", 33: "突尼斯", 34: "埃及", 35: "尼日利亚", 36: "喀麦隆",
    37: "南非", 38: "塞内加尔", 39: "美国", 40: "墨西哥", 42: "哥斯达黎加",
    43: "洪都拉斯", 44: "哥伦比亚", 45: "巴西", 46: "秘鲁", 47: "智利",
    48: "巴拉圭", 49: "乌拉圭", 50: "阿根廷", 51: "厄瓜多尔", 52: "日本",
    53: "韩国", 54: "中国", 56: "沙特阿拉伯", 57: "澳大利亚", 1031: "泰国",
    1058: "加纳", 1551: "黑山", 5752: "马来西亚",
}
WRITE_LEVEL_CURVE = False       # 原生实例普遍不存曲线（游戏内置经验表），默认不写
XP_TO_NEXT_LEVEL_1 = 188        # 原生 1 级升 2 级经验（progression costs[2]）
CURVE_FALLBACK = [0, 0, 188, 275, 367, 464, 566, 674, 787, 906, 1031, 1163, 1301, 1446,
                  1598, 1758, 1926, 2101, 2285, 2478, 2680, 2891, 3112, 3343, 3585, 3837,
                  4102, 4378, 4666, 4967, 5282, 5610, 5953, 6310, 6683, 7073]


def log(msg):
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as fh:
            fh.write("[%s] %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))
    except OSError:
        pass


_GR_TTL = 3.0
_gr_cache = {"t": 0.0, "val": []}


def game_running(cached=False):
    """只认 eFootball.exe 或网关端口 8086（工具自身是 pythonw，不能按进程名判断）。

    `cached=True` 时结果复用 3 秒：实测 `tasklist` + 端口探测要 0.34 s，而冷预览每张卡都要问
    一次（决定要不要临时改 `~mods`），连续点选会白等（2026-11-28）。
    **写存档前的判断不要用 cached**，那里要的是当下状态。
    """
    if cached and time.time() - _gr_cache["t"] < _GR_TTL:
        return list(_gr_cache["val"])
    reasons = []
    try:
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq eFootball.exe", "/FO", "CSV", "/NH"],
                             capture_output=True, text=True, encoding="gbk", errors="ignore",
                             creationflags=flags)
        if "efootball.exe" in (out.stdout or "").lower():
            reasons.append("eFootball.exe")
    except Exception:
        pass
    try:
        sk = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sk.settimeout(0.3)
        try:
            if sk.connect_ex(("127.0.0.1", 8086)) == 0:
                reasons.append("网关(8086)")
        finally:
            sk.close()
    except Exception:
        pass
    _gr_cache.update(t=time.time(), val=list(reasons))
    return reasons


def connect(readonly=False):
    if readonly:
        return sqlite3.connect("file:%s?mode=ro" % str(DB).replace(chr(92), "/"), uri=True)
    return sqlite3.connect(str(DB), timeout=10)


def design_of(cid):
    try:
        n = int(cid)
    except (TypeError, ValueError):
        return "", 0, ""
    high = (n >> 40) & 0xFF
    style = "0%d0%d" % ((high >> 4) & 0xF, high & 0xF)
    agent = (n >> 28) & 0xFFF
    return style, agent, DESIGN_FAMILY.get(style, "")


def design_sort_key(code):
    """`"0501 / 257"` → `(501, 257)`：设计码按**数值**比较。

    直接 `str()` 排序会逐个字符比，`"0501 / 4"` 会排在 `"0501 / 398"` 后面
    （第 8 位 '4' > '3'），看起来像「4 比 398 大」。解析失败返回 `(-1, -1)` 排最前。
    """
    try:
        style, _, agent = str(code or "").partition("/")
        return (int(style.strip() or 0), int(agent.strip() or 0))
    except ValueError:
        return (-1, -1)


_presets = None


SHOWTIME_FILE = HERE / "showtime-designs.json"
TYPE_CODES_FILE = HERE / "card-type-codes.json"
_type_codes = None


def card_type_names():
    """Player ID 的 card_type_code -> 卡种名。
    code = (player_id >> 40) & 0xFF，这是 ID 里真正的卡种编码（ShowTime=97、Highlight=96 等）。"""
    global _type_codes
    if _type_codes is not None:
        return _type_codes
    table = {}
    try:
        data = json.load(open(TYPE_CODES_FILE, encoding="utf-8"))
        table = {str(k): str(v) for k, v in (data.get("codes") or {}).items() if v}
    except (OSError, ValueError, AttributeError):
        pass
    _type_codes = table
    return table


# 卡种在界面上的英文短名（2026-11-27 用户要求：只改显示层，只留后半段）。
# 存档、配色、筛选、排序的内部值仍是 card-type-codes.json 里的完整名——
# cardface.family() 靠 "Trending-POTW" 的 "-" 前缀取色，改数据值会让 4,513 张卡退回灰底。
TYPE_LABEL = {
    "Standard": "Standard",
    "Legendary": "Legendary",
    "Trending-POTW": "POTW",
    "Trending-POTM": "POTM",
    "Trending-POTS": "POTS",
    "Trending-POTD": "POTD",
    "Featured": "Featured",
    "Epic": "Epic",
    "Epic-BigTime": "BigTime",
    "Highlight": "Highlight",
    "Highlight-ShowTime": "ShowTime",
}
TYPE_FULL = {v: k for k, v in TYPE_LABEL.items()}
TYPE_ORDER = list(TYPE_LABEL.values())


def type_label(card_type):
    """卡种的显示短名；未知卡种原样返回（不猜）。"""
    t = (card_type or "").strip()
    return TYPE_LABEL.get(t, t)


def card_type_by_id(card_id):
    try:
        return card_type_names().get(str((int(card_id) >> 40) & 0xFF)) or ""
    except (TypeError, ValueError):
        return ""


_showtime = None


def showtime_designs():
    """ShowTime 卡的设计码集合：预设标题/标签里含 "Show Time" 的设计，
    加上 showtime-designs.json 里手工补充的（设计码或具体卡号）。"""
    global _showtime
    if _showtime is not None:
        return _showtime
    import re
    designs = set()
    for code, row in presets().items():
        text = " ".join([str(row.get("title") or "")] + [str(x) for x in (row.get("labels") or [])])
        if re.search(r"show\s*time", text, re.I):
            designs.add(code)
    try:
        data = json.load(open(SHOWTIME_FILE, encoding="utf-8"))
        designs |= {str(x) for x in (data.get("designs") or [])}
    except (OSError, ValueError, AttributeError):
        pass
    _showtime = designs
    return designs


_showtime_cards = None


def showtime_cards():
    """ShowTime 手工指定的卡号集合（小 json）。**必须缓存**：load_rows 每行都会问一次，
    不缓存就是 15k 次读文件（实测占 load_rows 一半时间）。"""
    global _showtime_cards
    if _showtime_cards is None:
        try:
            data = json.load(open(SHOWTIME_FILE, encoding="utf-8"))
            _showtime_cards = {str(x) for x in (data.get("cards") or [])}
        except (OSError, ValueError, AttributeError):
            _showtime_cards = set()
    return _showtime_cards


_positions = None


def positions():
    """位置代号表（catalog.json 的 POSITIONS，parameters[0] 就是它的下标）。"""
    global _positions
    if _positions is None:
        try:
            data = [str(x) for x in (json.load(open(CATALOG, encoding="utf-8")).get("POSITIONS") or [])]
        except (OSError, ValueError, AttributeError):
            data = []
        _positions = data or ["GK", "CB", "LB", "RB", "DMF", "CMF", "LMF", "RMF",
                              "AMF", "LWF", "RWF", "SS", "CF"]
    return _positions


def presets():
    global _presets
    if _presets is not None:
        return _presets
    table = {}
    try:
        for row in json.load(open(PRESETS, encoding="utf-8")).get("rows") or []:
            code = row.get("design_code")
            if code:
                table.setdefault(code, row)
    except (OSError, ValueError):
        pass
    _presets = table
    return table


_names = None


def _editor_names():
    path = ROOT / "runtime" / "root" / "outputs" / "reference" / "player_editor_names.json.gz"
    out = {}
    try:
        for k, v in json.load(gzip.open(path, "rt", encoding="utf-8")).items():
            if isinstance(v, list):
                # 名字表是别名列表，编辑器界面用最后一项
                name = next((a for a in reversed(v) if a), "")
            else:
                name = v or ""
            out[str(k)] = name
    except (OSError, ValueError):
        pass
    return out


def _preview_info():
    out = {}
    try:
        cards = json.load(open(PREVIEWS, encoding="utf-8")).get("cards") or {}
        for cid, item in cards.items():
            src = item.get("source")
            try:
                src = json.loads(src) if isinstance(src, str) else src
            except ValueError:
                continue
            card = src[0] if isinstance(src, list) and src else (src if isinstance(src, dict) else {})
            ident = card.get("identity") or {}
            out[str(cid)] = {"position": ident.get("position") or ""}
    except (OSError, ValueError):
        pass
    return out


_reference = None


def reference_payloads():
    """verified-card-update.json.gz：card_id -> 官方 payload（明文参考数据集）。"""
    global _reference
    if _reference is not None:
        return _reference
    out = {}
    path = ROOT / "runtime" / "root" / "outputs" / "reference" / "verified-card-update.json.gz"
    try:
        data = json.load(gzip.open(path, "rt", encoding="utf-8"))
        for rec in data.get("cards") or []:
            payload = rec.get("payload") or {}
            gid = payload.get("gameplayer_id") or {}
            cid = gid.get("id") if isinstance(gid, dict) else gid
            if cid:
                out[int(cid)] = payload
    except (OSError, ValueError):
        pass
    _reference = out
    return out


def card_names():
    global _names
    if _names is not None:
        return _names
    _names = {"editor": _editor_names(), "preview": _preview_info(), "refs": reference_payloads()}
    return _names


STAR_BY_TYPE = {"Standard": 3, "Featured": 4, "Trending": 4, "Highlight": 4,
                "Legendary": 5, "Epic": 5, "BigTime": 5, "ShowTime": 5,
                # 游戏内显示名（card-type-codes.json 覆盖后的值）
                "Epic-BigTime": 5, "Highlight-ShowTime": 5}


def stars_for(card_type, rarity):
    """星级：优先按卡种推定（default_rarity 不是游戏星数——新增卡无星已证实），
    default_rarity 仅作参考。"""
    return STAR_BY_TYPE.get(card_type or "", int(rarity) if isinstance(rarity, int) and 1 <= rarity <= 5 else 0)


def _all_ints(seq, length=None):
    return (isinstance(seq, list) and (length is None or len(seq) == length)
            and all(type(v) is int for v in seq))


def level_limit_of(tpl_info, ref_info):
    """等级上限：以模板（养成版富化值）为准，模板缺失才回退参考集。
    绝不改写——上限是卡自己的属性，1 级上限的卡就保持 1。
    返回 (上限, 是否回退用了参考集)。"""
    tpl = (tpl_info or {}).get("level_limit")
    ref = (ref_info or {}).get("level_limit")
    if isinstance(tpl, int) and tpl >= 1:
        return tpl, False
    if isinstance(ref, int) and ref >= 1:
        return ref, True
    return 1, False


def fresh_level_info(limit):
    """1 级新卡等级信息：经验清零，升级经验取原生 1 级值。"""
    return {"customize_point": 0, "exp_current_level": 0,
            "exp_to_next_level": XP_TO_NEXT_LEVEL_1 if limit > 1 else 0,
            "exp_total": 0, "level": 1, "level_limit": limit}


_curve = None


def native_costs():
    global _curve
    if _curve is None:
        costs = []
        try:
            costs = [int(c) for c in (json.load(open(PROGRESSION, encoding="utf-8")).get("costs") or [])]
        except (OSError, ValueError, TypeError):
            costs = []
        _curve = costs if len(costs) >= 3 else list(CURVE_FALLBACK)
    return _curve


def level_curve(limit):
    """原生经验表截到 limit+1；超出原生表的部分按 5% 递增外推（与编辑器一致）。"""
    costs = list(native_costs())[:limit + 1]
    while len(costs) < limit + 1:
        costs.append(costs[-1] + max(1, (costs[-1] - costs[-2]) * 105 // 100))
    return costs


def careerplan_cost(count):
    """训练点数花费：n + max(0,n-4) + max(0,n-8) + ...（每 4 档加价）。"""
    n = int(count or 0)
    total = 0
    while n > 0:
        total += n
        n -= 4
    return total


def _max_level_plan(cid, payload, previews):
    """从成长预览的 maximum 取满级加点与能力；校验预算和基准后返回方案或原因。"""
    info = payload.get("level_info") or {}
    limit = info.get("level_limit")
    if type(limit) is not int or limit <= 1:
        return None, "等级上限为 1"
    card = previews.get(str(cid)) if isinstance(previews, dict) else None
    mx = card.get("maximum") if isinstance(card, dict) else None
    if not isinstance(mx, dict):
        return None, "没有预览满级数据"
    if type(mx.get("level")) is not int or mx.get("level") != limit:
        return None, "预览满级等级与上限不一致"
    training = mx.get("training")
    params = mx.get("parameters")
    if not isinstance(training, dict) or not _all_ints(params, 147):
        return None, "预览缺少满级加点或能力"
    counts = {}
    for g, n in training.items():
        if type(n) is not int or n < 0 or n > 40:
            return None, "预览加点数值异常"
        if n:
            counts[g] = n
    if sum(careerplan_cost(n) for n in counts.values()) != 2 * (limit - 1):
        return None, "预览加点与等级预算不一致"
    base = payload.get("_careerplan_base_parameters")
    if not _all_ints(base, 147):
        if type(info.get("level")) is not int or info.get("level") != 1:
            return None, "缺少成长基准"
        base = list(payload.get("parameters") or [])
        if not _all_ints(base, 147):
            return None, "缺少能力数组"
    try:
        doc = json.loads(card.get("source") or "[]")
    except (ValueError, TypeError):
        doc = None
    if isinstance(doc, list) and doc and isinstance(doc[0], dict):
        ba = doc[0].get("base_abilities")
        if isinstance(ba, dict):
            for k, v in ba.items():
                i = int(k)
                if i < 147 and base[i] != v:
                    return None, "预览基准与当前能力不一致"
    ability_indices = set()
    if isinstance(doc, list) and len(doc) > 1 and isinstance(doc[1], list):
        for g in doc[1]:
            if isinstance(g, dict) and isinstance(g.get("indices"), list):
                ability_indices.update(i for i in g["indices"]
                                       if type(i) is int and 0 <= i < 147)
    if not ability_indices or not _all_ints(payload.get("parameters"), 147):
        return None, "预览缺少训练分组或能力数组"
    return {"counts": counts, "parameters": params, "base": base,
            "abilities": ability_indices}, None


def max_level_players(ids=None, all_players=False):
    """把目标球员写到满级并自动分配训练点；ids=None 时默认只处理加卡器新增的卡。"""
    if game_running():
        raise RuntimeError("游戏或网关仍在运行，请完全退出")
    wanted = {int(x) for x in ids} if ids else None
    with connect(readonly=True) as con:
        rows = con.execute("select id, serial, source, json from gameplayers order by serial").fetchall()
        cps = {}
        for cid, serial, category, points in con.execute(
                "select id, serial, category, points from careerplan"):
            cps.setdefault((int(cid), int(serial)), {})[category] = int(points or 0)
    try:
        previews = json.load(open(PREVIEWS, encoding="utf-8")).get("cards") or {}
    except (OSError, ValueError):
        previews = {}
    changes, skipped = [], []
    for cid, serial, source, js in rows:
        cid, serial = int(cid), int(serial)
        if wanted is not None:
            if cid not in wanted:
                continue
        elif not all_players and source != "addcard-tool":
            continue
        try:
            payload = json.loads(js or "{}")
        except ValueError:
            skipped.append((cid, "payload 无效"))
            continue
        info = payload.get("level_info") or {}
        limit = info.get("level_limit")
        if type(limit) is not int or limit <= 1:
            skipped.append((cid, "等级上限为 1"))
            continue
        spent = sum(cps.get((cid, serial), {}).values())
        if (type(info.get("level")) is int and info["level"] >= limit
                and type(info.get("customize_point")) is int and info["customize_point"] == 0
                and spent == 2 * (limit - 1)):
            skipped.append((cid, "已经满级"))
            continue
        plan, reason = _max_level_plan(cid, payload, previews)
        if plan is None:
            skipped.append((cid, reason))
            continue
        curve = level_curve(limit)
        info = dict(info)
        info.update(level=limit, level_limit=limit, exp_current_level=0,
                    exp_to_next_level=0, exp_total=sum(curve[:limit + 1]), customize_point=0)
        payload["level_info"] = info
        payload["_careerplan_base_parameters"] = list(plan["base"])
        params = list(payload["parameters"])
        for i in plan["abilities"]:
            params[i] = plan["parameters"][i]
        payload["parameters"] = params
        payload["_level_training_curve"] = curve
        changes.append((cid, serial, payload, plan["counts"]))
    if not changes:
        return {"changed": [], "skipped": skipped, "backup": None}
    bk = backup()
    con = connect()
    try:
        at = time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime())
        for cid, serial, payload, counts in changes:
            con.execute("delete from careerplan where id=? and serial=?", (cid, serial))
            for g, n in counts.items():
                con.execute("insert into careerplan(id,serial,category,points,at) values(?,?,?,?,?)",
                            (cid, serial, g, careerplan_cost(n), at))
            con.execute("update gameplayers set json=? where id=? and serial=?",
                        (json.dumps(payload, ensure_ascii=False, separators=(",", ":")), cid, serial))
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()
    return {"changed": [(cid, serial) for cid, serial, _, _ in changes],
            "skipped": skipped, "backup": bk}


_base_names = None


def base_name_index():
    """base 号（低 28 位）→ 名字：**只从模板池 payload 里已有的名字**建表，用来给「新签版权」那批卡兜底。

    2026-11-29 加：50 张左右的卡（Epic 的 `0500/315·316·318·319` 等）payload 里没有
    `player_name`/`name`，名字表 `player_editor_names.json.gz` 也还没收录它们（新签版权的卡），
    于是列表显示「（未知球员）」。但同一个 base 号（=同一个球员）的**别的卡**往往有名字，
    例：`88046292831669` 的 base 134581 → `Luís Figo`、base 43076 → `Raphaël Varane`。
    这里据此建索引；只在名字表两条路都没命中时才会被用到（懒加载，第一次用到才扫库）。
    """
    global _base_names
    if _base_names is not None:
        return _base_names
    ed = card_names()["editor"]
    out = {}
    try:
        with connect(readonly=True) as con:
            for cid, pay in con.execute("select card_id, payload from managed_cards"):
                try:
                    key = str(int(cid))
                    base = str(int(cid) & 0xFFFFFFF)
                except (TypeError, ValueError):
                    continue
                if base in out:
                    continue
                # 名字表（14 位 / 低 28 位）优先，其次 payload 自带的名字
                name = ed.get(key) or ed.get(base) or ""
                if not name:
                    try:
                        p = json.loads(pay or "{}")
                    except ValueError:
                        p = {}
                    name = p.get("player_name") or p.get("name") or ""
                if name:
                    out[base] = name
    except sqlite3.DatabaseError:
        out = {}
    _base_names = out
    return out


def name_for_card(cid):
    """名字表：先按 14 位卡号查，再按低 28 位基础号查；都查不到时借同 base 号别的卡的名字
    （新签版权那批卡只能靠这条，见 `base_name_index()`）。"""
    ed = card_names()["editor"]
    try:
        cid = int(cid)
    except (TypeError, ValueError):
        return ""
    for key in (str(cid), str(cid & 0xFFFFFFF)):
        name = ed.get(key)
        if name:
            return name
    return base_name_index().get(str(cid & 0xFFFFFFF)) or ""


def card_name_of(cid, payload=None):
    p = payload or {}
    name = p.get("player_name") or p.get("name") or ""
    return name or name_for_card(cid)


_clubs = None


def _norm_text(s):
    return "".join(ch for ch in (s or "").lower() if ch.isalnum())


def _is_subsequence(needle, hay):
    it = iter(hay)
    return all(ch in it for ch in needle)


def _fuzzy_weak(needle, text):
    """没命中子串时的弱匹配，避免短词乱配：缩写按子序列（长度够大且够紧凑），
    拼写错误按相似度（长度相近 + ≥0.75）。"""
    n, t = len(needle), len(text)
    if n >= 4 and n * 2 >= t and _is_subsequence(needle, text):
        return True
    if n >= 5 and abs(t - n) <= 4:
        return difflib.SequenceMatcher(None, needle, text).ratio() >= 0.75
    return False


def club_registry():
    """球队 id -> {label_en, label_zh, norm}。
    英文名用原生 Team.bin / 中文映射表的 name_en；中文名缺失时回退英文（不编造）。
    norm 是模糊搜索用的全部名字（中文/英文/原生名/别名）。"""
    global _clubs
    if _clubs is not None:
        return _clubs
    en = {}
    try:
        teams = json.load(open(MATCH_TEAMS, encoding="utf-8")).get("teams") or {}
        for tid, item in teams.items():
            name = (item or {}).get("team_name") or ""
            if name:
                en[str(tid)] = name
    except (OSError, ValueError, AttributeError):
        pass
    try:
        for tid, item in json.load(open(TEAM_NAMES, encoding="utf-8")).items():
            name = item.get("name") if isinstance(item, dict) else ""
            if name:
                en[str(tid)] = name
    except (OSError, ValueError, AttributeError):
        pass
    zh = {}
    try:
        for tid, item in (json.load(open(TEAM_ZH, encoding="utf-8")).get("teams") or {}).items():
            if isinstance(item, dict):
                zh[str(tid)] = (item.get("name") or "", item.get("name_en") or "")
    except (OSError, ValueError, AttributeError):
        pass
    try:
        extra = json.load(open(EXTRA_ZH, encoding="utf-8")).get("clubs") or {}
        for tid, name in extra.items():
            if name:
                zh[str(tid)] = (name, zh.get(str(tid), ("", ""))[1])
    except (OSError, ValueError, AttributeError):
        pass
    reg = {"0": {"label_en": EMPTY_LABEL, "label_zh": EMPTY_LABEL,
                 "norm": ["无俱乐部", "noclub", "none"]}}
    for tid in set(en) | set(zh):
        name_zh, en_clean = zh.get(tid, ("", ""))
        native = en.get(tid) or ""
        label_en = en_clean or native or ("Team %s" % tid)
        label_zh = name_zh or label_en
        terms = {t for t in (name_zh, en_clean, native) if t}
        low = " ".join(terms).lower()
        for alias, words in CLUB_ALIASES.items():
            if any(w in low for w in words):
                terms.add(alias)
        reg[tid] = {"label_en": label_en, "label_zh": label_zh,
                    "norm": sorted({_norm_text(t) for t in terms if _norm_text(t)})}
    _clubs = reg
    return reg


def team_label(kind, key, zh_mode):
    """按当前语言模式取显示名。club / nation。"""
    key = str(key)
    reg = club_registry() if kind == "club" else nation_registry()
    info = reg.get(key)
    if info:
        return info["label_zh"] if zh_mode else info["label_en"]
    return (("球队 %s" if kind == "club" else "国家队 %s") if zh_mode else "Team %s") % key


def is_empty_choice(text):
    """下拉里选的是「N/A」占位（大小写、多余空格都容忍）。"""
    t = (text or "").strip()
    return t.upper() in ("N/A", "NA", EMPTY_LABEL.upper())


def match_clubs(text):
    """返回命中的俱乐部 key 集合；空输入返回 None（不过滤）。
    名字术语中英文都参与匹配，所以中文名/英文名/别名都能搜。"""
    if is_empty_choice(text):
        return {"0"}
    return match_registry(club_registry(), text)


_nations = None


def nation_registry():
    """国家队 id -> {label_en, label_zh, norm}：中文名来自 NATION_ZH，缺失回退英文。"""
    global _nations
    if _nations is not None:
        return _nations
    clubs = club_registry()
    reg = {"0": {"label_en": EMPTY_LABEL, "label_zh": EMPTY_LABEL,
                 "norm": ["无国家队", "nonation", "none"]},
           "-1": {"label_en": EMPTY_LABEL, "label_zh": EMPTY_LABEL,
                  "norm": ["未知国家队", "unknown", "none"]}}
    for tid in set(NATION_ZH) | {k for k in clubs if k != "0"}:
        key = str(tid)
        en = (clubs.get(key) or {}).get("label_en") or ""
        zh = (NATION_ZH.get(int(tid)) if key.isdigit() else None) or \
             (clubs.get(key) or {}).get("label_zh")
        if zh == en:
            zh = ""   # 俱乐部名回退英文时，国家队也按英文处理（不重复占用中文名）
        reg[key] = {"label_en": en or ("Team %s" % key),
                    "label_zh": zh or en or ("球队 %s" % key),
                    "norm": sorted({_norm_text(t) for t in (zh, en) if t})}
    _nations = reg
    return reg


SETTINGS = HERE / "settings.json"


def load_settings():
    try:
        data = json.load(open(SETTINGS, encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_settings(data):
    try:
        SETTINGS.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError:
        pass


def _sorted_labels(labels):
    """下拉列表排序：中文名排前面（按码位），英文名随后。"""
    def key(s):
        return (0 if any("\u4e00" <= ch <= "\u9fff" for ch in s) else 1, s)
    return sorted(labels, key=key)


def match_nations(text):
    if is_empty_choice(text):
        return {"0", "-1"}
    return match_registry(nation_registry(), text)


def match_registry(reg, text):
    """返回命中的 key 集合（与显示语言无关，中英文术语都会参与匹配）。"""
    needle = _norm_text(text)
    if not needle:
        return None
    subs, weak = set(), set()
    for key, info in reg.items():
        hit_weak = False
        for term in info["norm"]:
            if needle in term:
                subs.add(key)
                break
            if not hit_weak and _fuzzy_weak(needle, term):
                hit_weak = True
        else:
            if hit_weak:
                weak.add(key)
    return subs or weak


HIDDEN_FILE = HERE / "card-index.dat"   # 隐藏名单（只存哈希，文件里看不到卡号）
EDITS_FILE = HERE / "club-edits.json"   # 改过俱乐部/联赛的卡（外部记录，绝不写进 payload）
_HIDE_SALT = "ef27-hide:"
_hidden = None


def _hidden_hash(card_id):
    """卡号 -> 名单条目。文件里只出现这个哈希，不出现明文卡号。"""
    return hashlib.sha1((_HIDE_SALT + str(card_id).strip()).encode("utf-8")).hexdigest()[:16]


def _hidden_entries():
    try:
        lines = HIDDEN_FILE.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    return [ln.strip() for ln in lines if ln.strip() and not ln.startswith("#")]


def hidden_cards():
    """隐藏名单（card-index.dat 的哈希集合，模块级缓存一次）。
    只在展示层过滤：load_rows() 不返回这些卡，列表/计数/下拉/搜索都看不到；
    不改存档，也不拦 `--add <卡号>`。改完名单要重开工具才生效。
    名单用 `python -B addcard.py --hide/--unhide <卡号>` 维护。"""
    global _hidden
    if _hidden is not None:
        return _hidden
    _hidden = set(_hidden_entries())
    return _hidden


def update_hidden(add_ids=(), remove_ids=()):
    """维护隐藏名单，返回 (总条数, 新增, 移除)。"""
    entries = set(_hidden_entries())
    before = set(entries)
    for cid in add_ids:
        entries.add(_hidden_hash(cid))
    for cid in remove_ids:
        entries.discard(_hidden_hash(cid))
    body = ["# generated, do not edit"] + sorted(entries)
    HIDDEN_FILE.write_text("\n".join(body) + "\n", encoding="utf-8")
    global _hidden
    _hidden = set(entries)
    return len(entries), len(entries - before), len(before - entries)


def load_rows():
    names = card_names()
    pv, refs = names["preview"], names["refs"]
    pre = presets()
    rows = []
    votes = {}
    league_votes = {}
    hidden = hidden_cards()
    with connect(readonly=True) as con:
        owned = {str(r[0]) for r in con.execute("select id from gameplayers")}
        # 游戏内「解约」不是删除：往 warehouse 加一条，(id, serial) 仍留在 gameplayers 里。
        # 玩家视角的三种状态：在队 / 在仓库（解约）/ 没有。
        try:
            stored = {str(r[0]) for r in con.execute("select id from warehouse")}
        except sqlite3.DatabaseError:
            stored = set()          # 老档没有这张表
        for cid, pay, ctype, fp in con.execute(
                "select card_id, payload, card_type, fingerprint from managed_cards"):
            cid = str(cid)
            if _hidden_hash(cid) in hidden:
                continue
            try:
                p = json.loads(pay or "{}")
            except ValueError:
                p = {}
            style, agent, fam = design_of(cid)
            design_code = "%s / %d" % (style, agent)
            row = pre.get(design_code) or {}
            if cid in showtime_cards() or design_code in showtime_designs():
                # ShowTime 设计子集：游戏内同样归在高光族下（Highlight-ShowTime），不再单列 ShowTime
                card_type = "Highlight-ShowTime"
            elif ctype == "Highlight" and fam and fam != "Highlight":
                card_type = fam          # 存档把个别 0500 卡记成 Highlight，按设计族修正
            elif card_type_by_id(cid):
                card_type = card_type_by_id(cid)   # PID 里的 card_type_code 才是真卡种
            else:
                card_type = ctype or row.get("card_type") or fam or ""
            base = str(int(cid) & 0xFFFFFFF)
            name = p.get("player_name") or p.get("name") or name_for_card(cid) or ""
            refp = refs.get(int(cid)) or {}
            tpl_rarity = p.get("default_rarity")
            ref_rarity = refp.get("default_rarity")
            # 模板池（游戏自带数据）优先；参考集是作者导出，只做回退
            rarity = tpl_rarity if isinstance(tpl_rarity, int) else ref_rarity
            conflict = (isinstance(tpl_rarity, int) and isinstance(ref_rarity, int)
                        and tpl_rarity != ref_rarity)
            limit, limit_from_ref = level_limit_of(p.get("level_info"), refp.get("level_info"))
            params = p.get("parameters") or []
            position = (pv.get(cid) or {}).get("position") or ""
            if not position:
                # 预览表只覆盖 11.7k 张卡；位置缺失时用 payload 的 parameters[0]
                # （= POSITIONS 下标，和预览表交叉验证 11,189/0 一致）
                idx = params[0] if params else None
                if isinstance(idx, int) and 0 <= idx < len(positions()):
                    position = positions()[idx]
            nation_id = p.get("_nation_id")
            nation_tid = p.get("initial_base_national_team_id")
            if nation_id and nation_tid:
                votes.setdefault(nation_id, {}).setdefault(nation_tid, 0)
                votes[nation_id][nation_tid] += 1
            club_key = str(p.get("initial_base_team_id") or 0)
            league = p.get("_league_id")
            if isinstance(league, int) and league:
                league_votes.setdefault(club_key, {}).setdefault(league, 0)
                league_votes[club_key][league] += 1
            rows.append({
                "card_id": cid,
                "design_code": design_code,
                "name": name,
                "position": position,
                "type": card_type,
                "club_key": club_key,
                "nation_id": nation_id,
                "nation_tid": nation_tid,
                # 高精度预览（render）要的两个原始归属：`_nation_id` 用来取国旗，`initial_base_national_team_id` 判断「没有俱乐部徽时放国旗」
                "nation": nation_id or 0,
                "nation_team": nation_tid or 0,
                "title": row.get("title") or "",
                "date": str(row.get("sample_date") or ""),
                "limited": bool(row.get("limited")),
                "ovr": p.get("_overall") or refp.get("_overall") or "",
                "rarity": rarity if isinstance(rarity, int) else "",
                "conflict": conflict,
                "stars": 0,
                "level_limit": limit,
                "limit_from_ref": limit_from_ref,
                "owned": cid in owned,
                "stored": cid in stored,      # True = 在仓库（游戏里「解约」后停这儿，仍算拥有）
                "has_ref": int(cid) in refs,
                # 增能槽：只有非零 id 才算有槽（ef27-card-face §3.8），预览据此画梯形突起/不抬名字
                "boosters": any(p.get("initial_booster_id_list") or []),
                "booster_ids": [int(x) for x in (p.get("initial_booster_id_list") or [])],
                # 目录卡（catalogue:…）= 官方模板池；published-record:… = 工坊个人球员（自制卡），
                # 两类卡在存档里同表但来源不同，界面用「数据源」分开列。
                "origin": "official" if (fp or "").startswith("catalogue") else "custom",
            })
    # 国籍 id -> 国家队 team id：用同一张卡两字段共现投票还原（在遍历里顺带统计，
    # 不再单独多扫一遍 managed_cards）
    mapping = {nid: max(c, key=c.get) for nid, c in votes.items() if c}
    # 俱乐部 -> 联赛：同一俱乐部多数卡用的 _league_id（改俱乐部时自动带过去，实测 351 个俱乐部有样本）
    global _club_league
    _club_league = {club: max(c, key=c.get) for club, c in league_votes.items() if c}
    for r in rows:
        nid = r.pop("nation_id")
        ntid = r.pop("nation_tid")
        tid = mapping.get(nid) or ntid
        r["nation_key"] = str(tid) if tid else ("-1" if nid else "0")
    for r in rows:
        # 星级 = default_rarity + 1（游戏内实测：rarity 4 -> 5 星；rarity 5 超范围 -> 无星）
        r["stars"] = (r["rarity"] + 1) if isinstance(r["rarity"], int) and 0 <= r["rarity"] <= 4 else 0
    rows.sort(key=lambda r: (-(r["ovr"] or 0), r["type"], r["name"]))
    return rows


def backup():
    BACKUPS.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    target = BACKUPS / ("my-team-%s.sqlite3" % stamp)
    shutil.copy2(DB, target)
    for suffix in ("-wal", "-shm"):
        src = Path(str(DB) + suffix)
        if src.exists():
            shutil.copy2(src, Path(str(target) + suffix))
    if target.stat().st_size < 1024:
        raise RuntimeError("备份文件异常小，停止操作")
    log("备份存档 -> %s" % target.name)
    return target


def prune_backups(keep=KEEP_BACKUPS):
    """只保留最近 keep 份备份（按文件名时间戳）。"""
    try:
        files = sorted(BACKUPS.glob("my-team-*.sqlite3"))
        for f in files[:-keep] if len(files) > keep else []:
            for suffix in ("", "-wal", "-shm"):
                path = Path(str(f) + suffix)
                if path.exists():
                    path.unlink()
    except OSError:
        pass


def build_payload(card_id, conn):
    """以模板池（养成版富化的 1 级卡定义）为底，参考集只补缺。
    等级上限沿用模板值（上限是卡自己的属性，不改写）；补成长基准能力与名字。"""
    cid = int(card_id)
    ref = reference_payloads().get(cid) or {}
    tpl_row = conn.execute("select payload from managed_cards where card_id=?", (cid,)).fetchone()
    if not tpl_row:
        raise RuntimeError("模板池里没有这张卡，无法安全加卡")
    tpl = json.loads(tpl_row[0] or "{}")
    base = json.loads(json.dumps(tpl))
    for key, val in ref.items():
        if key not in base and val not in (None, [], {}):
            base[key] = val

    params = base.get("parameters")
    if not _all_ints(params, 147):
        raise RuntimeError("模板能力数组格式不符（需要 147 个整数）")

    limit, _fixed = level_limit_of(tpl.get("level_info"), ref.get("level_info"))
    base["level_info"] = fresh_level_info(limit)

    if not _all_ints(base.get("_careerplan_base_parameters"), 147):
        # 1 级、无培养加点时，基准能力 = 当前能力（游戏自身也这么算）
        base["_careerplan_base_parameters"] = list(params)
    if WRITE_LEVEL_CURVE:
        base["_level_training_curve"] = level_curve(limit)

    name = card_name_of(cid, base)
    if name:
        base.setdefault("name", name)
        base.setdefault("name_en", name)
        base.setdefault("player_name", name)

    if isinstance(tpl.get("default_rarity"), int):
        base["default_rarity"] = tpl["default_rarity"]   # 以游戏自带数据为准
    base["gameplayer_id"] = {"id": cid, "serial": 0}
    base.setdefault("acquisition_date", 0)
    base["red_card"] = 0
    base["games"] = 0
    base["goal"] = 0
    base["assist"] = 0
    base["is_lock"] = base.get("is_lock", "NO")
    base["_studio_native_status"] = "added-by-addcard"
    return base


def bump_serial_counter(conn, serials):
    """推进 growth_state 的 serial 发号器。
    游戏用它给新签球员发号；加卡器直接插行却不推进的话，之后正常签人会拿到重复 serial。"""
    serials = [int(s) for s in serials if s]
    if not serials:
        return
    want = max(serials) + 1
    cur = 0
    try:
        row = conn.execute("select value from growth_state where key='serial'").fetchone()
        if row and str(row[0]).strip().isdigit():
            cur = int(str(row[0]).strip())
    except sqlite3.DatabaseError:
        cur = 0
    if want <= cur:
        return
    upd = conn.execute("update growth_state set value=? where key='serial'", (str(want),))
    if upd.rowcount == 0:
        conn.execute("insert into growth_state(key, value) values('serial', ?)", (str(want),))


def add_cards(card_ids, club_key=None):
    """批量加卡：先全部构建并校验 payload，再备份、逐张插入。
    club_key 不为 None 时，同时把俱乐部（+自动联赛）改成它，并写进外部记录 club-edits.json。"""
    if game_running():
        raise RuntimeError("游戏或网关仍在运行，请先完全退出")
    if club_key is not None:
        club_key = str(club_key)
        if club_key not in club_registry():
            raise RuntimeError("俱乐部 id %s 不在俱乐部表里" % club_key)
    ids = [int(c) for c in card_ids]
    with connect(readonly=True) as con:
        have = {int(r[0]) for r in con.execute("select id from gameplayers")}
        # 仓库里的卡也算「已拥有」（游戏内解约只是进仓库），否则会被重复加一张
        try:
            have |= {int(r[0]) for r in con.execute("select id from warehouse")}
        except sqlite3.DatabaseError:
            pass
        tpl = {int(r[0]) for r in con.execute("select card_id from managed_cards")}
    todo = [c for c in ids if c not in have]
    skipped = [c for c in ids if c in have]
    missing = [c for c in todo if c not in tpl]
    todo = [c for c in todo if c in tpl]
    if not todo:
        raise RuntimeError("没有可加的卡（已拥有或模板池不存在）")
    if club_key is not None:
        # 自制卡的卡面渲染逻辑和官方卡不同（改了归属卡面也不会跟着变），先只允许原版卡
        with connect(readonly=True) as con:
            custom = [cid for cid in todo
                      if not (str(con.execute(
                          "select fingerprint from managed_cards where card_id=?", (cid,)
                      ).fetchone()[0] or "").startswith("catalogue"))]
        if custom:
            raise RuntimeError("自制卡暂不支持改俱乐部（%d 张）：%s\n"
                               "自制卡的卡面渲染走工坊资源，改归属后卡面不会跟着变；请整批只选原版卡。"
                               % (len(custom), "、".join(str(c) for c in custom[:6])))
    # 先构建全部 payload：有问题的卡在写存档前就报出来，不产生半截数据
    con = connect(readonly=True)
    try:
        payloads = {}
        failed = []
        for cid in todo:
            try:
                payloads[cid] = build_payload(cid, con)
            except Exception as e:
                failed.append((cid, str(e)))
    finally:
        con.close()
    if failed:
        raise RuntimeError("以下卡 payload 构建失败，未写入任何卡：\n" +
                           "\n".join("%s：%s" % (c, e) for c, e in failed[:8]))
    bk = backup()
    conn = connect()
    added = []
    edit_rows = []
    acquired_at = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()) + ".000000+00:00"
    try:
        for cid in todo:
            base = payloads[cid]
            serial = (conn.execute("select max(serial) from gameplayers").fetchone()[0] or 1000000) + 1
            # 卡的身份必须和 gameplayers 行一致：原生实例都是 {"id": 卡号, "serial": 行里的 serial}。
            # 写成 serial 0 会让网关的成长系统找不到这张卡（日志：pc_growth_store.GrowthError: 该球员尚未签下）
            base["gameplayer_id"] = {"id": cid, "serial": serial}
            if club_key is not None:
                before, after = apply_club_override(base, club_key)
                edit_rows.append({
                    "card_id": str(cid), "serial": serial, "at": acquired_at,
                    "club_before": before["club"], "club_after": after["club"],
                    "league_before": before["league"], "league_after": after["league"],
                })
            conn.execute("insert into gameplayers(id, serial, json, source, acquired_at) values (?,?,?,?,?)",
                         (cid, serial, json.dumps(base, ensure_ascii=False, separators=(",", ":")),
                          "addcard-tool", acquired_at))
            added.append((cid, serial))
        bump_serial_counter(conn, [s for _, s in added])
        conn.commit()
        log("加卡 %d 张（上限 %s）: %s" % (len(added),
            ",".join(str(payloads[c]["level_info"]["level_limit"]) for c, _ in added),
            ",".join(str(c) for c, _ in added)))
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    if edit_rows:
        # 记录放最后写：写失败不影响卡本身，但要明确告诉用户「卡加了、标记没写成功」
        try:
            write_edits(read_edits() + edit_rows)
        except RuntimeError as exc:
            log("改队记录写入失败：%s" % exc)
            raise RuntimeError("卡已加进去，但改队记录没写成：%s\n"
                               "（这些卡不会被「撤销改队」列入，可手动删除）" % exc)
    prune_backups()
    return added, skipped, missing, failed, bk


def needs_repair(payload):
    """v0.2 及更早加的卡缺成长基准/名字（上限也是照抄参考集的），进游戏会 1/1、无成长。
    上限本身是卡属性，这里只补缺失字段，不会把合法上限改大。"""
    info = payload.get("level_info") or {}
    if not isinstance(info.get("level_limit"), int):
        return True
    if not _all_ints(payload.get("_careerplan_base_parameters"), 147):
        return True
    return not (payload.get("name") or payload.get("player_name"))


def warehouse_ids():
    """游戏内「解约」的卡：warehouse 表里的卡号集合。老档没有这张表 → 空集。"""
    try:
        with connect(readonly=True) as con:
            return {str(r[0]) for r in con.execute("select id from warehouse")}
    except sqlite3.DatabaseError:
        return set()


# ---- 改俱乐部（外部记录，不写 payload） ----
# 记录文件：club-edits.json（和工具放一起）。撤销 = 连卡一起删（备份 + 级联）。
_club_league = {}          # 俱乐部 id(str) -> 多数联赛 id(int)；load_rows() 顺带算好


def club_league(club_key):
    """俱乐部默认联赛：目录里同俱乐部最常见的 _league_id。没有样本返回 None。"""
    if not _club_league:
        load_rows()
    return _club_league.get(str(club_key))


# 联赛 id -> 官方名（2026-11-28 取自网关 ML_COMPETITION_REGISTRY 导出，
# runtime\root\outputs\reference\decrypted\219_…_resp.txt）。只收池内出现、官方表里有的 id；
# 池内还有 101/192/200/210/221/337/340/346/588/703 等表里没有的 id，那些显示裸 id。
LEAGUE_NAMES = {
    113: "English League",
    116: "Italian League",
    119: "Spanish League",
    122: "Ligue 1 McDonald’s",
    125: "VriendenLoterij Eredivisie",
    128: "Liga Portugal Betclic",
    149: "Brasileirão Betano",
    152: "Argentine League",
    266: "J1 LEAGUE",
    269: "J2 LEAGUE",
    287: "Chilean League",
    343: "Ligue 2 BKT",
    473: "Swiss League",
    476: "Trendyol Süper Lig",
    518: "Scottish Premiership",
    549: "Danish League",
    566: "Belgian League",
    576: "Colombian League",
    585: "BYD SEALION 6 LEAGUE 1",
    603: "American League",
    635: "American League 2",
    694: "Korean League",
    759: "Liga Super Malaysia",
    777: "Moroccan League",
}


LEAGUE_ZH_FILE = HERE / "league-zh.json"   # 联赛中文名（id -> 中文），加译名直接改这个文件

_league_zh = None


def league_zh_names():
    """读 league-zh.json 的 leagues 表；坏了/缺文件按空表处理（回退英文名/裸 id）。"""
    global _league_zh
    if _league_zh is None:
        try:
            data = json.load(open(LEAGUE_ZH_FILE, encoding="utf-8"))
            _league_zh = {int(k): str(v) for k, v in (data.get("leagues") or {}).items() if v}
        except (OSError, ValueError, AttributeError, TypeError):
            _league_zh = {}
    return _league_zh


def league_label(league_id, zh=False):
    """联赛显示：`English League（113）`；zh=True 且有中文名时写 `英超（113）`。
    没名字的 id 原样显示，空值给空串。"""
    if league_id in (None, ""):
        return ""
    try:
        lid = int(league_id)
    except (TypeError, ValueError):
        return str(league_id)
    name = (league_zh_names().get(lid) if zh else None) or LEAGUE_NAMES.get(lid)
    return "%s（%d）" % (name, lid) if name else str(lid)


def resolve_club(text):
    """id / 英文队名 / 中文名 / 别名 -> 俱乐部 id；认不出返回 None。"""
    text = (text or "").strip()
    if not text:
        return None
    reg = club_registry()
    if text.isdigit() and text in reg:
        return text
    want = text.casefold()
    for k, v in reg.items():
        if k != "0" and v["label_en"].casefold() == want:
            return k
    hits = [h for h in (match_clubs(text) or set()) if h != "0"]
    return sorted(hits)[0] if hits else None


def read_edits():
    """读 club-edits.json；坏文件按空处理。"""
    try:
        data = json.load(open(EDITS_FILE, encoding="utf-8"))
    except (OSError, ValueError):
        return []
    edits = data.get("edits") if isinstance(data, dict) else None
    return [e for e in (edits or []) if isinstance(e, dict) and e.get("card_id")]


def write_edits(edits):
    try:
        EDITS_FILE.write_text(json.dumps({"version": 1, "edits": edits},
                                         ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError as exc:
        raise RuntimeError("写不了改队记录 %s：%s" % (EDITS_FILE, exc))


def edited_index():
    """卡号 -> 记录（同一张卡多次改只留最新一条）。"""
    out = {}
    for e in read_edits():
        out[str(e["card_id"])] = e
    return out


def apply_club_override(payload, club_key):
    """把俱乐部/联赛写进 payload，返回 (before, after)。只碰这两个字段。"""
    before = {"club": payload.get("initial_base_team_id"),
              "league": payload.get("_league_id")}
    club = int(club_key)
    payload["initial_base_team_id"] = club
    league = club_league(club)
    if league:
        payload["_league_id"] = league
    after = {"club": payload.get("initial_base_team_id"),
             "league": payload.get("_league_id")}
    return before, after


def revert_edits(pairs=None):
    """撤销「改过俱乐部」的卡：连卡一起删（先备份 + 级联清理），并从记录里移除。
    pairs=None 表示全部。返回 (统计, 备份文件, 处理的记录数, 已不存在的卡数)。"""
    if game_running():
        raise RuntimeError("游戏或网关仍在运行，请先完全退出")
    edits = read_edits()
    if pairs:
        want = {(int(c), int(s)) for c, s in pairs}
        edits = [e for e in edits if (int(e["card_id"]), int(e["serial"])) in want]
    if not edits:
        return {"cards": 0, "careerplan": 0, "squads": 0, "meta": 0, "warehouse": 0}, None, 0, 0
    keys = {(int(e["card_id"]), int(e["serial"])) for e in edits}
    with connect(readonly=True) as con:
        have = {(int(r[0]), int(r[1])) for r in con.execute("select id, serial from gameplayers")}
    todo = sorted(keys & have)
    stats, bk = ({"cards": 0, "careerplan": 0, "squads": 0, "meta": 0, "warehouse": 0},
                 None) if not todo else _delete_and_report(todo, "撤销改队")
    keep = [e for e in read_edits()
            if (int(e["card_id"]), int(e["serial"])) not in keys]
    write_edits(keep)
    log("撤销改队：删卡 %d（记录 %d 条，其中已不存在 %d）"
        % (stats["cards"], len(keys), len(keys - have)))
    return stats, bk, len(keys), len(keys - have)


def ownership_counts():
    """全库持有：(在队人数, 仓库人数)。在队 = gameplayers 里且不在 warehouse。
    候选池里的卡不一定都在 managed_cards（个别签到卡不在目录里），所以这里直接读库。"""
    try:
        with connect(readonly=True) as con:
            team_ids = {str(r[0]) for r in con.execute("select id from gameplayers")}
            try:
                stored = {str(r[0]) for r in con.execute("select id from warehouse")}
            except sqlite3.DatabaseError:
                stored = set()
    except sqlite3.DatabaseError:
        return 0, 0
    return len(team_ids - stored), len(stored)


def added_records():
    """工具加过的卡：[(卡号, serial, 名称, OVR, 是否需要补全, 批次时间)]。
    「需要补全」也包括身份字段不一致（gameplayer_id.serial 没写成行里的 serial）。"""
    out = []
    with connect(readonly=True) as con:
        for cid, serial, js, acq in con.execute(
                "select id, serial, json, acquired_at from gameplayers "
                "where source='addcard-tool' order by acquired_at desc, serial desc"):
            try:
                p = json.loads(js or "{}")
            except ValueError:
                p = {}
            gp = p.get("gameplayer_id")
            bad_id = (not isinstance(gp, dict) or gp.get("id") != int(cid)
                      or gp.get("serial") != int(serial))
            out.append((str(cid), serial, p.get("player_name") or p.get("name") or name_for_card(cid) or "",
                        p.get("_overall") or "", needs_repair(p) or bad_id, str(acq or "")))
    return out


def batch_label(acquired_at):
    """把存档里的 UTC ISO 时间转成本地「月-日 时:分」当批次名。"""
    try:
        from datetime import datetime
        dt = datetime.fromisoformat(acquired_at.replace("Z", "+00:00"))
        return dt.astimezone().strftime("%m-%d %H:%M")
    except (TypeError, ValueError):
        return acquired_at or "—"


def _delete_cards(conn, pairs):
    """删除卡并级联清理：gameplayers、careerplan、阵容 player_list、meta 里的出场/数据引用。
    与 Trians 删卡器同一套语义。返回统计 dict（不提交事务）。"""
    keys = [(int(c), int(s)) for c, s in pairs]
    drop = set(keys)
    stats = {"cards": 0, "careerplan": 0, "squads": 0, "meta": 0, "warehouse": 0}
    cur = conn.cursor()
    for key in keys:
        cur.execute("delete from gameplayers where id=? and serial=?", key)
        stats["cards"] += cur.rowcount
        cur.execute("delete from careerplan where id=? and serial=?", key)
        stats["careerplan"] += cur.rowcount
        # 仓库里的引用也要清，否则仓库会指向一条不存在的实例
        try:
            cur.execute("delete from warehouse where id=? and serial=?", key)
            stats["warehouse"] += cur.rowcount
        except sqlite3.DatabaseError:
            pass
    # 阵容里引用被删卡的槽位
    try:
        squads = conn.execute("select squad_id, json from squads").fetchall()
    except sqlite3.Error:
        squads = []
    for sid, js in squads:
        try:
            d = json.loads(js)
        except ValueError:
            continue
        pl = (d.get("squad_data") or {}).get("player_list") or []
        keep = []
        for p in pl:
            gid = (p.get("gameplayer_id") or {}) if isinstance(p, dict) else {}
            try:
                key = (int(gid.get("id")), int(gid.get("serial")))
            except (TypeError, ValueError):
                keep.append(p)
                continue
            if key not in drop:
                keep.append(p)
        if len(keep) == len(pl):
            continue
        d["squad_data"]["player_list"] = keep
        conn.execute("update squads set json=? where squad_id=?",
                     (json.dumps(d, ensure_ascii=False), sid))
        stats["squads"] += 1
    # meta 里的比赛阵容 / 球员统计引用（[id, serial] 列表）
    try:
        metas = conn.execute(
            "select key, value from meta where key like 'match_lineup_%' "
            "or key like 'player_stats_cards_%'").fetchall()
    except sqlite3.Error:
        metas = []
    for key, value in metas:
        try:
            pairs2 = json.loads(value)
        except ValueError:
            continue
        if not isinstance(pairs2, list):
            continue
        keep = []
        for p in pairs2:
            try:
                hit = isinstance(p, list) and len(p) == 2 and (int(p[0]), int(p[1])) in drop
            except (TypeError, ValueError):
                hit = False
            if not hit:
                keep.append(p)
        if len(keep) != len(pairs2):
            conn.execute("update meta set value=? where key=?", (json.dumps(keep), key))
            stats["meta"] += 1
    return stats


def _delete_and_report(pairs, label):
    """备份 + 级联删除，返回 (统计, 备份文件名)。"""
    bk = backup()
    conn = connect()
    try:
        stats = _delete_cards(conn, pairs)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    log("%s：卡 %d、职业规划 %d、阵容 %d、meta %d（备份 %s）"
        % (label, stats["cards"], stats["careerplan"], stats["squads"], stats["meta"], bk.name))
    return stats, bk


def remove_added_batches(batch_keys):
    """按批次（acquired_at）整批删除工具加的卡，并级联清理引用。"""
    if game_running():
        raise RuntimeError("游戏或网关仍在运行，请先完全退出")
    keys = [k for k in batch_keys if k]
    if not keys:
        return None, None
    marks = ",".join("?" * len(keys))
    with connect(readonly=True) as con:
        pairs = con.execute(
            "select id, serial from gameplayers where source='addcard-tool' and acquired_at in (%s)" % marks,
            keys).fetchall()
    if not pairs:
        return {"cards": 0, "careerplan": 0, "squads": 0, "meta": 0}, None
    return _delete_and_report(pairs, "撤销加卡批次 %d 个" % len(keys))


def remove_added(pairs):
    """删除指定的加卡记录（卡号+serial），并级联清理引用。"""
    if game_running():
        raise RuntimeError("游戏或网关仍在运行，请先完全退出")
    if not pairs:
        return {"cards": 0, "careerplan": 0, "squads": 0, "meta": 0}, None
    return _delete_and_report(pairs, "删除加卡记录")


def repair_added(pairs=None):
    """把旧版加卡记录补成当前格式（等级上限/成长基准/名字），保留现有等级与统计。
    pairs=None 表示全部 source='addcard-tool' 记录。返回 (修复数, 检查数)。"""
    if game_running():
        raise RuntimeError("游戏或网关仍在运行，请先完全退出")
    with connect(readonly=True) as con:
        rows = con.execute("select id, serial, json from gameplayers where source='addcard-tool'").fetchall()
    if pairs:
        want = {(int(c), int(s)) for c, s in pairs}
        rows = [r for r in rows if (int(r[0]), int(r[1])) in want]
    if not rows:
        return 0, 0
    bk = backup()
    conn = connect()
    fixed = 0
    try:
        for cid, serial, js in rows:
            try:
                old = json.loads(js or "{}")
                fresh = build_payload(cid, conn)
            except (ValueError, RuntimeError):
                continue
            changed = False
            info = dict(old.get("level_info") or {})
            level = info.get("level") if isinstance(info.get("level"), int) and info["level"] >= 1 else 1
            cur = info.get("level_limit") if isinstance(info.get("level_limit"), int) else 0
            limit = max(cur, fresh["level_info"]["level_limit"], level)   # 只补到模板值/当前等级，绝不下调
            if info.get("level_limit") != limit:
                info["level_limit"] = limit
                changed = True
            for key, default in (("level", level), ("exp_total", 0),
                                 ("exp_current_level", 0), ("customize_point", 0)):
                if not isinstance(info.get(key), int):
                    info[key] = default
                    changed = True
            if level == 1 and info.get("exp_to_next_level") in (0, None):
                info["exp_to_next_level"] = XP_TO_NEXT_LEVEL_1 if limit > 1 else 0
                changed = True
            old["level_info"] = info
            if not _all_ints(old.get("_careerplan_base_parameters"), 147):
                base = old.get("parameters")
                if not _all_ints(base, 147):
                    base = fresh["parameters"]
                old["_careerplan_base_parameters"] = list(base)
                changed = True
            for key in ("name", "name_en", "player_name"):
                if not old.get(key) and fresh.get(key):
                    old[key] = fresh[key]
                    changed = True
            # 身份字段：必须和行里的 (id, serial) 一致，否则网关成长系统认为「该球员尚未签下」
            gp = old.get("gameplayer_id")
            if not isinstance(gp, dict) or gp.get("id") != int(cid) or gp.get("serial") != int(serial):
                old["gameplayer_id"] = {"id": int(cid), "serial": int(serial)}
                changed = True
            if not changed:
                continue
            conn.execute("update gameplayers set json=? where id=? and serial=?",
                         (json.dumps(old, ensure_ascii=False, separators=(",", ":")),
                          int(cid), int(serial)))
            fixed += 1
        bump_serial_counter(conn, [int(r[1]) for r in rows])
        conn.commit()
        log("修复加卡 %d / %d 张（备份 %s）" % (fixed, len(rows), bk.name))
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    prune_backups()
    return fixed, len(rows)


def _hide_badge(cardface):
    """加卡器预览不显示队徽（本地只有巴萨徽，避免张冠李戴）。"""
    cardface._badge = lambda px: None


def _load_cardface():
    r"""复用换卡工具的卡框合成模块（只读）。

    **优先共享库**：`redraw_modules()` 导入 `cardrender` 后，它的 `__init__` 会把
    `cardface/preview/render/anim_preview/usm` 全部注册成顶层模块（sys.modules），
    所以 `import cardface` 拿到的就是**包里那份** `app/cardrender/cardface.py`。
    以前这里先插 `work\ef27-card-tool` 再 import，等于强迫走老垫片 → 发行包里会去读
    `work\` 下的开发版渲染库（干净机器上则直接 ImportError）。
    只有共享库整个缺失时才退回老路径。
    """
    import sys as _sys
    try:
        redraw_modules()
        from cardrender import cardface as _cf
        if _cf is not None:
            return _cf
    except Exception:                     # noqa: BLE001  共享库缺失/损坏
        pass
    tool = str(STUDIO / "src" / "tools" / "card-redraw" / "tools")
    if tool not in _sys.path:
        _sys.path.insert(0, tool)
    import cardface
    return cardface


def draw_stars(img, row):
    """在卡面底部画星级（优先 row["stars"]，其次 default_rarity）。"""
    from PIL import ImageDraw
    import math
    try:
        stars = int(row.get("stars") or 0)
    except (TypeError, ValueError):
        stars = 0
    if not (1 <= stars <= 5):
        return img
    w, h = img.size
    d = ImageDraw.Draw(img)
    r = max(3, int(0.018 * h))
    start_x = int(0.40 * w)
    y = int(0.955 * h)
    for i in range(stars):
        cx = start_x + i * int(r * 2.6)
        pts = []
        for k in range(10):
            ang = -math.pi / 2 + k * math.pi / 5
            rad = r if k % 2 == 0 else r * 0.45
            pts.append((cx + rad * math.cos(ang), y + rad * math.sin(ang)))
        d.polygon(pts, fill=(255, 214, 64, 255))
    return img


def _render_preview(cardface, row):
    """生成模拟卡面：类型配色渐变 + 官方卡框 + OVR/位置/名字。"""
    from PIL import Image, ImageDraw
    w, h = 240, 340
    ca, cb = cardface.colors(row.get("type") or "")
    grad = Image.new("RGBA", (w, h))
    px = grad.load()
    for y in range(h):
        for x in range(w):
            t = (x / w + y / h) / 2.0
            px[x, y] = (int(ca[0] + (cb[0] - ca[0]) * t),
                        int(ca[1] + (cb[1] - ca[1]) * t),
                        int(ca[2] + (cb[2] - ca[2]) * t), 255)
    d = ImageDraw.Draw(grad)
    code = row.get("design_code") or ""
    if code:
        d.text((10, h - 26), code, fill=(255, 255, 255, 200))
    _hide_badge(cardface)
    img = cardface.decorate_card(grad, row.get("type") or "", (w, h),
                                 {"ovr": row.get("ovr"), "position": row.get("position"),
                                  "name": row.get("name")},
                                 boosters=bool(row.get("boosters")),
                                 card_id=row.get("card_id"))
    return draw_stars(img, row)


ART_CACHE = HERE / "art-cache"
MASTER_SKILL = STUDIO / ".dsh" / "skills" / "ef27-growth-modding" / "SKILL.md"


def _cue_key():
    r"""AES key：环境变量 → 发行包内置 → 本工作区主手册，不打印、不落盘。

    只读取当前工作区的 `.dsh\skills`（V3），不访问 V2 旧环境；
    也可用 EF27_ADD_CARD_KEY / EF27_CARD_KEY / EF27_AES_KEY 环境变量。
    """
    for name in ("EF27_ADD_CARD_KEY", "EF27_CARD_KEY", "EF27_AES_KEY"):
        key = (os.environ.get(name) or "").strip().strip('"').strip("'")
        if key.lower().startswith("0x"):
            key = key[2:]
        if re.fullmatch(r"[0-9a-fA-F]{64}", key):
            return key
    key = (CUE_KEY or "").strip()
    if key.lower().startswith("0x"):
        key = key[2:]
    if re.fullmatch(r"[0-9a-fA-F]{64}", key):
        return key
    for path in (MASTER_SKILL,):
        try:
            txt = path.read_text(encoding="utf-8")
        except OSError:
            continue
        m = re.search(r"0x([0-9a-fA-F]{64})", txt)
        if m:
            return m.group(1)
    return None


def art_resource(card_id, has_ref=True):
    """卡面资源：官方特色卡在 Thumbnail/Player/Variation2022/<设计>_f01_<卡号>_；
    普卡只有 Thumbnail/Player/<基础号>_（导出函数会自动回退）。"""
    try:
        return str(int(card_id))
    except (TypeError, ValueError):
        return None


def art_cache_path(resource):
    return ART_CACHE / (resource + "_cardface.png")


# 高精度缓存版本：**渲染逻辑（配色/取色/卡框）一改就要 +1**，旧缓存自动失效。
# 2026-11-29 p5：POTW 改成「读期次颜色表」优先（cardrender\potw-agent-colors.json），
# 表未命中才取色；p1~p4 的旧图一律不再使用（p3/p4 有一批 POTW 被深色画布污染成绿框）。
# 2026-11-29 p6：Trending 名字抬 -32 的判据改成「agent≥340 或带增能」，旧 p5 缓存的位置是错的。
# 2026-11-29 p7：POTM 卡框改成按期次表取配色行（3_1_x 变体），旧 p6 的 POTM 全是青色。
# 2026-11-29 p8：增能槽 136 = 空槽（画灰色 booster_empty），旧缓存里它是蓝色图标。
CACHE_VER = "p13"


def full_cache_path(resource):
    """高精度模拟（换卡面工具那套）的缓存图。"""
    return ART_CACHE / ("%s_%s_full.png" % (CACHE_VER, resource))


def _tmp_full_path(card_id):
    """art-cache 写不进去时的备用缓存（系统临时目录）。"""
    import tempfile
    return Path(tempfile.gettempdir()) / ("ef27-card-%s-%d_full.png" % (CACHE_VER, int(card_id)))


def prune_art_cache(keep=None):
    """art-cache 超过上限（默认 64 MB，EF27_CARD_ART_CACHE_MB）时删最旧文件；同时清旧版本成品图。"""
    try:
        limit = int(os.environ.get("EF27_CARD_ART_CACHE_MB") or 64) * 1024 * 1024
    except ValueError:
        limit = 64 * 1024 * 1024
    try:
        for p in list(ART_CACHE.glob("p*_full.png")):
            if not p.name.startswith(CACHE_VER + "_"):
                try:
                    p.unlink()
                except OSError:
                    pass
        files = [p for p in ART_CACHE.iterdir() if p.is_file() and p.name != keep]
        files.sort(key=lambda p: p.stat().st_mtime)
        total = sum(p.stat().st_size for p in files)
        for p in files:
            if total <= limit:
                break
            try:
                size = p.stat().st_size
                p.unlink()
                total -= size
            except OSError:
                pass
    except OSError:
        pass


_redraw = None


def redraw_modules():
    """懒加载**卡面渲染共享库** `work\\ef27-card-render`（加卡器与换卡面工具的统一入口），
    缺了才退回直接 import 渲染器目录。返回 `(preview, render)`。"""
    global _redraw
    if _redraw is None:
        import sys as _sys
        pkg = str(STUDIO / "src" / "shared" / "base" / "card-render")
        if pkg not in _sys.path:
            _sys.path.insert(0, pkg)
        key = _cue_key()
        if key:
            # 共享渲染器统一读 EF27_CARD_KEY；让加卡器自己的 key 来源也能驱动高精度/动效预览。
            os.environ.setdefault("EF27_CARD_KEY", key)
        try:
            import cardrender as _cr
            _redraw = (_cr.preview, _cr.render)
        except Exception:                     # 包缺失/损坏时退回老路径
            for path in (str(STUDIO / "src" / "tools" / "card-redraw"),
                         str(STUDIO / "src" / "tools" / "card-redraw" / "tools")):
                if path not in _sys.path:
                    _sys.path.insert(0, path)
            import preview as _preview
            import render as _render
            _redraw = (_preview, _render)
    return _redraw


def anim_map_state():
    """启动时触发 base 的运行时映射表加载/缓存；返回状态供 UI 提示旧表回退。"""
    try:
        redraw_modules()
        import cardrender
        state = cardrender.runtime_map.get_table()
        if state.get('fallback'):
            log("动效映射回退到内置表：%s" % (state.get('reason') or "未知原因"))
        return state
    except Exception as exc:  # noqa: BLE001
        log("动效映射初始化失败：%s: %r" % (type(exc).__name__, exc))
        return {'rows': {}, 'source': 'fallback', 'fallback': True,
                'reason': str(exc), 'cache_hit': False}


def row_for_render(row):
    """把 `load_rows()` 的行（界面/列表已经在用的那份数据）转成 render 要的 row。
    **不再读库**：列表本来就从 managed_cards 的 payload 算好，预览直接用同一份。"""
    return {"ovr": row.get("ovr") or "", "position": row.get("position") or "",
            "name": row.get("name") or "", "stars": row.get("stars") or 0,
            "club": str(row.get("club_key") or "0"),
            "nt": int(row.get("nation_team") or 0),
            "nation": int(row.get("nation") or 0),
            "boosters": bool(row.get("boosters")) and (row.get("type") or "") != "Standard",
            "booster_ids": [int(x) for x in (row.get("booster_ids") or [])],
            "type": row.get("type") or ""}


def preview_row(card_id, card_type=None):
    """没传 `load_rows()` 的行时（例如 CLI/调试），现查一次 managed_cards 的模板 payload 兜底。
    注意 `render.card_row()` 是从 gameplayers 读的：那张卡没入库时只有名字（通用名字表兜底），
    OVR/位置/星级都是空的——所以加卡器一律用模板 payload，不用实例行。"""
    cid = int(card_id)
    payload, stored_type = {}, None
    try:
        with connect(readonly=True) as con:
            got = con.execute("select payload, card_type from managed_cards where card_id=?",
                              (cid,)).fetchone()
        if got:
            try:
                payload = json.loads(got[0] or "{}")
            except ValueError:
                payload = {}
            stored_type = got[1]
    except sqlite3.DatabaseError:
        pass
    kind = card_type or card_type_by_id(cid) or stored_type or ""
    params = payload.get("parameters") or []
    idx = params[0] if params else None
    position = ""
    if isinstance(idx, int):
        try:
            position = positions()[idx]
        except (IndexError, TypeError):
            position = ""
    rarity = payload.get("default_rarity")
    stars = (int(rarity) + 1) if isinstance(rarity, int) and 1 <= int(rarity) + 1 <= 5 else 0
    ids = [int(x) for x in (payload.get("initial_booster_id_list") or [])]
    return {"ovr": payload.get("_overall") or "", "position": position,
            "name": card_name_of(cid, payload) or "", "stars": stars,
            "club": str(payload.get("initial_base_team_id") or ""),
            "nt": int(payload.get("initial_base_national_team_id") or 0),
            "nation": int(payload.get("_nation_id") or 0),
            "boosters": any(ids) and kind != "Standard",
            "booster_ids": ids, "type": kind}


def render_high_res(card_id, row=None):
    """高精度模拟：换卡面工具的 底纹（每卡/agent/设计级）→ 人物 → 卡框/队徽/星级 全流程，
    输出 240×340 PNG，缓存到 art-cache\\<卡号>_full.png（第二次直接读）。

    `row` 传 `load_rows()` 的行（界面那边现成的），不传就现查模板 payload。
    首次约 3~9 秒（一次 cue4parse 导原版层 + 共享层探测），之后 10~20 ms。
    只有官方卡能走这条（自制卡的立绘在工坊容器里，仍走低精度那条）。
    """
    preview, _render = redraw_modules()
    cid = int(card_id)
    target = full_cache_path(str(cid))
    for cand in (target, _tmp_full_path(cid)):
        if cand.is_file() and not _png_is_black(cand):
            return cand
    with _PREVIEW_LOCK:                      # 和动效合成串行，别抢同一个 orig-cache / cue4parse
        for cand in (target, _tmp_full_path(cid)):
            if cand.is_file() and not _png_is_black(cand):
                return cand
        row = row_for_render(row) if row else preview_row(cid)
        # 游戏开着时不动 ~mods（fetch_orig 默认会把 CF_* 临时改名，装着重进游戏会出问题）
        hide = not game_running(cached=True)
        try:
            # 合并导出（2026-11-28）：一个进程把 卡级/agent级/设计级 三层一起带走，实测 5.2 s；
            # 逐层导出是 2~3 个进程各 2~5 s，固定成本都在扫容器 TOC 上。
            orig = preview.fetch_bundle(cid, hide_mods=hide)
        except preview.BundleCancelled:
            raise                        # 换卡时被主动取消，交给界面静默丢弃
        except Exception as exc:         # noqa: BLE001
            log("合并导出失败，退回逐层导出 %s：%s" % (cid, str(exc)[:160]))
            orig = preview.fetch_orig(cid, hide_mods=hide)
        if not orig:
            raise RuntimeError("容器里没有这张卡的卡面层")
        img = preview.compose_layers(orig, {}, card_id=cid, full=True, row=row)
        try:
            ART_CACHE.mkdir(parents=True, exist_ok=True)
            tmp = target.with_name(target.name + ".tmp.png")
            img.convert("RGBA").save(tmp)
            tmp.replace(target)
            prune_art_cache(keep=target.name)
            return target
        except OSError as exc:
            # 缓存目录写不进去（只读/权限/沙箱）：退到系统临时目录，至少预览能显示
            alt = _tmp_full_path(cid)
            img.convert("RGBA").save(alt)
            log("高精度缓存写不进 art-cache（%s），改存 %s" % (exc, alt))
            return alt


def is_custom_card(card_id):
    """自制卡 = 卡号里的 agent ≥ 4000（`(id >> 28) & 0xFFF`）。池内与 `published-record:` 零交叉
    （2026-11-26 核对，80/80），所以不用查 fingerprint。"""
    try:
        return ((int(card_id) >> 28) & 0xFFF) >= 4000
    except (TypeError, ValueError):
        return False


def _alpha_transparent_ratio(img):
    a = img.convert("RGBA").getchannel("A").histogram()
    return a[0] / float(sum(a) or 1)


def custom_card_layers(card_id):
    """自制卡的卡面层（2026-11-29 用户方案）：
    **有抠图的走 `_` / `_l`**（抠白后当人物层，和官方卡同一条 compose 链）；
    **没抠图的（作者给的整张卡面）同 Trending 系列，直接当 `f01`**（整卡面底，卡框/文字/队徽交给 render 画）。
    来源：cue4parse 扫 `~mods` 里的工坊容器（`_`/`_l` 两件都在）→ 工坊索引直读（开发机更快，只有一张）。
    返回 `(orig, mode)`，mode = `'person'` / `'face'` / `None`。
    """
    from PIL import Image

    cid = str(int(card_id))
    preview, _render = redraw_modules()
    imgs = {}
    try:
        got = preview.fetch_orig(int(cid), hide_mods=not game_running(cached=True)) or {}
    except Exception as exc:                    # noqa: BLE001
        log("自制卡取 _/_l 失败 %s：%s" % (cid, str(exc)[:160]))
        got = {}
    for slot, path in got.items():
        try:
            imgs[slot] = _cutout_white(Image.open(str(path)))
        except Exception:                       # noqa: BLE001
            continue
    if not imgs:
        try:
            import workshop_art
            art = workshop_art.load_card_art(cid)
            if art is not None:
                imgs["_l"] = _cutout_white(art.convert("RGBA"))
        except Exception as exc:                # noqa: BLE001
            log("自制卡直读工坊立绘失败 %s：%s" % (cid, str(exc)[:160]))
    person = face = None
    for slot in ("_l", "_"):
        img = imgs.get(slot)
        if img is None:
            continue
        if _alpha_transparent_ratio(img) > 0.2:
            if person is None:
                person = img
        elif face is None:
            face = img
    if person is not None:
        orig = {"_l": person}
        if imgs.get("_") is not None and _alpha_transparent_ratio(imgs["_"]) > 0.2:
            orig["_"] = imgs["_"]
        return orig, "person"
    if face is not None:
        return {"f01": face}, "face"
    return {}, None


def render_custom_high_res(card_id, row=None):
    """自制卡走高精度：和官方卡同一套 `compose_layers(full=True)` → 真实卡框/配色、队徽/国旗、
    星级、增能图标、日期角标、名字朝向（2026-11-29）。
    缓存与官方卡共用 `<CACHE_VER>_<卡号>_full.png`。"""
    preview, _render = redraw_modules()
    cid = int(card_id)
    target = full_cache_path(str(cid))
    for cand in (target, _tmp_full_path(cid)):
        if cand.is_file() and not _png_is_black(cand):
            return cand
    with _PREVIEW_LOCK:                         # 和官方高精度/动效串行，别抢同一份 orig-cache
        for cand in (target, _tmp_full_path(cid)):
            if cand.is_file() and not _png_is_black(cand):
                return cand
        orig, mode = custom_card_layers(cid)
        if not orig:
            raise RuntimeError("工坊容器里没有这张卡的立绘")
        row = row_for_render(row) if row else preview_row(cid)
        img = preview.compose_layers(orig, {}, card_id=cid, full=True, row=row)
        try:
            ART_CACHE.mkdir(parents=True, exist_ok=True)
            tmp = target.with_name(target.name + ".tmp.png")
            img.convert("RGBA").save(tmp)
            tmp.replace(target)
            prune_art_cache(keep=target.name)
            return target
        except OSError as exc:
            alt = _tmp_full_path(cid)
            img.convert("RGBA").save(alt)
            log("自制卡高精度缓存写不进 art-cache（%s），改存 %s" % (exc, alt))
            return alt


def render_preview_card(card_id, row=None):
    """界面统一入口：自制卡（agent≥4000）走高精度工坊立绘，官方卡走原版层。"""
    if is_custom_card(card_id):
        return render_custom_high_res(card_id, row)
    return render_high_res(str(card_id), row)


_cue_last = {"out": ""}          # cue4parse 最后一次输出的末行，失败时带进错误信息


_anim = None
_anim_mem = {}                   # 卡号 -> (frames, layer, mode)，最多留 2 张
# 高精度/动效共用一条 cue4parse + orig-cache 链，两个后台任务同时跑会抢同一个导出目录
_PREVIEW_LOCK = threading.RLock()


def cancel_preview_bundle():
    """杀掉正在跑的高精度「合并导出」（界面换卡时用，别让旧卡再占 4~5 秒）。"""
    try:
        preview, _render = redraw_modules()
        return preview.cancel_bundle()
    except Exception:                 # noqa: BLE001
        return False


def anim_modules():
    r"""懒加载动效模块（anim_preview），只读复用。

    **优先共享库**：`from cardrender import anim_preview`（包里 = `app/cardrender/anim_preview.py`）；
    共享库缺失才退回老垫片 `work\ef27-card-redraw` / `work\ef27-card-tool`。
    """
    global _anim
    if _anim is None:
        try:
            redraw_modules()
            from cardrender import anim_preview as _ap
        except Exception:                 # noqa: BLE001  共享库缺失/损坏
            import sys as _sys
            for path in (str(STUDIO / "src" / "tools" / "card-redraw"),
                         str(STUDIO / "src" / "tools" / "card-redraw" / "tools")):
                if path not in _sys.path:
                    _sys.path.insert(0, path)
            import anim_preview as _ap
        _anim = _ap
    return _anim


SKIP_STATIC_TYPES = ("Epic", "Highlight-ShowTime")   # 文件缺失时的兜底默认


def skip_static_bg_for(card_type):
    """「开动效时关静态背景」——**按卡种手填**，配置文件：
    `work\\ef27-card-render\\cardrender\\skip-static-bg.json`（和换卡面工具共用，改完保存即生效）。

    内置表已含全部 11 个卡种 → **只有写进 `types` 的卡种才改得动**，`default` 只对未知卡种生效；
    文件不存在/坏了才用内置兜底（POTD/Epic/ShowTime 关，其余保留）。
    """
    try:
        preview, _render = redraw_modules()
        return bool(preview.skip_static_for(card_type))
    except Exception:                 # noqa: BLE001
        t = card_type or ""
        if t == "Legendary":
            return False
        if t == "Trending-POTD":
            return True
        return t in SKIP_STATIC_TYPES


def anim_layer_slot(card_id, layer):
    """这条动效层实际来自哪个槽（`f02` / `f05` / `f10` / `b08`）。

    层名不可靠：更新包里的层名会变成哈希（`cf29f2b1f224_v`），看名字分不出主体还是流光。
    所以先查 `anim-map.csv` 的槽位映射（`mapped(card_id, slot) + '_v'`），再查预设表
    （`card_videos`），最后才退回层名里的 `_fXX_`。
    """
    if not layer:
        return ""
    ap = anim_modules()
    for slot in ("f02", "f05", "f10", "b08"):
        try:
            t = ap.mapped(int(card_id), slot)
        except Exception:                 # noqa: BLE001
            t = None
        if t and t + "_v" == layer:
            return slot
    try:
        for slot, name in ap.card_videos(int(card_id)):
            if name == layer:
                return slot
    except Exception:                     # noqa: BLE001
        pass
    for slot in ("f02", "f05", "f10", "b08"):
        if "_%s_" % slot in str(layer):
            return slot
    return ""


def anim_skip_static_bg(card_id, layer, card_type):
    """开动效时要不要关掉静态底：**只有主体背景层 f02 才关**（用户 2026-11-29 要求）。

    按卡种的开关（`skip-static-bg.json`）回答的是「这个卡种要不要用动效铺满整卡」，
    前提是这条动效层负责铺底。池内实测（2026-11-29）：
      - `f10` 流光：8,153 张只有这一层 → 关掉静态底就剩深色画布 + 光效；
      - `f05` 辅助：4,367 张（POTW 那类 `0300_0_f05_v`）→ 辅助特效，不负责铺底；
      - `f02` 主体：2,780 张 → 只有这类才允许关静态底。
    层名可能是哈希（更新包换算表的 after 名），所以先按槽位判定，不能只看 `_f02_` 字样。
    """
    if anim_layer_slot(card_id, layer) != "f02":
        return False
    return bool(skip_static_bg_for(card_type))


def anim_background_frames(card_id, row=None):
    """高精度卡面 + 动态背景 → 帧列表（PIL）。

    优先背景层 f05/f02（垫在人物后面，用 `person_mask` 遮罩，人物不被染色）；
    没有背景层就退回 f10 流光（整卡滤色）。返回 (frames, layer, mode)。
    帧来自 `anim-cache`（解码过一次就有），合成每帧约 10~12 ms；结果按卡号记 2 张，来回切卡不重算。
    """
    preview, render = redraw_modules()
    ap = anim_modules()
    cid = int(card_id)
    cached = _anim_mem.get(cid)
    if cached:
        return cached
    with _PREVIEW_LOCK:                      # 和静态高精度串行（同一条 cue4parse/orig-cache 链）
        cached = _anim_mem.get(cid)
        if cached:
            return cached
        layer = ap.background_layer(cid)
        mode = "背景"
        if not layer:
            layer = ap.overlay_layer(cid)
            mode = "流光"
        elif "_f10_" in layer:
            # 背景层回落链里也包含 f10（整卡流光），这时按流光叠
            mode = "流光"
        if not layer:
            raise RuntimeError("这张卡没有动态背景层")
        frames, _cached = ap.frames(layer)
        row = row_for_render(row) if row else preview_row(cid)
        orig = preview.fetch_orig(cid, hide_mods=not game_running(cached=True))
        if not orig:
            raise RuntimeError("容器里没有这张卡的卡面层")
        # 底座只到人物为止（text=False, full=False），卡框/文字每帧再画到最上层——和游戏层序一致。
        # 「开动效时关静态背景」：**先确认这条动效层真的是背景层 f02**，再用按卡种的开关；
        # 只有 f10（流光）/f05（辅助）时关静态底会让卡片只剩深色底 + 光效（2026-11-29 用户要求）。
        prev_skip = preview.SKIP_STATIC_BG
        preview.SKIP_STATIC_BG = anim_skip_static_bg(cid, layer, row.get("type"))
        try:
            base = preview.compose_layers(orig, {}, card_id=cid, text=False, full=False)
        finally:
            preview.SKIP_STATIC_BG = prev_skip
        mask = preview.person_mask(cid)
        # 卡框/名字/星级/队徽这一层是**静态**的：只在透明画布上画一次，之后每帧直接 alpha 叠加。
        # 逐帧跑 render() 要 30+ ms/帧，这样降到 1~2 ms（75 帧 1.7~3.6 s → 0.2~0.4 s）。
        from PIL import Image
        overlay = render.render(Image.new("RGBA", (240, 340), (0, 0, 0, 0)), cid, (240, 340), row=row)
        out = []
        for frame in frames:
            if mode == "背景":
                canvas = ap.composite_behind(base, frame, mask)
            else:
                canvas = ap.composite(base, frame, ap.OVERLAY_BLEND)
            canvas.alpha_composite(overlay)
            out.append(canvas)
        _anim_mem[cid] = (out, layer, mode)
        while len(_anim_mem) > 2:             # 只留最近 2 张（一张约 24 MB）
            _anim_mem.pop(next(iter(_anim_mem)))
        # 顺手把第 0 帧存成静态高精度缓存，之后关掉动效不用再合成一遍
        try:
            target = full_cache_path(str(cid))
            if not target.is_file():
                ART_CACHE.mkdir(parents=True, exist_ok=True)
                tmp = target.with_name(target.name + ".tmp.png")
                out[0].convert("RGBA").save(tmp)
                tmp.replace(target)
                prune_art_cache(keep=target.name)
        except OSError:
            pass
        return out, layer, mode


def _cue_run(pattern, out):
    """跑 cue4parse 导出，返回**本次运行新写出**的 PNG 列表。

    2026-11-27 加固：旧实现 `rmtree(ignore_errors=True)` 清不掉也继续跑，cue4parse
    写失败时会把上一次的旧 PNG 当结果交回来，现场表现成各种离奇错误（例如报
    PermissionError 在 copy2 上）。现在：清不掉直接报错；只认本次运行之后写出的文件。
    注意**空列表是合法结果**（该卡没资源），调用方靠它走下一级回退。
    """
    # V3 需要 -g GAME_UE5_7 + studio\tools\asset-decoder\*.usmap；统一由共享库给参数。
    render_root = STUDIO / "src" / "shared" / "base" / "card-render"
    if not (HERE / "cardrender").is_dir() and render_root.is_dir() and str(render_root) not in sys.path:
        sys.path.insert(0, str(render_root))
    try:
        from cardrender import cue_env
        cue_tool = cue_env.cue_dir()
        exe = cue_env.cue_exe()
        cue_args = cue_env.args()
    except Exception:
        cue_tool = ROOT / "studio" / "tools" / "asset-decoder"
        exe = cue_tool / "cue4parse.exe"
        cue_args = ["-g", "GAME_UE5_7"]
        um = ROOT / "studio" / "tools" / "asset-decoder" / "eFootball-6.2.usmap"
        if um.is_file():
            cue_args += ["-m", str(um)]
    key = _cue_key()
    if not key:
        raise RuntimeError("主手册里找不到 AES key")
    try:
        ART_CACHE.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        raise RuntimeError("导出目录不可写（%s）：%s" % (ART_CACHE, e))
    if out.exists():
        shutil.rmtree(out, ignore_errors=True)
        if out.exists():
            raise RuntimeError("清不掉旧的导出目录（被占用或没有写权限）：%s" % out)
    started = time.time()
    cmd = [str(exe), "-i", str(ROOT / "game"), "-k", key, *cue_args,
           "-p", pattern, "-o", str(out), "-f", "png"]
    r = subprocess.run(cmd, cwd=str(cue_tool), capture_output=True, text=True,
                       encoding="utf-8", errors="ignore", timeout=180,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    lines = ((r.stdout or "") + (r.stderr or "")).strip().splitlines()
    _cue_last["out"] = lines[-1].strip() if lines else ""
    if r.returncode != 0:
        raise RuntimeError("cue4parse 退出码 %s：%s" % (r.returncode, _cue_last["out"][:200]))
    if not out.is_dir():
        return []
    return [p for p in out.rglob("*.png") if p.stat().st_mtime >= started - 1]


def _png_is_black(path):
    """识别纯黑/近黑底图：部分设计码的 f01 层是黑底（不是卡面），
    导出后直接贴出来就是黑卡。"""
    try:
        from PIL import Image, ImageStat
        im = Image.open(path).convert("RGBA")
        n = im.width * im.height
        transparent = sum(im.getchannel("A").histogram()[:16]) / n
        if transparent > 0.05:
            return False
        return ImageStat.Stat(im.convert("L")).mean[0] < 12
    except Exception:
        return False


def _pick_cardface(pngs):
    """优先 <卡号>_l（大图，通常是卡面/抠图），其次 _f01_、_m01_、最大图；
    纯黑层（部分设计码的 f01）直接排除。"""
    usable = [p for p in pngs if not _png_is_black(p)]
    pool = usable or pngs

    def score(p):
        n = p.name.lower()
        if n.endswith("_l.png"):
            return (4, p.stat().st_size)
        if "_f01_" in n:
            return (3, p.stat().st_size)
        if "_m01_" in n:
            return (2, p.stat().st_size)
        return (1, p.stat().st_size)
    return max(pool, key=score)


def _cutout_white(img):
    """白底人像 -> 抠图：只从画面边缘把连通的近白区域变透明（不碰人物里面的白色球衣）。

    自制卡/工坊立绘常常是「白底人像」，直接当整张卡面贴会是一块白板；
    抠出来后交给 render_rendered_card 的「抠图」分支，就会铺到卡种渐变 + 卡框上（和官方卡同一条逻辑）。
    边缘不是白的（已经是成卡图）就原样返回。
    """
    from PIL import Image
    img = img.convert("RGBA")
    w, h = img.size
    px = img.load()

    def whiteish(x, y):
        r, g, b, a = px[x, y]
        return a > 8 and r >= 235 and g >= 235 and b >= 235

    edge = [(x, 0) for x in range(w)] + [(x, h - 1) for x in range(w)] + \
           [(0, y) for y in range(h)] + [(w - 1, y) for y in range(h)]
    hits = sum(1 for p in edge if whiteish(*p))
    if hits < len(edge) * 0.6:
        return img                     # 边缘不是白底：当成成卡图，别动
    seen = bytearray(w * h)
    stack = [p for p in edge if whiteish(*p)]
    while stack:
        x, y = stack.pop()
        i = y * w + x
        if seen[i]:
            continue
        seen[i] = 1
        if not whiteish(x, y):
            continue
        px[x, y] = (255, 255, 255, 0)
        if x > 0:
            stack.append((x - 1, y))
        if x + 1 < w:
            stack.append((x + 1, y))
        if y > 0:
            stack.append((x, y - 1))
        if y + 1 < h:
            stack.append((x, y + 1))
    return img


def export_workshop_art(card_id):
    """自制卡：从工坊容器读立绘，存进 art-cache 当原始卡面（show_art 再套框叠字）。"""
    try:
        import workshop_art
        img = workshop_art.load_card_art(card_id)
        if img is None:
            if not workshop_art.available():
                raise RuntimeError("找不到工坊容器或它的索引（work\\ef27-card-tool）")
            raise RuntimeError("工坊容器里没有这张卡的立绘")
        ART_CACHE.mkdir(parents=True, exist_ok=True)
        target = art_cache_path(str(card_id))
        try:
            _cutout_white(img).save(target)
        except OSError as e:
            raise RuntimeError("写不进卡面缓存（%s）：%s" % (target.parent, e))
        return target
    except Exception as e:
        log("导出工坊立绘失败 %s：%s" % (card_id, str(e)[:200]))
        raise


def export_custom_art(card_id):
    """自制卡兜底：跟官方卡一样用 cue4parse 导出（工坊容器在 ~mods 里，同样能被扫到）。"""
    try:
        from PIL import Image
        cid = str(card_id)
        out = ART_CACHE / ("export-" + cid)
        pngs = _cue_run("*Thumbnail/Player/Variation2022/*%s_*" % cid, out)
        if not pngs:
            pngs = _cue_run("*Thumbnail/Player/%s_*" % cid, out)
        if not pngs:
            raise RuntimeError("工坊容器里没有这张卡的立绘；cue4parse 末行：%s"
                               % (_cue_last["out"] or "无输出"))
        png = _pick_cardface(pngs)
        img = _cutout_white(Image.open(png))
        ART_CACHE.mkdir(parents=True, exist_ok=True)
        target = art_cache_path(cid)
        try:
            img.save(target)
        except OSError as e:
            raise RuntimeError("写不进卡面缓存（%s）：%s" % (target.parent, e))
        return target
    except Exception as e:
        log("导出工坊原画失败 %s：%s" % (card_id, str(e)[:200]))
        raise


def export_official_art(resource):
    """按卡号导出官方卡面 PNG；无 Variation2022 资源时退回普卡头像（低28位）。"""
    try:
        out = ART_CACHE / ("export-" + resource)
        pngs = _cue_run("*Thumbnail/Player/Variation2022/*%s_*" % resource, out)
        if not pngs:
            try:
                base = int(resource) & 0xFFFFFFF
            except ValueError:
                base = None
            if base:
                pngs = _cue_run("*Thumbnail/Player/%d_*" % base, out)
        if not pngs:
            raise RuntimeError("导出 0 个 PNG（该卡无官方卡面资源）；cue4parse 末行：%s"
                               % (_cue_last["out"] or "无输出"))
        png = _pick_cardface(pngs)
        if _png_is_black(png):
            raise RuntimeError("导出图是纯黑底（该设计码的 f01 层无卡面），改用模拟卡面")
        target = art_cache_path(resource)
        try:
            shutil.copy2(png, target)
        except OSError as e:
            raise RuntimeError("写不进卡面缓存（%s）：%s" % (target.parent, e))
        return target
    except Exception as e:
        log("导出原画失败 %s：%s" % (resource, str(e)[:200]))
        raise


def render_rendered_card(png_path, row):
    """官方卡面 PNG -> 预览图。
    - 完整卡面（240×340 等设计图）直接等比缩放到高度 340
    - 头肩抠图（带透明底）则叠在配色渐变上再套卡框
    """
    from PIL import Image
    cardface = _load_cardface()
    w, h = 240, 340
    art = Image.open(png_path).convert("RGBA")
    alpha = art.getchannel("A")
    transparent_ratio = sum(1 for v in alpha.getdata() if v < 16) / float(art.width * art.height)
    if transparent_ratio > 0.2:      # 抠图：渐变 + 卡框
        ca, cb = cardface.colors(row.get("type") or "")
        canvas = Image.new("RGBA", (w, h))
        px = canvas.load()
        for y in range(h):
            for x in range(w):
                t = (x / w + y / h) / 2.0
                px[x, y] = (int(ca[0] + (cb[0] - ca[0]) * t),
                            int(ca[1] + (cb[1] - ca[1]) * t),
                            int(ca[2] + (cb[2] - ca[2]) * t), 255)
        scale = min(w / art.width, (h * 0.92) / art.height)
        aw, ah = max(8, int(art.width * scale)), max(8, int(art.height * scale))
        art = art.resize((aw, ah), Image.LANCZOS)
        canvas.alpha_composite(art, ((w - aw) // 2, h - ah - int(h * 0.05)))
        _hide_badge(cardface)
        dec = cardface.decorate_card(canvas, row.get("type") or "", (w, h),
                                     {"ovr": row.get("ovr"), "position": row.get("position"),
                                      "name": row.get("name")},
                                     boosters=bool(row.get("boosters")),
                                     card_id=row.get("card_id"))
        return draw_stars(dec, row)
    # 完整卡面：等比缩放到高 340，居中，再叠加 payload 元素（OVR/位置/名字/稀有度）
    scale = min(w / art.width, h / art.height)
    aw, ah = max(8, int(art.width * scale)), max(8, int(art.height * scale))
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    img.alpha_composite(art.resize((aw, ah), Image.LANCZOS), ((w - aw) // 2, (h - ah) // 2))
    out = Image.new("RGB", (w, h), (14, 16, 22))
    out.paste(img, (0, 0), img)
    return draw_stars(_overlay_payload(out.convert("RGBA"), row, cardface), row)


def _overlay_payload(img, row, cardface):
    """在卡面上叠加卡面要素（位置/字号与 decorate_card 布局一致）。"""
    from PIL import ImageDraw
    w, h = img.size
    d = ImageDraw.Draw(img)
    ow, sh = (0, 0), (2, 2)   # 白字 + 轻阴影

    def text_xy(x, y, txt, font, fill=(255, 255, 255, 255)):
        d.text((x + sh[0], y + sh[1]), txt, font=font, fill=(0, 0, 0, 180))
        d.text((x, y), txt, font=font, fill=fill)

    ovr = str(row.get("ovr") or "")
    if ovr:
        text_xy(int(0.04 * w), int(0.02 * h), ovr,
                cardface._font("msyhbd.ttc", max(12, int(0.16 * h))))
    pos = (row.get("position") or "").strip()
    if pos:
        text_xy(int(0.065 * w), int(0.235 * h), pos[:3],
                cardface._font("msyhbd.ttc", max(7, int(0.065 * h))))
    name = (row.get("name") or "")[:20]
    if name:
        vt = cardface._vertical_text(name, cardface._font("msyhbd.ttc", max(9, int(0.075 * h))),
                                     (255, 255, 255, 255))
        if vt is not None:
            img.alpha_composite(vt, (int(0.07 * w), int(0.45 * h)))
    return img


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] in ("--version", "-V"):
        print("ef27 加卡器 v%s（%s）" % (VERSION, VERSION_DATE))
    elif len(sys.argv) > 1 and sys.argv[1] == "--add":
        added, skipped, missing, failed, bk = add_cards(sys.argv[2:])
        print("added", added, "skipped", skipped, "missing", missing,
              "failed", failed, "backup", bk.name)
    elif len(sys.argv) > 1 and sys.argv[1] == "--dry":
        con = connect(readonly=True)
        try:
            for cid in sys.argv[2:]:
                p = build_payload(cid, con)
                print(cid, p.get("name") or "（无名）", "上限", p["level_info"]["level_limit"],
                      "基准", len(p["_careerplan_base_parameters"]),
                      "能力", len(p["parameters"]), "rarity", p.get("default_rarity"))
        finally:
            con.close()
    elif len(sys.argv) > 1 and sys.argv[1] == "--repair":
        fixed, checked = repair_added()
        print("fixed", fixed, "checked", checked)
    elif len(sys.argv) > 1 and sys.argv[1] == "--max-level":
        args = sys.argv[2:]
        all_players = len(args) == 1 and args[0] == "all"
        ids = None if (all_players or not args) else args
        res = max_level_players(ids=ids, all_players=all_players)
        bk = res.get("backup")
        print("maxed", res.get("changed"), "skipped", res.get("skipped"),
              "backup", bk.name if bk else None)
    elif len(sys.argv) > 2 and sys.argv[1] in ("--hide", "--unhide"):
        if sys.argv[1] == "--hide":
            total, added, removed = update_hidden(add_ids=sys.argv[2:])
        else:
            total, added, removed = update_hidden(remove_ids=sys.argv[2:])
        print("hidden total", total, "added", added, "removed", removed)
    elif len(sys.argv) > 1 and sys.argv[1] == "--hidden":
        print("hidden total", len(hidden_cards()))
    elif len(sys.argv) > 1 and sys.argv[1] == "--edits":
        recs = read_edits()
        print("改队记录 %d 条" % len(recs))
        for e in recs:
            print("  %-16s serial=%-8s 俱乐部 %s→%s 联赛 %s→%s" % (
                e.get("card_id"), e.get("serial"), e.get("club_before"), e.get("club_after"),
                league_label(e.get("league_before")), league_label(e.get("league_after"))))
    elif len(sys.argv) > 1 and sys.argv[1] == "--revert-edit":
        stats, bk, total, gone = revert_edits()
        print("删卡", stats, "记录", total, "已不存在", gone, "备份", bk.name if bk else None)
    elif len(sys.argv) > 2 and sys.argv[1] == "--add-club":
        key = resolve_club(sys.argv[2])
        if not key:
            sys.exit("认不出这个俱乐部：%s（可用 id 或英文队名）" % sys.argv[2])
        added, skipped, missing, failed, bk = add_cards(sys.argv[3:], club_key=key)
        print("added", added, "skipped", skipped, "missing", missing,
              "failed", failed, "backup", bk.name if bk else None)
    elif len(sys.argv) > 1 and sys.argv[1] == "--list":
        for r in load_rows()[:20]:
            print(r["card_id"], r["name"], r["type"], r["ovr"], r["design_code"])
    else:
        from addcard_ui import gui
        gui()
