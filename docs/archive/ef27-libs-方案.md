> 2026-12-12 注：card-lab 已并入 `work\ef27-player-workshop\`（CLI = `工坊CLI.cmd`），下文 `work\ef27-card-lab\*` 路径为历史记录。

# 一层依赖整改方案（2026-12-11）


> **状态：2026-12-11 已按此执行（阶段 1–4 完成）**，最终结构见 work\项目依赖关系.md。
> 目标：**工具只依赖底座，最多一层**；工具之间不再互相 import。
> 状态：只出方案，**尚未改任何代码**。

## 1. 现状违规（5 条）

| # | 谁 → 谁 | 现状 | 触发点 |
|---|---|---|---|
| 1 | card-lab → **add-card** | `cardlab_store._ac()` 调 `addcard.add_cards` / `remove_added` | 存档三行、serial 分配、备份 |
| 2 | card-lab → **coach-link** | `_lp()` 调 `live_publish.publish` | 发布 live cpk |
| 3 | local-mods → **coach-link** | `_live_publish()` / `_cle()` | 发布 + 联动编解码 |
| 4 | coach-editor → **local-mods / coach-link / mod-pack** | `app\vendor\` 是副本 | 打包自包含 |
| 5 | card-redraw → **movie-pack** | `redraw_movie.py` → `movielib` | 整期换影片 |

## 2. 目标结构

```
work\ef27-base\                     ← 2026-12-11 阶段 1 已建：唯一共享层
  card-render\                      ← 原 ef27-card-render（cardrender 包 + 索引/配色/frames）
  mod-pack\                         ← 原 ef27-mod-pack（modpack 包 + templates + pack.py）
  movie-pack\                       ← 原 ef27-movie-pack（movielib/moviepak/cli + 影片工具.cmd）
  libs\                             ← 原 ef27-local-mods（local_mods.py + reapply.py + components）
  bin\                              ← cue4parse\、retoc\（从 client-temp 复制）
  live_publish.py                   ← 待阶段 3：从 ef27-coach-link 提出来
  savekit.py                        ← 待阶段 4：从 ef27-add-card 抽出（存档侧）

底座（layer 0，工具只准 import 这些）
  runtime\native_cpk.pyd
  work\ef27-base\card-render\        （import cardrender 时 sys.path 指这里）
  work\ef27-base\mod-pack\           （import modpack 时 sys.path 指这里）
  work\ef27-base\libs\               （live_publish / local_mods / savekit）
  work\ef27-base\movie-pack\         （import movielib 时 sys.path 指这里）

过渡：old 路径（work\ef27-card-render 等 5 个）现在是 NTFS junction，
阶段 4 改完 import 后删掉。

工具（layer 1，只 import 上面底座，彼此不 import）
  ef27-add-card · ef27-card-lab · ef27-card-redraw（含 card-tool）· ef27-coach-editor（含 coach-link）
```

## 3. 逐处改动

| 文件 | 改什么 |
|---|---|
| `work\ef27-base\libs\live_publish.py`（阶段 3 新建） | 从 `ef27-coach-link` 移入实现；旧文件留 8 行 shim（按路径 exec 实现，避免自引用） |
| `work\ef27-base\libs\savekit.py`（阶段 4 新建） | 从 `addcard.py` 抽 `seed_save` / `add_to_team` / `remove_from_team` / `_backup_save` / `_connect` / `managed_ids` / `team_ids`（约 200 行），并把 `add_cards` 的插入逻辑（serial、bump、payload）一并搬进来 |
| `work\ef27-coach-editor\app\coach_link_edit.py` | 阶段 3 从 `ef27-coach-link` 移入（与现有 vendor 副本同字节，只留一份） |
| `work\ef27-card-lab\cardlab_store.py` | `_lp()` → `from live_publish import publish`（sys.path 指 `ef27-base\libs`）；`_ac()` 的三处调用换成 `savekit.*`；sys.path 去掉 `work\ef27-add-card` |
| `work\ef27-base\libs\local_mods.py` | `_live_publish()` / `_cle()` 改为从同目录取 |
| `work\ef27-card-redraw\redraw_movie.py` | `import movielib` 前插 `work\ef27-base\movie-pack` |
| `work\ef27-base\movie-pack\cli.py` | 同样从 `ef27-base` 定位（已在本目录，仅路径常量调整） |
| `ef27-coach-editor\同步依赖.py` | vendor 源改为 `work\ef27-base\libs\{live_publish}.py` + 本地 `coach_link_edit.py` + `work\ef27-base\mod-pack\modpack` |
| `ef27-coach-editor\app\coach_store.py` | sys.path 优先 base，其次 vendor（保持发行包自包含） |

## 4. 兼容与回滚

- 旧位置一律留 **shim**（`from ef27_libs.X import *`），任何遗漏的旧 import 仍能跑。
- 回滚：把 shim 换回实现、删 `ef27-libs` 即可，不影响数据/存档。
- `card-tool` 已冻结：**不改**，它只 import cardrender 垫片，仍是一层。

## 5. 验证清单（改完跑一遍）

| 工具 | 命令 | 期望 |
|---|---|---|
| card-lab | `cardlab.cmd list` / `verify` / `status` | 三态正常、verify 全 OK |
| local-mods | `python -B reapply.py --status` | 组件/哈希一致 |
| coach-editor | 启动 GUI 冒烟 + `打包.py --dry`（若有） | 能读表、vendor 齐全 |
| movie-pack | `python -B cli.py status --scan`（或 `info`） | 不报 ImportError |
| card-redraw | 双击启动，切一张卡预览 | 不报 ImportError |
| add-card | `python -B addcard.py --version` / `--list` | 正常 |

## 6. 工作量与风险

- 约 **1–2 小时**（不含 GUI 手动冒烟）；改动集中在 8 个文件 + 1 个新目录。
- 主要风险：`sys.path` 顺序（libs 必须在工具前）、`savekit` 抽取时漏掉 serial/bump 逻辑、vendor 同步后发行包路径。
- 建议顺序：先 `live_publish`/`coach_link_edit`/`movielib`（纯搬 + shim，风险低）→ 再 `savekit`（有逻辑搬家，需回归）→ 最后 vendor 同步。
