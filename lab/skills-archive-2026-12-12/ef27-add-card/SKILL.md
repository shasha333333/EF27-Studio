---
name: ef27-add-card
description: ef27offline 加卡器 v1.9.7：将官方模板卡或自制卡加入球队，管理实例、预览和存档；实例/serial 逻辑已抽到 ef27-base\libs\savekit（card-lab 共用）。
whenToUse: 给球队加官方卡或自制卡、修加卡后「等级 1/1 / 升不了级 / 该球员尚未签下」、加普卡、或排查加卡器问题时。
---

> 技能目录：[`../README.md`](../README.md)。遇到跨领域问题时按目录中的职责边界选择主文档。

# 加卡器（官方模板卡 / 自制卡 → 我的球队）

工具 `work\ef27-add-card\addcard.py`（**v1.8**，数据/存档/导出/CLI）+ `addcard_ui.py`（界面），入口 `打开加卡器.cmd`。
**v1.0.0 已冻结**（2026-11-27 用户要求「暂时冻结」）：本版不再改动，修 bug / 加功能请另起版本号。

> ⛔ **v1.7 已冻结（2026-11-29 用户要求「暂时冻结」）**
> - **冻结范围**：工作副本 `work\ef27-add-card\`（`addcard.py` / `addcard_ui.py` / `打包.py` / `使用说明模板.txt` / 各 json）
>   与 `_dist\ef27-add-card-v1.7\`、`_dist\efb27养成版--加卡器v1.7.zip` —— **都不再改动**。
> - 要修 bug / 加功能 → **另起 v1.8**（`addcard.VERSION`、`打包.py` 的 VERSION/OUT/ZIP 同步，重新记指纹）。
> - 冻结版指纹：源 `addcard.py` 98,134 B / `5188CB50565DBB2EEE1A7206C956C9E1E0A23F153462B03BA07AC9D7B986D88C`；
>   包内 `app\addcard.py` 102,128 B / `72A9D8E0DB9B79D19F77DE618E6702F6F94923EE0646C5DDB01A12E1677FAA97`；
>   zip 52,568,227 B / `C1B66C5748DC0870B378BA3F97E19EC0722E4D767859B4AAC7FBF8DBF0FE5AF1`。
> - 解冻前不接受"顺手改一下"；连文档里的小错字也留到 v1.8。
> - **v1.8 已打包（2026-11-29）**：`VERSION = "1.8"`——只动了**动效解析路径**
>   （`cardrender\anim-map.csv` 合并更新包 → 9,900 行、`native-layers.json` 重建 → 39,379 张、f02 主体 / f05 辅助 / f10 流光
>   的预览默认层），**加卡/存档逻辑与 v1.7 完全一致**，`CACHE_VER` 仍 `p8`（静态高精度图逐字节不变）。
>   产物：`_dist\ef27-add-card-v1.8\`（**248 文件 / 125,170,005 B**）+ `_dist\efb27养成版--加卡器v1.8.zip`
>   （**52,989,853 B / SHA256 `40B53EF4…A9C62C` / 337 条目**）；v1.7 的目录与 zip 原样冻结。
>   更新说明：`work\ef27-add-card\HISTORY.md`（v0.3–v1.8 已合并），技术细节见 `ef27-card-face` §8.17–§8.19。
> - **冻结时目录被改名归档**：2026-11-29 用户把 `work\` 整体改成了 **`work1\`**（内容不变，
>   `work1\ef27-add-card\addcard.py` 98,134 B / `5188CB50…D88C` 与冻结指纹一致）。
>   本文档仍按规范的 `work\` 写；实际动手前先 `Test-Path work` / `Test-Path work1` 看哪个在。
>   恢复开发 = 把 `work1` 改回 `work`（或整份按 v1.8 另开目录），别在半截路径上开发。

→ 2026-11-28 走过 v1.1（联赛名 + 预览大改）→ v1.5（渲染解耦 + 自带 cardrender/ffmpeg）→ v1.5.1（根目录 3 文件 + `app\`）→ v1.6（静态底修复 + 6 层找存档）
→ **v1.7 发行包（2026-11-29）**：`_dist\ef27-add-card-v1.7\`（213 文件 / 116.1 MB）+
`efb27养成版--加卡器v1.7.zip`（52,568,227 B / SHA256 `C1B66C57…FE5AF1` / 281 条目），需解压到游戏 `work\` 下。
v1.7 = 预览正确性 + 性能（合并导出/插队、POTW/POTM 期次配色、增能图标按原生类型、空槽 136 灰、Trending 名字新判据、设计码数值排序），
`CACHE_VER = "p8"`；**加卡规则与存档格式没动**。包内高精度预览终于能用了（v1.6 因渲染库 `ROOT` 推断错误静默退回低精度，v1.7 加 `EF27_GAME_ROOT` 修复）。
→ **v1.8（2026-11-29，已打包）**：**动效解析路径更新**——换算表 = 基础包 `dt200` ∪ 更新包 `dt870`
（9,862 → **9,900 行**，新期次如 ShowTime 555/524 不再回落第 0 期）、`native-layers.json` 重建（38,191 → **39,379** 张）、
**f02 主体 / f05 辅助 / f10 流光**（预览默认 f02、f10 不再当背景）。**加卡规则与存档格式没动**，`CACHE_VER` 仍 `p8`。
**版本标注（2026-11-29 用户要求）**：带高精度渲染但包内失效的 **v1.5 / v1.5.1 / v1.6** 已统一改名加
`-BUG高精度预览失效`（目录与 zip 同名后缀；**只改名、内容零改动、未重打包**），
原因与清单见 `ef27-add-card-release` 的「版本命名」。
**找存档（v1.6 起）**：`_pick_root()` 顺序 = `EF27_ADD_CARD_ROOT` → `root-path.txt`（脚本旁边）→ **往上 6 层**找
`data\gateway\my-team.sqlite3` → **弹窗让用户选游戏根目录**（选完写 root-path.txt）→ 兜底 `HERE.parent.parent`；
启动器/诊断.cmd 同样按 6 层找 `python\pythonw.exe`，找不到也用 FolderBrowserDialog 让用户选并记下来。
→ **v1.9（2026-11-29，工作副本，未打包）**：**Epic 静态底优先级修正 + 名字可借**——
① `compose_layers()` 原来把设计级 `0500_0_f04`（**只有 36% 不透明、中心 alpha=0 的金框，不是底图**）
排在本期底前面，于是 Epic 卡中间一直是深色画布（「静态背景不加载」）；现在 `epic_period_bg()` 先取
**本期 `f01`**（`0500_315/319` 那套 176 KB 真底）→ 再取**本期动效 f02 解一帧**（`0500_316/318` 那套，
`anim_bg_still(agent_only=True)` 以前是死代码），设计级 f04 加了「不透明占比 ≥60%」门槛；
`_design_bg`（底图 f01 + 花纹 f04）移到 `_shared_bg` 前。
② `name_for_card()` 加「同 base 号借名」回退 → 无名卡 **49 → 23**（Figo/Varane/Seaman 这类都回来了）。
`VERSION = "1.9"`；**加卡/存档逻辑仍然没动**。
→ **v1.9.1（2026-11-29，工作副本）**：只改界面——渲染/导出状态文字从窗口左下角**移到预览图下方**
（预览栏 `render_lbl` + `set_render()`），**首次打开默认按「卡号 ▼」排序**（`settings.json` 加
`"default_sort": "card_id_desc"` 做一次性迁移）。**加卡/存档逻辑仍然没动**。
→ **v1.9.2（2026-11-29，工作副本）**：**自制卡接上高精度**——`render_preview_card()` 分流
（agent≥4000 → `render_custom_high_res()`）：有抠图 → `_`/`_l` 人物层；没抠 → 整卡面当 `f01`（同 Trending）；
自制卡从此也有真实卡框/队徽/星级/增能图标/日期角标。**加卡/存档逻辑仍然没动**。
→ **v1.9.3（2026-11-29，工作副本）**：**Epic「截一帧动效当静态底」的兜底默认关掉**——
新增配置 `work\ef27-base\card-render\cardrender\epic-anim-still.json`（`{"enabled": false}`，改完保存即生效）；
关掉后 Epic 缺本期底时直接退回设计级 `0500_0_f01` + 花纹，不再解帧。`CACHE_VER` **p9 → p10**。
→ **v1.9.4（2026-11-29，工作副本）**：**修「静态底漏用文件」**——① `_batch_scan()` / `agent_asset()` 的
找文件从**精确名**改成**前缀匹配**（设计级 `f01`/`m01` 的真实文件名带代表卡号，如
`0400_0_f01_70368744185175_.png`；以前拷不进来还被写进 `_miss` 判「没有」）；② 负缓存加**游戏指纹自动作废**
（`_gamever.txt` = `game\pak` / 更新包目录 mtime + dt870 size，变了就 `clear_miss()`）。
`CACHE_VER` 不动（240×340 成品逐字节不变，见下）。**加卡/存档逻辑仍然没动**。
→ **v1.9.5（2026-11-29，已打包）**：**本期 `f01` 是纯黑占位 → 直接跳过、不再往下借**（用户要求）：
新增 `cardrender\black-f01.json`（`{"mode": "stop"}`，`continue` 只跳这一层、`types` 可限定卡种）；
`is_black_f01()` 先按文件大小（≤1,200 B）判，**纯黑层不进渲染**；`black_f01_stop()` 命中即把画布留深色，
不试 `f04`/`m01`/设计级/动效帧。自制卡「只有抠图、没有本期 f01」也按同样规则处理（face 模式不受影响）。
`CACHE_VER` **p10 → p12**。**加卡/存档逻辑仍然没动**。
**适配养成版 V2.1**（`growth-update.json` 的 `version=V2.1`、Steam 6.1.0.0；存档/模板池口径不变，pool 15,447）。
**省钱第一**：动手前先读 `ef27-growth-modding` 的「成本纪律」（一任务一会话、少截图、精准读、输出筛、文档一次写对）；会话花费自查 `node work\ef27-add-card\session_usage.mjs`。
**改存档前必须退出游戏与网关（8086）**；工具会自动备份 + 校验。

> 长操作（单次 >30 秒或累计 >2 分钟，如批量加卡/全量构建）与大规模改动，先按 `ef27-growth-modding` 的「审批纪律」征得用户同意再动手。

## 读法（先看这里）

| 你要做的事 | 看哪节 |
|---|---|
| 只想用工具 | `## CLI` + `## 界面操作` |
| 改代码 | `## 实现要点（改代码前先看）` → `## 坑` |
| 加进去的卡不认 / 升不了级 | `## 坑`（`gameplayer_id.serial` 必须是行 serial）+ `## 待游戏内验证` |
| 想追溯旧版本行为 | [`HISTORY.md`](HISTORY.md) |

## 历史记录

这里保留了 v0.3 至 v1.0.0 的版本变更细节。详见 [HISTORY.md](HISTORY.md)。

## 卡种类别：已定案（2026-11-26 游戏内验收）

- **游戏内显示名已全部验收（2026-11-26）**：`0x10` = 传奇 Legendary、`0x30` = 状态火热 POTW、`0x31–0x33` = POTM/POTS/POTD、
  `0x40` = 精选 Featured（不偏移）、`0x50` = Epic、`0x51` = Epic-BigTime、`0x60` = Highlight、`0x61` = Highlight-ShowTime。
  规律是**「系列 + 子类」**：高位字节高 nibble 定系列、低 nibble 定子类。
  所以「BigTime 与 Epic 分不清」不是位域问题，而是**存档/原生 class 表在 05/06 两族用低一档的旧名**
  （80=Legendary、81=Epic、96=Featured、97=Highlight）；位域本身分得很清（`0500` vs `0501`）。
  原生表在 `runtime\root\outputs\reference\card-class-table.csv`（70,642 行，`class_value` 就是高位字节，
  当次核对（池 14,818 张）与存档 `card_type` 100% 一致、0 例外），细节见 `ef27-card-types-render` §2。
- 覆盖表 `card-type-codes.json` **2026-11-27 起覆盖全部 11 个 code**：
  `0=Standard、16=Legendary、48–51=Trending-POTW/POTM/POTS/POTD、64=Featured、80=Epic、81=Epic-BigTime、96=Highlight、97=Highlight-ShowTime`。
  `0`/`16`/`64` 与存档同名，写它们只是为了不被存档里的坏值带偏——之前有 2 张普卡 `card_type='UNKNOWN'`，
  表里没 `0` 就原样显示 **UNKNOWN**（已修）。**改完必须关掉加卡器重开**（启动时只加载一次）。
- **界面显示用英文短名，数据值不变**（2026-11-27 用户要求，只改显示层）：`TYPE_LABEL` 把
  `Standard/Legendary/Featured/Epic/Highlight` 原样保留，`Trending-*` 显示成 `POTW/POTM/POTS/POTD`、
  `Epic-BigTime→BigTime`、`Highlight-ShowTime→ShowTime`；`TYPE_FULL` 负责选中行回推。
  下拉顺序走 `TYPE_ORDER`。**别把 codes.json 的值改成短名**——`cardface.family()` 靠 `-` 前缀取色，改了会让 4,513 张卡退回灰底。
