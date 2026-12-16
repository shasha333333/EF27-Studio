# 加卡器

把官方模板卡 / 自制卡加入球队、管理实例与存档（serial 语义、解约进仓库）。

- 工具目录：`src\tools\add-card\`
- 入口：双击 `打开加卡器.cmd`；CLI 用游戏自带 Python：`python -B addcard.py --help`
- 安全门：见 `AGENT.md`（写存档/CPK 前必须完全退出游戏与网关）。
- 共享存档 / serial 实现：`src\shared\base\libs\savekit.py`；写前存档备份：`save_backup.py`（保留策略见同目录 `save-backup.json`）
- 版本：以 `release.json`、`--version` 和 `CHANGELOG.md` 为准。

批量造卡（名单 → person → 普卡预填 → 卡面）不在加卡器里，见 `src\tools\player-workshop\技术路线.md`。

## 1. 存档四表（加卡只动前三张）

| 表 | 语义 |
|---|---|
| `managed_cards(card_id, fingerprint, payload, card_type, subtype, evidence)` | 模板池：原版 + 自制卡定义 |
| `growth_members(pool, card, payload)` | 池候选；`gameplayer_id.serial` **必须 0** |
| `gameplayers(id, serial, json, source, acquired_at)` | 已持有实例；`gameplayer_id.serial` **必须等于行 serial** |
| `warehouse(id, serial)` | 游戏内「解约」= 进仓库，**不删** `gameplayers` 行 |

三态：在队 = gameplayers 且不在 warehouse；仓库 = 在 warehouse；没有 = 都没有。
**任何「是否拥有」判断都要 `owned or stored`**，否则解约过的卡会被重复加。

## 2. payload 配方

1. 底 = `managed_cards.payload`（模板），参考集只补缺键；
2. `parameters` **必须 147 个 int**；
3. `level_info = {level 1, level_limit 模板值, exp 0, exp_total 0, exp_to_next_level 188}`；
4. `_careerplan_base_parameters` = `parameters` 副本；
5. `name/name_en/player_name` 用名字表（`runtime\...\player_editor_names.json.gz`；先 14 位卡号再低 28 位）；
6. `gameplayer_id = {"id": 卡号, "serial": 行 serial}`（**不能 0**，0 会让网关报「该球员尚未签下」）；
7. 插入后 `growth_state.serial` 推进到 `max(serial)+1`；
8. `acquisition_date=0`、`default_rarity` 用模板、`_studio_native_status='added-by-addcard'`。

**等级上限一律沿用模板**（1 就是 1），不改写、不统一抬 40。

**增能照抄模板**；要清空模板自带的增能，必须同时改 `parameters[144]/[145]`（及 careerplan 同下标）。

**一键满级**：`--max-level` 处理加卡器新增的卡，`--max-level all` 处理存档全部卡，`--max-level 卡号...` 处理指定卡；GUI 在「更多」菜单。会写入满级 `level_info`、`_level_training_curve`、`parameters` 和 `careerplan` 加点记录（不写 `_overall`）；缺少满级预览数据的卡跳过。

## 3. 卡种与数据源

- 卡种按 `code = (player_id >> 40) & 0xFF`：0 Standard、16 Legendary、48–51 POTW/POTM/POTS/POTD、64 Featured、80 Epic、81 BigTime、96 Highlight、97 ShowTime（覆盖表 `card-type-codes.json`）。
- 自制卡 = 卡号 `agent = (id >> 28) & 0xFFF >= 4000`（与 fingerprint 无关）。
- 「数据」列（官方/模板/冲突/自制）看 `has_ref`；「数据源」下拉（原版/自制）看 `fingerprint` 前缀——两者别混。
- 名字/位置/俱乐部/联赛/国籍/卡面原画来源见 `HISTORY.md`。

## 4. 坑

- **写存档要完全权限**：`data\gateway\` 和 `src\tools\add-card\backups\` 在受限沙箱下拒绝写入；`--dry`/`--list` 用副本存档即可。
- **先退游戏与网关**（8086）；工具会在写前自动备份到 `backups\my-team-<时间>.sqlite3`（含 `-wal`/`-shm`），按统一配置保留最老初始 1 份 + 最新 2 份。
- **`gameplayer_id.serial` 不能写 0**：症状是「卡能显示、完全升不了级」，网关日志 `GrowthError: 该球员尚未签下`。
- 只从模板池加卡；参考集有、模板池没有的卡会被拒。
- 改 `addcard.py` / `club-zh-extra.json` / `league-zh.json` 后要重开工具。
- 预览：高精度走 `src\shared\base\card-render\cardrender`（`EF27_GAME_ROOT` 让包内也能找到游戏根）；自制卡走 `custom_card_layers()`（有抠图用 `_`/`_l`，没抠图整卡当 `f01`）。
- 导出失败先怀疑目录权限，不是 cue4parse 坏。

## 5. 发行

走 Studio 统一 Release 流程，配置在 `release.json`，接口见 `docs\Studio管理接口.md`。
版本号以 `release.json` / `version_sources` 预检为准；变更记录见 `CHANGELOG.md`。

## 6. 历史

版本指纹、旧版打包适配、逐版变更与验收记录、数据源明细，全部在 `HISTORY.md`。
