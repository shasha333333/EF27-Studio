# 加卡器版本变更记录

> 版本与验收的历史记录。当前操作规则以 [SKILL.md](SKILL.md) 为准。

## v1.0.0 变更（2026-11-27，界面重做）

- **界面整层重做**：界面代码在 `addcard_ui.py`（深色主题、表格 + 固定 276px 预览栏、双击/回车加卡、
  右键菜单、`Ctrl+C/F/A` 与 `F5`、「更多」收纳；旧的右侧按钮列取消，加卡按钮在左下；卡号列移到最后一列；星级画 ★）。
  `addcard.py` 只剩数据/存档/导出/CLI，`__main__` 不带参数时 `from addcard_ui import gui`。
- **加卡规则、payload、存档格式与 v0.7.2 完全一致**，没有新增写存档行为；`settings.json` 加 `"ui": 2`，
  升级后第一次打开会**重置一次列宽**（旧列宽合计 1,627 px 会把预览栏挤出屏幕）。
- 同时带上 v0.7.2 之后的三处修复：卡种显示短名（`POTW/BigTime/ShowTime`）、`cardface.family()` 配色归一（4,513 张）、
  上色方向改 UV；`card-type-codes.json` 补齐 0/16/64；卡面导出链加固（严格清缓存 + 只认新文件 + 失败写日志）。