- **模板池里有少数"有卡无图"的卡**——例如 `89139361874801`（亨利）、`89138019852950`（Elkan Baggott），
  设计码 `0501`，但游戏容器里**一条卡面资源都没有**（`_`/`_l`/`f01/f09/m01` 全缺），
  所以给它们换卡面时"找不到可替换的层"。判断能不能换图，要看容器里实际有哪些层
  （`work\ef27-base\card-render\cardrender\native-layers.json`），不要只看 `card_type`；层组合与整卡面自制见 `ef27-card-face`。
  这两张也**不在原生 class 表**里（属新卡，与"有卡无图"对得上）。

## payload 配方（v0.4）

1. 底：`managed_cards.payload`（模板）；参考集只 `setdefault` 模板缺的键
2. `parameters` 必须 147 个 int，否则拒绝
3. `level_info = {level 1, level_limit 上限, exp 全 0, exp_to_next_level 188（上限>1 时）}`
4. `_careerplan_base_parameters` = `parameters` 副本（模板已有则保留）
5. `name`/`name_en`/`player_name` = 名字表（先按 14 位卡号、再按低 28 位基础号；覆盖 15,398/15,447，见「已知限制」）
6. `gameplayer_id` = `{"id": 卡号, "serial": 该行 gameplayers.serial}`（**必须 dict**；serial **不能写 0**——原生 68/68 都等于行里的 serial，写 0 网关成长系统会报「该球员尚未签下」，见下）
7. 插入后 `growth_state.serial` 要推进到 `max(serial)+1`（`bump_serial_counter()`），否则游戏下次正常签人会和我们的卡撞号
8. `default_rarity` 用模板值（参考集个别卡错）
9. `acquisition_date=0`，`games/goal/assist/red_card=0`，`is_lock="NO"`，标记 `_studio_native_status="added-by-addcard"`

**增能是「照抄模板」的，别假设新卡没增能（2026-11-29 核对）**：模板 `managed_cards.payload` 里
**3,206/15,447 张自带非零 `initial_booster_id_list`**（最常见 `136` 有 1,629 张，其次 `96` 116、`104` 106、`101` 96；
除 136 外多数是 `全面升级 +3（条件生效）` 的群体增能），
`parameters[144]/[145]` 与列表前两位在这 15,447 张上**完全一致**（0 处不一致），第三元素恒 0。
`build_payload()` 直接继承模板 → 加进去的卡会带着模板的 1~2 格增能；要清空得显式写
`initial_booster_id_list=[0,0,0]` **并把 `parameters[144]/[145]`（和 `_careerplan_base_parameters` 同下标）一起改 0**，
只改列表会让两处打架。id→效果的全表：源 `Trians\efb27-player-editor\progression_catalog.json`，
**随渲染库的副本 `cardrender\frames\boosters\booster-catalog.json`**（`{id: {name, amount, conditional, effects[]}}`，
加卡器要显示增能名/档位就 import 这个，别另抄一份）；说明见 `ef27-card-face` §3.8.1。

## 等级上限规则

- **一律沿用模板 `level_info.level_limit`**：40 就是 40，33 就是 33，**1 就是 1**——上限是卡自己的属性，工具不改写、不统一抬到 40。
- 只有模板缺 `level_limit` 时才回退参考集的值。
- 旧版「1/1、无成长」的根因是整份 payload 来自参考集（能力/上限/技能都是另一套数据），不是上限本身低；修正方式是整份换成模板定义，而不是改上限数字。

## 解约 = 进仓库（不是删除）

游戏内「解约」不删 `gameplayers` 行，而是往 `warehouse(id, serial)` 加一条；实测该档 `warehouse` 19 条**全部仍在 `gameplayers` 里**（子集，交集 19/19）。所以：

| 状态 | 判定 | 显示 |
|---|---|---|
| 在队 | `id in gameplayers` 且不在 warehouse | 拥有 = `是` |
| 在仓库（解约过） | `id in warehouse` | 拥有 = `仓库` |
| 没有 | 两边都没有 | 空 |

- `load_rows()` 每行带 `owned`（在 gameplayers）和 `stored`（在 warehouse）；**只看 `owned` 会得出「解约前后没变化」的错误结论**。
- 加卡判定（`add_cards()` 的 `have`）把 warehouse 也算已拥有 —— 否则解约过的卡会被当成未拥有**再插一张**。
- 「只看未拥有」筛选同样按 `owned or stored` 跳过。
- 删除加卡记录时级联删 `warehouse` 同 `(id, serial)` 的记录，并在完成提示里报「仓库记录 N 条」。
- 老档可能没有 `warehouse` 表，全部按 `sqlite3.DatabaseError` 兜成空集。

## 两个「官方」别搞混（数据列 ≠ 数据源）

| 概念 | 在哪 / 字段 | 区分的是什么 | 取值 |
|---|---|---|---|
| **数据**（列） | 表格「数据」列 / `has_ref` | **球员 payload 的来源**：除了存档模板池，官方参考集 `verified-card-update.json.gz` 里有没有这张卡的数据 | `官方` = 参考集有且无冲突（13,617）/ `模板` = 只有模板池 payload（1,725）/ `冲突` = 模板与参考集 `default_rarity` 不一致（25）/ `自制` = 自制卡不参与 payload 比对，统一标自制（80） |
| **数据源**（下拉） | 筛选第一行 / `origin` | **卡本身的来源**（存档里这条记录的类型） | `原版` = `fingerprint=catalogue:…` 的官方目录卡（15,367）/ `自制` = `fingerprint=published-record:…` 的工坊个人球员（80） |

- `has_ref` 只影响三处：数据列显示、`sort_value()` 排序、`art_resource()` 的导出回退链；**不影响能不能加卡**。
- `origin` 只做数据源分流（`source_rows()`），和 payload 完整度无关：**原版卡里也有只有模板、没有参考集数据的**（数据列显示「模板」）。
- 自制卡没有参考集数据，所以自制模式下「数据」列统一显示 `自制`，「只看有官方数据」开关同时灰掉。
- **自制卡 = 卡号里的 agent ≥ 4000**（`(player_id >> 28) & 0xFFF`）：池内 `catalogue:` 15,367 张全部 agent<4000、
  `published-record:` 80 张全部 agent≥4000，**零交叉**（2026-11-29 复核）——不读 fingerprint 也能从卡号认出自制卡。
  工坊卡 agent 多为 40xx，所以这些设计码不在 `native-card-presets.json` 里，也没有原生卡面。

## 数据来源

| 数据 | 来源 |
|---|---|
| 卡列表/能力/上限/稀有度 | `managed_cards`（存档 DB，**15,447** 张 = 原版 15,367 + 自制 80；口径与重数命令见下「张数口径」） |
| 数据源（原版/自制） | `managed_cards.fingerprint` 前缀：`catalogue:` = 原版官方目录卡；`published-record:` = 自制（工坊个人球员，`evidence='Windows authored record'`）；`load_rows()` 打标 `origin=official/custom`。**这只看「卡从哪来」，不看 payload**——payload 有没有官方数据是另一列（`has_ref`，见上节） |
| 隐藏名单 | `work\ef27-add-card\card-index.dat`：每行一个 `sha1("ef27-hide:"+卡号)[:16]`（**2026-11-27 起 0 条**，2026-11-29 复核文件里只剩一行 `# generated, do not edit`；之前那 11 条已全部放出——是曼联工坊 BigTime 队 `9015…`；**文件里没有明文卡号**）；`load_rows()` 遍历时 `continue`，列表/计数/下拉/搜索/排序/Ctrl+A 全看不到；用 `--hide` / `--unhide` 维护。反查已隐藏卡：对 `managed_cards` 全部卡号算同一个哈希比对即可 |
| 球员名 | `runtime\...\reference\player_editor_names.json.gz`（46,465 条；先 14 位卡号、再低 28 位） |
| 位置 | `growth-card-previews.json`（文件 11,667 张，池内命中 11,536）；其余 3,911 张用 payload `parameters[0]` 查 `catalog.json` 的 `POSITIONS` 下标补全（与预览表交叉验证 11,189/0 一致），现在池内 0 缺失 |
| 俱乐部 | 模板 `initial_base_team_id`；中文名 `studio\pc-resources\real-team-names.json`（372 支）+ `work\ef27-add-card\club-zh-extra.json` 补充表（275 条），英文名原生 `team_names.json`／`match_teams.json`；缺的常用队有内置别名（巴萨/曼联/国米/巴黎…） |
| 联赛 | `_league_id`（占位 0）；英文名硬编码 `LEAGUE_NAMES`（24 条，网关 ML_COMPETITION_REGISTRY 导出），中文名 `work\ef27-add-card\league-zh.json`（24 条，`{"leagues": {id: 中文}}`）；显示统一 `联赛名（id）`，两边都没有的 id 显示裸 id |
| 国家队 | `_nation_id`（国籍，覆盖全）+ `initial_base_national_team_id` 共现投票映射（`load_rows()` 遍历时顺带投票，不额外扫库）；中文名内置 `NATION_ZH`，其余用原生英文名 |
| 设计名/上线/卡种 | 卡种按 **PID 的 card_type_code**：`code = (player_id >> 40) & 0xFF`，映射表 `work\ef27-add-card\card-type-codes.json`（48-51=POTW/POTM/POTS/POTD，96=Highlight，97=ShowTime；表里没有的回退存档 `card_type`）。设计名/上线来自 `native-card-presets.json`（605 设计码） |
| 升级经验表 | `studio\resources\native-progression.json`（原生 EXPERIENCE_LIST） |
| 卡面原画 | cue4parse 从 `game\pak\pc1000` 导出（见 ef27-cue4parse-export） |

### 张数口径（2026-12-03 重数）

同一份存档、**用工具自己的 API**（`addcard.load_rows()` / `ownership_counts()` / `club_registry()`，v1.8）实测，
时点 2026-12-03 13:15 前后，存档 `data\gateway\my-team.sqlite3` 40,992,768 B（`-wal` 0 B，已 checkpoint）。
（上一次是 2026-11-29 20:30：当时 `gameplayers` 145 / `warehouse` 99 / 在队 46；实例相关数字每天都在变。）
**数字随加卡/解约天天变**，引用前按下面的命令重数；正文各节与 v0.x 变更记录里的 14,965 / 14,888 / 77 / 1,273 是当次时点的历史值。

| 项 | 值 | 口径 |
|---|---|---|
| 模板池 `managed_cards` | **15,447** | 全表行数 |
| ├ 原版 `catalogue:` | **15,367** | `fingerprint` 前缀 |
| └ 自制 `published-record:` | **80** | 同上 |
| 隐藏名单 `card-index.dat` | **0 条** | 文件里只剩一行 `# generated, do not edit` |
| `load_rows()` 可见行 | **15,447** | 池 − 隐藏名单（= 全池） |
| 数据列：官方 / 模板 / 冲突 / 自制 | 13,617 / 1,725 / 25 / 80 | 参考集 `verified-card-update.json.gz`（13,877 张）比对 |
| `gameplayers` | **136** 行 / 136 个 id | 在队 + 仓库 |
| ├ `source=addcard-tool` | **112** | 29 个批次，2026-11-25 14:48 → 2026-11-29 08:53（UTC） |
| └ `match_stats` / `growth-signing` | 17 / 7 | 原生签到/比赛 |
| `warehouse`（解约进仓库） | **110** 行 | 全部仍 `gameplayers` 的子集（110/110） |
| 在队（`gameplayers` − `warehouse`） | **26** | `ownership_counts()` = `(26, 110)`；**这 26 张全部是工坊卡** |
| 自制池 已有/总数 | **80/80** | 63 `addcard-tool` + 17 `match_stats`；54 张在仓库、26 张在队 |
| 归属（payload 两字段） | 只有俱乐部 12,427 / 只有国家队 2,446 / 两个都有 191 / 都没有 383 | `initial_base_team_id` / `initial_base_national_team_id` |
| 名字 | 无名 **23** 张 | `load_rows()` 的 `name` 为空（名字表 46,465 条 + v1.9 同 base 号借名；49 → 23） |
| 位置 | 缺 **0** | 预览表命中 11,536，其余 3,911 张靠 `parameters[0]` |
| 国家队 `nation_key` | `-1` **1,036** / `0` **1** | 映射不到 / 两字段都空 |
| 元数据缺口 | 缺 `_overall` **508** 张、`level_limit==1` **3,927** 张 | 列表显示 `—` / 天生不能升级 |
| 自带非零增能 | **3,206** / 15,447（`136` 1,629、`96` 116、`104` 106、`101` 96） | `initial_booster_id_list` |
| 卡种（游戏内显示名） | Highlight 7,926 / Trending-POTW 2,452 / Standard 1,272 / Epic 1,009 / Highlight-ShowTime 787 / Trending-POTM 784 / Trending-POTS 325 / Featured 308 / Legendary 254 / Epic-BigTime 170 / Trending-POTD 160 | `card-type-codes.json` 覆盖后 |
| 球队 key | 603 个（72 个没有中文名，涉及 395 张卡） | `club_registry()`；`_club_league` 351 条样本 |

