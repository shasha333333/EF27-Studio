# ef27 自制卡完整技术路线（2026-12-12 实机打通）

> 场景：给**游戏里已有**的球员（person 存在）造一张新卡：新卡号 + 真 3D 脸 + 数据。
> 所有结论都在这台机器上实测过：Villa（person 7444，0500/agent 4001）出卡、上官方脸、进游戏显示正常。

## 一、卡号是什么

```
card_id = style(8b) << 40 | agent(12b) << 28 | person(28b)
```

- `style`：设计码（0500 = 0x50 EPIC，0501 = 0x51 Big Time；0x10 = 0100）
- `agent`：卡版本（工坊卡 agent ≥ 4000，常用 4001–4095）
- `person`：球员身份（**不是**卡号，Villa = 7444、Xavi = 866）

推论：新卡 = 已有 person + 自己挑 style/agent；同一 person 可以有任意多张卡。

## 二、三层数据

### 1. cpk（`game\cpk\dt870_console_win.cpk` → 三份副本 + 两处哈希登记）

| 表 | 结构 | 说明 |
|---|---|---|
| `common/etc/pesdb/Player.bin` | 400 B/条，按卡号升序 | `+0..8` 头；`+8` 卡号；`+16..20` 俱乐部；`+20..88` **位压缩区**（身高/体重/国籍/稀有度/26 项能力/技能已解，见 `Player.bin字段.md`）；`+88..400` 五个名字段（61/61/61/61/68，全名/短名交替） |
| `common/etc/pesdb/PlayerVariationDetail.bin` | **168 B/条 = 3×56**（第 1 格 = 卡号 + 44 B 设计名） | 一条记录：第 1 格 `+0` u64 卡号、`+8` 标志、`+12..56` ASCII 系列名（44 B，`--design-name`）；第 2 格设计/系列 id；第 3 格恒 0。**按 168 对齐追加**（2026-12-13 实机验收） |
| `common/etc/appearance/PlayerAppearance.bin` | **64 B/条，与 Player.bin 逐条并行** | `+0` 卡号低 32 位；`+4` `(style<<8) \| (agent>>4)`；`+8..64` = 107 个外观字段（`appearance-fields.json`） |

**外观表必须和 Player.bin 同序、同数、同增同删**——这是自制卡“默认脸”的根因（本工具历史上漏写）。

### 2. 存档（`data\gateway\my-team.sqlite3`）

| 表 | 内容 |
|---|---|
| `managed_cards` | 卡定义 payload（24+ 字段）：名字三件、`_overall`、`parameters`（147 个 int，`[0]` 位置、`[14..40]` 26 项属性）、`_skills`/`play_style`/`level_info`/`initial_booster_id_list` 等 |
| `growth_members` | 池成员（`pool` + `card` + payload） |
| `gameplayers` | 实例（id + serial + json），serial 由 `savekit` 分配 |

### 3. `~mods` 资源包（按卡号/卡号派生名索引）

| 包 | 内容 | 命名 |
|---|---|---|
| `PCWorkshop_Models_P.ucas` | 3D 脸模 | `RealFace/SK_<person><ep00\|ep01>v<agent>_Face.uasset` |
| `PCWorkshop_Portraits_P.ucas` | 卡面立绘 | 索引 `PCWorkshop_Portraits_P.idx.json`，key 形如 `0501_4092_f09_<卡号>` |
| `PCWorkshop_Movies_P.pak` | USM 动效 | 靠 `filenameConvTable.csv` 的 `<设计>_<agent>_f02` 映射 |

官方脸模在 `game\pak\pc3600_console_win.utoc`（加密，retoc+AES 可读）；工坊脸在 `~mods\PCWorkshop_Models_P.utoc`（未加密）。

## 三、完整步骤

### 0. 前置
完全退出游戏与网关（工具会拒绝写入）；所有写操作自动打 cpk + 存档配对备份。

### 1. 找人：person 必须已存在

```
工坊CLI.cmd find "DAVID VILLA"     # 名字表 46,465 条 → person 7444
工坊CLI.cmd person 7444           # 他的 10 张卡：设计 / agent / OVR / 是否在存档
```

判定：名字能搜到 **且** 至少一张卡在 `managed_cards` 里（纯 cpk 记录不行，`seed_save` 需要 payload 行）。

### 2. 出卡

```
工坊CLI.cmd add --person 7444 --style 80 --agent 4001 \
    [--template <同人卡>] [--attr speed=95] [--pos 12] [--dry-run]
```

工具内部顺序：

1. 解析 person / style / agent，算卡号；
2. 选**数据基线**：同 person + 同设计、存档里有的卡（OVR 高优先）；`--template` 可手动覆盖；
3. 写组件（`app\data\components\card-<id>.json`，只记意图，可重放）；
4. `apply()`：Player.bin 插 400 B 记录（克隆模板或**零基线合成**，改卡号+5 个名字段）→ **外观表同位置插 64 B 块**（模板卡 / 默认外观档 / 零基线）→ VD **追加一条 168 B 记录并按 168 对齐**（第 1 格写卡号 + 可选设计名）→ **conv 表补 `_f02`/`_f02_v` 两行（组件里记 conv，`--conv-from` 自动推导）** → 一次重打包 → 三份同步 + 两处登记；
5. 存档：`managed_cards`（克隆模板 payload、改名字/新 uuid/`parameters`）+ `growth_members`（serial 0）+ `gameplayers`（分配 serial）；
6. 失败自动回滚组件，不留半成品。

> **零基线路径**（2026-12-13）：`add --scratch ...` 跳过第 2 步（不选数据基线），
> record 从 0 写全部已解字段、外观用默认档、VD 只写卡号（可 `--design-name`）、存档按 schema 合成；
> 可选 `--appearance-from` / `--save-from` 只借一块。详见 README「零基线出卡」。

