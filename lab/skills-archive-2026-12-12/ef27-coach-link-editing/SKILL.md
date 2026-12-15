---
name: ef27-coach-link-editing
description: ef27offline 教练联动（心有灵犀）与增能修改：教练修改器 v0.5.1（已并入原 coach-link 的编辑逻辑，live_publish 在 ef27-base\libs）、改存档/改 cpk/哈希登记同步/自定义联动/验证与回滚。
whenToUse: 要给教练换 Link1/Link2、换增能、新建自定义联动，或排查「改了没生效 / 被网关拦 / 编辑器提示不在联动表里 / 详情面板不刷新」。
---

> 技能目录：[`../README.md`](../README.md)。联动/增能的**编码**只在
> `efootball-coach-link-reverse-engineering` 里维护，本篇只讲「怎么改、怎么发、怎么验」。

# 教练联动 / 增能 修改

## 事实底稿（2026-12-10 实机验证）

| 事实 | 证据 |
|---|---|
| 存档 `coaches.json` 的 `ability_id` 四槽 = `[增能1, 增能2, Link1, Link2]` | 编辑器与命令行都按这个顺序读写 |
| **客户端读 dt870**（不是 dt200） | 增能 944 改 +5、dt200 改回 +2，游戏仍显示 +5 |
| 联动/增能的**文案按 id 写死** | 改表后文字不变；能验的只有触发条件与行为 |
| 表在 `dt870`/`dt200` 的 `common/etc/pesdb/CoachLink.bin`（8 B/条）、`CoachBooster.bin`（4 B/条） | `runtime/native_cpk.pyd` 可直接读写 |
| 改 dt200 不用动哈希，但它的表**被 dt870 覆盖** | 12-04 与 12-10 两轮一致 |

编码（位域、位置位表、增能 amount/attribute）见 `efootball-coach-link-reverse-engineering`。

## 三种改法（按风险从低到高）

1. **只改存档**：把 Link1/Link2 指向表里已有的 id，不动任何包。最稳，随时可回滚。
2. **改已有联动的定义**：同一个 id，改核心/关键风格与位置。要写 dt870 + dt200 并发布。
3. **新建自定义联动**：id 1–1023（常用 1004 起），追加一条记录。同样要发布。

2/3 都走同一条发布链（见下），改完必须重启游戏。

## 发布链（绕开网关完整性校验）

网关比对的是 **live cpk（dt870）的 SHA256 与登记哈希**。把「盘上的包」和「登记」一起换掉即可：

1. 写 `game\cpk\dt870_console_win.cpk`（和 `dt200_console_all.cpk`，可选）；
2. 复制到 `game\ProgramData\KONAMI\eFootball\ST\Download\dt870_console_win.cpk`；
3. 复制到 `data\studio\pc-native\releases\d1295335996c49f384825664e6d5da44\dt870_console_win.cpk`；
4. 更新 `data\gateway\pc-installed.json` 的 `live_cpk_sha256`；
   更新 `…\d129…\manifest.json` 的 `live_source_sha256` / `live_cpk_sha256` / `live_cpk_bytes`。

`pc-installed.json` 与 release 的 `manifest.json` **都不在** `release-startup.txt` /
`release-manifest.json` 清单里（只有 `data/gateway/growth-series.json` 和
`runtime/pc_growth_gateway.pyd` 等被哈希锁死，别去改它们）。

## 一键脚本

```powershell
# 看编码（dry-run）
.\python\python.exe -B work\ef27-lab\coach-link-probes\set_link_live.py --id 1006 --src 18 --src-pos LWF,RWF --tgt 1 --tgt-pos CF

# 真写：dt870+dt200 → 同步三份 → 更新登记
.\python\python.exe -B work\ef27-lab\coach-link-probes\set_link_live.py --id 1006 --src 18 --src-pos LWF,RWF --tgt 1 --tgt-pos CF --apply

# 顺手把某个教练的 Link1（slot 2）/ Link2（slot 3）指过去
... --coach 607162 --slot 2 --apply
```

- `work\ef27-base\libs\live_publish.py`：只做发布（`publish()` / `publish(dry_run=True)`），
  可被其它脚本复用；
