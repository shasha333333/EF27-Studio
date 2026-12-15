# ef27-coach-link-editing 历史记录

> 旧版 SKILL.md 与合并进来的内容都归档在这里；SKILL.md 只留当前规则。


---

## 归档：ef27-coach-link-editing 旧 SKILL.md（重构前全文）（2026-12-12 重构时从 SKILL.md 移入）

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


---

## 归档：efootball-coach-link-reverse-engineering（散装 skill）（2026-12-12 重构时从 SKILL.md 移入）

---
name: efootball-coach-link-reverse-engineering
description: eFootball 教练联动与增能：CoachLink / CoachBooster 编码、位置位表、编辑器两页的数据来源、校验与旧实验证据。
whenToUse: 要解码/构造 CoachLink 或 CoachBooster 记录、查位置位与风格 id、理解编辑器「替换心有灵犀 / 增能替换」的数据来源时；具体改包发布流程看 ef27-coach-link-editing。
---

> 技能目录：[`README.md`](README.md)。跨领域时按目录里的职责边界选主文档。

# eFootball 教练联动 / 增能 编辑

ef27offline 养成版里，教练的四个能力槽（`ability_id`）就是：

```text
[0] 增能 1     [1] 增能 2     [2] Link 1     [3] Link 2
```

这个技能记录四件事：

1. 这四个值分别指向哪张表、怎么解码；
2. 哪些改动能进游戏（只改存档），哪些会触发作者网关校验（改 cpk）；
3. 编辑器里「替换心有灵犀 / 增能替换」两个页面怎么用、怎么扩展；
4. 命令行工具与回滚方式。

## 权威数据源

| 用途 | 路径 | 说明 |
|---|---|---|
| 存档（唯一可写） | `data\gateway\my-team.sqlite3` | `coaches` 表：`coach_id / serial / json`，`json.ability_id` 是四个槽 |
| 联动表 | `game\cpk\dt870_console_win.cpk`（退 dt200）→ `common/etc/pesdb/CoachLink.bin` | 8 字节/条，49 条（原生 32 + 作者追加 17） |
| 增能表 | 同上 cpk → `common/etc/pesdb/CoachBooster.bin` | 4 字节/条，71 条（原生 52 + 作者追加） |
| 教练记录 | 同上 cpk → `common/etc/pesdb/Coach.bin` | 176 字节/条，id 在 +0（u64），四槽在 bit 160/148/128/138 |
| 联动名字/说明/效果 | `studio\pc-resources\native-coach-links.json` | 只有原生 1–32 有 `label / description / effect` |
| 风格名 | `studio\pc-resources\native-playing-styles.json` | id → 中文风格名 |
| 增能属性名 | `studio\resources\native-coach-attributes.json` | `coach_enum` 编号 → 中文属性名（注意不是 `native_enum`） |

用 `runtime\native_cpk.pyd` 读 cpk（只读）：

```python
import sys; sys.path.insert(0, r'runtime')
import native_cpk as nc
cpk = nc.Cpk(open(r'game\cpk\dt870_console_win.cpk', 'rb').read())
data = nc.unwrap(cpk.read('common/etc/pesdb/CoachLink.bin'))
```

## 编码

### Link（8 字节/条）

```text
link_id      = record[0] | ((record[1] & 3) << 8)   # 10 位，1..1023
source_style = record[1] >> 2                        # 核心球员风格 id
target_style = record[2] & 31                        # 关键球员风格 id
位置字段     = bit21..55
bit46        = condition（双人逼抢类）
```

位置位表（32 条原生记录反推，32/32 命中）：

```text
核心: 1→34  2/3→27,39  4→36  5→23  6/7→29,41  8→44  9/10→25,48  11→31  12→38
关键: 2/3→26,37,42  4→35  5→22  6/7→30,40  8→43  9/10→24,49  12→28
```

位置编号：1=CB 2=LB 3=RB 4=DMF 5=CMF 6=LMF 7=RMF 8=AMF 9=LWF 10=RWF 11=SS 12=CF。

### Booster（4 字节/条）

```text
id        = value & 0x3FF          # 10 位，ability_id[0]/[1] 存的就是它
amount    = (value >> 10) & 31     # 加成量
attribute = (value >> 15) & 31     # 属性，用 native-coach-attributes.json 的 coach_enum
```

`attribute` 对照 `coach_enum`：1=进攻意识 2=控球 3=紧密控球 4=盘球 5=地面传球 6=空中传球
7=射门 8=定位球 9=弧线 10=头球 11=防守意识 12=抢球 13=积极性 14=脚下力量 15=速度
16=加速 17=身体接触 18=身体控制 19=跳跃 20=体力 ……（以 JSON 为准）。

