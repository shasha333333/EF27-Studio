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