重数命令（**只读副本**；`data\gateway\` 在 workspace-write 下连 `-shm` 都建不出来，别直接连正式存档）：

```powershell
Copy-Item data\gateway\my-team.sqlite3* .tmp\dbcopy\ -Force
$env:EF27_ADD_CARD_DB = "$PWD\.tmp\dbcopy\my-team.sqlite3"
python -B -X utf8 -c "import sys;sys.path.insert(0,'work\\ef27-add-card');import addcard as c;rows=c.load_rows();print(len(rows),c.ownership_counts())"
```

## 星级规则

- 列表「星级」= `default_rarity + 1`（游戏内实测 rarity 4 → 5★；rarity 5 → 超出 5 星、不画星）
- **不是**卡种推定；卡种只影响预览配色

## 预览

- **两档精度**（2026-11-28 起，预览栏底部勾选框「高精度模拟（真实底纹/队徽，较慢）」，默认开；
  存 `settings.json` 的 `preview_quality` = `high`/`low`）：
  - **高**：**通过共享渲染库 `work\ef27-base\card-render\cardrender` 引用**换卡面工具的渲染器
    （`preview.compose_layers` + `render.render`，`addcard.redraw_modules()` 优先 import 该包，
    包缺失才退回直连 `work\ef27-card-redraw`）；走每卡/agent/设计级真实底纹 → `_l` 人物 → 真实卡框配色 → 队徽/国旗 →
    原生星级 → 增能图标（**颜色按原生 category 取 `booster_1..5`，2026-11-29 已打对**，
    见 `ef27-card-face` §3.8.2；`row_for_render()` 已经带 `booster_ids`，所以这里会自动对上色）。
    结果缓存 `art-cache\<卡号>_full.png`，**第二次 7~20 ms**；
    首次 0.8~9 s（一次 cue4parse 导原版层 + 共享层探测）。失败自动退回低精度。
  - **低**：单张原画 + `cardface.decorate_card`（见下）。
  - 复用靠两个可选参数（**改换卡面工具时别删**）：`render.render(..., row=None)`、
    `preview.compose_layers(..., row=None)`；加卡器**不额外读库**——直接用列表已经加载好的
    `load_rows()` 行（`row_for_render()` 改字段名），只有 CLI/调试没传行时才现查模板 payload。
    不能用 `render.card_row()` 凑合：它只读 `gameplayers` 实例行，没入库的卡只有名字（通用名字表兜底）、
    OVR/位置/星级全空（实测 47242/Zico/Messi 都是这样）。
    另有 `preview.fetch_orig(..., hide_mods=True)`（游戏开着时不做 `~mods` 改名）。
  - **自制卡也走高精度**（v1.9.2 起）：`render_preview_card()` 按卡号 agent≥4000 分流到
    `render_custom_high_res()`，层来自 `custom_card_layers()`：
    **有抠图的走 `_` / `_l`**（抠白后当人物层，和官方卡同一条 `compose_layers` 链）；
    **没抠图的（作者给的整张卡面）同 Trending 系列，直接当 `f01`**（整卡面底，卡框/文字/队徽由 `render` 画）。
    来源：cue4parse 扫 `~mods` 里的工坊容器（`_`/`_l` 都在）→ 工坊索引 `workshop_art.load_card_art()` 直读（开发机更快，只有一张）；
    缓存与官方卡共用 `p9_<卡号>_full.png`。实测 80 张里：20 张抠图 / 32 张整卡面 / 28 张索引里没有（走 cue4parse）。
    动效仍无（自制卡没有官方 f02/f05/f10 层）。
  - **静态底链路**（和高精度共用 `compose_layers`，2026-11-29 改过顺序）：
    每卡 `f01`（**纯黑占位跳过**）→ agent 级 `f04`（`<设计>_<agent>_f04`，桩图跳过）→
    **Epic 专属：本期 `f01` → 本期动效 `f02` 解一帧**（`epic_period_bg()`，见下）→
    设计级 `f04`（`<设计>_0_f04`，**只在 `design-fallback.json` 允许的设计码上借**，默认 `{"0500": true, "0501": false}`；
    2026-11-29 起还要求**不透明占比 ≥60%**）→ 借设计级 `_0_f01` + 叠设计花纹（受开关）→
    本期 agent 级 `f01`/`m01`（`<设计>_<agent>_*`）→ 留深色。
    **`0500_0_f04` 是框、不是底**（2026-11-29 测：36% 不透明、中心 alpha=0）——以前把它当"设计级整卡面"贴上去，
    Epic 卡中间永远露深色画布，这就是用户报的「静态背景不加载」；现在改为先取本期自己的底，
    `_design_bg`（底图 f01 + 花纹 f04）也提到 `_shared_bg` 之前。
    **新签版权那批 Epic 是「统一设计」**：`0500_315`/`319` 共用一套 176 KB 的 `f01`（md5 相同），
    `0500_316`/`318` 的 `f01` 是 1082 B 纯黑占位、真美术只在动效层 `0500_316_f02_v`（同 md5），
    所以 `epic_period_bg()` 对拿不到本期 `f01` 的卡用 `anim_bg_still(agent_only=True)` 解一帧当静态底
    （按**层名**缓存到 `cardrender\frames\anim-still\<层名>.png`，一整批卡只解一次 ≈2 s，需 ffmpeg）。
    **⚠️ 这个截帧兜底默认已关**（v1.9.3 用户要求）：开关是 `cardrender\epic-anim-still.json` 的
    `"enabled": false`（改完保存即生效、按 mtime 重载）；关着时 `epic_period_bg()` 只认本期 `f01`，
    拿不到就交给设计级 `0500_0_f01` + 花纹。**别把截帧当成默认行为写死**。
    2026-11-28 修过一次：第 4 步以前被 `_allow_design_fallback()` 挡住，导致 POTM/POTS/Featured/Highlight
    等卡种没有每卡 f01 就整张变深色（134/336 → 108/340）。
    **m01 是列表横版（466×342）的头像背景，不是小图背景**——小图（180×180）的原生背景是 `b02`（240×340，
    见 `ef27-card-face` §3.6.1）；m01 也不参与大卡面（旧的「180×120 半张、旋转 180° 拼接」已作废）。
    **`b02` 不能当大卡面底**（2026-11-29 测：`0500_316_b02` 76% 全透明、中心 alpha=0）。
    **设计级 `f01`/`m01` 的文件名带代表卡号**（`0400_0_f01_70368744185175_.png`、
    `0600_0_f01_105553116376103_.png`、`0100_0_m01_17592186155054_.png`）——`_batch_scan()` 必须按
    **前缀**取（`rglob('<prefix>_<slot>*.png')`，精确名优先、排除 `_max`），别再改回精确名匹配：
    v1.9.3 之前那样会把存在的层判成「没有」，写进 `_miss.json` 后永久短路（v1.9.4 修）。
    负缓存现在有「游戏指纹」（`SHARED\_gamever.txt`），游戏更新会自动 `clear_miss()`。
    **本期 `f01` 是纯黑占位时的策略**（v1.9.5）：`cardrender\black-f01.json` 的 `mode`，默认 `stop`
    —— 直接判定这一期没有静态底、画布留深色，**不再往下借**（f04/m01/设计级/动效帧都不试）；
    改成 `continue` 则只跳过这一层继续原链，`types` 可只对某些卡种生效。
    `is_black_f01()` 先按大小（≤1,200 B）判，纯黑层不会进渲染。
    **自制卡算同一类**：agent≥4000 且没有官方本期 `f01`（只有抠图立绘）时同样判“没有底”→ 留深色；
    face 模式（作者整卡面）不受影响（`orig['f01']` 先贴）。`CACHE_VER` v1.9.5 两次调整后是 **p12**。
  - **「开动效时关静态背景」按卡种手填**：配置文件 `work\ef27-base\card-render\cardrender\skip-static-bg.json`
    （**必须和渲染器同目录**：v1.5 起 `preview.SKIP_STATIC_FILE = HERE/'skip-static-bg.json'`；
    `types` 里 true=关、false=保留；**改完保存即生效**，按 mtime 自动重载，加卡器与换卡面工具共用）。
    **`default` 是陷阱**：内置表已含全部 11 个卡种，只有写进 `types` 才改得动，`default` 只对未知卡种生效（2026-11-28 实测）。
    **前提是这条动效层真的铺底**：v1.9 起 `anim_skip_static_bg()` 先解析槽位（`anim_layer_slot()`），
    **只有 `f02`（主体背景）才认卡种开关**；`f05`（辅助）/`f10`（流光）一律保留静态底（池内 505 张受影响：
    Epic 341 + ShowTime 164）。**别再用层名 `_f02_` 字样判断**——更新包里的层名是哈希（`cf29f2b1f224_v`）。
    旧位置 `work\ef27-card-redraw\skip-static-bg.json` 自 v1.5 起**不再被读**。加卡器侧入口 `skip_static_bg_for(type)` → `preview.skip_static_for()`；
    合成时临时改 `preview.SKIP_STATIC_BG` 再 `finally` 还原。
  - **动态背景**（预览栏第二个勾选框「动态背景（仅高精度）」，默认关，存 `settings.json` 的 `preview_anim`；
    高精度关掉时自动置灰+取消）：`anim_background_frames()` 调换卡面工具的
    `anim_preview.background_layer()`（f05/f02；没有就退回 f10 流光）→ `ap.frames(layer)` 解 USM（`anim-cache`）
    → 底座 `compose_layers(text=False, full=False)` + 每帧 `composite_behind(base, frame, person_mask)`
    → `render.render()` 重画卡框/文字。15 fps，75 帧首次合成 1.7–3.6 s，帧列表按卡号记 2 张（约 24 MB/张）。
    依赖 `ffmpeg`（`usm.py` 从 PATH 或 `EF27_FFMPEG` 找；本机是 `D:\Program Files\Shutter Encoder\Library\ffmpeg.exe`）。
  - **性能（2026-11-28）**：帧合成 = 静态 overlay（卡框/名字/星级）在透明画布上画一次 + 每帧 alpha 叠加
    （逐帧 `render()` 32 ms → 1~2 ms，75 帧 1.7~3.6 s → 0.9 s）；播放按 `(缩放,帧号)` 缓存 `PhotoImage`
    （每帧 12.5 ms → 0.2 ms）；**开动效时不再单独合成静态图**，第 0 帧回写 `art-cache\<卡号>_full.png`；
    `_PREVIEW_LOCK`（RLock）把静态/动效两条 cue4parse 链串行。`load_rows()` 3.7 s → **1.5 s**
    （`showtime_cards()` 原来每行读一次 json，15k 次 → 已缓存）。
- 低精度：官方卡面按 14 位卡号导出 `Variation2022/` 下的资源。**优先 `<卡号>_l.png`**（大图，通常才是卡面/抠图），其次 `<设计>_f01_<卡号>_`、`_m01_`、最大图；无则回退普卡头像（低 28 位 `_`）
- **黑底陷阱**：部分设计码（如 0501 Epic）的 `_f01_` 层是纯黑底图，旧选择器优先 f01 → 预览成黑卡。现在 `_png_is_black()` 先把纯黑（不透明且平均亮度 <12）候选排除；若全部候选都黑则报错改用模拟卡面；命中旧的黑缓存会自动删掉重导
- 叠加：OVR/位置/名字/星级；**不显示队徽**
- 缓存 `art-cache\<卡号>_cardface.png`
- **自制卡**：和官方卡走同一条渲染链，只是取图来源不同（优先级从高到低）：
  1. `workshop_art.py` 直读 `work/ef27-card-redraw/tools` 的容器快照（快，~0.05s，**只有开发机有**）；
  2. `export_custom_art()` 用 cue4parse 扫 `~mods` 里的工坊容器导出 `<卡号>_l.png`（和官方卡完全同一条链，**发行包靠这条**）；
  3. 都没有 → 退回模拟卡面。
  - 取到图后先过 `_cutout_white()`：边缘超过 60% 是近白就从边缘 flood-fill 抠成透明（只抠连通的背景，不碰白色球衣），
    再由 `render_rendered_card()` 的「抠图」分支铺到卡种渐变 + 卡框上；已经成卡图（边缘不白）则原样使用。
  - 标题显示「· 工坊卡面」，缓存在同一个 `art-cache\<卡号>_cardface.png`。
  - 直读容器时纹理是 **BGRA**（`R=byte2 G=byte1 B=byte0 A=byte3`），不是换卡面工具写入的 `B,G,R,0xFF`；
    索引和快照都在 `work/ef27-card-redraw/tools`（`data/` 三个 json + `original/`），`~mods` 里的活动容器被改过之后
    大小/偏移和索引对不上，**别拿它配这份索引读**。

## 界面操作

> **界面代码在 `work\ef27-add-card\addcard_ui.py`**（2026-11-27 先拆出 `ui.py`，随后由 Claude 重做界面并落到 `addcard_ui.py`，约 1,359 行 Tkinter/ttk，深色主题）。
> `addcard.py` 只留数据/存档/导出/CLI；`__main__` 不带参数时 `from addcard_ui import gui`。
> **旧 `ui.py`（46.8 KB）是拆出后未改过的原版，已无引用**，改界面别改它。
> 接口与字段约定直接看 `addcard.py` 的公开函数与 `row` 字段（原 `UI-接口说明.md` 已于 2026-12-11 删除，内容属 `ui.py` 时代；
> 其中「核心 API/字段/`_sync()` 约定对 `addcard_ui.py` 同样成立」这条仍有效）。
> `addcard_ui.py` 顶部 `import addcard as core` + `gui()` 第一句 `_sync()`（同步 `apply_root()` 之后的路径，**别改成顶层 `from addcard import *`**）。

- 布局（新版 UI）：**顶部两行筛选**（第一行 搜索框+清空✕ / 原版·自制分段 / 只看未拥有·只看有官方数据·中文名 / 重置筛选 / 刷新 F5；第二行 卡种·星级·位置·俱乐部·国家队）→ **主体** `表格（weight=1） | 预览栏（固定 276px）` → **底部操作行**（`加入选中` / `加入并改俱乐部…` / `查看 payload` / 状态文字 / `管理加卡记录` / `更多`）→ **状态栏**。窗口最小 1080×640，几何由 `fit_geometry()` 夹进屏幕。**旧的"右侧按钮列"已取消**，加卡按钮在左下。
  **v1.9.1**：**渲染/导出状态文字挪到预览图下方**（预览栏 `render_lbl`，`grid` 在卡面图之后、info 面板之前，空的时候 `grid_remove`，
  不再占用底部状态栏；底部状态栏只留「显示/匹配/仓库/复制」这类计数）；`preview_scale()` 的已用高度也把 `render_lbl` 算进去。
- 配色/样式集中在 `UI_COLORS` 与 `_ui_theme()`：clam 深色主题、表格斑马纹、**仓库卡黄 / 已拥有灰 / 数据冲突红**；改配色只改 `UI_COLORS`。
- 交互（新版）：**双击单元格或回车 = 加卡**；**右键菜单**（加卡 / 查看 payload / 复制卡号）；`Ctrl+C` 复制卡号、`Ctrl+F` 聚焦搜索、`Ctrl+A` 全选当前列表、`F5` 刷新；未选卡时加卡按钮置灰。
- 列顺序（新版）：球员 / OVR / 星级 / 位置 / 俱乐部 / 国家队 / 卡种 / 拥有 / 数据 / 改 / 上限 / 设计 / 上线 / 设计码 / 卡号（卡号移到最后一列）；**星级画成 ★**（旧版是数字）。
- 「更多」收纳：备份目录、日志、撤销全部改队；**没有「退出」按钮，直接关窗口**。
- `settings.json` 新增 `"ui": 2` 版本号：旧版保存的列宽在首次升级时**重置一次**（老 `columns` 之和 1,627 px 会让表格把预览栏挤出屏幕）。
- 列：球员 / OVR / 星级 / 位置 / 俱乐部 / 国家队 / 卡种 / 拥有 / 数据 / 改 / 上限 / 设计 / 上线 / 设计码 / 卡号（新版顺序，卡号在最后）；列多，表格带横向滚动条。**「数据」列看的是球员 payload**（官方/模板/冲突/自制），和数据源下拉不是一回事，见「两个『官方』别搞混」。**「拥有」列是三态**：`是`（在队）/ `仓库`（游戏内解约过）/ 空
- **数据源：原版 / 自制**（新版是两个分段按钮，`settings.json` 的 `filters.source`）。切换只重排 + 重建下拉，不重读存档；自制模式下「只看有官方数据」自动灰掉。**别和表格「数据」列的 官方/模板 混**：那列看的是球员 payload（`has_ref`），这个按钮看的是卡来源（`origin`）
- 筛选：搜索框（空格分隔多关键词，匹配卡号/球员/设计名/设计码）、卡种、星级、**位置**（GK/CB/…/CF）、**俱乐部**、**国家队**（队名可下拉选也可直接输入；支持英文名、中文名、常用别名，模糊匹配顺序：子串 → 缩写子序列 → 拼写容错）
- 俱乐部/国家队下拉：第一项是空白（= 不筛选），第二项是 `N/A`（只看无俱乐部/无国家队/映射不到的卡），后面是队名；把输入框删空同样恢复不筛选
- 显示语言：默认**原生英文名**（俱乐部/国家队两列一致，不混语言）；勾选「中文名」整个列表切中文，再取消回英文。切换只重排显示，不重读存档；搜索中英文都能用。
- 列显示：**星级画 ★**（新版）；0 星（`default_rarity=5`，超出 5 星）显示 `—`；OVR 缺失显示 `—`
- 空值：统一显示 **`N/A`**（`EMPTY_LABEL` 常量）
- 选择：单击、Ctrl/Shift 多选、**鼠标拖动连续选择**（拖到列表上下边缘会滚动）、**Ctrl+A 全选当前列表**（只选筛出来的行）
- 排序：点列头排序，同列再点切升/降序（标题带 ▼/▲）；文本列默认升序、数值列（OVR/上限/星级/拥有/卡号）默认降序。
  **v1.9.1 起首次打开默认按「卡号 ▼」**（新卡在前）：`sort_state` 的兜底列从 `ovr` 改成 `card_id`，
  并加一次性迁移标记 `settings.json` 的 `"default_sort": "card_id_desc"`（没有这个标记时忽略旧 `sort`，
  切到卡号降序一次；之后用户点列头的结果照常保存，不会被再覆盖）。
- 预览在选中变化后 120ms 防抖刷新，拖动时不会每行都重渲染
- 「查看 payload（选中一张）」：弹窗显示这张卡最终要写入的 JSON（只读 + 复制），排查字段问题用
- 「管理加卡记录」：删除选中 / 撤销选中批次 / 撤销最近批次 / 旧卡补全（仅旧版卡存在时出现）；批次列显示该次加卡的本地时间；**状态列会标「仓库」/「改队」**
- **「加入并改俱乐部…」**：选中卡 → 选新俱乐部（英文队名，可模糊）→ 确认后加卡并改 `initial_base_team_id` + `_league_id`；
  记录进 `club-edits.json`。**只对原版卡开放**（选中里有自制卡会整批拦下）。**「撤销全部改队」= 连卡一起删**（备份 + 级联清理），不是改回原值
- 界面状态（窗口位置大小、数据源、筛选、列宽、排序、语言）存 `work\ef27-add-card\settings.json`，改动后 800ms 与关闭时自动保存，下次启动恢复

## 删除 / 补全 / 备份

- 「管理加卡记录」→「删除选中」：删 `source='addcard-tool'` 的行（不碰原生卡），**先自动备份**（2026-11-29 用户确认已在真存档上试过）
- **级联清理**（和 Trians 删卡器同一套语义，`_delete_cards()`）：`gameplayers` + `careerplan` + `warehouse`（同 id+serial 的仓库记录，否则仓库会指向不存在的实例）+ `squads` 里的 `player_list` 槽位 + `meta` 的 `match_lineup_*`／`player_stats_cards_*` 引用；删完若阵容人数不足要进游戏补人
- 批次：一次 `add_cards()` 写入的行共用同一个 `acquired_at`；管理窗口按它分批次，可「撤销选中批次」或「撤销最近批次」（`remove_added_batches()`，同样先备份 + 级联清理）
- **坑**：批次按钮必须用 Treeview item → `acquired_at` 的映射取原始时间，**不能拿「批次」列的显示文本（月-日 时:分）去匹配 `acquired_at`**——旧实现就是这么错的，选中批次删 0 张
- 旧卡补全：当记录里有**旧版加的卡**（缺成长基准/名字，上限是照抄参考集的），窗口底部才会出现「补全旧卡字段（N）」按钮和说明；v0.4 加的卡不会触发，按钮直接隐藏。（2026-11-29 用户确认已在真存档上试过。）
- 备份在 `backups\`，保留 10 份；备份 <1KB 视为失败并中止

## 已知限制

- 名字：名字表 + **同 base 号借名**（v1.9）后 15,424/15,447；剩 **23 张**无名卡
  （`0500 / 319` 新签版权那批 + 4 张普卡，连 base 号都没有）加进去显示「未知」
- OVR：508 张卡在模板和参考集里都没有 `_overall`（老数据/特殊卡），列表显示 `—`，不是解析错误；试过按 `ovr_weights.json` 线性拟合，误差 10–50，不可用
- 位置：预览表 11,667 张、池内命中 11,536，其余 3,911 张用 `parameters[0]` 查 `POSITIONS` 补齐，现池内 0 缺失
- 俱乐部名：池内 603 个球队 key，其中 **72 个没有中文名（涉及 395 张卡）**，中文模式回落英文（`club-zh-extra.json` 补了 275 支，含 J 联赛、泰国、马来西亚、土耳其、巴甲等）；连英文名都没有的才显示「球队 <id>」占位。要加译名直接编辑该文件的 `clubs`（id -> 中文），重启工具生效，不用改代码。少数字段保留 AC/FC/SC/DT 这类惯例缩写（AC米兰、FC东京）。
- 俱乐部搜索不含拼音（环境没有 pypinyin），别名表在 `addcard.py` 顶部 `CLUB_ALIASES`，要加直接改
- 国家队：`_nation_id` 在池里有 139 种取值，其中 59 种能靠存档里与 `initial_base_national_team_id` 共现投票映射到国家队（`load_rows()` 遍历时顺带统计，每次启动现算，不写死）；映射不到的 1,036 张、两字段都空的 1 张，都显示 `N/A`（下拉选 `N/A` 可一起筛出来）
- 等级上限 1 的卡（3,927 张，多为当季 Trending）加进去就是不能升级，这是卡本身属性，工具不改
- **卡种按 PID 编码**：`card_type_code = (player_id >> 40) & 0xFF` 才是真卡种。实测池内取值（2026-11-29 重数）：`0x00` Standard(1,272)、`0x10` Legendary(254)、`0x30–0x33` POTW/POTM/POTS/POTD(2,452/784/325/160)、`0x40` 存档叫 Featured(308)、`0x50` 俱乐部赛季/存档叫 Legendary(1,009，其中 4 张 DB 误标 Highlight)、`0x51` 存档叫 Epic/BigTime(170)、`0x60` **Highlight**(7,926，其中 7,629 张存档误标 Featured)、`0x61` **ShowTime**(787，存档叫 Highlight)。覆盖表在 `card-type-codes.json`，只写需要纠正的 code，其余回退存档值
- **同一 code 内仍有子类**：`0x51` 里 Epic(141) 与 BigTime(27)、`0x60` 里 36 张存档标 Epic，说明 8 位 code 只区分大系列，子类要靠存档 `card_type` 或其它位——目前这些沿用存档值
- `~mods` 自造容器被拒 → 卡面只能靠 cue4parse 导出，不能自制官方立绘（见 ef27-official-card-route）
- **不能创建全新球员**，只能加模板池已有的 15,447 张（**伪造 `published-record` 行能过本工具、过不了游戏**——
  2026-12-03 实机验证，证据与可复用流程见 `ef27-self-made-workshop-card`）
- **改实例 payload 的国籍没有用**（2026-11-25 实测）：给加进去的卡把 `_nation_id` 30 → 146（巴西），
  游戏里仍显示原国籍（Qatar）→ 游戏按卡号回目录取国籍，不读实例 payload 的 `_nation_id`。
  另：拿到的目录卡 `initial_base_national_team_id` 全是 0（71/71 实例），只有 `_nation_id` 有值。
  「加卡时改国籍/俱乐部」这个需求因此搁置；要验证俱乐部得另做测试卡（`initial_base_team_id` + `_league_id`）
- **改俱乐部已验收生效**（2026-11-26）：改 1 张原版卡后，游戏内俱乐部/联赛随 payload 变化；工具侧（写入 + `club-edits.json` + 一键撤销）也已验过。
- **卡面队徽由「数据里的归属」决定，不是卡面纹理**（2026-11-26 查证）：卡面 UI 里有 `EmblemClub` / `EmblemNationality`
  两个 widget，由状态 `Emblem_Club` / `Emblem_Nationality` 切换（`studio\resources\native-card-widgets.json`）；
  渲染侧只看一个布尔 `meta.national`（`studio\pc-resources\tournament_hub\hub.js:770` 与 `:810`），而 `meta` 是**网关**
  通过 `POST <hub>/portraits` 下发的（地址/token 在 `data\gateway\pc-studio-auth.json`）。
  线路上本来就同时给两个归属：`initial_base_team_id`（俱乐部）与 `initial_base_national_team_id`（国家队），
  见 `runtime\root\outputs\reference\decrypted\094_gate_CMD_GET_MYCLUB_PLAYER_DATA_resp.txt`（142 / 211 次）。
  池内 15,447 张（2026-11-29 重数）：只有俱乐部 12,427、只有国家队 2,446、**两个都有 191**、都没有 383 ——
  这 191 张就是「加了俱乐部仍显示国家队」的高嫌疑对象。**推论**：`initial_base_national_team_id` 非 0 时渲染侧取
  `national=true`，要换回俱乐部队徽得清掉这个「第二个归属」（改俱乐部时顺带清）。
- **队徽探针** `work\ef27-add-card\probe_emblem.py`（只读，不改存档/容器）：确认 8086 在听 → 自动探测 `<hub>/portraits`
  → 打印指定卡的 `meta`（重点 `national`）与它在存档里的归属。用法 `python -B probe_emblem.py`、
  `--ids 卡号,…`、`--dump`、`--paths`。改归属前后各跑一次，`national` 翻转即坐实。
  **实测（2026-11-26，游戏在跑）**：网关根路径是「巅峰赛」页（`/`、`/weekly`、`/growth/{snapshot,weekly-*}`，
  鉴权头是 `X-Growth-Token`，token 在 `data\gateway\pc-studio-auth.json`）；**hub 的 `/portraits` 这台机子上不存在**——
  `pc-world.json` 的 `tournaments` 为 `[]`（没开锦标赛）时相关路由 404，未登记的 POST 一律被
  「请通过养成版启动器进入游戏」挡回 403。所以 `national` 标志只能等 hub 挂出来时观测，或改用游戏内目视。
  **网关看不进去**：`runtime\pc_growth_gateway.pyd` 是 VMProtect 加密的（`h.vmp1` 段、0 条可读字段名），只能实跑观测。
- **自制卡不能改俱乐部**（v0.7.1 起拦下）：卡面走工坊资源，改归属后卡面不跟着变
- **自制卡（80 张）的现状**：来源是存档 `published-record`，不是另外的目录/文件；v1.9.2 起走高精度
  （立绘抠白后当人物层 / 整卡面当 f01，见「预览」一节），读不到立绘才退模拟卡面；
  少数自制卡 `initial_base_team_id` 存的是国家队 id（如 Lev Yashin 显示 俱乐部 Russia、国家队 N/A），
  这是工坊记录本身的字段，工具没做纠正；**自制卡已真写盘**（2026-11-29 重数：池内 80 张 80/80 已拥有，
  其中 67 张 `source=addcard-tool`、11 `match_stats`、2 `growth-signing`；56 张解约在 `warehouse`）
- **窗口几何**：`settings.json` 里可能残留旧版写坏的 `1920x1057+-131+69`（负坐标串），`fit_geometry()` 能容忍并夹回屏幕，正常关闭一次就会写回干净值
- **新版 UI 的三个已知瑕疵（2026-11-27 记录；第 2 条已于 2026-11-28 v1.0.1 修掉）**：
  1. 右侧预览 info 面板的「卡种」显示**完整值**（如 `Epic-BigTime`），而列表列显示短名（`BigTime`）——同页两种写法；
  2. ~~「加入并改俱乐部…」对话框的「现联赛」列显示的是**联赛 id**（如 `113`）~~ → **2026-11-28 v1.0.1 已改**：
     `league_label(id, zh=…)` 统一显示 `联赛名（id）`（如 `English League（113）` / 中文名模式下 `英超（113）`）。
     英文名表 `LEAGUE_NAMES`（24 条官方名，J1/J2 去赛季前缀，取自网关 ML_COMPETITION_REGISTRY 导出）；
     中文名表 `league-zh.json`（24 条，`{"leagues": {id: 中文}}`，勾「中文名」时用，改完重启生效）。
     池内 `101/192/200/210/221/337/340/346/588/703` 这些两边表里都没有的 id 仍显示裸 id；
  3. `ui.py`（拆分后未改的原版界面）仍留在工具目录里，**已无引用**，属死代码。
- **新版 UI 的预览竞态**：只有 120 ms 防抖 + 单 job `after_cancel`，**没有代次守卫**；后台导出比选中慢时理论上仍可能把上一张的原画盖到当前卡（连续快速点选未复现）。
- **隐藏名单**（`card-index.dat`，**2026-11-27 起为空**）：只在**展示层**过滤（`load_rows()` 里 `continue`），存档不动；
  `--add <卡号>` 与 `--dry` 仍能加/查（没拦）。文件里只有 `sha1("ef27-hide:" + 卡号)` 前 16 位，没有明文卡号，
  名单用 `python -B addcard.py --hide/--unhide <卡号>` 维护，改完要重开工具才生效。
  这是**抬门槛不是安全**：卡号空间有限，愿意反推的人还是算得出来

## 当前进度与下一步（2026-11-29 更新）

- **v1.9.6 已发布（2026-11-29）**：`VERSION = "1.9.6"`、`CACHE_VER` **p12 → p13**。
  产物：`_dist\ef27-add-card-v1.9.6\`（**257 文件 / 126,465,135 B**，根目录含 2 张截图）+
  `_dist\efb27养成版v2.1--加卡器v1.9.6.zip`（**54,196,423 B / SHA256 `C3B9AFED567FAB5F50C4F2A408CCD61C128FE5B3A320C3A80040AFDCEC15EC71` / 346 条目**）。
  只改一处：`preview._is_dark()` 判黑从**只看 R 通道均值**改成**按亮度 `L`**。原因：`89132382660721`
  （BigTime 0501/268）的卡级 `f01` 是双色纯蓝图 `(11,40,217)/(5,21,202)`、R 均值 8.6 → 旧判据把它当黑层，
  触发 v1.9.5 的「纯黑 f01 直接停」→ 整卡深色。修后 `_is_dark=False`、`is_black_f01=False`、`black_stop=False`，
  该卡背景用回蓝层 `(11,40,217)`，成品 mean `(93.3, 92.4, 140.6)`。
- **v1.9.5 已发布（2026-11-29，纯黑 f01 直接停）**：`VERSION = "1.9.5"`、`CACHE_VER` **p10 → p12**。
  产物（**以用户重压的那份为准**）：`_dist\ef27-add-card-v1.9.5\`（**257 文件 / 126,464,361 B ≈ 120.6 MB**，
  根目录 5 文件 = 3 个原文件 + 用户放的 `运行截图1.png` 467,039 B / `运行截图2.png` 391,276 B）+
  `_dist\efb27养成版v2.1--加卡器v1.9.5.zip`（**54,004,440 B / SHA256 `B59B9A1DA3D8ECFCC81447EA95044BCB783CFB46C318BF965B4B098D5B7CAE58` / 347 条目**）。
  ⚠️ 打包脚本的原始产物 `_dist\efb27养成版--加卡器v1.9.5.zip`（53,411,589 B / 345 条目 / **无截图**）仍在磁盘上，**别再分发**；
  打包细节与验证记录见 `ef27-add-card-release` 的「v1.9.5 打包要点」。
  - `preview.py`：新增 `black-f01.json` 策略（`mode: stop|continue`、`types` 白名单）、`is_black_f01()`
    （**先看文件大小 ≤1,200 B，纯黑 f01 不解码、不进渲染**）、`black_f01_stop()`；
    `compose_layers()` 在「每卡 f01」之后立刻判：本期 f01 是纯黑占位 → 画布留深色，**不再往下借**
    （f04 / m01 / 设计级 / 动效帧全不试）。
  - 影响面（用审计脚本 `.tmp\tools\f01_black_audit.py` 对容器里 4,170 张 f01 全量判定 + 存档卡分布）：
    **1,617 张官方卡**的底由「借来的」变成深色——
    Epic 525/954、ShowTime 623/787、Highlight 309/7,926、POTD 160/160；POTW/POTM/POTS/Featured/Legendary
    没有纯黑 f01（是"无 f01"，继续走原链），不受影响。Epic 的 428 张真底（315/319 那类）也不受影响。
  - 实测：Epic 270/316/318、Highlight 1291、ShowTime 468 的合成角像素从金/青变成 `(12,14,20)`；
    315/319、POTW、POTM、Featured、Standard、Legendary、BigTime 的 sha1 与 v1.9.4 逐字节相同。
  - **自制卡同步**（同日补）：`black_f01_stop()` 对 agent≥4000 且**拿不到官方本期 f01** 的卡也返回 True
    —— 自制卡的「person 模式」（立绘只有抠图）以前还会去借设计级 `0500_0_f01`，现在同样留深色；
    「face 模式」（作者整卡面）走 `orig['f01']`，在判停之前就贴上了，不受影响。
    实测 23 张自制 Epic（0500 person）均值从 ~121 降到 ~101；face 模式与官方卡不变。
  - **审计脚本**：`.tmp\tools\f01_black_audit.py`（一次 `-p "*Variation2022/*_f01*"` 导出 4,170 张再判黑；
    `--export` 强制重导、`--json` 落期次清单、`--no-db` 只报期次。实测 355 个纯黑期次 / 1,137 真底期次）。
    **待正式化**：本应放 `work\ef27-add-card\tools\`，但该目录在 DSH workspace-write 沙箱下不可写（提权被拒），
    所以先落在 `.tmp\tools\`；换游戏版本后重跑它即可更新上表。
- **v1.9.4 工作副本（2026-11-29，修「静态底漏用文件」，已随 v1.9.5 打包）**：`VERSION = "1.9.4"`，只动 `preview.py`。
  1. **前缀匹配**：`_batch_scan()` 与 `agent_asset()` 找文件改成 `rglob('<prefix>_<slot>*.png')`（排除 `_max`，
     精确名优先）。原因：设计级 `f01`/`m01` 的真实文件名**带代表卡号**（`0400_0_f01_70368744185175_.png`、
     `0600_0_f01_105553116376103_.png`、`0100_0_m01_17592186155054_.png`），老代码只认 `0400_0_f01.png`
     → 拷不进 SHARED，还 `_miss_add()` 判「容器里没有」，之后被 `_miss` 短路永远不再扫。
  2. **负缓存自动作废**：`_game_stamp()` + `_gamever.txt`（`game\pak`、更新包目录的 mtime + `dt870` size），
     每个进程第一次用负缓存时比对，变了就 `clear_miss()`（连带 `.scanned`/`_empty.json`）。
  3. 实测：旧缓存 89 条 `_miss` + 74 个 `.scanned` 自动清掉；`shared_asset(0400)` 立刻拿到
     `0400_0_f01.png`(89 KB)/`0400_0_m01.png`(34 KB)，`0600_0_f01.png`(84 KB)/`0600_0_m01.png`(33 KB)；
     `design_layer(m01)` 对 Featured/Legendary 也真的取到设计级 m01（横版底不再退 b02/f01）；
     把 `_gamever.txt` 改坏后新进程 `.scanned` 5 → 0、指纹自动修回。
  4. **240×340 成品没变**：13 张基准 sha1 与 v1.9.3 逐字节相同（`CACHE_VER` 仍 p10）——因为 0400/0600
     的设计级 f01 还被 `design-fallback.json` 挡着，精选要真出底得做 T20（第 3 条，未做）。
- **v1.9.3 工作副本（2026-11-29，截帧兜底默认关，已随 v1.9.5 打包）**：`VERSION = "1.9.3"`、`CACHE_VER` **p9 → p10**。
  - `preview.py` 新增 `anim_still_enabled()` + 配置 `cardrender\epic-anim-still.json`（`{"enabled": false}`）；
    `epic_period_bg()` 的「本期 f01 → 动效 f02 解一帧」第二步现在受它控制，关着时直接返回 None，
    由后面的设计级 `0500_0_f01` + 花纹兜底；缓存键带上开关值，改配置立刻生效（不用重启）。
  - 实测（关）：`anim_still_enabled()`=False；`0500/316`、`0500/318` 的 `epic_period_bg()` 返回 None，
    整卡 sha 由 `433190ce…` → `ce61bd06…`、`c3c065e0…` → `0d215b31…`（不再用 f02 帧）；
    `0500/319` 仍用本期 `f01`（本来就不是截帧）。把配置临时改成 true 验证过：316 又回到 `0500_316_f02_v.png`，随后已改回 false。
  - 其他（自制卡高精度、名字回退、默认排序、渲染状态位置、skip 规则）**均未改动**。
- **v1.9.2 工作副本（2026-11-29，自制卡追平官方高精度，已随 v1.9.5 打包）**：`VERSION = "1.9.2"`。
  1. `addcard.py` 新增 `is_custom_card()`（agent≥4000）、`custom_card_layers()`、`render_custom_high_res()`、
     `render_preview_card()`：**有抠图 → `_`/`_l` 当人物层；没抠 → 整卡面当 `f01`**（用户方案），
     走同一套 `compose_layers(full=True)`，于是自制卡也拿到真实卡框/配色、队徽/国旗、星级、增能图标、日期角标。
  2. `addcard_ui.py` 去掉 `not is_custom` 的拦截；高精度两条调用点（正常渲染 + 动效失败的退回）都改走 `render_preview_card()`。
  3. `preview.py`：`agent_asset()` 对 agent≥4000 直接返回 None（工坊卡没有 `<设计>_4xxx_*` 官方期次资源，
     以前每张要白扫 2~3 s）；`epic_period_bg()` 对 agent≥4000 不再借设计级 f02 动效帧。
  - 实测：Yashin（不透明整卡）mode=face、0.4 s；Gerrard（42% 透明抠图）mode=person、0.0 s；
    Iniesta mode=face、1.9 s；三张出图 100% 不透明、角上是 EPIC 金框 (188,146,81)。
  - **已知取舍**：整卡面类若作者已经把名字/OVR 画进图里，`render` 会再叠一遍（要看实物定）；
    自制 BigTime（0501，25 张）底仍是深色，因为 `design-fallback.json` 对 0501 默认不借设计级。
- **v1.9.1 工作副本（2026-11-29，界面两处调整，已随 v1.9.5 打包）**：`VERSION = "1.9.1"`，只动 `addcard_ui.py`：
  1. **渲染/导出状态挪到预览图下方**：新增预览栏 `render_lbl`（在卡面图之后、`info` 面板之前），`set_render()`
     统一写它；「正在合成高精度卡面 / 已生成 / 合成失败 / 正在导出原画 / 原画已导出 / 动效合成 / 帧数 /
     退回静态高精度」全部改走这里，底部状态栏只留计数。换卡时先 `set_render()` 清空，避免显示上一张的旧状态。
  2. **默认排序 = 卡号从大到小**：`sort_state` 兜底从 `ovr` 改成 `card_id` + `desc`，靠 `settings.json` 的
     `"default_sort": "card_id_desc"` 标记做一次性迁移（老 settings 里存的 OVR 排序会被忽略一次）。
  - 冒烟验证：`ProbeTk` 起窗口 12 s 后取 Treeview → 前 5 行卡号 `88047366601026 / 88047366549630 / …`，
    表头显示「卡号 ▼」；渲染状态标签位于 `x=1419 y=589`（预览图下方），底部状态栏不再出现渲染文字；
    GUI 9.1 s 正常退出、无 `crash.log`。
- **v1.9 工作副本（2026-11-29，已改完并本地验证，已随 v1.9.5 打包）**：从 v1.8 升版，只动两处，
  **加卡/存档逻辑一行没动**：
  1. **Epic 静态背景**（`work\ef27-base\card-render\cardrender\preview.py`）：
     - 新增 `epic_period_bg()`：Epic(0x50) 先取**本期 `f01`**（不透明、240×340），再取**本期动效 `f02` 解一帧**
       （`anim_bg_still(agent_only=True)`，之前是死代码），排在设计级 f04 之前；
     - `epic_design_bg()` 加「不透明占比 ≥60%」门槛：`0500_0_f04` 只有 36%、中心 alpha=0（是**金框**不是底图），
       以前被当整卡面贴 → Epic 卡中间永远深色（用户报「静态背景不加载」）；
     - `_design_bg`（底图 f01 + 花纹 f04）移到 `_shared_bg` 之前；
     - `b02` 不再当大卡面兜底（`0500_316_b02` 76% 全透明）。
  2. **名字回退**（`work\ef27-add-card\addcard.py`）：`base_name_index()` + `name_for_card()` 末尾借
     **同 base 号（低 28 位）** 别的卡的名字 → 无名 **49 → 23**（`88046292831669` → Luís Figo、
     `88045755869252` → Raphaël Varane、`88046292697896` → David Seaman…）。
  3. **开动效时的跳静态底要认槽位**（`addcard.py`，2026-11-29 用户要求）：`anim_layer_slot()` 先按
     `anim-map.csv` 的槽位映射把层名解析成 f02/f05/f10（更新包里的层名是哈希，如 `cf29f2b1f224_v`，
     看名字分不出来），`anim_skip_static_bg()` **只允许 f02（主体背景层）关静态底**；f05（辅助）/f10（流光）
     一律保留静态底，否则只剩深色画布 + 光效。影响面：**505 张**（Epic 341 + ShowTime 164，全是 f05）；
     528 张哈希 f02 的卡照旧 skip；实测 Epic f05 样本底座亮度 33 → 58（静态底回来了），ShowTime 样本不变。
  - 验证（2026-11-29）：13 张跨卡种基准渲染里 **POTW / POTM / Highlight / ShowTime / Featured / Standard /
    Legendary / BigTime 逐字节不变**（sha1 同值），只有 Epic 变了（预期）；5 张 Epic 整卡渲染 100% 不透明、
    亮度 82~104，不再有黑心；`--version` = 1.9、`--list` 正常。
  - 待办：**打包发行走 `ef27-add-card-release`**（每次打包前先问用户）；`_dist` 当前版本 **v1.9.5（2026-11-29 已打包）**。
- **v1.7 已发布（2026-11-29）**：`_dist\ef27-add-card-v1.7\`（**213 文件 / 121,688,775 B ≈ 116.1 MB**）+
  `efb27养成版--加卡器v1.7.zip`（**52,568,227 B / 281 条目 / SHA256 `C1B66C5748DC0870B378BA3F97E19EC0722E4D767859B4AAC7FBF8DBF0FE5AF1`**）。
  本版内容（**加卡规则/存档格式未动**）：
  1. **预览合并导出（C 方案）**：`preview.fetch_bundle()` 一个 cue4parse 进程导「卡级 + 本期 agent 级 + 设计级」三层，
     需要借期次底的卡 **8.8 s → 3.9 s**，成品 PNG 逐字节一致；`render_high_res()` 先走它，失败退回 `fetch_orig`。
  2. **换卡插队**：`Popen.terminate()` + `_BUNDLE['gen']` 代次令牌 + 界面 `_ticket` 守卫，换卡 **0.8 s** 内杀旧起新。
  3. **卡框配色**：POTW 读 `cardrender\potw-agent-colors.json`（217 期）；**POTM 新增 `cardrender\potm-agent-colors.json`**（43/94 期，
     见 `ef27-card-face` §3.3.2）；Highlight/ShowTime 青紫渐变（`cardface.GRADIENT_OVERRIDE`）。
  4. **增能图标按原生 category** 取 `booster_1..5`（`frames\boosters\booster-grades.json` 418 条）；
     **空槽 `136` 画灰色 `booster_empty`**（`render.booster_grade_of()`）；定义表 `frames\boosters\booster-catalog.json`（471 条）。
  5. **Trending 名字抬 -32** 判据改成「`agent≥340` 或带增能」（`cardface._name_shift(type, has_booster, agent)`）。
  6. **设计码列按 `(style, agent)` 数值排序**（`core.design_sort_key()`），修掉「4 排到 398 后面」。
  7. **`CACHE_VER` p5 → p8**（标题显示 `v1.7 · p8`，旧 `art-cache` 图自动作废）。
  8. **包内高精度预览修复**：v1.6 包的渲染库 `ROOT` 按仓库布局推断 → 包内指到包目录 → `cue4parse -i` 找不到 `game\`，
     静默退回低精度；v1.7 给 cardrender 6 个模块加 `EF27_GAME_ROOT` 覆盖，`_setup_render_env()` 设到游戏根，
     包内实测 POTW/POTM 都能出高精度图（详见 `ef27-add-card-release`）。
  9. **彻底不依赖 `work\`（2026-11-29 二次打包修）**：`_load_cardface()` / `anim_modules()` 原来先往 sys.path 插
     `ROOT/work/ef27-card-redraw/tools`、`ROOT/work/ef27-card-redraw` 再 `import cardface / anim_preview`，
     于是**打包后仍然加载本机 `work\` 里的兼容垫片**（干净机器会上直接 ImportError）；现在先 `redraw_modules()`
     再 `from cardrender import cardface / anim_preview`，只有共享库缺失才退回老路径。
     **回归测试**：把 `work\ef27-card-{tool,redraw,render}` 改名后跑 `.tmp\probe_clean.py <app>`，
     四个模块 `__file__` 必须都在 `app\` 下。
  - 新增工具/数据：`work\ef27-base\card-render\parse_card_id.py`（卡号解析，位域见 `ef27-card-types-render` §5）、
    `potw-agent-colors.json` / `potm-agent-colors.json`、`frames\boosters\booster-{catalog,grades}.json`、
    `_trace\potw-agents\`（217 张逐期模拟卡 + `_sheet.png` + `report.csv`）。
- **v1.6 已发布（2026-11-28）**：`_dist\ef27-add-card-v1.6-BUG高精度预览失效\`（**209 文件 / 115.7 MB**）+
  `efb27养成版--加卡器v1.6-BUG高精度预览失效.zip`（**52,534,219 B / 277 条目 / SHA256 `C8896E59…611A3`**）。三件事：
  ① **静态底修复**：POTM/POTS/Featured/Highlight 等不再整张深色（`_shared_bg` 拆出 gate，见 `ef27-card-face`）；
  ② **找存档/找 python 改 6 层 + 弹窗**：`_pick_root()` = `EF27_ADD_CARD_ROOT` → `root-path.txt` → 6 层内自动找
     → 弹窗选游戏根目录（写回 root-path.txt）→ 兜底；启动器/诊断.cmd 同规则（`FolderBrowserDialog` 选到就记忆）；
  ③ **性能**：`fetch_orig` 空结果落 `orig-cache\_empty.json`（3.4 s → 0）、`game_running(cached=True)` 复用 3 秒
     （0.34 s → 0，写存档前仍走实时）。包内 `app\cardrender\` 带两份默认配置，`nations\` 国旗缓存**不再随包**。
- **v1.5.1（2026-11-28，上一版）**：用户要求「根目录只留启动/检测/使用说明」，于是把包重排成
  **根目录 3 个文件 + `app\`**（`_dist\ef27-add-card-v1.5.1-BUG高精度预览失效\`，225 文件 / 116.3 MB；
  `efb27养成版--加卡器v1.5.1-BUG高精度预览失效.zip`，**54,165,992 B / 301 条目 / SHA256 `F9B7B90F…8AC2`**）。
  `addcard.VERSION = "1.5.1"`；**代码/加卡规则/存档格式与 v1.5 完全一致**，只改布局：
  - 程序、json、`cue4parse.exe`、`workshop_art.py`、`cardrender\`、`ffmpeg\` 全进 `app\`；
    `cache\`/`art-cache\`/`logs\`/`backups\`/`settings.json` 运行时也落在 `app\`，根目录永远干净。
  - 包内 `addcard.py` 多一处补丁：`ROOT = _find_game_root(HERE)`（往上找 `data\gateway\my-team.sqlite3`），
    因为 `app\` 比开发目录多一层；开发目录仍是 `HERE.parent.parent`。
  - `打包.py` 现在一键出目录 + zip：`python -B work\ef27-add-card\打包.py`（`--dir-only` 只出目录）。
    它顺带改 `打开加卡器.cmd`（UTF-8，补 `app\`）与 `诊断.cmd`（GBK，取 `_dist\_build\ef27-add-card-v1.0.0\` 那份）。
  - **v1.5 的两个包保留不动**（`_dist\ef27-add-card-v1.5-BUG高精度预览失效\` + 同名 zip）；v1.0.0 仍是冻结版。
  - 细节（6 处补丁、编码坑、验证记录）见 `ef27-add-card-release` 的「v1.5.1 打包要点」；
    逐条说明在 `work\ef27-add-card\HISTORY.md`（v1.5.1 节）。
  - 已实测「解压到 `<游戏目录>\work\` 下」再启动：启动器能找到 `..\..\python\pythonw.exe`、
    `--version` 正常、包内 GUI 冒烟 4.9 s 正常退出。
- **v1.5 已发布（2026-11-28）**：`_dist\ef27-add-card-v1.5-BUG高精度预览失效\`（225 文件 / 116.3 MB）+
  `_dist\efb27养成版--加卡器v1.5-BUG高精度预览失效.zip`（**51.7 MB / 54,240,689 B** / 280 条目 / SHA256 `A8F1D17D…8DFA26D`）。
  **包结构变了**：没有 `app\` 层，**必须解压到 `<游戏目录>\work\` 下**（`ROOT` 用 `HERE.parents[1]` 解析到游戏根目录，
  放别处启动会提示「找不到存档」）。包内自带 `cardrender\`（5.9 MB 渲染库）与 `ffmpeg\`（87.5 MB，动态背景解码），
  `league-zh.json` 也进了包；`addcard.VERSION = "1.5"`。更新说明见 `HISTORY.md`（v1.5 节）。
  **重打命令**：`python -B work\ef27-add-card\打包.py`（`--out 目录 --dir-only` 可试跑不覆盖）；
  它从 `cardrender\` 整目录 + `work\ef27-base\card-render\ffmpeg-files.txt`（34 个 ffmpeg 文件，源 `C:\Program Files\Shotcut`）
  取依赖，把 `addcard.py` 打 5 处补丁（`CUE_KEY`、`_cue_key` 顺序、`CUE_TOOL`、`_setup_render_env`、启动根目录检查），
  说明用 `work\ef27-add-card\使用说明模板.txt`（**UTF-8、沿用 v1.0.0 章节结构，别改回 GBK/短文本**）。
  出完包记得删 `cache/art-cache/logs/settings.json` 再压 zip。
- **v1.1 工作副本（2026-11-28）**：预览大改，**不碰写存档逻辑**——加卡/改俱乐部/撤销/补全/级联删除与 v1.0.1 一致。
  ① 「加入并改俱乐部…」的「现联赛」列与底部提示、CLI `--edits` 统一成 `联赛名（id）`
  （`LEAGUE_NAMES` 24 条官方英文名 + `league-zh.json` 24 条中文名，`league_label(id, zh)`，缺名回落裸 id）。
  ② **预览两档精度**：「高精度模拟」= 复用换卡面工具的 `compose_layers`+`render`
  （`render_high_res()`，缓存 `art-cache\<卡号>_full.png`，首次 0.8~9 s / 二次 7~20 ms，失败退回低精度）；
  下面是「动态背景（仅高精度）」= `anim_background_frames()`（f05/f02 背景片，无则 f10 流光，15 fps）。
  存 `settings.json` 的 `preview_quality` / `preview_anim`。
  ③ 静态底链路与换卡面工具共用：每卡 f01（黑占位跳过）→ agent f04 → 设计级 f04（受 `design-fallback.json` 控制）
  → 共享/渐变；m01 是横版（466×342）头像背景、不是小图背景（小图原生背景 = b02 240×340，见 `ef27-card-face` §3.6.1）。
  ④ 版本号单一来源 `addcard.VERSION`（现 `1.1` / `VERSION_DATE`），窗口标题读它、CLI `--version`。
  **`_dist\` 仍是冻结的 v1.0.0，没有重新打包**——要发 v1.1 先问用户，按 `ef27-add-card-release` 走；
  打包时高精度依赖 `work\ef27-base\card-render\cardrender`（9 个 py + `frames` + `native-layers.json`，见其 `manifest.json`），
  要么一起带上，要么缺依赖时自动退回低精度。更新说明见 `HISTORY.md`（v1.1 节）。
- **v1.0.0 已冻结**（2026-11-27，用户要求暂时冻结；适配养成版 **V2.1**）：
  `_dist\ef27-add-card-v1.0.0\` + `_dist\efb27养成版--加卡器v1.0.0.zip`（**17,572,598 B** / SHA256 `2BBC7AA4…FACDECE9`，
  16 个文件）。**冻结后不要再改这两个产物**；确实要修就发 v1.0.1，并重新记录指纹。
  注意：`_dist\ef27-add-card-v1.0.0\` 这份**被真实使用过**（`app\settings.json`、`app\logs\app.log`、`app\art-cache\`
  是运行时产物，2026-11-27 14:20 / 17:48 两次跑过），**它不是干净的打包源**，重新打包请用 `_dist\_build\ef27-add-card-v1.0.0\`。
  另：zip 里的 `使用说明.txt`（4,657 B）比目录里那份（4,658 B）少一个「`「`」——14:06 那次压包之后才补的错字，冻结版保留原样。
- **v1.0.0 已发布**（2026-11-27）：界面从 `addcard.py` 拆出 → `ui.py` → 由 Claude 重写成 `addcard_ui.py`（深色主题、预览栏、双击/回车加卡、右键菜单、快捷键、「更多」收纳），
  `addcard.py` 的 GUI 分支已改为 `from addcard_ui import gui`；版本号升 `v1.0.0`、更新说明已写（现并入 `HISTORY.md`）。
  指纹与打包流程见 `ef27-add-card-release`。v1.0.0 与 v0.7.2 的加卡规则/存档格式**完全一致**，只换了界面。
- **已实测**：Windows + 真实存档 GUI（15,447 行加载、筛选、预览、排序、状态栏、深色标题栏、无 crash.log）；
  真实存档**加卡**（2026-11-27 13:42 加 14 张、13:46 加 11 张；到 2026-11-29 累计 **31 批 125 张**，
  首末批次 2026-11-25 14:48 → 2026-11-29 12:07 UTC；**2026-12-03 复查为 29 批 112 张**，差额是之后删除/解约清理掉的）；包内 CLI（`--list`/`--hidden`/`--edits`/`--dry`）；
  **改俱乐部**（「加入并改俱乐部…」写出 `initial_base_team_id`+`_league_id`、`club-edits.json` 有记录）与
  **撤销批次 / 撤销改队**（管理窗口里点过，卡和记录都清干净）——**2026-11-28 用户验收**。
  **补全旧卡、管理窗口的「删除选中」**：2026-11-29 用户确认**已在真存档上试过**（两者都会写存档，仍走「先备份」流程）。
- 发行包还没做的验证：干净机器、Defender 实扫、中文安装路径、残缺环境（缺 `python\`）；`诊断.cmd` 与崩溃弹框未实跑。
- **下一步功能候选**（按性价比，2026-11-26 盘过一遍）：
  1. ~~【必修】预览配色/卡框回归~~ **已于 2026-11-27 修好（仅 `work\ef27-card-redraw\tools\cardface.py`）**：
     v0.7.2 改名后 `DEFAULT_PALETTE` / `frame_mask()` 按精确名匹配失效，**实际影响 4,513 张**（0x30–0x33 共 3,608 +
     0x61 的 737 + 0x51 的 168，不是原先估的 737+157），全部退回灰底 `CFCFCF/979797` + `epic.png`。
     修法已落地：新增 `family()` 做「取 `-` 前半段」归一（未知值原样返回），`colors()` / `frame_mask()` 先过它；
     同日又修了**上色方向**（旧算法用遮罩 R 通道做对角插值 → 上下颠倒；改为四角/纵向 UV 渐变）。
     自检 `python -B .tmp\cardface-check\check.py`（打印配色/卡框）+ `grid.py`（走 `_render_preview` 渲染十个卡种）。
     **`_dist` 里那份独立 `cardface.py` 仍是旧版**，要同步得重打包（打包必须先问用户）。
  2. 卡种列宽自适应（`Highlight-ShowTime` 19 字符会被 80px 截断）。
  3. GUI 批量粘卡号加卡（CLI 已有 `--add <卡号…>`）。
  4. 加卡前预检报告（已拥有/在仓库/池里没有/无面图/上限=1 一次列清）。
  5. 仓库取回（删 `warehouse` 行）、塞阵容（写 `squads.player_list`）——各需 1 张卡的游戏内验证。
  6. 加卡时选起始等级（`level_info` 格式已知，但要连 `exp_total` / `_careerplan_base_parameters` 一起验）。
  另有四个观察项（2026-11-27/28）：**`highlight.png` 仍未被使用**（Highlight 族现在用 `epic.png`，改用会动 8,402 张的观感，属观感改动、需拍板）；
  **POTW 卡框颜色已定案（2026-11-29）**：`render.potw_row()` **先读期次表**
  `cardrender\potw-agent-colors.json`（`{agent: 行号}`，开发目录读外层
  `work\ef27-base\card-render\potw-agent-colors.json`），按 `(player_id>>28)&0xFFF` 命中就返回、
  不看画布；表未覆盖的新期次才退回卡面取色。只在**高精度**那条路生效（低精度
  `decorate_card` 仍按绿画），详见 `ef27-card-types-render` 的「已定案」；
  **Highlight / ShowTime 卡框取色已定案（2026-11-29）**：两族都是「上青 `3CDCFF` → 下紫 `B432FF`」渐变，
  `cardface.GRADIENT_OVERRIDE` / `GRADIENT_ROWS` 把官方纯紫行（`6_0_0`/`6_1_0`）压掉，高低精度两条路都生效，
  详见 `ef27-card-types-render` 的「已定案」；
  **池内张数已按 2026-11-29 重数**（`managed_cards` **15,447** = 15,367 原版 + 80 自制；`load_rows` 15,447；
  `gameplayers` 136 / `warehouse` 110 / 在队 26；自制池 80/80），完整口径与重数命令见「张数口径」一节；
  正文 v0.x 变更记录里的 14,965 / 14,888 / 77 是当次时点的历史值。
  明确不值得做：改国籍（游戏不读实例 payload）、新建球员、自制卡改俱乐部、给「有卡无图」的卡补纹理、`~mods` 自造容器。

## 待游戏内验证 / 已确认

**已确认（2026-11-26 游戏内）**：
- `gameplayer_id.serial` 修复后**升级链路通**（修完的卡练满过 40/40、36/36）。
- 「加入并改俱乐部」对**原版卡生效**：游戏内俱乐部/联赛随 payload 变化。
- **卡种显示名 8 个字节全部核对完**：`0x10` 传奇 Legendary、`0x30` 状态火热 POTW、`0x31–0x33` POTM/POTS/POTD、
  `0x40` 精选 Featured、`0x50` Epic、`0x51` Epic-BigTime、`0x60` Highlight、`0x61` Highlight-ShowTime。

**仍待验证**：
1. **队徽归属优先级**（今天卡在这一步）：`initial_base_national_team_id` 非 0 时是否压过俱乐部，目前是推论。
   两条路：A) 等 `pc-world.json` 的 `tournaments` 非空（hub 挂出来）再跑 `probe_emblem.py`；
   B) 退游戏后把 `52889032722855`（Haaland，俱乐部 173 / 国家队 16）的 `initial_base_national_team_id` 清零，
   进游戏看队徽是否变俱乐部（有备份、可撤销）。
2. 发行包（v1.0.0）的**用户侧双击实测**：包内 GUI 已在开发机跑通（15,447 行加载 / 15,333 行插入 / 无 crash.log），
   但「解压到任意目录 → 双击 → 首次选根目录」这条路径还需人工点一次（沙箱里只跑了 CLI + 目录外退出）。
3. 旧条目仍未动：星级显示、普卡 Standard 加卡、上限=1 的卡。（~~自制卡真写盘加卡~~ **已不再待验**：
   池内 80 张自制卡 80/80 已拥有，其中 67 张是 `addcard-tool` 写入的，见「已知限制」。）

## CLI

```
python -B addcard.py --version           # 版本号（读 addcard.VERSION）
python -B addcard.py --dry <卡号...>     # 只打印将写入的 payload 摘要，不写存档
python -B addcard.py --add <卡号...>     # 批量加卡（需游戏退出）
python -B addcard.py --repair            # 修复所有加卡记录
python -B addcard.py --list              # 打印前 20 行
python -B addcard.py --hide <卡号...>    # 加入隐藏名单（只写哈希，重开工具生效）
python -B addcard.py --unhide <卡号...>  # 移出隐藏名单
python -B addcard.py --hidden            # 只打印名单条数
python -B addcard.py --add-club <队名/ID> <卡号...>  # 加卡并改俱乐部（联赛自动带）
python -B addcard.py --edits             # 列出改队记录
python -B addcard.py --revert-edit       # 撤销全部改队（连卡一起删）
set EF27_ADD_CARD_DB=<路径>              # 用副本存档调试（不碰正式存档）
```

## 实现要点（改代码前先看）

- **预览层改为「合并导出」+ 插队（2026-11-28，C 方案；**已在 v1.7 随包**）**：`preview.fetch_bundle(card_id)`
  用**一个** cue4parse 进程（`-p` 可重复：卡级 `*Thumbnail/Player/*<卡号>_*` + `*Variation2022/<设计>_<agent>_*`
  + `*Variation2022/<设计>_0_*`）把三层一次导出，再扇出到 `orig-cache\<卡号>\` 与 `_shared\`（写 `.done`/`.scanned`）。
  实测：**需要借期次底的卡 8.8 s → 3.9 s**，成品 PNG **逐字节一致**（SHA256 同值）；有每卡 f01 的卡 2.3 s → 2.8 s（小亏，多扫了 agent 期次）。
  三层都缓存时不开进程；本期/设计级已缓存时只导卡级（≈2.3 s）。`render_high_res()` 先走 bundle，失败自动退回 `fetch_orig`。
  **插队**：`preview.cancel_bundle()` 用 `Popen.terminate()` 杀掉在跑的导出（`subprocess.run` 版做不到），
  `_BUNDLE['gen']` 代次令牌保证被取消的那次**不写缓存**、等锁期间也来得及放弃；界面 `update_preview` 用 `_ticket` 守卫，
  换卡时杀旧起新（老的「⏳ 等上一张卡面处理完…」分支已删），实测 0.8 s 内收工。界面侧入口 `addcard.cancel_preview_bundle()`。
  **别改回 `subprocess.run`**：它没法中途杀，插队就失效了。

- **预览资产查找走批量扫描（2026-11-28，B 方案；**已在 v1.7 随包**）**：
  `preview._batch_scan(prefix)` 一次 `-p "*Variation2022/<设计>_<agent>_*"` 把 `f01/f04/m01` 一起导到临时目录、
  拷回 `_shared\`，再写 `<设计>_<agent>.scanned` 标记；`agent_asset()` / `shared_asset()` 先查标记，
  **同一期次 / 同一设计之后不再扫**。冷启动首次 10.7–11.8 s → **8.1 s**，二次 7 ms → **3 ms**；
  已缓存期次不受影响（0.44 s）。`clear_miss()` 会连 `.scanned` 一起清（换游戏版本后用）。
  回归实测：POTM 323 / POTS 341 / ShowTime 448 / Highlight 35 前后均值**逐位一致**。

- **行只存 key**：`load_rows()` 的每行带 `club_key` / `nation_key`（球队 id 字符串，`"0"`=无，`"-1"`=国家队映射不到），显示名到渲染时才用 `team_label(kind, key, zh_mode)` 算。这样切语言只重排、不重读存档。
- **筛选按 key**：`match_clubs()` / `match_nations()` 返回 key 集合（中英文/别名都参与匹配，与显示语言无关）；`apply_filter()` 比较 `r["club_key"]`，不要改成比较显示名。
- **注册表**：`club_registry()` / `nation_registry()` 每项含 `label_en`、`label_zh`、`norm`（归一化后的全部搜索词，含别名）。中文名缺失时 `label_zh` 回退英文，保证不空白。
- **语言模式**：`lang_zh`（勾选框「中文名」，默认关=原生英文）；`relabel()` 只重建下拉值 + 重排列表，会尝试保留选中。
- **模糊匹配**：先子串；全部无子串命中才退化到「缩写子序列」和「相似度 ≥0.75」，避免短词乱配。
- **性能**：`load_rows()` 约 1.3s（国籍映射已在同一次遍历里统计，不再额外扫库）；切换语言/排序不重读存档
- **排序**：`sort_state = {col, desc}` + `sort_value(r, col)`（数值列转 int，文本列 casefold；俱乐部/国家队按当前显示语言取标签）；`sort_by()` 由列头命令触发，重新跑 `apply_filter()` 即可
- **设计码列必须按数值排（2026-11-29 修）**：`sort_value()` 里 `design_code` 走 `core.design_sort_key()`（`"0501 / 257"` → `(501, 257)`）。
  **别再退回字符串比较**——字符串会逐字符比，`"0501 / 4"` 会排到 `"0501 / 398"` 后面（第 8 位 `'4' > '3'`），
  看起来就是「4 比 398 大」；`"0501 / 1050"` 也会插到 `398` 前面。别把 `design_code` 改成 `int()` 直接转（带 `" / "` 会抛 ValueError）。
- **状态持久化**：`settings.json` 存 `geometry / filters（含 source）/ columns / sort / lang_zh`；`current_settings()` 采集，`schedule_save()` 800ms 防抖，`on_close()` 再存一次。
- **数据源**：`load_rows()` 每行带 `origin`（`catalogue:` 前缀 = official，其余 = custom）。`source_rows()` 按当前 `src_var`（原版/自制）取子集；
  `apply_filter()` 第一道就按 `origin` 过；`rebuild_choices()` 按当前源重建卡种/位置/俱乐部/国家队下拉，并顺手灰掉「只看有官方数据」。
  **筛选/统计一律走 `source_rows()`，不要再用全量 `rows`**（旧代码的状态栏「模板池 %d」就是全量，会串源）。
- **两个标记别弄混**：`origin`（official/custom）= 卡来源，只用于数据源分流；`has_ref` = 参考集 `verified-card-update.json.gz` 里有没有这卡的 payload，
  只用于「数据」列显示/排序/`art_resource()` 回退。二者独立：原版卡也可以 `has_ref=False`（数据列显示「模板」）。
- **隐藏名单**：`hidden_cards()` 读 `card-index.dat` 的哈希集合（模块级缓存一次），`load_rows()` 用 `_hidden_hash(cid)` 比对后 `continue`；
  `update_hidden()` 负责增删并重写文件（`--hide` / `--unhide`）。只在展示层生效，不影响 `build_payload()` / `add_cards()`——所以 CLI 仍能加。
  换算法只需改 `_HIDE_SALT` 和 `_hidden_hash()`（注意：改了要重新生成名单）。
- **自制卡立绘**：`workshop_art.py` 读 `work/ef27-card-redraw/_data/pc1000/index/{manifest,chunk_blocks,streams}.json` 建索引，
  按 `<卡号>_l.uasset → <卡号>f.uasset → <卡号>_.uasset` 找块，`zlib` 解压后从载荷尾部取宽高（`-24` 处 `w,h`），
  BGRA→RGBA 后返回 PIL 图。`export_workshop_art()` 把原图写进 `art-cache`，再走和官方卡同一条 `show_art()`。
  直读失败时 `export_custom_art()` 用 cue4parse 兜底（`Variation2022/*<卡号>_*` → `Thumbnail/Player/<卡号>_*`）。
  **它是可选依赖**：两条都失败就退回模拟卡面并提示，不影响加卡。
- **导出失败要能查（2026-11-27 加固）**：`_cue_run()` 改为「先严格清空 `art-cache\export-<卡号>`，
  清不掉直接报错；只返回**本次运行之后**写出的 PNG」。老实现 `rmtree(ignore_errors=True)` 会静默失败，
  cue4parse 没写出新文件时把**上一次的旧 PNG** 当结果交回去，现场表现成离奇错误（曾在 `copy2` 上抛
  PermissionError，实际是目录不可写）。**空列表是合法结果**（该卡没资源），调用方靠它走下一级回退：
  `Variation2022/*<卡号>_*` → `Thumbnail/Player/<低28位>_*`。cue4parse 末行输出存 `_cue_last["out"]`，
  会拼进错误信息；`export_official_art` / `export_custom_art` / `export_workshop_art` 失败时
  **各写一行 `log("导出…失败 <卡号>：<原因>")` 到 `logs\app.log`**（以前只显示在界面小字，事后查不到）。
  写缓存失败也会明确报「写不进卡面缓存（<目录>）」——**优先怀疑目录权限**，而不是 cue4parse 坏了：
  对照实验是「`.tmp` 里直跑 cue4parse 能 0.2 秒出图」。
- **仓库**：`load_rows()` 顺带读 `warehouse`（缺表就空集），行里带 `stored`；`warehouse_ids()` 给管理窗口用。
  **任何「是否拥有」的判断都要用 `owned or stored`**，只判 `owned` 会把解约过的卡当成未拥有（会重复加卡）。
- **窗口布局**：根窗口用 grid（主体行 `weight=1`，表格列 `weight=1`，预览栏固定）；**不要再改回 pack**——老实现 `btns.pack()` 排在 expand 的 table 之后，会被塞进表格与预览列之间的缝隙，窗口一窄就只剩一两个字。`fit_geometry()` 负责把保存的几何夹进屏幕。
  另：筛选栏把 weight 给**行尾空列**（新版是 `bar.columnconfigure(6, weight=1)` / `bar2.columnconfigure(10, weight=1)`），**不要给搜索框那一列**——
  否则窗口一宽，右侧的 `数据源/卡种/星级/位置` 会被挤出可视区（2026-11-27 实测 1879 宽时整个卡种下拉不可见）。
  表格 15 列的自然宽度约 1,388 px，**加上预览栏 288 px 才刚好放得下 1879 宽的窗口**；若 `settings.json` 里存了更大的列宽，预览栏会被顶出屏幕。
- **占位符一律 ASCII**：`EMPTY_LABEL = "N/A"`。曾用非 ASCII 破折号，落盘时字符被损坏成 `"     ~"`，选中后 `strip()` 失配、筛不出东西——以后常量别用花式字符。
- **卡种判定**：`card_type_by_id()` 用 `(player_id >> 40) & 0xFF` 查 `card-type-codes.json`；表里没有的 code 才回退存档 `card_type`。另有两条兜底：`showtime-designs.json` 手工指定、存档标 Highlight 但设计族非 Highlight 的按设计族修正。**别再按设计族整族覆盖卡种**。
- **卡面挑选要有黑底检测**：`_pick_cardface()` 不能只看文件名优先级，`_f01_` 对部分设计码是纯黑层（实测 87 个含 f01 的导出里 13 个是黑的），必须用 `_png_is_black()` 过滤。
- **配色/卡框必须走 `cardface.family()`**（2026-11-27 修）：卡种名现在是游戏内显示名（`Trending-POTW` / `Epic-BigTime` / `Highlight-ShowTime`），
  而 `DEFAULT_PALETTE`、`color.json`、`frame_mask()` 的素材仍按基础系列名（`Trending` / `Epic` / `Highlight`）索引，
  `family()` 只做「取 `-` 前半段且命中已知基础名」的归一，未知值原样返回。**别再改成按精确名匹配**——那会让 4,513 张卡退回灰底。
- **上色按 UV，不按遮罩 R 通道**（2026-11-27 修）：游戏 `DT_PlayerCardFrameColor` 每行给的是**四角**（`FA_LeftUp/RightUp/LeftBottom/RightBottom`），
  且每行都 `LeftUp==RightUp`、`LeftBottom==RightBottom` → 本质是**纵向渐变**。旧实现拿遮罩的 R 通道当系数做对角插值，
  结果上下颠倒（顶部紫、铭牌青）。现在 `palette4()` 有四个角就用四角双线性，没有就按 UV 纵向 `ca→cb`；
  已实测 Epic/BigTime/Highlight/ShowTime 四族均值完全一致（±1）。单帧渲染 0.02–0.07s，缓存后复用。
  **注意**：观感主体其实是**设计层美术**（`<设计码>_f01_`，卡框花纹已烘进图里），合成框只是最外一圈；
  预览与游戏不一致时先怀疑"没导出设计层"，不要去调色表。
  自检脚本：`.tmp\cardface-check\check.py`（打印各卡种配色/卡框 + 卡框对比图）、`grid.py`（走 `_render_preview` 出十宫格）。
- **沙箱内跑预览自检要指定副本存档**：`data\gateway\` 在 workspace-write 下**不可写**，而存档是 WAL 模式，
  直接 `sqlite3.connect()` 会因建不出 `-shm` 报 `unable to open database file`。做法：先 `Copy-Item` 主库到 `.tmp\dbcopy\`，
  再 `$env:EF27_ADD_CARD_DB=<副本路径>`（`ro` 也不行，`?immutable=1` 只够读单表）。

## 坑

- **`work\ef27-add-card\` 在 workspace-write 沙箱下写不进去**（2026-11-28 实测）：`Set-Content`、`File.WriteAllBytes`、
  python `open(...,'wb')` 全部 `Permission denied`；用 `diagnose-windows-sandbox-acl` 修过 ACL（`GRANTED`、`WRITE_OWNER` 变 True）
  之后**仍然不行**，要用得把会话切到 **完全权限（full access）**。别反复试写这个目录，`_dist\`、`.tmp\`、`work\`（新建）可写。
- **`.cmd` 编辑的 LF 陷阱（2026-11-28 踩过）**：`write`/`edit` 工具只写 **LF**，而 cmd 拿到 LF 会把 `if (` 块和长行拆坏
  （症状：`'' is not recognized`、`'fined' is not recognized`、`'honw.exe' is not recognized`、双击一闪就没）。
  **发行包不受影响**——`打包.py` 的 `write_launcher()` 会转 **CRLF + GBK**。
  开发目录要转 CRLF 只能用用户自己的终端跑：
  ```
  python -c "p=r'work\ef27-add-card\打开加卡器.cmd';d=open(p,'rb').read();open(p,'wb').write(d.replace(b'\n',b'\r\n'))"
  ```
  现成可用的开发启动器：**`work\加卡器-开发.cmd`**（CRLF+GBK，由 python 写出，已验证能起 `pythonw`）。
  另：`诊断.cmd` 是 GBK，启动器出包也是 GBK（cmd 按 ANSI 读），别统一成 UTF-8。

- **写存档需要完整权限**：`data\gateway\`（以及 `work\ef27-add-card\backups\`）在 DSH 的 workspace-write 沙箱下**拒绝写入**
  （实测 `[System.IO.File]::WriteAllText` 直接 Access denied）。跑 `--add` / `--repair` / GUI 时必须用一次
  `danger-full-access` 提权（`sandbox_permissions`），否则工具会在备份/写库那步失败；只读操作（`--dry`/`--list`）用副本存档即可。
- **`work\ef27-add-card\` 在 pwsh 里也不可直接写**（2026-11-28 实测：`Set-Content`、`File.WriteAllBytes` 都 `Access denied`，
  而 `_dist\`、`.tmp\` 可写）。改代码/文档用编辑工具（或提权），不要用 pwsh 直写。
- **pwsh 调 python 时别用管道捕获输出**（`2>&1 | ...` → `\\.\pipe\LOCAL\... denied`）：
  用 `Start-Process -RedirectStandardOutput <文件> -RedirectStandardError <文件> -Wait` 落文件再读。
- 2026-11-28 实测：一次 `--add` 批量加 11 张（各卡种一张）成功，serial 1000165–1000175，11/11 `gameplayer_id.serial` 与行一致。

- **`gameplayer_id.serial` 必须是行里的 serial，不能写 0**（v0.3–v0.5 一直写 0，2026-11-25 晚才发现）：
  症状是「卡能加、能显示，但完全升不了级」；网关日志 `data\gateway\growth.log` 里是
  `ERROR 养成版请求未完成：CMD_USE_MYCLUB_ITEM (gameplayer_id=None)` + `pc_growth_training.py:96 level`
  + `pc_growth_store.GrowthError: 该球员尚未签下`。原生 68 张实例全部 `gameplayer_id.serial == gameplayers.serial`。
  修法：插入时先分配 serial 再回填；已有卡跑 `--repair`（它现在也重写身份字段）；顺带 `bump_serial_counter()` 推进 `growth_state.serial`。
  池侧保持相反：`growth_members.payload`（池候选）的 `serial` **必须是 0**，详见 `ef27-card-pool`。
- 排查这类「加进去但游戏不认」的问题，先看 `data\gateway\growth.log`（网关把 Python traceback 直接写在这里），比猜字段快得多
- **「解约」不是删除**：游戏只是往 `warehouse(id, serial)` 加一条，`gameplayers` 里那条仍在（实测 19/19 是子集）。
  只查 `gameplayers` 的工具会得出「解约后毫无变化」的假结论 —— 要读 `warehouse` 分三态，见上节
- 进程检测不能看 `pythonw.exe`（工具自身就是）→ 查 `eFootball.exe` + 8086 端口
- 备份后要确认文件真的写出（曾出现空备份）
- 加卡前检查：已拥有跳过、模板池不存在跳过
- 只在模板池内加卡；参考集有、模板池没有的卡会被拒
- 改 `addcard.py`、`club-zh-extra.json`、`league-zh.json` 后必须**关掉工具重开**才生效（启动时一次性加载）
- 下拉是可编辑 Combobox：值来自启动时构建的列表；用 `set()` 的值即使不在列表里也能当筛选词用（会走模糊匹配）