## 已验证的对应关系

| 教练 | ability_id | 解码 |
|---|---|---|
| Carlo Ancelotti 933736 | `[944, 111, 493, 924]` | 进攻意识+2、控球+2；Link1 创意指挥官 AMF→偷猎者 CF（绝代双骄）；Link2 全能中场 CMF→进攻型后卫 LB/RB（左右飞翼） |
| Rafael Benitez 736020 | `[728, 282, 817, 750]` | 空中传球+2、身体控制+2；Link1 指挥官 DMF/CMF→偷猎者 CF；Link2 全能中场→自由侧翼 |
| Alex Ferguson 989711 | `[168, 891, 953, 777]` | 进攻意识+2、积极性+2；Link1 指挥官→影子前锋；Link2 影子前锋→组织型前锋 CF |
| Luis Enrique 607162 | `[720, 856, 8, 565]` | 紧密控球+1、加速+1；Link1 全能中场 CMF→偷猎者 CF；Link2 高产翼锋 LWF/RWF→偷猎者 CF |

Ancelotti 两条联动与游戏内文字逐字一致，这是硬校验；Conte 7 号、R. Rodríguez 1 号、
Chivu 5 号、Klopp 18 号与 efhub 的位置完全一致，是交叉校验。

## 什么能改、什么不能改（重要）

**只改存档 `ability_id` → 生效。** 已实机验证：把 Luis Enrique 的 Link2 从 565 改成
493（安切洛蒂 Link1），游戏内立刻显示成安切洛蒂那条联动。

**改 cpk 也能生效，但要同步哈希登记（2026-12-10 实机验证）。**
以前「改 cpk 必被网关拦」的结论只对了一半：网关校验的是 `dt870` 与登记哈希是否一致，
把「盘上的包」和「登记里的哈希」一起换掉就能过，游戏进大厅、改动生效：

- 打包：`game\cpk\dt870_console_win.cpk`；
- 同步三份：`Download\dt870_console_win.cpk`、`releases\d129…\dt870_console_win.cpk`；
- 改两处登记（都不在 `release-startup.txt` / `release-manifest.json` 清单里）：
  `data\gateway\pc-installed.json` 的 `live_cpk_sha256`、
  `releases\d129…\manifest.json` 的 `live_source_sha256` / `live_cpk_sha256` / `live_cpk_bytes`。

已验证的判据（同一轮实验）：
- `CoachBooster.bin` 里 944 的 amount 2→5，游戏教练页显示 **+5**；把 dt200 改回 2、dt870 留 5，
  游戏仍显示 +5 → **客户端读 dt870**（dt200 只当基础包）。
- `CoachLink.bin` 里 957 的核心风格 4→18，游戏内联动变为「自由侧翼 → 偷猎者」；新增自定义 id 1006
  也能出现在联动列表里。
- 注意：联动的**文案**是按 id 写死的文本，改表不改字；能验的是触发条件/行为。
- 改 dt200 不用动哈希（不被校验）；但 dt200 的表会被 dt870 覆盖，改内容优先改 dt870。

工具：

```powershell
# 一条命令：写联动定义 → 同步三份 cpk → 更新哈希登记
.\python\python.exe -B work\ef27-lab\coach-link-probes\set_link_live.py --id 1006 `
    --src 18 --src-pos LWF,RWF --tgt 1 --tgt-pos CF --apply
```

编辑器「替换心有灵犀」页的下拉里多了 **「自定义联动…（写入 cpk）」**：选风格/位置，
保存时自动写 dt870/dt200 + 同步哈希 + 改存档槽位（会先要求退出游戏）。
改 cpk 前必须完全退出游戏和网关，否则文件被占用。

其他事实：

- 游戏实际读取的 live 包在 `game\ProgramData\KONAMI\eFootball\ST\Download\dt870_console_win.cpk`，
  `game\cpk\dt870` 是源；两者 hash 不同，改 game\cpk 不一定被读。
- 原始 `originals\dt200_console_all.cpk` 的 CoachLink.bin 只有 32 条；游戏里的 49 条是作者补的。
- 存档 JSON 是紧凑格式（`{"a":1,"b":2}`，无空格）。重写时用
  `json.dumps(doc, ensure_ascii=False, separators=(",", ":"))` 才能保持字节级一致，
  以免网关的 `_personal_coach_revision` 之类校验对不上。

## 操作流程

### A. 编辑器 UI（推荐）

`Trians\efb27-player-editor\editor.py` 工具栏：

- **「替换心有灵犀」**：左侧教练列表（滚动），右侧上下两半 Link1 / Link2，
  各一个只写名字的下拉框 + 深色描述区（名称 / 触发风格位置 / 效果 / 说明）。
- **「增能替换」**：同样的布局，替换两个增能槽，描述区显示属性 / 加成 / 编号。

保存只改存档 `ability_id` 的对应两位，写前备份到
`Trians\efb27-player-editor\experiments\backups\coach-links-*.sqlite3` 或 `coach-boosters-*.sqlite3`，
写完回读校验。必须先退出游戏和网关。

代码入口：

```text
coach_link_catalog()      # 读 cpk CoachLink.bin + native-coach-links.json
coach_link_text(id)       # 多行描述
coach_link_choices()      # (名字, id)
read_coach_links()        # 读 coaches.json
write_coach_links()       # 写 ability_id[2]/[3]
coach_booster_catalog()   # 读 CoachBooster.bin + native-coach-attributes.json
coach_booster_text(id)
coach_booster_choices()
write_coach_boosters()    # 写 ability_id[0]/[1]
```

### B. 命令行工具

`work\ef27-coach-editor\app\vendor\coach_link_edit.py`：

```powershell
# 看某位教练
.\python\python.exe -B work\ef27-coach-editor\app\vendor\coach_link_edit.py --list --grep 607162

