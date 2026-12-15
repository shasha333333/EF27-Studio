---
name: ef27-add-card
description: ef27offline 加卡器 v1.10（V3/UE5.7）：把官方模板卡/自制卡加入球队、管理实例与存档（serial 语义、解约进仓库）、CLI/GUI、发行打包与验证。
whenToUse: 给球队加卡、修「加进去但升不了级 / 该球员尚未签下」、查某张卡是否在队/仓库、删卡/撤销、打加卡器发行包时。
---

# 加卡器 v1.10

> **V3 状态（2026-12-14，2026-12-15 游戏内验收）**：加卡器已迁移到 V3 并通过游戏内验收。预览/导出使用 `cardrender.cue_env`（V3：`GAME_UE5_7` + `eFootball-6.2.usmap`）；
> 本工作区 `.dsh\skills` 已含全部 skill；key 按环境变量 → 本工作区 skill 手册读取（不访问 V2 旧环境）；发行包按用户确认内置 `CUE_KEY`。
> 20:55 缺 key 时写出的空 `usm-names.json` 已清理，`anim_preview.all_layers()` 现在不缓存空结果；V3 共 523 个动效层。
> 用户实测加卡入库正常；高精度预览、官方原画导出、动态背景已在 V3 实测通过；加卡规则/存档内容不变。