- 写盘前会自动备份到 `_data\backups\`（`*.coachlink-*.bak`、`my-team.sqlite3.coachlink-*.bak`）；
- 改 cpk 前**必须完全退出游戏与网关**，否则文件被占用。

## 编辑器（`Trians\efb27-player-editor\editor.py`）

「替换心有灵犀」页：

- 下拉最后一项 **「自定义联动…（写入 cpk）」**：弹窗选编号、核心风格/位置、关键风格/位置、双人勾选；
- 点「保存」时：先 `require_game_closed()` → 写 dt870/dt200 → 发布 → 清缓存回读 → 再写存档槽位；
- 普通联动选择仍只改存档 `ability_id`。

「增能替换」页：只改存档 `ability_id[0]/[1]`（换用已有增能）；**改增能数值**（如 +2→+5）
要改 `CoachBooster.bin`，当前没有编辑器入口，用下面这段思路或临时脚本：

```python
# 4 字节/条：id(10) | amount(5)<<10 | attribute(5)<<15
# 找到 id == 944 的记录，把 amount 换成 5，wrap + cpk.replace 后写回
```

（现成实现：`work\ef27-gateway-clone\patch_booster.py`，改完记得跑 `live_publish.publish()`。）

## 验证

- 增能：教练页数字（+5 就是生效）；
- 联动：看触发条件/实战行为，**不要看文案**（文案按 id 写死）；
- 文件级：三份 dt870 哈希一致、`pc-installed.json` 的 `live_cpk_sha256` 与之一致；
- 重启游戏后才生效。

## 回滚

| 改了什么 | 怎么回滚 |
|---|---|
| cpk | 拷回 `_data\backups\*coachlink-*.bak` / `*.editor-*.bak`，再跑一次 `live_publish.publish()` 让登记跟上 |
| 哈希登记 | `_data\backups\dt870-hash-test-*\pc-installed.json` / `manifest.d129.json` |
| 存档 | 编辑器快照（`Trians\efb27-player-editor\experiments\backups\coach-links-*.sqlite3`）或命令行 `.bak` |

回滚 cpk 后如果登记还是新哈希，启动会提示「需要更新」——记得把登记也回滚（或再发布一次）。

## 坑

- **`coach_link_catalog` 有 `@lru_cache(maxsize=1)`**：写入新联动后必须 `cache_clear()`，
  否则编辑器会报「不在当前联动表里」（2026-12-10 修，页面打开与写入后都清）。
- 联动文案是静态文本，改表不会改字。
- `Download` / `data\studio` 写入在 DSH 沙箱下需要 `danger-full-access`；
  游戏运行时文件被占用，必须退出。
- **官方更新会覆盖 dt870**，届时重跑 `set_link_live.py --apply` 或 `live_publish.publish()`。
- dt200 改了不用同步哈希，但会被 dt870 覆盖；只改 dt200 等于没改。

## 待办（2026-12-10 记录）

- **新建联动在游戏里「名称/描述为空、跑位示意图不显示」**：自定义 id（1004/1006/1008/1009）
  功能可用，但游戏 UI 里名称与说明是空字符，跑位示意图也不出来。
  原因推测：文案与示意图按 link id 去固定文本/图集表取，新 id 没有对应条目。
  - 待查：文本表在哪个 cpk（`dt261_*` 那类）、键结构是什么、能否为新 id 插入条目；
  - 备选：复用已有 id 覆盖其内容（有文本，但会与其它教练共用同一条目）；
  - 验收：进教练页能看到名称/描述、跑位示意图正常渲染。

## 教练修改器（独立工具，v0.5，2026-12-11）

从球员修改器里拆出来的独立 GUI：`work\ef27-coach-editor\`，入口
**`work\ef27-coach-editor\打开教练修改器.cmd`**（不在项目根目录；启动器只在各自 work 包内）。
自包含：程序在 `app\`，依赖在 `app\vendor\`（local_mods / live_publish / coach_link_edit / modpack 副本，
`同步依赖.py` 刷新），`打包.py` 出 `_dist\ef27-coach-editor-v<版本>\` + `.zip`（**发行只许跑这个脚本**）。

界面：左侧教练列表 + 搜索；右上头像/能力槽/战术摘要；页签顺序 **战术 / 增能 / 联动**
（选中的页签字更大、padding 更大）。

| 页签 | 能力 | 落点 |
|---|---|---|
| 战术 | 6 项熟练度 0~99 | 存档 `coaches.json` 同名字段 |
| 增能 | 替换槽位；**新建增能**（编号区间内空号）；**修改增能**（滚动列表，改加成量/属性） | 槽位 → 存档 `ability_id[0]/[1]`；新建/修改 → cpk `CoachBooster.bin` + 组件 |
| 联动 | 替换槽位；**新建联动**（风格 + 受风格约束的位置下拉）；**修改联动** | 槽位 → `ability_id[2]/[3]`；新建/修改 → cpk `CoachLink.bin` + 组件 |

要点：

- **编号区间**：增能/联动各一行，默认都是 1010–1020；**默认灰掉锁住**，勾选「解锁」（悬停有提示）才能改。
  新建只能从区间内空号里选（下拉），默认「上次新增 +1」，记在 `_data\settings.json`，越过区间尾绕回。
- **「只改我自己加的」开关**（默认勾选）：修改对话框只列组件里我们管的 id；取消勾选才能改原生/作者条目。
  改原生条目会先 `detach()` 把该 id 从旧组件摘掉，避免同 id 两组件给不同值而冲突。
- **联动位置只能选风格允许的**：来自 `native-playing-styles.json` 的 `positions` ∩ `coach_link_edit.GROUPS`；
  **没有「不限」**，GK 风格固定显示 `GK`（编码为空位置位）。原记录超出允许时显示「（当前，超出允许）」。
- **联动效果**：原生 1–32 用 `native-coach-links.json`（跳过 `Dummy` 占位）；
  其余按「核心风格 +4 / 关键风格 +4 / 位置每重合 +2，≥4 才算」找最近的模板，显示成
  `突破传球（同类 突破传球A）`，实现见 `app\coach_store.py` 的 `infer_effect()`。
- **头像预览**：`/Game/Assets/ui/Data/Symbol/Coach/coach_<coach_id>_.uasset`；
  `导出头像.py` 调 cue4parse 导出 291 张到 `_data\cue`（89 位教练覆盖 81 位），
  没有明文的再退回明文容器现场解码（`PF_B8G8R8A8` 切尾部像素、`PF_DXT5` 套 DDS 头）。
  **cue4parse 必须带 `-g GAME_UE4_26`**，否则会在 `global_console_win.utoc` 上报
  `Couldn't find chunk 0x00000000 | 5` 退出；它是第三方只读解析库，不是游戏原生工具。