# 看某条联动
.\python\python.exe -B work\ef27-coach-editor\app\vendor\coach_link_edit.py --show-link 493

# 演练：把 607162 的 Link2 换成 493（不写盘）
.\python\python.exe -B work\ef27-coach-editor\app\vendor\coach_link_edit.py --coach 607162 --slot 3 --link 493 --apply
```

### C. 校验与回滚

- 编辑器每次保存都有 sqlite 快照；命令行工具有 `_data\backups\*.coachlink-*.bak`。
- 回滚存档：把 `coaches` 表对应教练的 `ability_id` 改回原值，或用快照覆盖。
- 回滚 cpk：把 `_data\backups` 里对应的 `.bak` 拷回原位。
- 改完要**重启游戏**；游戏/网关运行时不要写存档。

## 已知限制

- 联动表 49 条原生/作者记录；自定义 id 与自定义记录内容**现在可用**（2026-12-10 实机验证），
  前提是改完 cpk 后同步哈希登记——流程见 `ef27-coach-link-editing`。
- 非原生 id（445/489/493/565/612/623/676/727/750/777/801/817/924/953/957/967/1004…）
  没有名字/说明文本，UI 里名称与描述是**空字符**、跑位示意图也不显示（2026-12-10 记录，待办见
  `ef27-coach-link-editing`）；效果按同风格对推断（如 493 → 突破传球（同类 突破传球A））。
  游戏内文案按 id 写死，改表不改字。
- 增能表 71 条同样只认已有 id；个人教练那批是作者追加的。
- **效果文本只覆盖原生 1–32**（`native-coach-links.json` 里还有 label 为 `Dummy` 的占位条目，要跳过）。
  作者追加/自定义 id 用「风格 + 位置」最近邻推断：核心风格相同 +4、关键风格相同 +4、两侧位置每重合
  一个 +2，≥4 分才算命中，显示成 `突破传球（同类 突破传球A）`；规则实现在
  `work\ef27-coach-editor\app\coach_store.py` 的 `infer_effect()`。
- **GK 风格没有位置位**：风格 positions 只有 `GK` 的（16/17/33/34/35），联动记录里位置字段为空
  （对照 967 这条：核心 16、无位置位）。新建时界面对这类风格固定显示 `GK`，编码上等于不写位置位。
- 未解：`bit32` / `bit45`（只出现在作者追加的联动里，无原生样本）；
  联动名字/说明与 id 的完整对应（文本表里有「绝代双骄/左右飞翼/两翼齐飞/南美连线」等名字，
  但没有可靠的 id 索引）。

> 改联动/增能的操作流程（存档、cpk、哈希登记、脚本、编辑器自定义）见
> [`ef27-coach-link-editing`](ef27-coach-link-editing/SKILL.md)；本篇只保留编码与逆向事实。

## 相关文件

- 解码表：`work\ef27-lab\coach-link-probes\coach-link-table.md`
- 修改记录：`work\ef27-lab\coach-link-probes\changes.md`
- 编辑器：`Trians\efb27-player-editor\editor.py`
- 命令行工具：`work\ef27-coach-editor\app\vendor\coach_link_edit.py`（只改 cpk 记录）、
  `work\ef27-lab\coach-link-probes\set_link_live.py`（写记录 + 发布）、
  `work\ef27-base\libs\live_publish.py`（同步三份 cpk + 两处哈希登记）
- 操作流程/回滚：`ef27-coach-link-editing`
