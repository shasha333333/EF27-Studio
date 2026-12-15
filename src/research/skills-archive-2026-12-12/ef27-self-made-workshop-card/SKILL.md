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