### 3. 上 3D 脸（新卡号必须自备资源）

```
python -B work\ef27-base\libs\facemodel.py --card 89034940488980 [--from <同人卡>] [--dry-run]
```

1. 目标名由卡号推出：`SK_<person><ep00|ep01>v<agent>_Face`（0500→ep00、0501→ep01）；
2. 选源：工坊包优先；没有再进官方 `pc3600`（retoc + AES key 取 chunk）；
3. `rename_package` 改包名（同名长替换、导出表重建）；
4. **imports 从 uasset 的 `/Game/` 名字推导**（CityHash64，实测与真实存储表一致；骨骼网格 13–15 个，写 0 会加载失败）；
5. `write_container` 打 `PCFace_<person>v<agent>_P`（365 B pak + utoc + ucas）进 `~mods`。

### 4. 卡面立绘（可选，另一条链）

```
python -B work\ef27-base\libs\facepack.py --card <新卡号> --from <有原画的卡>
python -B work\ef27-base\libs\facepack.py --card <新卡号> --frame <目录>   # 自己的 5 层图
```

5 层（`f` / `_l` / `_` / `_b` / `_m`）→ 10 个资源写 `~mods\CardFace`。与 3D 头模无关。

### 4b. 卡框（两个资源，缺一个少一个框）

```
Variation2022/<设计>_<agent>_f04   240×340   大图框   ← 设计级 <设计>_<期次>_f04 里挑“纯环”版
Variation2022/<设计>_<agent>_m06   180×120   横版框   ← 设计级 <设计>_m06
```

游戏按字面名找，**不借设计级、也不是 UI 画的**（2026-12-13 实机：两个都补上 → 两个框同时出现）。
f04 分两种：带中心花纹（`0500_0_f04` 中心不透明 27.9% → 叠在人物上像“半空纹”）和纯环
（`0500_316_f04` 中心 0% / 98.5% 透明）。判据：中心 1/3 区域 alpha>200 占比必须为 0。

### 5. 验收 / 维护

```
工坊CLI.cmd verify                 # Player/VD/外观/定义/实例 + 外观表对齐
工坊CLI.cmd repair-appearance      # 外观表错位时按 Player.bin 顺序重排
工坊CLI.cmd apply                  # 作者更新整包换掉 dt870 后重放组件
工坊CLI.cmd backups / rollback     # 配对备份 / 回滚
工坊CLI.cmd remove-many <卡号...>   # 成对删（Player/VD/外观/存档/组件）
```

## 四、实测证据与坑

- 9 张对照卡（换模板/换 person/换 agent、抄整条 400 B 记录（未解位原样保留）、抄 payload）→ **全默认脸**；补外观表块 + 改名脸资源后 **显示正确**。
- 外观表错位时（历史遗留 5 处 + 1 孤儿块）→ 默认脸；`repair-appearance` 修到 47,593/47,593 后正常。
- 打包骨骼网格不保留 imports → 默认脸（包加载失败）。
- 包内路径必须 `../../../PesConsole/Content/Assets/...`（写成 `../../../Game/...` 不生效）。
- VD 记录里的系列名：`--design-name` 写第 1 格 `+12..56`（44 B），**2026-12-13 实机显示正常**；
  关键是整条 168 B 按 168 对齐（旧代码按 56 B 追加会把名字写进第 2/3 格，游戏读不到）。
- **零基线（`add --scratch`）2026-12-13 实机结论**：记录/外观/类型文字/状态伤病/增能全部生效；
  卡框来自 `f04`/`m06` 两个资源（与 payload 合成无关）；唯一还没解决的是 **AI 比赛风格不显示**。
- **写入门禁（2026-12-13）**：`gk_flag`（415 其实是 GK 适性高位）/`rarity`（被 strength_a 覆盖）/
  `unk368`/`unk446` 禁写；`form`/`injury` 只能 0..2、`theme` 0..33、`celebration` 0..342 等按官方实测域卡口。
- USM 单独生效：agent 命中 `filenameConvTable.csv` 的 `_f02` 映射才有，与脸无关。
- Villa 的官方脸能从 `pc3600` 取；原画快照里没有他的层，所以卡面要自备 5 层图。

## 五、工具清单

| 工具 | 作用 |
|---|---|
| `work\ef27-player-workshop\工坊CLI.cmd` | find/person/add/update/verify/repair-appearance/apply/backups/rollback/remove-many… |
| `work\ef27-base\libs\facemodel.py` | 复制改名 3D 脸模 → ~mods IoStore 包 |
| `work\ef27-base\libs\facepack.py` | 卡面 5 层 → 10 资源 → ~mods\CardFace |
| `work\ef27-base\mod-pack` | IoStore v2 读写、uasset 改名、imports/容器头 |
| `work\ef27-base\bin\retoc` | 官方加密 IoStore 读取（AES key） |
| `work\ef27-base\libs\live_publish.py` | cpk 三份同步 + 两处哈希登记 |

## 六、还没做的

1. **完全没有脸资源的球员**（官方/工坊包里都没有 `SK_<person>...`）：只能走 GLB 自制头模（`studio\pc-resources\pc-head-input-contract.json`）。
2. ~~**类型（VD 设计名）显示**~~ —— 2026-12-13 已解决（168 B 记录对齐；`verify` 有 `vd_check`）。
3. **合成存档的卡框**：要把真实卡 payload 里的 `_personal_design_revision` / `_studio_*` 设计键逐步拼进 `blank_save`。
4. **跨 person 的 3D 脸**：`facemodel.py` 要加 `--face-from`。
5. GUI 接入「按球员搜索 → 出卡 → 自动上脸 / 卡面」。
