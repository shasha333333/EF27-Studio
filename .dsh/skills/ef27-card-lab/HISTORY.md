# ef27-card-lab 历史记录

> 旧版 SKILL.md 与合并进来的内容都归档在这里；SKILL.md 只留当前规则。
>
> **2026-12-13 交接摘要（现行，详见 `work\项目依赖关系.md` 与 `work\V3迁移_阶段记录.md`）**：
> 出卡从「模板克隆」迁移为「内存 Draft + 零基线 + `lab.commit` 六段事务」；GUI 单窗口，
> 向导嵌入右侧；数据页/建模页/目标预览完成；P1-6（外观按索引）与 P1-7（payload 卡号）已修；
> 备份增加体检/保留/删除保护。真实生成测试曾写入并删卡（cpk 2e0d→504167，数据等同）；
> `20261213-160831` 备份在测试中误删、不可恢复。下一步：第二轮整改只读核对，先要 9 项问题原文。
>
> ⚠️ 归档里的字段/边界结论可能已过时：**当前解析规则以 SKILL.md 为准**；
> 文末「解析规则定稿 / 旧结论更正」「收尾」两节是最新更正记录。


---

## 归档：ef27-card-lab 旧 SKILL.md（重构前全文）（2026-12-12 重构时从 SKILL.md 移入）

---
name: ef27-card-lab
description: ef27offline 造卡命令行（cardlab）：把自制工坊卡写进游戏真正读取的 dt870（Player.bin 400B + PlayerVariationDetail 168B）、同步三份副本与两处哈希登记、补存档三行；组件式重放，跨作者更新。
whenToUse: 要新造一张球员卡、把新卡号变成游戏里能显示的卡、作者更新后把自制卡补回来，或排查「脚本说成功但游戏里没这张卡 / 卡在列表里但空白」时。
---

> 技能目录：[`../README.md`](../README.md)。跨领域按职责边界选主文档。
> 工具在 `work\ef27-card-lab\`；证据与考古在 `ef27-self-made-workshop-card`；
> 卡面在 `ef27-card-face`（自制卡 5 层模式，v0.10.9 起 GUI 支持）。

# ef27 造卡机（cardlab v0.1）

## 一分钟结论

**新卡号要游戏认，必须同时做三层**（缺一层就空白/默认值）：

1. **cpk**：`dt870_console_win.cpk` 的 `common/etc/pesdb/Player.bin` 插一条 400 B（克隆模板卡、改 `+8` 卡号与
   `88/149/210/271/332` 名字位段），`PlayerVariationDetail.bin` 追加一槽 168 B；
2. **发布**：`game\cpk` → `Download` + release 目录三份同步，改写 `pc-installed.json` 与 release `manifest.json`
   的 `live_cpk_sha256` / `live_source_sha256` / `live_cpk_bytes`（走 `base\libs\live_publish.py`）；
3. **存档**：`managed_cards`（`published-record:<id>`）+ `growth_members`（serial 0）+ `gameplayers`（实例，
   serial 由 `base\libs\savekit.py` 分配并推进 `growth_state.serial`）。

## 用法

```
cardlab.cmd add --name "ZHANG SAN" [--short ZHANGSAN] [--template 卡号] [--person N] [--no-save] [--dry-run]
cardlab.cmd adopt <卡号>       # 把已存在的自制卡登记成组件
cardlab.cmd list / status / verify
cardlab.cmd remove <卡号>      # cpk + 存档一起删（--keep-save 只删 cpk）
cardlab.cmd apply              # 作者更新整包换掉 dt870 后，把组件重放回去
```

前置：游戏与 8086 网关**完全退出**；`add` 会自动备份 cpk（`_data\backups\card-lab\`）和存档。

## 组件（跨作者更新）

`work\ef27-card-lab\components\card-<卡号>.json`，格式 `ef27-card-component-v1`：

```json
{"format":"ef27-card-component-v1","id":"card-89055610056649","card_id":89055610056649,
 "name":"Test Clone","short":"CLONE","template":89055610058935,
 "style":80,"agent":4078,"person":45001,"version":1,"enabled":true}