- 发行包：`_dist\ef27-add-card-v1.0.0\` + `_dist\efb27养成版--加卡器v1.0.0.zip`（16 个文件 / 17,572,545 B），
  包内多了 `app\addcard_ui.py`、没有 `ui.py`；流程见 `ef27-add-card-release`。

## v0.7.2 变更（2026-11-26，游戏内验收后）

- **「卡种」列改用游戏内显示名**（在游戏里逐类核对过）：`0x30–0x33` = `Trending-POTW/POTM/POTS/POTD`（游戏写「状态火热 POTW」）、
  `0x40` = `Featured`（精选，**不偏移**）、`0x50` = `Epic`、`0x51` = `Epic-BigTime`、`0x60` = `Highlight`、
  `0x61` = `Highlight-ShowTime`、`0x10` = `Legendary`（传奇）。规律是「系列 + 子类」，只看卡号高位字节。
- `STAR_BY_TYPE` 补 `Epic-BigTime` / `Highlight-ShowTime`（5★）；ShowTime 设计子集不再单列 `ShowTime`，归入 `Highlight-ShowTime`。
- **只改显示，不动存档**；`card-type-codes.json` 改完要关掉工具重开（启动时只加载一次）。
- 发行包：`_dist\efb27养成版--加卡器v0.7.2.zip`（15 个文件 / 17,563,007 B），流程见 `ef27-add-card-release`。

## v0.7.1 变更（2026-11-26，验收反馈第 1、3 条）

- **改俱乐部只允许原版卡**：自制卡卡面走工坊资源，改了归属卡面不会跟着变（显示旧队）。
  「加入并改俱乐部…」选中里有自制卡就整批拦下；`add_cards(club_key=…)` 与 `--add-club` 也拒绝自制卡并列出卡号。
- **管理类按钮挪到右下角**：`管理加卡记录` / `撤销全部改队` / `打开备份目录` / `打开日志` 改成窗口右下角一排，
  状态文字移到左下；右侧只剩 `加入选中` / `加入并改俱乐部…` / `查看 payload` / `刷新列表` / `退出`。
  （之后又改成**状态独占一行、按钮单独一行**：原来状态和按钮同一行，窗口一窄状态就被按钮挤没了。）
- **「俱乐部空缺卡显示国家队」已定性（2026-11-26 复查）**：这类卡的俱乐部数据与卡面**都已正确写入**，不是缺数据。
  真正的原因是**队徽由数据里的归属决定**：卡面 UI 只有 `EmblemClub` / `EmblemNationality` 两个 widget，渲染侧按网关下发的
  布尔 `meta.national` 二选一；`initial_base_national_team_id` 非 0 时就取国家队。所以「补数据」没用，
  要动的是**清掉第二个归属**（或让网关下发 `national=false`）。机制、字段与验证脚本见文末「已知限制」里那条队徽说明。

## v0.7 变更（2026-11-26，待游戏内验收）

- **加卡时可改俱乐部**：新按钮「加入并改俱乐部…」→ 只写 `initial_base_team_id` + `_league_id`
  （联赛按该俱乐部在目录里的多数联赛自动带，351 个俱乐部有样本；**不允许手填联赛**）。只对新加的卡生效。
- **外部记录**（按用户要求，**payload 里不加任何标记字段**）：`work\ef27-add-card\club-edits.json`，
  按 `(card_id, serial)` 记 `club_before/after`、`league_before/after`、`at`。
- **一键撤销 = 连卡一起删**：主界面「撤销全部改队」/ 管理窗口 / CLI `--revert-edit`；
  走现有删除链路（备份 → `gameplayers` → careerplan/阵容/meta/warehouse 级联）→ 清记录条目。
- 列表新增「改」列（改过的显示 `俱乐部`，可排序）；管理窗口状态列加 `改队`。
- CLI 新增 `--add-club <俱乐部id或队名> <卡号...>`、`--revert-edit`、`--edits`。
- **改俱乐部已验收生效**（2026-11-26）：改 1 张原版卡后，游戏内俱乐部/联赛随 payload 变化。
  **国籍仍不做**：实测把 `_nation_id` 30→146（巴西）游戏仍显示 Qatar —— 国籍由卡号位域决定，不读实例 payload。

## v0.6 变更（2026-11-25 深夜，已验收）

把 v0.5.1 的修复和 v0.6 的新东西合成一次发行，发行说明见 `work\ef27-add-card\更新说明-v0.6.md`：

- **`gameplayer_id.serial` 必须等于该行 `serial`**（写 0 是池候选格式）→ 否则网关报「该球员尚未签下」，卡能显示但升不了级。
  插入时回填、`--repair` 修存量、`bump_serial_counter()` 推 `growth_state.serial`。
  本机 29 张修完后又练满了两张（40/40、36/36），确认升级链路通。
- **解约 = 进仓库**（`warehouse` 是 `gameplayers` 的子集）：拥有列三态、加卡去重、管理记录标注、删除级联、状态栏口径
  `球员 X 位 · 仓库 Y 位 · 自制池 已有/总数`。
- **自制卡预览出人像**：直读工坊容器快照 → cue4parse 扫 `~mods` → 模拟卡面；白底人像自动抠图后套卡框。
  新增 `workshop_art.py`（可选依赖）。
- 发行包另带崩溃钩子（`app\logs\crash.log`）和 `诊断.cmd`，见 `ef27-add-card-release`。

## v0.5.1 变更（2026-11-25 晚）

- **修「加进去升不了级」**：`gameplayer_id.serial` 原来写 0（那是**池候选**的格式），持有实例必须等于行里的 `serial`。
  网关日志 `data\gateway\growth.log` 会写 `pc_growth_training.py:96 level` → `pc_growth_store.GrowthError: 该球员尚未签下`。
  插入时回填真 serial、`--repair` 重写存量 29 张、`bump_serial_counter()` 推进 `growth_state.serial`。
- **认「解约」= 进仓库**：读 `warehouse` 表，「拥有」列三态（是 / 仓库 / 空）、加卡时仓库里的也算已拥有、
  管理记录标「仓库」、删除级联清 `warehouse`、状态栏改成 `池 N · 在队 N · 仓库 N`。
- 发行包另加了崩溃钩子（`app\logs\crash.log`）和 `诊断.cmd`，见 `ef27-add-card-release`。

## v0.5 变更（2026-11-25 下午）

- **界面不再折叠**：根因是 `btns` 用 pack 排在 `table`（expand=True）**之后**，被塞进表格与预览列之间的缝里，
  缝多宽按钮多宽；加上保存的 `1920x1057` 窗口比屏幕宽，系统把窗口推到 `-131`，右侧整条跑出屏幕。
  现在根窗口改 **grid**：`表格（weight=1）| 按钮列（固定）| 预览列（固定）`，状态栏单独一行，
  `root.minsize(1080, 640)`，并新增 `fit_geometry()` 把保存的几何夹进屏幕（`1920x1057`→`1880x990`，
  同时容忍 Tk 写出的 `+-131` 负坐标串）。「查看 payload（选中一张）」改为「查看 payload」。
- **新增「数据源」下拉：原版 / 自制**。两类卡同表不同源：`fingerprint=catalogue:…` = 原版（14,888），
  `fingerprint=published-record:…` + `evidence='Windows authored record'` = 自制（77，其中 24 张未拥有，
  带 `_personal_player_uuid` / `_studio_innate_design`）。`load_rows()` 按前缀打标 `origin=official/custom`。
- **切换数据源重建下拉**：卡种/位置/俱乐部/国家队按当前源重建（自制只有 Epic、BigTime），只重排不重读存档；
  当前源记进 `settings.json` 的 `filters.source`。「数据」列对自制卡显示 `自制`（原版仍是 官方/模板/冲突）；
  自制模式下「只看有官方数据」自动灰掉。
- **自制卡预览 = 模拟卡面**：卡号是工坊 id，`Variation2022/` 没有原画，跳过 cue4parse 直接画模拟卡面。
  **自制卡卡面渲染已实现**（用户方案；`workshop_art.py`：读工坊容器快照 → cue4parse 扫 `~mods` → 模拟卡面，
  白底人像自动抠图后套卡框），不要再当成「未定方案」。
- 状态栏（右下角）格式：`显示 2 张 · 球员 33 位 · 仓库 0 位 · 自制池 17/66 · 0.0s`
  —— **显示 N 张** = 当前筛选后列表行数；**球员/仓库** = 全库持有（在队 / 仓库）；**自制池 已有/总数** = 自制池的持有比（已扣隐藏名单）。
  球员数来自 `ownership_counts()`（直接读库，因为个别签到卡不在 `managed_cards` 里，`load_rows` 数不到）
- payload 规则、加卡/撤销/补全/级联清理/排序/多选/中英切换/卡面黑底全部沿用 v0.4，未改动。

## v0.4 变更（2026-11-25 晚）

- **卡种改为按 Player ID 编码判定**：`card_type_code = (player_id >> 40) & 0xFF`。实测池内：`0x00` Standard(1,272)、`0x10` Legendary(254)、`0x30–0x33` POTW/POTM/POTS/POTD(2,353/770/325/160)、`0x40` 存档叫 Featured(303)、`0x50` 俱乐部赛季/存档叫 Legendary(958，其中 4 张 DB 误标 Highlight)、`0x51` 存档叫 Epic/BigTime(168)、`0x60` **Highlight**(7,665，存档误标 Featured)、`0x61` **ShowTime**(737，存档叫 Highlight)。映射表 `card-type-codes.json`，只写要纠正的 code，其余回退存档值；同 code 内子类（BigTime 27、0x60 里 36 张 DB-Epic）仍靠存档值
- **位置筛选 + 位置补全**：预览表只覆盖 11,729 张，其余用 `parameters[0]` 查 `catalog.json` 的 `POSITIONS` 补齐（交叉验证 11,189/0 一致），池内 0 缺失
- **星级列改数字**（`5`，不再 ★★★★★ 被列宽裁）；0 星显示 `—`；**OVR 缺失显示 `—`**（508 张模板+参考集都没有 `_overall`，线性拟合误差 10–50，不可用）
- **点列头排序**（▼/▲，文本升序/数值降序）+ **界面状态记忆**（`settings.json`：窗口/筛选/列宽/排序/语言，800ms 防抖 + 关闭保存）
- **批次撤销**：一次 `add_cards()` 共用一个 `acquired_at`；管理窗口「撤销选中批次 / 撤销最近批次」。**所有删除先自动备份并级联清理**（`gameplayers` + `careerplan` + 阵容 `player_list` + `meta` 的 `match_lineup_*`/`player_stats_cards_*`）
- **查看 payload** 按钮（选中卡 → 只读 JSON + 复制）
- **卡面黑底修复**：部分设计码的 `_f01_` 是纯黑层（实测 87 个含 f01 的导出里 13 个黑），改为优先 `<卡号>_l.png` + `_png_is_black()` 过滤，旧黑缓存自愈
- **俱乐部/国家队筛选**（中文/英文/别名，模糊匹配）+ **中英显示切换**（默认原生英文名，勾「中文名」整列切中文）
- **译名补充** `club-zh-extra.json`（球队 id → 中文，275 条），中文模式下池内 14,965 张都有中文名
- **空值统一** `N/A`（无俱乐部/无国家队/映射不到，下拉可选 `N/A` 单独筛）
- **性能**：`load_rows()` 1.6s → 1.3s；**状态栏**移到窗口右下角

## v0.3 变更（2026-11-25 白天 · payload 与字段）

- **payload 改为模板优先**：`managed_cards` 是养成版富化过的 **1 级卡定义**（147 能力、技能、`level_info.level_limit`、俱乐部/国籍/增能槽）。参考集 `verified-card-update.json.gz` 只在模板缺字段时补（如 `sell_gp`）。
- **根因**：旧版直接搬参考集 payload，参考集 `level_limit` 常为 1 → 进游戏显示「等级 1/1、无成长」。
- **补写原生字段**：`level_info`（等级 1，**上限沿用模板值，不改写**）、`_careerplan_base_parameters`（1 级无加点 = `parameters` 副本）、`name`/`name_en`/`player_name`（名字表）。
- **普卡 Standard 开放**：1,270 张，模板自带 147 能力。
- **旧卡补全**：仅当记录里存在旧版加的卡时，管理窗口才出现「补全旧卡字段（N）」，补成长基准/名字并沿用模板上限；上限只补到模板值/当前等级，**不下调也不凭空抬高**；CLI `--repair`。
- `acquired_at` 列写原生 ISO 时间；payload 内 `acquisition_date = 0`（与原生实例一致）。
- 加卡前先构建全部 payload，失败则不写存档（不产生半截数据）。
- 卡种在 v0.3 里先改用存档 `card_type`（v0.4 已被 PID 编码取代，见上）。