工具在 `work\ef27-add-card\`：`addcard.py`（数据/存档/导出/CLI）+ `addcard_ui.py`（Tkinter 深色界面）；
启动 `打开加卡器.cmd`（解压到游戏 `work\` 下，首次会问游戏根并把结果写 `root-path.txt`）。
**存档实例/serial 逻辑已抽到 `work\ef27-base\libs\savekit.py`**，`ef27-card-lab` 也用它。

> 批量造卡（名单 → person → 普卡预填 → 卡面）不在加卡器里；见 `ef27-card-lab` 的 `roster --plan`（2026-12-14）。

## 1. 存档四表（加卡只动前三张）

| 表 | 语义 |
|---|---|
| `managed_cards(card_id, fingerprint, payload, card_type, subtype, evidence)` | 模板池：15,447 = 原版 15,367（`catalogue:`）+ 自制 80（`published-record:`） |
| `growth_members(pool, card, payload)` | 池候选；`gameplayer_id.serial` **必须 0** |
| `gameplayers(id, serial, json, source, acquired_at)` | 已持有实例；`gameplayer_id.serial` **必须等于行 serial** |
| `warehouse(id, serial)` | 游戏内「解约」= 进仓库，**不删** `gameplayers` 行 |

三态：在队 = gameplayers 且不在 warehouse；仓库 = 在 warehouse；没有 = 都没有。
**任何「是否拥有」判断都要 `owned or stored`**，否则解约过的卡会被重复加。

## 2. payload 配方（v0.4 起没变）

1. 底 = `managed_cards.payload`（模板），参考集只补缺键；
2. `parameters` **必须 147 个 int**；
3. `level_info = {level 1, level_limit 模板值, exp 0, exp_total 0, exp_to_next_level 188}`；
4. `_careerplan_base_parameters` = `parameters` 副本；
5. `name/name_en/player_name` 用名字表（`runtime\...\player_editor_names.json.gz`，46,465 条；先 14 位卡号再低 28 位）；
6. `gameplayer_id = {"id": 卡号, "serial": 行 serial}`（**不能 0**，0 会让网关报「该球员尚未签下」）；
7. 插入后 `growth_state.serial` 推进到 `max(serial)+1`；
8. `acquisition_date=0`、`default_rarity` 用模板、`_studio_native_status='added-by-addcard'`。

**等级上限一律沿用模板**（1 就是 1），不改写、不统一抬 40。

**增能照抄模板**：3,206/15,447 张模板自带非零 `initial_booster_id_list`；要清空必须同时改
`parameters[144]/[145]`（及 careerplan 同下标）。

## 3. 卡种与数据源

- 卡种按 `code = (player_id >> 40) & 0xFF`：0 Standard、16 Legendary、48–51 POTW/POTM/POTS/POTD、
  64 Featured、80 Epic、81 BigTime、96 Highlight、97 ShowTime（覆盖表 `card-type-codes.json`）。
- 自制卡 = 卡号 `agent = (id >> 28) & 0xFFF >= 4000`（与 fingerprint 无关）。
- 「数据」列（官方/模板/冲突/自制）看 `has_ref`；「数据源」下拉（原版/自制）看 `fingerprint` 前缀——两者别混。
- 名字/位置/俱乐部/联赛/国籍/卡面原画来源见 `HISTORY.md`（压缩成一节）。

## 4. CLI

```
python -B addcard.py --version / --list / --dry <卡号...> / --add <卡号...>
--repair            # 修复旧加卡记录（补 level_info/名字）
--hide/--unhide/--hidden          # 隐藏名单（只写 sha1 哈希）
--add-club <队名/ID> <卡号...>    # 加卡并改俱乐部（只对原版卡）
--edits / --revert-edit           # 改队记录 / 撤销（连卡一起删）
set EF27_ADD_CARD_DB=<副本路径>   # 用副本存档调试
```

## 5. 坑（都踩过）

- **写存档要完全权限**：`data\gateway\` 和 `work\ef27-add-card\backups\` 在受限沙箱下拒绝写入；`--dry`/`--list` 用副本存档即可。
- **先退游戏与网关**（8086）；工具会自动备份，但备份后要确认文件真写出来（出过 0 字节备份）。
- **`gameplayer_id.serial` 不能写 0**：症状是「卡能显示、完全升不了级」，网关日志 `GrowthError: 该球员尚未签下`。
- 只从模板池加卡；参考集有、模板池没有的卡会被拒。
- 改 `addcard.py` / `club-zh-extra.json` / `league-zh.json` 后要重开工具。
- 预览：高精度走 `work\ef27-base\card-render\cardrender`（`EF27_GAME_ROOT` 让包内也能找到游戏根）；
  自制卡走 `custom_card_layers()`（有抠图用 `_`/`_l`，没抠图整卡当 `f01`）。
- 导出失败先怀疑目录权限，不是 cue4parse 坏。

## 6. 发行打包（原 `ef27-add-card-release`）

**只跑两条命令，核 3 个数**（`pack_verify.py` 固定 8 行：大小 / SHA256 / 条目 / 顶层目录 / 根目录文件 / pyc / 残留 / RESULT）：

```
python -B work\ef27-add-card\打包.py
python -B _dist\_tools\pack_verify.py "_dist\efb27养成版v<版本>--加卡器v<工具版本>.zip"
```

- **打包前必须问「当前养成版版本号」**（决定 zip 名和「适配版本」行）；zip 根目录要有 2 张运行截图。
- 打包源已改到 `work\ef27-base\`（cardrender / mod-pack / bin）；包内布局根目录 5 文件 + `app\`。
- 版本命名：带高精度渲染但包内失效的 v1.5/v1.5.1/v1.6 已加 `-BUG高精度预览失效`（只改名、内容零改动）。
- 当前版 **v1.10（V3）**（2026-12-14）：`Efb27Offine\_dist\ef27-add-card-v1.10\` +
  `Efb27Offine\_dist\efb27养成版V3--加卡器v1.10.zip`（57,650,493 B / SHA256 `d304701f…` / 324 条目；`pack_verify` OK）。
- V3 打包脚本已适配（cue4parse `native`、V3 studio ffmpeg、key 占位替换、导入时 `_setup_render_env()`）；**教练修改器打包尚未适配**。

## 7. 历史

版本指纹表、7 处包内代码适配、v0.3–v1.9.6 的逐版变更与验收记录、数据源明细，全部在同目录 `HISTORY.md`。