- **启动参数**：`pythonw -I -B`，**不能加 `-S`**（`-S` 砍掉 site-packages，PIL 没了头像会「解码失败」）。
- **目录定位（学加卡器，2026-12-11 重写）**：**启动器 `.cmd` 自己找**——读 `app\root-path.txt` →
  往上 6 层找 `python\pythonw.exe` → PowerShell 弹窗选游戏根并写回 `root-path.txt` → 报错。
  Python 侧 `coach_store.pick_root()` 同一顺序（判据换成存档 `data\gateway\my-team.sqlite3`：
  环境变量 → root-path.txt → 上 6 层 → 弹窗 → 静默模式兜底）。解析结果写进 `EF27_GAME_ROOT`，
  vendor 里的 local_mods / live_publish / coach_link_edit 共用同一个根。
  两个启动器的写法照抄加卡器：`setlocal enabledelayedexpansion`、**不用括号块包 if/for**、
  `root-path.txt` 不进发行包（`打包.py` 已排除）。
- **发行**：`_dist\ef27-coach-editor-v0.5\` + `efb27-coach-editor-v0.5.zip`（约 52 KB / 13 文件），
  **只由 `打包.py` 生成**；包里只放面向用户的 **`使用说明.txt`**（开发 README 不进包，
  缺 `使用说明.txt` 时打包直接报错）；`root-path.txt`、`_tmp`、`__pycache__` 不进包。

### 组件化（跨作者更新）

新增/修改的 cpk 条目都落成 `work\ef27-base\libs\components\` 里的组件
（`custom-booster-<id>.json` / `custom-link-<id>.json`），由 `启动养成版-自动应用改动.cmd`
（在 `work\ef27-base\libs\` 内）在启动前重放 + 同步三份副本与两处哈希登记；
作者更新覆盖 dt870 后自动恢复。**组件格式 / 更新流程 / 停用回滚 / 边界统一写在
`work\ef27-coach-editor\README.md` 的「cpk 改动怎么跨作者更新」一节**（2026-12-11 整合；
旧 `ef27-local-mods\README.md` 已于 2026-12-11 删除，内容全在这份 README）。

## 相关

- 编码与逆向：`efootball-coach-link-reverse-engineering`
- 网关校验整体说明：`ef27-growth-modding` 的「网关完整性校验」一节
- 实验记录：`work\ef27-lab\coach-link-probes\changes.md`、`work\ef27-gateway-clone\README.md`