```

`apply` 只读组件、按模板卡重新克隆；模板卡被更新掉时自动换同设计同 agent 的另一张工坊卡。
**不保存改好的包**，所以作者更新后一条命令回来。

## 边界

- **名字只能 ASCII**（`Player.bin` 名字是定长 ASCII 字段；中文用拼音/英文）。
- **数值改不了**：新卡是整条克隆模板卡（OVR/位置/国籍/技能都跟模板）；`+16..+88` 字段语义未解。
- **卡面**：card-lab 不管卡面；要显示立绘用卡面重绘的「自制卡」模式（5 层 × 2 目录，见 `ef27-card-face` §3.7）。
- 写回后 dt870 会明显变大（36.8 MB → 约 42.3 MB，重压 `Player.bin` 的压缩率不同，功能无影响）。
- **`reapply --rebuild` 是雷**：`local_mods` 的基线里没有 card-lab 的卡，rebuild 会把它们冲掉；普通 `apply` 安全。
- 没有 AES/密钥需求；`native_cpk.pyd` + `live_publish` 就够。

## 排错

| 现象 | 先查 |
|---|---|
| 启动提示「需要更新」 | 三份 cpk 是否同一哈希、两处登记是否改全 |
| 卡在球队列表但面/数据空白 | cpk 两张表有没有这张卡（`verify`）；模板卡是否还在 |
| 卡根本不出现 | 存档三行是否齐（`list` 的 定义/实例 列） |
| 加进去升不了级 | 实例 `gameplayer_id.serial` 是否等于行 serial（`verify` 会报） |

## 实测（2026-12-11）

`add → verify → remove` 全过；模拟作者更新（从 cpk 删掉、组件保留）后 `apply` 重放并 `verify` 通过；
用户实机确认名字/数值正常显示。版本：工具 0.1，适配养成版 v2.1。


---

## 归档：ef27-self-made-workshop-card SKILL.md（2026-12-12 重构时从 SKILL.md 移入）

---
name: ef27-self-made-workshop-card
description: ef27offline 自制工坊卡（伪造卡/复刻工坊卡）：卡号位域、私有字段、四表足迹、复刻流程；2026-12-11 cpk 主表路线已打通（工具 ef27-card-lab），本文保留 12-03/12-04 只写存档时的失败证据、发布足迹（release/加密 players.json）、存档 SQL 与回滚清单。
whenToUse: 要追溯「造卡为什么以前不认 / 哪些假设被证伪 / 发布足迹与回滚」时；真正动手造卡看 ef27-card-lab，卡面看 ef27-card-face。
---

> 技能目录：[`../README.md`](../README.md)。跨领域按职责边界选主文档。
> 本篇是**「凭空造卡」这条路线**的唯一出处：结论、证据、可复用流程、被证伪的假设。
> 加卡规则见 `ef27-add-card`；卡面层与渲染见 `ef27-card-face`；`~mods` 打包见 `work\ef27-base\mod-pack`；入池见 `ef27-card-pool`。

> **2026-12-11 现状（优先读）**：cpk 主表路线**已打通**——新卡写进 dt870 的 `Player.bin`/`PlayerVariationDetail`
> + 三份副本与两处哈希登记 + 存档三行，游戏里名字/数值正常显示（工具 `ef27-card-lab`）。
> 下面 §0–§9 是 12-03/12-04 的考古记录，对应「**只写存档、不写 cpk 主表**」时的现象（空白/默认值），
> 不要当成现在的限制；§11 是 12-11 打通的做法与证据。

# 自制工坊卡（伪造卡 / 复刻工坊卡）

## 0. 一分钟结论（2026-12-03 实机验证；**只写存档时的结果，历史**）

- **工具层完全成立**：往 `managed_cards` 插一行 `published-record:<新卡号>`，加卡器就能加、能预览、能读卡面和数据。
- **游戏层不认**：进游戏后这张卡**卡面空白、数据空**，且被当成异常对象（解约不进仓库）。补了池成员、补了网关 json、装了 `~mods` 卡面，**都不改变结果**。
- 卡的「显示数据」既不在 `gameplayers.json`，也不在 `data\gateway\growth-card-previews.json` / `growth-catalogue.json`；那两个 json 是**作者 Windows 编辑器**的数据格式，不是游戏运行时读的。
- 目前**唯一被游戏认可的新球员形态出自作者的 PC 工坊编辑器**（`studio\web\*`，**未随玩家版发行**；玩家目录里只有
  `growth-web`=巅峰赛、`growth-trainer`=修改器、`growth-filter` 三个页面）。它编译出 `data\studio\pc-native\releases\<hash>\`
  与 cpk，存档里才有 `published-record` + `growth_members` + 工坊 pak 资源。工具链对它是**消费者**，不是生产者。
  **2026-12-04 复核：游戏内没有任何工坊入口**，旧写的「游戏内工坊新建」对玩家不可用——那句作废。

## 1. 真实工坊卡长什么样

### 1.1 卡号位域（与官方卡只差 agent）

14 位十进制卡号：`style[40,8] | agent[28,12] | person[0,28]`，设计码 = 高位字节两个 nibble 各写两位十进制（`0x51 → 0501`）。

| | 工坊卡（Kane `89055610058935`） | 官方卡（`87960930222243`） |
|---|---|---|
| hex | `0x50FEE000B8B7` | `0x5000000000A3` |
| style / 设计码 | `0x50` / **0500** | `0x50` / 0500 |
| agent | **4078**（≥4000 是判定阈值） | 0 |
| person | 47287 | 163 |
| `card_type` / `subtype` | `Epic` / `Epic` | `Legendary` / null |
| `evidence` | **`Windows authored record`** | `Windows PC catalogue` |

- 全池 80 张工坊卡：agent 只在 **4067~4095**，设计码**只有 `0500`(55) / `0501`(25)**，`card_type` 只有 `Epic`/`BigTime`。
- 判定代码：`addcard.is_custom_card()` = `((id>>28)&0xFFF) >= 4000`；与 `fingerprint` 前缀无关（两者零交叉）。

### 1.2 payload 里那 11 个「私有字段」才是身份锚点

工坊卡 payload 比官方卡多出：`name` / `name_en` / `player_name`、`_personal_player_uuid`（GUID）、
`_personal_design_revision`（sha256）、`_studio_innate_design`（技能 id 表）、`_studio_skill_source_design`、
`_studio_custom_skill_protocol`（`studio-custom-skills-v2-2`）、`_studio_additional_design`、`ai_playing_styles`、
`_careerplan_base_parameters`。
官方卡多出：`_league_id` / `_skills` / `sell_gp` / `_studio_level_limit_source`。

**官方 15,367 张卡 payload 里一个都没有 `player_name`**（0/15,367）；工坊卡 80/80 都有。
官方卡的名字靠名字表 `player_editor_names.json.gz`（46,465 条），实例 payload 里的名字是加卡器写进去的冗余。

### 1.3 资源路径（每卡 10 个）

工坊卡在容器里是 **两个目录 × 5 层**，全部由工坊 pak 提供：

```
PesConsole/Content/Assets/ui/Data/Thumbnail/Player/<卡号>_{_ b m l f}
PesConsole/Content/Assets/ui/Data/Thumbnail/Player/Variation2022/<卡号>_{_ b m l f}
```

| 层 | 尺寸（Kane 实测） | 说明 |
|---|---|---|
| `_` / `_b` / `_m` | 180×180 | 小图 / 底 / 横版 |
| `_l` | **512×736** | 大图（不是官方卡的 240×340） |
| `f` | **512×512** | 整卡面（官方卡没有这一层） |

`native-layers.json` 里工坊卡是 `person=['_','_l','f']`、**设计层 `[]`** —— 所以工坊卡整张卡面自己烘，游戏不叠设计层。

### 1.4 存档足迹（Kane 实测，四表）

| 表 | 内容 | 语义 |
|---|---|---|
| `managed_cards(card_id,fingerprint,payload,card_type,subtype,evidence)` | 1 行 | 卡定义（加卡器只读这张表） |
| **`growth_members(pool,card,payload)`** | 1 行 | **池成员**，payload 32 键含 `_overall`/`_nation_id`；`gameplayer_id.serial` 必须是 **0** |
| `gameplayers(id,serial,json,source,acquired_at)` | 1 行 | 实例；真工坊卡是 `source=match_stats`（游戏侧写入）或 `addcard-tool` |
| `warehouse(id,serial)` | 视状态 | 解约后进这里（原生卡必进） |

外加两个**编辑器侧** json（`data\gateway\`）：`growth-card-previews.json` 的 `cards`（11,684 条，键=卡号，值含 `source`/`maximum`）、
`growth-catalogue.json` 的 `level_fixes`（6,765 条）。**改它们对游戏内显示无效果**（见 §3）。

## 2. 复刻流程（2026-12-03 实跑，工具层全过）

最少改动 = **票一张现成工坊卡整行，只改卡号/指纹/私有字段**：

1. 选新卡号：`(0x51<<40) | (4078<<28) | <未占用的 person>`，保证不在 `managed_cards`/`gameplayers`。
2. 写 `managed_cards`：复制模板行，改 `card_id` / `fingerprint='published-record:<id>'`；payload 里改
   `name/name_en/player_name`、换一个新 `_personal_player_uuid`；`card_type`/`subtype`/`evidence` 原样沿用。
3. 写 `growth_members`：复制模板行，改 `card`，payload 里 `gameplayer_id={id, serial:0}`。
4. 加卡：`addcard.add_cards([新卡号])` → 写 `gameplayers`、回填真实 serial、推进 `growth_state.serial`。
   （`--dry` 只校验，不写盘；`add_cards` 会先自动备份。）
5. 卡面：从工坊容器导出模板卡 5 层 PNG（`cue4parse -p "*<模板卡号>*" -f png`），
   用 `work\ef27-base\mod-pack\pack.py` 按上表 10 个路径重新打包，容器名 `*_P`（≤18 字符），放进 `~mods`。
   模板：180×180 用 `portrait_small`，512×736 / 512×512 用 `portrait_large`。
   判定挂载：`cue4parse -p "*<新卡号>*"` 命中数 = 10、`Total assets` +10 即成功。
6. 网关 json（可选，对游戏内无效果，只影响加卡器显示）：`previews.cards` 复制一条、`level_fixes` 加一条。

实跑产物（已全部回滚）：卡号 `90155121687423`（Test Tester）、`90155121687424`（Kane Clone）；
容器 `CFTESTK_P` / `CFTEST2_P`（各 10 个资源，挂载验证通过）。

## 3. 游戏侧为什么仍空白（证据）

| 观察 | 结论 |
|---|---|
| 加卡器能读卡面与数据 | 我们的记录**自洽**：`managed_cards` + `growth_members` + `~mods` 资源三件齐全，工具走本地链路 |
| 游戏里卡面空白、数据空 | 游戏**不走这些本地文件** |
| `growth_receipts` 的 `training:level` 回执：`request` 带我们的 `{id, serial}`，`response.exp_info_postmatch` 有 `level=35 / level_limit=35 / exp_total=95786`，但 **`data_list` 为空** | 网关认这个 id+serial、能按实例 payload 算等级，**但给不出能力/卡面数据** |
| 第二张（补了 `growth_members`）**一条回执都没有** | `growth_members` 不是游戏显示数据源 |
| 游戏内解约后 `warehouse` **没有新增行**（仍 110），卡仍在 `gameplayers` | 游戏把这张卡当**异常对象**，走不了正常生命周期 |
| `growth-card-previews.json` 的 `method = windows-editor-integer-overall-v1`、`growth-catalogue.json` 的 `edition = growth` | 这两个是**作者 Windows 编辑器**的数据，不是游戏运行时读的 —— 解释了为什么补了没效果 |

**剩下三个可能触发点，都超出工具射程**：`game\cpk` 里的卡主数据表（Konami CPK，`~mods` 覆盖不了）、
网关内部的工坊登记（`runtime\pc_growth_gateway.pyd` 是 VMProtect，读不出字段名）、
`data\gateway\growth-card-preview-seed.bin`（1.6 MB 二进制，性质未明）。

## 4. 被证伪的假设（别再试）

1. ~~「插一行 `published-record` 就能加卡」~~ → 只能加到工具层，游戏层不认。
2. ~~「补 `growth_members` 就完整了」~~ → 加了也没用（第二张实测，连回执都没有）。
3. ~~「补两个网关 json 就有数据」~~ → 无效，那是编辑器数据。
4. ~~「给新卡号造 `~mods` 卡面就能显示」~~ → 10 个资源挂载成功、cue4parse 能导出，游戏里仍空白。
   这也是 `work\ef27-base\mod-pack\说明.md` 边界里那条「不能给游戏数据里本来没有的卡号造出可见内容」的实测确认。
5. ~~「改官方卡 payload 里的名字/国籍」~~ → 国籍已证无效（游戏按卡号回目录取）；名字在官方卡 payload 里根本没有。

## 5. 工具侧副作用（今天踩到）

- 加卡器对这类卡**能读**：`load_rows()` 会显示它，`render_preview_card()`（agent≥4000）会从 `~mods` 取图渲染。
  所以「工具里正常」**不能**作为「游戏里能显示」的证据。
- `ef27-add-card` 的「张数口径」已过时（2026-12-03 重数）：工坊卡 80 张，`addcard-tool` **63** / `match_stats` **17** /
  `growth-signing` **0**，在仓库 **54** / 在队 **26**（旧记录是 67/11/2、仓库 56）。

## 6. 回滚清单（今天这一轮的样板）

顺序：**删容器 → 还原存档 → 还原网关 json**，都在游戏完全退出时做。

1. `~mods\` 下删掉测试容器三件套（`CFTESTK_P.*`、`CFTEST2_P.*`）。
2. 存档整库还原实验前备份（单文件即可，备份时要确认 `-wal` 为 0 / 已 checkpoint）：
   `Copy-Item <备份>.sqlite3 data\gateway\my-team.sqlite3 -Force`，再删残留 `-wal`/`-shm`。
3. `data\gateway\growth-card-previews.json` / `growth-catalogue.json` 还原改动前备份。
4. 核验数值：`managed_cards` 15,447 / `growth_members` 11,498 / `gameplayers` 136 / `warehouse` 110 /
   `growth_receipts` 141；`previews.cards` 11,684；`level_fixes` 6,765；测试卡号全表 0 命中。
   （2026-12-03 回滚后实测即为此值。）

## 7. 建议路线

要「自己名字的球员」，**玩家侧目前没有可行路线**：造卡能力只在作者的 PC 工坊编辑器里（`studio\web\*`，玩家包已剔除），
它在发布的同一刻就把 `players.json`（加密）+ `manifest.json` 的逐卡绑定 + cpk 表一起写死，外部补不出来。
**别把「游戏内工坊新建」当路线**（游戏里没这个入口，2026-12-04 复核）。
可行的是围绕**已有**工坊卡：换立绘、改卡面（`ef27-card-face` / `work\ef27-card-redraw\tools`）、重新入池（`ef27-card-pool`）、
加进队（`ef27-add-card`）；「借壳」（新卡号沿用现有卡的 `_personal_player_uuid`，只改名字）是唯一未验证的伪造型路线，
风险是共用 uuid 串卡。

## 8. 红线

- 写存档/网关 json 在 DSH `workspace-write` 下会被拒（`data\gateway\` 连 `-shm` 都建不出来），必须 `danger-full-access` + **先备份**。
- 改 `data\` 前退游戏与网关（8086），别在游戏运行时写。
- 伪造记录属「大规模改动」，按 `ef27-growth-modding` 的审批纪律先问用户。
- 读图/截图/贴图仍按红线 6，且本项目**不许**把渲染结果内嵌进回复。

## 9. 2026-12-04 补记：cpk 主数据表这条线已经走到头（实测，全部已回滚）

> 工具与探测脚本在 `work\ef27-workshop-pesdb\`（`probe_pesdb.py` / `add_pesdb_record.py` / `add_conv_rows.py` / `seed_card.py`）。
> 下面这一轮**所有改动都已还原**（cpk 哈希、存档四表、`~mods` 均已复原）。

### 9.1 主数据表到底在哪

工坊卡的「球员主数据」不在 sqlite、也不在 `data\gateway\*.json`，而在 cpk 的 `common/etc/pesdb/` 下，
外面套一层 **ESYS 封装**（8 字节头 `ff 22 83 57 45 53 59 53` + 小端压缩/解压尺寸 + 压缩+加密数据）：

| 表 | 结构 | 增量（对照 `originals\`） |
|---|---|---|
| `Player.bin` | **400 B 定长，按卡号升序**；`+8`=u64 卡号，`+88/+149/+210/+271/+332` 是三组「全名/短名」 | +80 条（=80×400） |
| `PlayerVariationDetail.bin` | **168 B 定长槽位**，`+0`=u64 卡号，`+12`=设计名（工坊卡是 `Epic Personal PC`） | +80 槽（追加在末尾） |
| `PlayerBooster.bin` | 12 B 头 + 22 B/条 | +1,760（=80×22） |
| `filenameConvTable.csv` | `before,after` 两列；**每张工坊卡有 7~8 行**自己的映射（`0500_<agent>_f07_<卡号>_,<卡号>f` 等） | +2,304 行 |

`manifest.json` 自证：`format=efootball-pc-delivery-v2`、`players_added=80`、`record_stride=400`、
`original_player_records_preserved=24203`；`players[i].package_id` 就是 `managed_cards.payload._personal_player_uuid`。

### 9.2 写入通道（不用密钥、不用作者编辑器）

`runtime\native_cpk.pyd` **未加壳、可直接 import**：`Cpk(raw)` / `read(name)` / `unwrap(blob)` /
`wrap(明文, 原 blob)`（**逐字节还原原文件 = True**）/ `replace({name: blob})`（返回整包新字节）。
改表 → `wrap` → `replace` → 写回，全程不需要 AES 密钥。（`pc_growth_gateway.pyd`、`apply_definitions`
这类编译期代码仍是封死的：`compiled_function` 桩、`player_runtime.decrypt` 拒绝非官方进程。）

### 9.3 三处写盘实验的结果（关键否定证据）

| 改哪里 | 结果 |
|---|---|
| `dt200`（基础包）加 `Player.bin` 一条 + `PlayerVariationDetail` 一槽 | 游戏能启动，卡仍在，**OVR/位置/国籍是默认值（70/GK/英格兰），卡面与其余字段仍空白** |
| 再补 `filenameConvTable.csv` 7 行 | 仍然空白 |
| 改 `dt870`（更新包，**游戏实际读的那份**）同样三张表 | **启动提示「需要更新」并失败** |

**结论：`dt870` 有哈希校验**（`data\gateway\pc-installed.json` 的 `live_cpk_sha256` 与盘上文件比对；
不匹配就要求更新，而网关给不出更新 → 卡死）。`dt200` 能改但**被更新包整表覆盖**（dt870 的 `Player.bin`
有 47,592 条、113 张工坊卡，dt200 只有 24,284 / 81 张），所以基础包改了也白改。
→ **「cpk 主数据表」这条可能触发点到此关闭**，别再从 cpk 方向加卡。

### 9.4 顺带确认的事实

- 客户端对「认不出的卡」显示的是**默认值**（OVR 70 / GK / 英格兰）+ 空白卡面，不是空对象。
- 存档三行（`managed_cards.published-record:` + `growth_members` + `gameplayers`）足以让卡**出现在列表里**，
  但显示数据仍要过网关那层定义（加密的 `players.json` / 网关内部登记）。
- 实验清理后的基准值（2026-12-04 复原）：`managed_cards` 15,447 / `growth_members` 11,498 /
  `gameplayers` 136 / `warehouse` 110；cpk 哈希 `dt200=F0F15D…`、`dt870=A49B2B…`；
  `~mods` 无 `WSTEST_P.*`。
- 写 `game\cpk` / `game\ProgramData` / `data\gateway` 在 `workspace-write` 下都会被拒，要 `danger-full-access`；
  `game\cpk` 偶尔被网盘类进程短暂占用，重试即可。

## 10. 2026-12-04 补记 2：发布足迹与数据库指令（只读 + 副本试跑，真存档未动）

> 详版：`work\ef27-workshop-pesdb\发布足迹与数据库指令.md`；脚本：`db_footprint.py`、`db_publish_tables.py`、
> `emit_sql.py`（生成 SQL）、`verify_sql_dryrun.py`（副本试跑）、`probe_crypto.py` / `probe_decrypt.py`。

- **发布 = 一次 PC 交付重编译**，产物在 `data\studio\pc-native\releases\<32位hash>\`：`players.json`（60.9 MB，**加密、无魔数**）、
  `manifest.json`（21.4 MB 明文，486,097 行）、`retired-previous-records.json`、`dt200`/`dt870` 两份 cpk、`custom-resources\`、`PesConsole\`。
  当前三个 release：`dbc1b2b4`(11-18)、`02fc413e`(11-24)、`d1295335`(11-27，生效)。
- **manifest 逐卡记录才是卡面解析源**：`package_id`(=payload `_personal_player_uuid`) / `card_id` / `donor_id` /
  `appearance_donor_id` / `card_design.resolved_PC_layers` / `private_aliases` / `face` / `native_cooked_sha256`。
  工坊卡没有通用设计层，每卡一组私有别名 → 「换已有工坊卡」能做、「凭空加一张」做不了。
- **存档登记比原先记的多两处**：除 `managed_cards`/`growth_members`/`gameplayers`，还有
  `growth_state['growth-v3-workshop-release']`（当前 release hash）、`growth_state['growth-pack-pools-release']`
  （`<release 路径>|covers-c-portrait-d-detail-v2`）、`protected-player-delivery`、`growth-pack-pools`，
  以及 `pool-settings:pack-<uuid>` 里的 `weights{<卡号>:1}`（**卡在哪个包看这里**，`pc_default_level:35`/`stars:5`）。
  `growth_publications`/`growth_drafts` 全程 0 行，**不是**登记处；`growth_consumed` 只在抽到卡时写。
- **SQL 已可生成 + 副本验证**：`emit_sql.py` 出 5 段（卡定义/池成员 serial=0/实例并推进 `growth_state.serial`/池权重/核验），
  `verify_sql_dryrun.py` 在副本上跑通（三表各 +1、warehouse 不变、serial 1000198→1000199）。
- **显示数据不在存档**：`player_runtime.decrypt(blob, name)` 实测 `RuntimeError`（非官方进程），
  同模块带 `certified_game_pid` / `game_launch_proof` / `require_gateway_session` → 外部造不出合法 `players.json` 条目。
  （2026-12-04 实测；`player_crypto` 不是可 import 的模块名。）
- **WAL 陷阱**：当前 `my-team.sqlite3` 主文件比真实状态**旧一笔**（`-wal` 里有一笔未 checkpoint 的删除，
  主文件 15,448 / WAL 感知 15,447）。只拷 `my-team.sqlite3` 会备份到旧数据，备份必须带 `-wal`。
- 未验证、待拍板：①**借壳**（新卡号沿用现有卡的 `_personal_player_uuid`，只改名字）——玩家侧唯一还能试的伪造型路线；
  ②只改池不建卡（把现有卡重新分配/加权，完全在能力内）；③向作者要工坊编辑器导出的合法交付（`players.json` 加密，只有作者能生成）。
  ~~游戏内工坊新建后做前后差分~~ 作废：游戏里没有工坊入口（2026-12-04 复核，`studio\web\` 不在玩家包）。

## 11. 2026-12-11 打通：cpk 主数据表路线成立（实机验收）

> §9.3 第 1、3 条**作废**。12-04 真正测的是 `dt200`（游戏不读的那份），`dt870` 那次失败在「哈希校验」，
> 而哈希在 12-10 已被 `live_publish` 的三份同步 + 两处登记绕开。12-11 把 12-04 没做成的实验补做，一次成功。

### 11.1 做法（不需要密钥，也不需要作者编辑器）

1. 克隆模板工坊卡（Kane `89055610058935`）的 `Player.bin` 400 B 记录，改 `+8` 卡号与 `88/149/210/271/332` 名字位段，
   按卡号升序插进 **live cpk（`game\cpk\dt870_console_win.cpk`）** 的 `common/etc/pesdb/Player.bin`；
2. 克隆模板卡的 `PlayerVariationDetail.bin` 168 B 槽位、改槽首卡号，**追加到末尾**（作者工具也是这么加的）；
3. `live_publish.publish()`：`Download` + release 两份副本 + `pc-installed.json` / release `manifest.json` 两处哈希；
4. 存档三行：`managed_cards`（`published-record:<id>`）+ `growth_members`（`gameplayer_id.serial=0`）
   + `gameplayers`（`addcard.add_cards` 分配 serial 并推进计数器）。

新卡 `89055610056649`（`0x0050FEE000AFC9` = 0500 / agent 4078 / person 45001），名字 `Test Clone`。

### 11.2 结果（用户实机确认「成功了」）

- 启动**没有**「需要更新」提示；卡在球队里，**名字与数值正常显示**；
- 关键判据：12-03 同样的存档 payload + 同样缺 cpk 记录 → 显示默认值且空白；这次只多了 cpk 两条记录就正常
  → **cpk 主表是必要条件**（§9.3 第 3 条「显示数据必须过网关 players.json」的推断是错的）；
- 文件侧：`Player.bin` 47,592 → 47,593 条（仍升序）、`PlayerVariationDetail` 14,528 → 14,529 槽、
  三份 cpk 同哈希、两处登记已更新。

### 11.3 副作用 / 注意

- 写回后整包 36.8 MB → **42.3 MB**（`wrap` 重压 `Player.bin` 的压缩率与原包不同，功能无影响，`live_cpk_bytes` 同步改了）；
- **卡面仍空白**：新卡号没有 `~mods` 资源；`PlayerBooster.bin` 与 `filenameConvTable.csv` 这轮没写，不影响名字/数值；
- 留档：`_data\backups\cardtest-20261211-121233\`（dt870 原件 + 两处 json + `rollback.ps1`）、
  存档 `_data\backups\my-team.20261211-121302.sqlite3`。

### 11.4 工具：`work\ef27-card-lab\`（v0.1，命令行，已全流程实测）

按教练修改器的组件逻辑：`components\card-<卡号>.json` **只存意图**（卡号/名字/模板），
`apply` 负责重放——作者更新整包换掉 dt870 后一条命令回来，不保存改好的包。

```
cardlab.cmd add --name "MY PLAYER" [--short S] [--template 卡号] [--person N] [--no-save] [--dry-run]
cardlab.cmd adopt <卡号>      # 把已存在的自制卡登记成组件
cardlab.cmd remove <卡号>     # cpk + 存档一起删（--keep-save 只删 cpk）
cardlab.cmd apply             # 重放（作者更新后）
cardlab.cmd list / status / verify
```

实测覆盖：`add` → `verify` → `remove` → 模拟作者更新（从 cpk 删掉、组件保留）→ `apply` 重放 → 再 `verify` 全过。
`apply` 的模板卡若被更新掉，会自动换同设计同 agent 的另一张工坊卡。

**名字只能是 ASCII**：`Player.bin` 名字是定长 ASCII，中文请用拼音/英文。

### 11.5 仍然没解决 / 别误读

- 这是「克隆一张**已有工坊卡**的整条记录」，不是从零定义属性；数值改不了（`+16..+88` 字段语义未解）。
- 卡面、增能、名字表（`runtime\` 里的 `player_editor_names.json.gz` 在哈希清单里，不能加）仍缺。
- 作者更新后要重跑 `cardlab apply`；长期方案是把卡片加进 `ef27-local-mods` 的启动重放链。

## 2026-12-12 · 新 CLI 面 + 工坊副本

- `add` 支持 `--style/--agent/--pos/--json`（卡号三段可覆盖，出卡时带属性/位置）。
- 新增 `pack4`（官方四槽打包，不查索引，可写 `<设计>_<agent>_f04`）、`backups/rollback/backup-prune`、
  `batch/remove-many`、`ovr`。
- 球员工坊自带副本 `app\lab\`（组件在 `app\data\components`，与 `work\ef27-card-lab\components` 分开）。
- `add` 写盘失败会自动回滚组件（不再留半成品）。

---

## 2026-12-12 实机实验：自制新卡号的 3D 外观（默认脸）从哪来

**结论：头模 / 卡面 / USM 都按卡号绑定在 `~mods` 工坊包里；person 和模板数据都不携带外观。**

实验：9 张对照卡（person = Villa 7444 / Xavi 866；模板 = Kane 官方卡、本人官方卡、吹雪工作室卡
`89059368108898`；agent = 4001~4006、4092、4094；payload 照抄含 `_studio_*`、72 字节逐字节一致），
游戏内**全部默认脸**，名字/号码/数据页正常；只有 agent 4093 那张出现了 USM。

证据：
- `PCWorkshop_Portraits_P.idx.json` 里吹雪卡 `89059368108898` 命中 5 条（key 形如
  `0501_4092_f09_90158879870443` = 设计_agent_层_卡号）；9 张测试卡命中 0 条。
- `~mods` 三个包：`PCWorkshop_Models_P.ucas` 1.4 GB（模型）、`PCWorkshop_Portraits_P.ucas` 660 MB（立绘）、
  `PCWorkshop_Movies_P.pak` 204 MB（USM）。
- 同期验证「按球员出卡」：`find/person/add --player` 可用；模板自动挑该 person 同设计、存档里有的卡。

测试卡（9 张）：89034940488980、89035208924436、89035477353314、89035745835191、89036014224226、
89059636544354、89036282659682、89059368115476、89059904986388。实验备份在
`work\ef27-player-workshop\cache\backups\`（cpk 20261212-183619 ~ 185845 多份、存档同段时间戳）。

### 二轮：脸资源命名与版本组（同日）

反编译发现脸是资源而不是数据：`RealFace/SK_<person><组>v<agent>_Face.uasset`，组 = `ep00`/`ep01`/`lg00`。
工坊模型包里 Xavi 866 只有 `SK_866ep00v4092/v4094`，Villa 7444 没有。

对照实验（2 张）：`0501/4092/866`（90158879736674）与 `0501/12/7444`（89063663082772）都默认脸 →
**版本组必须精确匹配**。复制改名管线见 `data\studio\pc-native\releases\*\manifest.json` 的 `model_packages`
（`source` → `path`）；自定义头契约见 `studio\pc-resources\pc-head-input-contract.json`。两张实验卡已清理。

### 三轮：打通（同日，实机确认）

1. **外观表**：`PlayerAppearance.bin` = 64 B/条、与 `Player.bin` 逐条并行（47,593 ↔ 47,593）。
   `+0` = 卡号低 32 位，`+4` = `(style<<8) | (agent>>4)`，`+8..` 外观参数。
2. 历史遗留 5 处错位 + 1 个孤儿块；按 word0 多重集重建顺序后修到 47,593/47,593 全对齐。
3. 测试卡 XAVI F1（89034940482402，0500/4001/866）：外观块从吹雪卡 `89059368108898` 复制，改 `+0/+4`
   （`0x10000362` / `0x50FA`）。
4. 脸资源：`SK_866ep00v4092_Face` → `rename_package` → `SK_866ep00v4001_Face` → `write_container`
   打成 `PCFaceTest_P`（imports 13）放 `~mods`。
5. **实机确认显示哈维**。cpk 哈希 `081a8b7c…`，备份 `20261212-195519`。
6. 教训：外观表必须与 Player.bin 同步插入/删除；打包骨骼网格必须保留 imports，否则默认脸。

### 工具接入（同日）

- `store.apply()`：插入 Player.bin 记录时，在同一位置同步插入 64 B 外观块（参数取自模板卡，改 `+0/+4`）；
- `store.drop()`：删记录时同步删外观块；
- `verify` 增加「外观表：N 块 / N 条记录，对齐 N」以及每张卡的 `外观=有/缺`；
- 新增 `repair-appearance [--dry-run] [--json]`：按 word0 多重集重排外观表（修复历史错位）。
- 实测：add（XAVI T2）→ 47,594/47,594 对齐；remove-many → 回到 47,593/47,593 对齐。
- `work\ef27-base\libs\facemodel.py`：复制同人一份 RealFace → rename_package 改名成
  `SK_<person><组>v<agent>_Face` → 从 uasset 的 `/Game/` 名字推导 imports → write_container 打
  `PCFace_<person>v<agent>_P` 到 `~mods`。源支持工坊包（未加密）与官方 pc3600（retoc+AES）。
  Villa 7444 实测能从 pc3600 取到源（2.4 MB，imports 15），Xavi 866 走工坊包（2.1 MB，imports 13）。

### Player.bin 字段解码（同日）

- 真值：15,445 张有存档 payload 的卡（29 个已知字段）+ 47,593 条记录，位级反推（LSB-first）。
- 已解：
  - 俱乐部 `16..20` u32（= `initial_base_team_id`，99.9%）；
  - 身高 bit 248 / 8 bit / +100；体重 bit 280 / 7 bit / +30（Messi 170/67、Kane 188/86、
    Courtois 200/96、Haaland 195/87）；
  - 国籍 bit 329 / 9 bit（= `_nation_id`，100%）；稀有度 bit 566 / 3 bit（99.85%）；
  - 26 项能力 bit 368–550（6 bit/项，存储 = 显示 − 40，全量 95–99.5%）；
  - 38 个技能位 bit 603–680（1 bit/技能，2000 样本精确匹配）。
- 外部交叉验证：社区笔记（jiahao.uk）的 Speed=434、身高 248、体重 280 与本表一致。
- 文档：`work\ef27-player-workshop\Player.bin字段.md`。
- 未解：记录头 `0..8`、`20..31`、位置位图、play_style、外观表 56 B、VD 剩余字节。

### 二轮字段解码（同日）

- 位置：`parameters[0]` = 主位置下标（0 GK…12 CF），`parameters[1..13]` = 13 个位置熟练度
  （0 无/1 副/2 主），顺序 CF,SS,LWF,RWF,AMF,DMF,CMF,LMF,RMF,CB,LB,RB,GK（由 pos0→2 统计反推）。
  记录位：586/598/590/596/580/594/510/588/576/584/318/592/414（各 2 bit）。
- 惯用脚：`parameters[43]` → bit 654（0 右 / 1 左）；弱足两值 `[41]/[42]` → bit 582/542（2 bit）；
  状态 `[45]` → bit 478（2 bit）；伤病 `[49]` → bit 572（3 bit，名字暂定）。
- payload 参数：`[46]` 年龄、`[47]/[48]` 身高/体重、`[61]` 风格 id。
- 仍未定位：play_style 的记录位、年龄记录位；外观表 56 B、VD 余量仍未知。

### A/B 实验（卡面位，同日）

- 三批测试卡（约 50 张）在 `game\cpk` 里逐 bit 开关，游戏内观察：
  - **bit 626 = 隐藏卡面队徽**（置 1 后队徽位置空白、详情页仍有；0100/0500 一致）；
  - `600/601/446/447/560–562/625/647/648`：0500 设计下会切换特殊背景（法国/巴西/阿根廷/日本/无背景）
    和“圆圈动效”，0100 设计下卡面全黑（无资源）；**只影响卡面展示，与数据无关**；
  - 记录里的技能位**不改变**详情页技能列表（显示读存档 payload）；
  - 记录头 `0..63` 填 5/0xB3/0x66/0x6C/0x74/0xBF、`parameters[49]` 0–7、大段 160..222 等全置 1：
    都无可见变化（仍未知）。
- 测试卡全部清理，外观表回到 47,592/47,592。

### 字段自写流程（v0.3，2026-12-12 晚）

- 新增 `app/lab/fields.py` + `add --set`：已解字段可选自写（身高/体重/国籍/年龄/脚/弱足/状态/伤病/
  位置/13 适性/持球与无球风格/庆祝/稀有度/26 能力/74 技能/8 Com Skill/模型 11 项），
  未解位（记录头、160..222、288..317 等）原样抄模板。
- 实验卡 `89040309325291`（基底 Cruyff 87960930356715，0500/person 134635，agent 4021）实机验收：
  名字、CF、左脚、180/75/25、速度 90、加速 88、状态“稳定”、伤病“中”、弱足偶尔/高 全部正确；
  AI 比赛风格显示「急速子弹」（speeding_bullet=675）和「重炮手」（long_ranger=647）——
  与记录位一致（模板自带的 Com Skill 位会一起显示）。模型比例肉眼看不出，属正常（差异很小）。
- 实机发现「球员技巧」多出一个 **dummy**：来自 `skill.AMAZON`。catalog 里 14/51/68 三项的标签是
  **预留技能（编号 14/51/68）**（AMAZON/THAMES/CONGO），游戏显示为 dummy。已在 `fields.py` 加
  `RESERVED_SKILLS`，`--set skill.X` 会拒绝这三项。技能位（603–680）与 Com Skill 位（351/616/625/647/
  650/675/680/687）互不重叠，之前是选了预留槽，不是把两类搞混。
- 新增 `--unset skill.X|com.X` 与 `--clear skills|com|both`：记录位、`parameters` 技能标志、
  `_skills` 列表、`ai_playing_styles` 同步删/清。踩了一个顺序 bug：原实现“先 set 后 clear”，
  导致 `--clear both --set skill.HEADER` 把新加的也清掉；已改为 **clear → remove → set**，
  离线测试通过。验证卡 `89040846106569`（UNSET TEST，新 person 45001）：记录只剩 HEADER + trickster，
  payload ai 只剩 trickster。

### 联合技能 / 剩余键（同日）

- **Com Skills（AI Playing Styles）位已解**（283 张带 `ai_playing_styles` 的卡精确匹配）：
  trickster 616、mazing_run 625、long_ranger 647、incisive_run 650、speeding_bullet 675、
  long_ball_expert 680、lone_wolf 687、early_cross 351。
  这也说明前两批 A/B 里 616/625/647/650/675/680 “改卡面没反应”是因为它们本来就是 Com Skills。
- **球员模型 11 项已解**（2026-12-12 晚）：`PlayerAppearance` byte 8..13 的 12 个 nibble
  = 颈长/颈围/肩高/肩宽/胸围/腰围/手臂/臂长/大腿/小腿/腿长（低 nibble 在前）。
  用 4 张卡（Messi 两张 + person 162114 + person 34881）的 efdb 模型值逐项确认，含“肩宽 12 ≠ 大腿 9”
  的消歧样本。物理 5 项暂不处理（推测为派生值）。


### 解析规则定稿 / 旧结论更正（2026-12-12 晚）

作者工具 2.2（PyInstaller + Python 3.12）解包拿到 `efootball_core.py` 常量，逐项核对后的更正：

- 记录头 `0..63` 不是未知：`0..31` 青年队 id、`32..63` 所属俱乐部 id。
- `160..222` 拆为：合同到期 160..184、任意球姿态 187..191、租借到期 192..216、角球姿态 219..222。
- `224..245` 市场价值；`256..279` legacy_fee。
- `288..317` 不是“特殊槽”：三槽 = **增能（booster）**：308=槽1、288=槽2、298=槽3；
  15,446/15,446 张卡与 `initial_booster_id_list` 完全一致。
- `320..328` 第二国籍；`338..346` 国家队出场；`352..360` 庆祝；`361..366` 卡主题。
- `372..379` 持球风格（真值 374）；`440..445` 无球风格。
- `560..574` 全部命名：点球姿态 560..562、带球前倾 563..564、card_strength A 565..568、
  跑动前倾 569..570、card_strength B 571..574。
- `626` = **国家队卡标记**（A/B 表现为“卡面队徽空白”）；`629` 金球；`648` 惯用手；`415` is_gk；
  `254` form/injury 开关。
- AI 风格确认 7 项：616/625/675/650/351/647/680（旧文里的 `lone_wolf 687` 不在作者表，作废）。
- 技能 67 项（旧文 38/74 的列表作废；`223=GK High Punt`、`287=Chop Turn` 也是技能）。
- 旧结论“记录头未解 / 288..317 未解 / play_style 未解 / 560..574 未解”全部作废。
- **仍未解**：`368..371`（4 bit，16 种取值）、`446..447`（2 bit）；卡面设计层（VD/PrSkill/~mods）
  与外观表其余字节。
- 实机怪现象：`--clear com` 清了记录位与 payload 后，工坊/个人卡仍显示模板的 AI 风格；
  怀疑工坊卡的 AI 风格走设计层（待验）。


### 作者工具 2.2 的可信范围（2026-12-12 补）

- **可信**：`efootball_core.py` 里的位布局/偏移常量（YOUTH/OWNER club、contract/loan、market value、
  booster 三槽、card theme、strength A/B、motion、is_gk、NT card、golden ball、hand 等），已用 47,594 条数据核对。
- **不可信（旧版本）**：技能名表（67 项旧名单，缺当前新增技能）、AI 风格名表（只有 7 项，缺 `lone_wolf 687`）、
  GUI 流程与“超人化”实现细节。
- 结论：**只把作者当“位偏移参考”，名称/名单一律以存档 payload（`_skills`、`ai_playing_styles`）和
  `catalog.json` 为准**。
- 事后复核：作者 `ABILITIES_NEW` 与 `native-ability-bits.json` **完全一致**（492/390/466/…/472），
  之前说“个别出入（进攻意识 498）”是误读了 marshal 常量顺序——498 实际是「平衡」。`fields.py` 的能力位表无需修改。


### 收尾：最后两个未知位 + 成长曲线（2026-12-12 深夜）

- `368..371`（4 bit）A/B：AB4-0 / AB4-15 对比基线 AB-BASE（14），卡面、详情页、球队列表**均无可见差异**
  → 记为「未解，暂未发现影响」。分布实验：16 种取值接近均匀（4.7–8.1%），逐卡变化、不随 person；
  与 person/agent nibble、位置、form/injury/弱足、主题、strength A/B、xor/sum 校验和都只有 1/16 随机命中率。
- `446..447`（2 bit）A/B：AB2-0 / AB2-2 对比基线（1），同样无可见差异 → 记为「未解，暂未发现影响」。
  该字段取值 0/1/2（1 占 73%、0 占 17%、2 占 10%，3 不出现），不是随机分布，更像开关型标记。
- 成长曲线已定位但**暂不接入**：`progression_catalog.json` 的 `xp_costs`（36 项，与 `native-progression.json`
  的 `costs` 一致）；每卡上限在存档 `level_info.level_limit`（40 最多）；`Player.bin` 里没有等级/经验字段。
  同目录还有 469 条增能目录（id→名称/效果），可配 288..317 三槽。


### 外观表解析（作者工具里找到，2026-12-13）

- 作者核心定义了 `APPEARANCE_RECORD_SIZE=64`、`APPEARANCE_FACE_OFF=58`、`APPEARANCE_FACE_MASK=4`，
  以及 `APPEARANCE_FIELDS`（**107 条**，格式 `(分类, 字节偏移, bit 偏移, 宽度, 标志, 名称)`）与
  `APPEARANCE_CATEGORIES`（body/equip/face/eyes/eyebrows/nose/mouth/ears/hair/facialhair）。
- 已导出完整表到 `work\ef27-player-workshop\appearance-fields.json`；SKILL 里只保留分类摘要。
- 这解释了之前“外观表 56 B 未知”：它是 107 个位域（脸/眼/眉/鼻/嘴/耳/发/胡/装备），不是连续参数。
  模型 11 项只是其中 body 分类的前 11 条（byte 8 bit0 起，每 4 bit 一个）。
- 暂未接入 CLI（没有 `--set face.xxx`）；需要时按这张表写 `PlayerAppearance.bin` 对应字节即可。


### 卡面/动效设计层：VD 格式更正（2026-12-13）

- 作者核心 `VARIATION_STRIDE=56`、`VARIATION_NAME_OFF=12`、`VARIATION_NAME_LEN=48`：
  `PlayerVariationDetail.bin` 是 **56 B/条**——`+0` u64 卡号、`+12..60` 设计名（48 B）。
  非空记录按卡号升序，空槽全 0。实测 2,441,880 B / 56 = 43,605 条，与文件长度整除吻合。
- 旧说法“VD 一槽 168 B”不准确：168 = 3×56，是 `store._insert_vd` 追加整块的历史取巧
  （1 条内容 + 2 条空槽），能工作但不规范，待改成 56 B 单条插入。
- 设计名例子：`Epic Personal PC`（工坊）、`FC Barcelona 73-74`、`Feyenoord 01-02`。
- 卡面/动效解析链：卡号 → 设计码（bits 40..47）+ 期次（bits 28..43）→ `filenameConvTable` 的
  `<设计>_<期次>_<槽>` → 官方名或工坊 hash → `Movies/PlayerCard/<name>.usm`；~mods 可覆盖。
- 仍未解：设计名→5 层资源集合的语义、工坊 hash 生成规则、USM 内容生成。
- 记录头不是 USM 索引（已否）：0..63 = 青年队/俱乐部 id。

### 2026-12-13 收尾：把“卡面五层未解”移出 SKILL（过时信息归档）

- 旧 SKILL「仍未解」列过：`卡面/动效的设计层（VD、PrSkill、~mods 五层）与外观表其余字节`。
  其中 **~mods 五层 + 外观表其余字节早已解出**，这条是过时信息：
  - 5 层模型：每卡 5 层 × 2 目录 = 10 个资源；`_`/`_b`/`_m` 180×180、`_l` 512×736、`f` 512×512，
    缺层按 f → `_l` → `_` 推导；实现见 `work\ef27-card-redraw\redraw_shop.py`（`SIZES`/`ORDER`/`BYTES`），
    通用层 `work\ef27-base\libs\facepack.py`；完整说明在 `ef27-card-face` §5。
  - 外观表：64 B 已解成 107 个位域（上一条已记录），并已接入 CLI `--set app.*`。
- 因此 SKILL 现在只把「VD 设计名的显示」「VD 表非卡槽条目」列为未解，并明确写：
  卡面 5 层与外观表**不是 cardlab 的缺口**（cardlab 只管记录/外观/VD/存档）。
- 顺带更正上一条的 VD 名字宽度：56 B 步长下名字实际是 **`+12..56` 共 44 B**（作者常量 NAME_LEN=48 被截断）；
  工具按 `[12:56]` 写、截 43 字符，文件长度必须保持 56 的整数倍。
- 上一条里的「设计名→5 层资源集合的语义」也一并作废：资源按卡号 /（设计+期次）取（`ef27-card-face` §2），
  VD 的设计名只影响 UI 的“类型”文本，不参与资源查找。
- 教训：跨 skill 的结论要两处对齐（造卡归 cardlab、卡面归 card-face、外观表归本 skill 字段表），
  过时表述及时挪进 HISTORY，别留在 SKILL 里。

### 2026-12-13（晚）：VD 记录结构定稿 168 B = 3×56，类型文字问题解决（实机验收）

- **结论**：`PlayerVariationDetail.bin` 是 **168 B/条 = 3 × 56** 的记录表，不是 56 B 平铺数组。
  第 1 格才被游戏当“记录”读（`+0` 卡号、`+8` 标志、`+12..56` 44 B 设计名）；第 2 格常放设计/系列 id
  （51/52/53/54、28526、842147616…，无名字，~92% 为 0）；第 3 格恒 0。
- **证据（只读全量测量）**：基线 cpk（`cache\backups\...20261211-121959.bak`）VD = 2,440,872 B = 168 × 14,529 整、
  残尾 0；14,484 条带名字的槽 **100%** 落在 168 的整数倍上；live 上 14,483/14,483 同样成立。
  早先记的“1,224 个非卡槽 id（含 id=51）”其实是第 2 格；“不能整表排序”的真因是排序会打散 168 B 的组。
- **bug 与修复**：12-13 把 `_insert_vd` 从「追加 168 B」改成「追加 56 B」→ 新记录按 `len % 3` 落进第 2/3 格，
  游戏读不到这条卡号，**类型/系列文字空白**（字节 hex 全对也没用）。改动：
  `store.py` 新增 `VD_GROUP=168`；`_insert_vd` 写整条 168 B、按 168 对齐、切掉全 0 残尾（残尾有数据则报错拒写）；
  `_drop_vd` 整条清零不再抽 56 B；新增 `vd_check()` 并接进 `verify`。
- **实机验收**：`add --scratch --name VDTEST --design 0500 --agent 4079 --design-name TESTDESIGN`
  → 卡 89055978447105，VD 记录 #43596（组首），`verify` 报 `VD：14533 条记录、残尾 0、错位 0`，
  游戏内类型行显示 **TESTDESIGN** ✅。
- **作废**：HISTORY 里“VD 是 56 B/条”“168 = 历史取巧、待改 56 B 单条”的表述，以及 SKILL 里
  “类型不显示、原因未定 / strA 相关”的结论。
- **环境坑（同日记）**：本机 python 写 `game\*` 与 `data\` 根被沙箱拒（`Errno 13`，`work\`、`_data\`、
  `data\gateway` 正常），写 cpk 的命令要提权重跑；已补进 `ef27-growth-modding` 的「工作区卫生」。

### 2026-12-13（晚）：conv 表接入 CLI + agent 号分配规则

- **conv（`common/etc/playercard/filenameConvTable.csv`）现在可写**：BOM + 9,900 行 CRLF、两列 `before,after`，
  保留字节格式，新行追加在末尾；写前备份 cpk、写后 `live_publish` 三份同步。
  `conv list [--design] [--agent] [--limit] [--json]` / `conv set <before> <after>` / `conv del <before>`。
- **`add` 集成**：`--conv-from <源卡号>` 借源卡同设计的哈希自动补 `<设计>_<agent>_f02` 与 `_f02_v` 两行；
  `--conv-hash c789e82971c2` 直接指定。两行写进组件 `conv` 字段 → `apply` 重放自动补回、`remove` 自动删。
  同一次重打包完成（Player/VD/外观/conv 一起），不多一次写盘。
- **agent 号分配**：新增 `agents` 命令。占用 = cpk 里所有卡的 agent + conv 表里出现的 agent + 本工具
  `app\data\lab\agents.json` 登记过的号（删卡也不复用）。实测：4000..4095 里已占 32 个
  （4015-4017、4067-4095），空闲 60 个（4003-4014 去掉 4010、4018-4066）。
- **注意**：老 agent（如 4078）在 conv 表里连静态层都有行（`0500_4078_f01 → pcm_b2d6eea1ed19_b`）；
  静态层既可以按字面名 `<设计>_<agent>_f04` 提供（A/B 已证），也可以加 conv 行指到哈希名。
- 自编 agent 出卡的四件套：`agents` 空号 → 卡号 agent 段 → conv 两行 → 静态层（f04 等）。

### 2026-12-13（深夜）：横版框走 m06 定稿，齿轮层与卡面边框分家

- 实机对照（卡 90135525858647，0501/4005）：大图有边框、横版没边框、大图多一层齿轮。
- **结论**：大图边框由 UI 自己画（族配色 + frame 图），**不吃 m06**；横版边框才是设计级 `m06`，
  经 conv 一跳 `<设计>_<期次|agent>_m06 → <设计>_m06`（实测 0501 有 51 行、0500 有 15 行）。
  `<设计>_<agent>_f04` 是**齿轮叠加层**，不是卡面边框。
- 自制卡要横版框：`conv set <设计>_<agent>_m06 <设计>_m06` 一行即可，不需要往容器放 m06 文件。
- **备选（备注，不采用）**：吹雪工坊把 f01/f03/f04/f05/f10 全部映射到同一份 `pcm_<hash>_b` 整卡材质
  （例 `0501_4073_* → pcm_88291f2381a0_b`），横版框可能烤在材质里；我们没有材质生成器，主线仍走 m06。
- 另记：`update --attr` 之前只写存档不写 400 B 记录的能力位，已修（两边同步）。

### 2026-12-13（深夜 2）：update --set + 全覆盖测试卡 + 齿轮层不再加

- **`update --set` 上线**：和 `add` 同一套语法（字段名 / `apt.X` / `ability.X` / `skill.X` / `com.X` / `model=` / `app.*`），
  记录 400 B 与存档 payload 同改；`--unset` / `--clear` 也支持。之前已建好的卡终于能补国籍/技巧/增能/风格了。
- **齿轮层（`<设计>_<agent>_f04`）以后不额外加**：它是叠加层不是边框，自制卡补了只会糊在人物上。
  实测卡 90135525858647 的 `CF858647F_P` 容器已删。
- **m06 已由 `add --conv-from/--conv-hash` 自动带出**（该设计存在设计级 `<设计>_m06` 时）。
- **全覆盖测试卡**（卡号 89041651530050，0500/4026，person 162114 Lamine Yamal）：
  43 个字段取极值（身高 250 / 体重 130 / 年龄 15 / 身价 4194303 / 合同 20280630）、13 项适性 2、
  26 项能力 99、71 个技能全开、8 种 AI 风格全开、3 个随机增能、107 个外观字段随机、model 交替 0/15；
  卡面静态取自 89059640427848、动效哈希 c70684906932、m06→0500_m06；3D 脸从 pc3600 取 Yamal。
  建造脚本 `_data\_build_card.py`（`--dry` / `--real`，SEED 可复现）。
- 同晚补：`fields.apply_payload` 现在把 **技巧名单（`_skills`）**、**增能（`initial_booster_id_list`）**、
  **有球/无球风格（`play_style`）** 一起同步进存档 payload —— 之前只写记录位，详情页会显示为空。

### 2026-12-13（凌晨 3:30）：数值域与边框资源定稿（实机 A/B 结果）

- 测试卡 89041651530050（0500/4026/162114）A/B 结果：
  - **form / injury 有效域 0..2**，写 3（位宽能装）→ 游戏空白；改 2 后正常显示。
  - **增能**：写真实普通型 id `107`（传球 +3）→ 显示；之前 466/357/329 是「条件生效」型 → 空白。
    3 个槽全满在全库只出现 1 次（我们那张），未验证。
  - **AI 比赛风格仍不显示**：记录位（8 全开 / 只留 1 个）+ payload `ai_playing_styles`（8 条 / 1 条）都试过，
    游戏均为空 → **未解**，另有一个读取位置或解锁条件，暂不动。
  - **卡面边框**：补 `Variation2022/0500_4026_f04`（240×340）+ `0500_4026_m06`（180×120）后，
    大图框与横版框**同时出现** → 边框 = 按 agent 字面命名的两个资源，不是 UI 画、也不是 conv 一行。
    作废同日早先“大图边框由 UI 画、不吃 m06”“边框只加 conv 行”的说法。
  - **f04 有两种**：带中心花纹（`0500_0_f04` 中心 27.9% 不透明）与纯环（`0500_316/318_f04` 中心 0%、98.5% 透明）。
    用户说的“半空纹”就是前者；自制卡要选**中心 0%** 的纯环版。
- 待办：测试卡当前 f04 仍是 `0500_0_f04`（游戏进程占着容器，换不了），等游戏完全退出后换成 `0500_316_f04`。

### 2026-12-13（凌晨 4 点）：写入门禁 + 字段位段纠错

- **`gk_flag`(415) 是错的**：415 属于 GK 适性(414..415)，写 `apt.GK=2` 就会把它置 1。
  `fields.py` 里保留可读，但**禁止写**（写它会改坏 GK 适性）。
- 新增 `fields.LOCKED_FIELDS` / `fields.RANGES` / `fields.check_write()`：
  - 禁写：`gk_flag`（位段错）、`rarity`（被 strength_a 覆盖）、`unk368` / `unk446`（未解位）；
  - 实测域（官方卡统计）：`form`/`injury` 0..2、`theme` 0..33、`celebration` 0..342、
    `dribble_anim` 0..2、`strength_a` 0..9、`arm_*` 0..9、`fk_pose` 0..19、`corner_pose` 0..9、
    `penalty_pose` 0..7、`nat_apps` 0..300；
  - `add --set` / `update --set` 都过这道门，越域/禁写直接报错（`--dry-run` 也能提前看到）。
- `add --scratch` 的默认值里去掉 `unk446=1`（已禁写），只保留 `strength_a=8 / strength_b=12`。
- 全字段测试卡（89041651530050）上留下的越域值（`theme=63`、`celebration=511`、`rarity=7`、`strength_a=15`）
  就是“左下角特殊标签”的嫌疑来源，等实机对照确认后再归一。

## 2026-12-13 18:48：批次 2 冻结交接

- 批次 1 完成；批次 2 只完成部分生产代码 + 部分隔离模拟，**未完整验收，不得标记完成**。
- 当前 live cpk `aa16e597f1a3d3033199eba398db07b830ac6de7a52d197749a97103ad26cc89`；
  测试卡 Cheikh Niasse `105835510494019`，height 189 / hair_color_r 11；写入备份 `20261213-181824`（未保护）。
- 生产代码变更：`Draft.original` / changed-only `edit_payload`；`store.py` 环境路径覆盖；
  `EF27_CARD_LAB_SIMULATION=1` 旁路 `game_running()`（P0 安全）；`name/short` 未提供时保留原 400 B 记录。
- 未验证：changed-only 真实 GUI 保存、组件 edit + apply 重放、`full=True` 的 skills/com clear 语义。
- 模拟现场 `cache\simulation\batch2` 保留（约 3.607 GB）；原始失败 27 项/1 失败（组件 fields 39 vs 实际 36）；
  现存更新结果 40 项/1 失败（无变更 edit_payload 返回空字典而非 `{}`）；均非 PASS。
- 详细待办：`work\V2.1到V3环境差异与工具兼容覆盖率.md`；交接：`work\项目依赖关系.md` 与 `work\V3迁移_阶段记录.md`。
