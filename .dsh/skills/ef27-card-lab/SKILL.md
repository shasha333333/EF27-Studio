---
name: ef27-card-lab
description: ef27offline 造卡命令行（cardlab）：把自制工坊卡写进游戏真正读取的 dt870（Player.bin 400B + PlayerVariationDetail 168B）、同步三份副本与两处哈希登记、补存档三行；组件式重放，跨作者更新。
whenToUse: 要新造一张球员卡、把新卡号变成游戏里能显示的卡、作者更新后把自制卡补回来，或排查「脚本说成功但游戏里没这张卡 / 卡在列表里但空白」时。
---

> 技能目录：[`../README.md`](../README.md)。跨领域按职责边界选主文档。
>
> **V3 状态（2026-12-14）**：本轮只修了 V3 底座/写层和 Appearance 孤儿块兼容（`store.appearance_layout`），
> 球员工坊核心造卡/写入/发布流程尚未整体迁移；V3 存档里的 28 个旧 V2 组件仍未迁入/归档。
> V3 实测数据：Player 42,776、Appearance 42,777（第 33,349 块为孤儿，保留并跳过映射）。详见
> `work\V3迁移_阶段记录.md`。
> **工具已并入球员工坊**：`work\ef27-player-workshop\`（CLI `工坊CLI.cmd` → `app\lab\cli.py`；原
> `work\ef27-card-lab\` 已删除）；组件在 `app\data\components\`，备份在 `cache\backups\`。
> **完整链路（卡号结构 / 三层数据 / 出卡+上脸+卡面 / 坑）见 `work\ef27-player-workshop\技术路线.md`**。
> 证据链与考古见同目录 `HISTORY.md`（原 `ef27-self-made-workshop-card` 全文）；
> 卡面在 `ef27-card-face`（自制卡 5 层模式，v0.10.9 起 GUI 支持）。

> **⚠️ 2026-12-13 18:48 批次 2 冻结（先读）**
> - 批次 1 完成；批次 2 只完成部分生产代码 + 部分隔离模拟，**未完整验收，不得标记完成**。
> - 当前 cpk `aa16e597…`（3 个组件）；真实测试卡 Cheikh Niasse `105835510494019`，height 189 / hair 11。
> - **P0**：`EF27_CARD_LAB_SIMULATION=1` 会旁路真实 `game_running()`；未加路径边界前，禁止在 live 环境使用。
> - 未验证：`Draft.original` / changed-only `edit_payload` 的真实 GUI 保存；组件 edit + apply 重放；
>   `full=True` 的 skills/com `clear` 语义。
> - 接手先读 `work\项目依赖关系.md` 与 `work\V3迁移_阶段记录.md`；先只读，不跑测试、不改代码。

> **⚠️ 2026-12-13 架构迁移（现行；先读这段再看下面历史用法）**
> - GUI 已改成**单窗口**：左栏「新建球员…」→ 右侧嵌入三步向导（`app\ui\newplayer.py`：检索 → 身份策略 →
>   汇总确认）；「完成配置」只回编辑页，不写盘。旧 Toplevel 向导、`new_draft`、模板克隆链均已删除。
> - 状态是**一个内存 Draft**（`app\lab\draft.py`）：数据/建模/卡面共享，字段带来源；校验、预填、
>   身份解析、CLI 参数组装全在 lab。`model` 不单独存（= appearance 前 11 字段）。
> - 生成唯一入口 `app\lab\commit.py`：T1 校验 → T2 dry-run（同参）→ T3 `cache\staging` 预置卡面 →
>   T4 `add --scratch` → T5 发布 `~mods`（同名先备份）→ T6 `verify_components`；T5/T6 失败会删本次卡面 +
>   `remove` 撤销本次卡（`store.remove_many` 不删 `~mods`）。
> - 新增只读/维护命令：`faces`、`config`（person 号段 45001..45100）、`backup-audit/pin/unpin/delete`。
> - 已修：**P1-6** 外观借用按 `Player.bin` 索引（不再按 32 位 word0，agent 差 16 会撞）；
>   **P1-7** 借来 payload 的 `gameplayer_id.id` 改成目标卡号、serial 归 0。
> - 头模仍只记录选择、**不注入**；卡框 f04/m06 仍走 `pack4`；离线 CPK compact 不做
>   （增长来自追加式重打包的未引用区，数据无残留）。
> - 恢复点：`20261213-160821`（推荐）、`20261211-121959`（基线）、`20261213-165822`
>   （用户生成 Frenkie 前，已 pin）；`20261213-160831` **已误删、不存在**。
>   `20261213-181824` 是 18:18 真卡写入备份，尚未加保护。
>   完整交接：`work\项目依赖关系.md` 与 `work\V3迁移_阶段记录.md`。

# ef27 造卡机（cardlab v0.1）

## 一分钟结论

**新卡号要游戏认，必须同时做三层**（缺一层就空白/默认值）：

1. **cpk**：`dt870_console_win.cpk` 的 `common/etc/pesdb/Player.bin` 插一条 400 B（克隆模板卡、改 `+8` 卡号与
   `88/149/210/271/332` 名字位段），`PlayerVariationDetail.bin` 追加一条 **168 B 记录**（3×56，只写第 1 格：卡号 + 设计名）；
2. **发布**：`game\cpk` → `Download` + release 目录三份同步，改写 `pc-installed.json` 与 release `manifest.json`
   的 `live_cpk_sha256` / `live_source_sha256` / `live_cpk_bytes`（走 `base\libs\live_publish.py`）；
3. **存档**：`managed_cards`（`published-record:<id>`）+ `growth_members`（serial 0）+ `gameplayers`（实例，
   serial 由 `base\libs\savekit.py` 分配并推进 `growth_state.serial`）。

## 用法

```
工坊CLI.cmd find "DAVID VILLA"    # 按名字找人 → person；人不存在就拒绝（换头模/身体未支持）
工坊CLI.cmd person 7444           # 该 person 的全部卡（设计/agent/OVR/是否在存档）
工坊CLI.cmd faces --person 7511   # 头模 + 外观组合（只读；--fields N 看 107 字段；--json 给 GUI）
工坊CLI.cmd config                # 文档配置项（person 号段）：看 / --init 生成
工坊CLI.cmd add --player "DAVID VILLA" --style 80 [--agent 4001] [--dry-run]
                                  # 按球员出卡：模板自动挑该人同设计的卡（OVR 高优先）
工坊CLI.cmd add --name "ZHANG SAN" [--short ZHANGSAN] [--template 卡号] [--person N] [--no-save] [--dry-run]
工坊CLI.cmd add --scratch --name "ZHANG SAN" --design 0501 --person 100000001 --agent 4021 \
                 --set height=170 --set ability.speed=92 --set model=6,9,2,9,9,7,10,5,9,10,3 \
                 --design-name "UEFA Champions League 2008-09" \
                 --set app.hairstyle_overall=1 --set app.hair_color_r=20 [--subtype BigTime] [--dry-run]
                                  # 零基线：三张表从 0 起写 + 默认外观档 + 存档按 schema 合成
                                  # 可选借来源：--appearance-from <卡号>（配 --appearance-bytes 14..38）、--save-from <卡号>
工坊CLI.cmd add --name "X" --design 0501 --pos RWF --set position=RWF   # --design 0501 = --style 81；--pos 可写名字
工坊CLI.cmd adopt <卡号>       # 把已存在的自制卡登记成组件
工坊CLI.cmd list / status / verify
工坊CLI.cmd remove <卡号>      # cpk + 存档一起删（--keep-save 只删 cpk）
工坊CLI.cmd apply              # 作者更新整包换掉 dt870 后，把组件重放回去
工坊CLI.cmd update <卡号> [--name X] [--attr speed=95 ...] [--set 字段名=值 ...]   # 改名字/属性/任意已解字段（写 cpk + 存档）
工坊CLI.cmd show <卡号> [--json] / list --json / templates [--json]   # GUI 用的只读接口
工坊CLI.cmd add ... --style 80 --agent 4001 --person N --pos 12 --json  # 卡号三段可覆盖（style/agent 盖模板）
工坊CLI.cmd pack4 --card <卡号> --design 0501 [--f01 --f09 --portrait --small --f04-file] [--f04 copy]
                                # 官方四槽（f01/f09/_l/_）打包，**不查索引**；可把设计层写成 <设计>_<agent>_f04
工坊CLI.cmd backups / rollback [--stamp S] [--dry-run] / backup-prune   # 配对备份 / 回滚 / 轮转（基线1+最新2）
工坊CLI.cmd batch --card ID --attr speed=90 / remove-many ID ...        # 批量改/批量删（GUI 只暴露批量删卡）
工坊CLI.cmd ovr --position CF --attr speed=95                           # OVR 预演（±5，游戏内为准）
工坊CLI.cmd agents [--json]                                             # agent 占用/空闲（4000..4095），分配前必看
工坊CLI.cmd conv list [--design 0500] [--agent 4078] [--limit N] [--json]   # 动量换算表（只读）
工坊CLI.cmd conv set 0500_4005_f02 c789e82971c2 [--dry-run]             # 加/改一行（备份 + 发布）
工坊CLI.cmd conv del 0500_4005_f02                                      # 删一行
工坊CLI.cmd add --scratch ... --conv-from 89055610058935                # 出卡时一并补 _f02 / _f02_v 两行
                                                                        # （值借源卡同设计的哈希；也可 --conv-hash c789e82971c2）
```

> **自编 agent 的完整条件（2026-12-13 定）**：`agents` 里 4000..4095 的空号 + 卡号 agent 段 + 动效 conv 两行
> + 静态层（`<设计>_<agent>_f04` 等，按字面名或 conv 指到哈希）；四个都齐才算“能出动态的工坊卡”。
> agent 号记在 `app\data\lab\agents.json`，删卡也不复用（防和吹雪/官方的号撞）。

> **按球员出卡（2026-12-12 起）**：`add --player/--person` 会校验 person 存在，并自动挑
> 「该 person 在同设计下、存档里有的卡」当模板（OVR 高优先）。模板不暴露给用户，但它决定
> cpk 记录的身体数据和 VD 槽的设计名，所以**只能同设计克隆**；person 不存在 / 没该设计 → 拒绝。
> 旧路径（`--template` 手动指定）保留给 GUI 出卡和排障。
>
> **2026-12-12**：球员工坊的 `app\lab\cli.py|store.py` 就是本 CLI（多出 `--style/--agent/--pos`、`pack4`、
> `batch/rollback` 等），组件目录统一为 `app\data\components`（原 `work\ef27-card-lab\components` 已并入）。
> 自编 agent 的动效/设计层机制见 `ef27-card-face` §6（必须改 `filenameConvTable` 或按哈希名提供）。

**GUI**：`work\ef27-player-workshop\`（球员工坊，双击 `打开球员工坊.cmd`）；状态与决策见同目录 `README.md`。
**person 号段 = 文档配置项**（2026-12-13）：自动分配 person 只在 `app\data\lab\config.json` 的
`person_range`（默认 **45001..45100**）内自增，用完报错、**不自动越界**（防止自造 person 影响面扩大）；
显式 `--person` 不受限（CLI 给警告）。改号段只改这个文件；`工坊CLI.cmd config` 看生效值。
**头模 / 外观枚举**（2026-12-13，只读）：`工坊CLI.cmd faces --person <号> [--json] [--fields N]` 列该人
所有 RealFace（`SK_<person><组>v<agent>_Face`，官方 `pc3600` 529 / 工坊包 86，**同一个人可以有多份**：
梅西 12 份）+ 同名 `HairStrands` 标记（跨 person 借脸要一起改名）+ 外观 64 B 块去重（梅西 9 套，给出可借的
代表卡号）。索引缓存 `cache\face-index.json`（容器 size/mtime 变了自动重建，`--refresh` 强制）。
GUI 同源：主界面 person 行右侧「头模…」/ 顶栏「头模/外观…」= `FacesDialog`，只读参数面板
（2026-12-13；3D/贴图预览仍是待办，别当已有功能）。
**属性下标 / OVR 公式**：`work\ef27-player-workshop\参数映射与OVR.md`（14..40 = 26 项，写存档 `parameters`）。

前置：游戏与 8086 网关**完全退出**；`add` 会自动备份 cpk（`cache\backups\`）和存档。

## 组件（跨作者更新）

`work\ef27-player-workshop\app\data\components\card-<卡号>.json`，格式 `ef27-card-component-v1`：

```json
{"format":"ef27-card-component-v1","id":"card-89055610056649","card_id":89055610056649,
 "name":"Test Clone","short":"CLONE","template":89055610058935,
 "style":80,"agent":4078,"person":45001,"version":1,"enabled":true}
```

`apply` 只读组件、按模板卡重新克隆；模板卡被更新掉时自动换同设计同 agent 的另一张工坊卡。
**不保存改好的包**，所以作者更新后一条命令回来。

## 3D 头模 / 卡面：一张外观表 + 一份脸资源（2026-12-12 实机打通）

自制新卡要出真脸，必须**同时**做两件事（卡面另算，见下）：

### 1. 外观表（必须写）

`common/etc/appearance/PlayerAppearance.bin` 是和 `Player.bin` **逐条并行**的表：**64 字节/条**，
条数、顺序与 `Player.bin` 完全一致（实测 47,593 ↔ 47,593）。每条前 8 字节：

| 偏移 | 含义 |
|---|---|
| `+0` u32 | 卡号低 32 位（基础记录就是 person 本身） |
| `+4` u32 | `(style << 8) \| (agent >> 4)`：0500/4092 → `0x50FF`，0500/4001 → `0x50FA` |
| `+8..` | 外观参数（从同 person 的一张卡复制即可） |

**建卡时要在 Player.bin 的插入位置同步插一块；删卡同步删。** 只插 Player.bin 不插这张表 → 后续记录全部错位，
新卡也查不到外观（本工具历史上漏了这一步，是「默认脸」的根因）。

### 2. 脸资源（必须给）

`PesConsole/Content/Assets/character/RealFace/SK_<person><组>v<agent>_Face.uasset`

- 组：`ep00` ↔ 0500、`ep01` ↔ 0501（86 个工坊脸逐一对照；`lg00` 推测 Legend）；
- 游戏按 `(person, 组, agent)` 拼名去 pak 里查：官方脸在 `pc3600_console_win.utoc`，
  工坊脸在 `~mods\PCWorkshop_Models_P.utoc`；
- 新卡号没有现成资源时：复制同人的一份脸 → `modpack.uasset.rename_package` 改名成目标名 →
  `modpack.iostore.write_container` 打 **IoStore v2** 包放 `~mods`：
  容器名 `Xxx_P`、容器 ID = `package_id('/PCWorkshop/<name>')`、目录挂载 `../../../`、
  **包存储表必须保留原包的 imports**（骨骼网格是 13 个；写 0 会加载失败）。
- 现成工具：`python -B work\ef27-base\libs\facemodel.py --card <新卡号> [--from <同人卡号>] [--dry-run]`
  —— 自动选源（工坊包优先，其次官方 `pc3600`，用 retoc+AES 取）、改名、推导 imports、
  打 `PCFace_<person>v<agent>_P` 到 `~mods`；目标资源已存在会跳过（`--force` 重做）。

### 3. 卡面（可选，另一条链）

`~mods\CardFace` 的 10 个资源（5 层 × 2 目录），走 `work\ef27-base\libs\facepack.py`；与头模无关。

### 实测结论

- 只抄 cpk 400 B 记录 / VD 槽 / 存档 payload → **默认脸**（9 张对照卡，换模板/换 person/换 agent 都无效）；
- 补外观表块 + 改名脸资源 → **XAVI F1（89034940482402，0500/4001/866）显示哈维**；
- 前提是外观表先修到 47,593/47,593 全对齐（历史遗留 5 处错位 + 1 个孤儿块）；
- USM 动效另走 `filenameConvTable.csv` 的 `<设计>_<agent>_f02`，与脸无关。

### 已知缺口

- 外观表已接入工具：`add` 会同步插块、`remove/remove-many` 同步删块，`verify` 会检查对齐，
  `repair-appearance` 可修复历史错位（`--dry-run` 只看统计）；
- 脸资源已接工具：`work\ef27-base\libs\facemodel.py`（工坊包优先，官方 `pc3600` 用 retoc+AES 取）；
- 仍做不到的：官方/工坊包里都没有 `SK_<person>...` 资源的球员（例如 Villa 7444 目前只能靠
  `facemodel.py` 从 pc3600 取，前提是官方包里有他的脸）；完全没有脸资源的球员只能走 GLB 自制模型
  （`studio\pc-resources\pc-head-input-contract.json`）。


## Player.bin 400 B 解析规则（2026-12-12 定稿；2026-12-13 复核修正）

来源：`studio\pc-resources\native-*.json` + 作者工具 2.2 的 Python 核心常量（PyInstaller 解包），
用 47,594 条记录逐项核对；2026-12-13 又全量复核一遍，补了 3 处、修了 1 处码表（见下）。
位序 LSB-first（bit N = 第 N//8 字节第 N%8 位）。

> ⚠️ **作者工具只有“位布局/偏移”这部分可信**；它的技能名表、AI 风格名表、GUI 流程都是旧版本的。
> 名称以存档 payload（`_skills`、`ai_playing_styles`）和 `catalog.json` 为准，不要照抄作者的名字表。

**bias 约定**：存值 = 显示值 + bias（bias 为负），显示值 = 存值 − bias。
身高 bias −100、体重 −30、年龄 −10、能力 −40；代码里 `fields._set(rec, bit, w, value + bias)` 就是这个方向。
（2026-12-13 踩过：把符号用反会误判“偏移错了”。）

### 记录头 / 卡号

| bit | 宽 | 字段 |
|---|---|---|
| 0..31 | 32 | 青年队 id |
| 32..63 | 32 | 所属俱乐部 id |
| 64..127 | 64 | 卡号（external PID） |
| 128..159 | 32 | 俱乐部（= `initial_base_team_id`） |

### 卡级字段

| bit | 宽 | 字段 |
|---|---|---|
| 160..184 | 25 | 合同到期日 YYYYMMDD |
| 185..186 | 2 | 补位（恒 0） |
| 187..191 | 5 | 任意球姿态 |
| 192..216 | 25 | 租借到期日（约 5% 有） |
| 217..218 | 2 | 补位（恒 0） |
| 219..222 | 4 | 角球姿态 |
| 224..245 | 22 | 市场价值 |
| 246..247 | 2 | 补位（恒 0） |
| 248..255 | 8 | 身高（+100 = cm） |
| 256..279 | 24 | legacy_fee |
| 280..286 | 7 | 体重（+30 = kg） |
| 288..297 | 10 | 增能槽 2（booster[1]） |
| 298..307 | 10 | 增能槽 3（booster[2]） |
| 308..317 | 10 | 增能槽 1（booster[0]） |
| 318..319 | 2 | 位置适性 LB |
| 320..328 | 9 | 第二国籍 |
| 329..337 | 9 | 国籍 |
| 338..346 | 9 | 国家队出场数 |
| 347..350 | 4 | 带球手臂 |
| 351 | 1 | AI：Early Cross |
| 352..360 | 9 | 庆祝动作 1 |
| 361..366 | 6 | 特殊卡主题（普通卡 0） |
| 367 | 1 | 恒 0 |
| 368..371 | 4 | **未解，暂未发现影响** |
| 372..379 | 8 | 持球风格（真值 374..379） |
| 380..383 | 4 | 跑动手臂 |
| 415 | 1 | **不是门将标记**：415 属于 GK 适性(414..415)，只读、禁写 |
| 440..445 | 6 | 无球风格 |
| 446..447 | 2 | 未知（A/B 无可见变化） |
| 478..479 | 2 | 弱足使用频率 |
| 536..541 | 6 | 年龄（+10 = 岁） |
| 542 | 1 | 伤病（中） |
| 543 | 1 | 伤病（高） |
| 556..559 | 4 | 主位置（码表见下，**不是** catalog 顺序） |
| 560..562 | 3 | 点球姿态 |
| 563..564 | 2 | 带球前倾 |
| 565..568 | 4 | card_strength A |
| 569..570 | 2 | 跑动前倾 |
| 571..574 | 4 | card_strength B |
| 578..579 | 2 | 弱足精度 |
| 582..583 | 2 | 状态稳定性（form） |
| 600..601 | 2 | 带球动作 |
| 626 | 1 | 国家队卡标记 |
| 629 | 1 | 金球标记 |
| 648 | 1 | 惯用手 |
| 654 | 1 | 惯用脚（0 右 / 1 左） |
| 688..703 | 16 | 补位（恒 0） |
| 704.. | — | 名字区：5 槽（61/61/61/61/68），全名/短名交替 |

### 主位置码表（`556..559`，4 bit；`parameters[0]` 同一个码）

2026-12-13 实测修正：**主位置不是 catalog `APTITUDES` 顺序**，而是门将优先的枚举：

| code | 位置 | code | 位置 |
|---|---|---|---|
| 0 | GK | 7 | RM |
| 1 | CB | 8 | AMF |
| 2 | LB | 9 | LWF |
| 3 | RB | 10 | RWF |
| 4 | DMF | 11 | SS |
| 5 | CMF | 12 | CF |
| 6 | LM | — | — |

证据：4,976 张门将卡 `position=0`（另有 4 张 12 的异常卡）；凯恩 `12`（CF）；梅西 `10`（RWF）/`11`（SS）；
与存档 `parameters[0]` 400/400 完全一致。`parameters[1..13]` 的**适性**才用 catalog 顺序。

### 位置适性（各 2 bit，576..598 交叉排布 + 3 个散位）

RMF 576、AMF 580、**form 582**、CB 584、CF 586、LMF 588、LWF 590、RB 592、DMF 594、RWF 596、SS 598；
另有 LB 318、CMF 510、GK 414（各 2 bit）。顺序 = catalog `APTITUDES`（CF,SS,LWF,RWF,AMF,DMF,CMF,LMF,RMF,CB,LB,RB,GK）。

### 26 项能力（各 6 bit，存储值 = 显示值 − 40）

| 能力 | bit | 能力 | bit |
|---|---|---|---|
| 进攻意识 | 492 | 防守意识 | 390 |
| 控球 | 396 | 抢断 | 448 |
| 盘带 | 486 | 侵略性 | 504 |
| 紧密控球 | 550 | 防守参与 | 544 |
| 短传 | 518 | GK 扑救意识 | 466 |
| 高传 | 530 | GK 接球 | 416 |
| 射门 | 524 | GK 反应 | 454 |
| 头球 | 402 | GK 范围 | 422 |
| 定位球 | 368 | 速度 | 434 |
| 弧线 | 428 | 加速 | 480 |
| 踢球力量 | 384 | 弹跳 | 408 |
| 身体对抗 | 512 | 平衡 | 498 |
| 体力 | 472 | — | — |

### 技能（1 bit/项）

位表以 `studio\pc-resources\native-skill-bits.json` + 实测为准（catalog 现有 75 个名字，其中
`AMAZON(14)/THAMES(51)/CONGO(68)` 是预留槽、显示 dummy，不能写）；作者表的 67 项旧名单只作参考，
它的 `223=GK High Punt`、`287=Chop Turn` 与实测一致，但整体名单偏旧。

### AI 比赛风格（1 bit/项）

Trickster 616、Mazing Run 625、Speeding Bullet 675、Incisive Run 650、
Early Cross 351、Long Ranger 647、Long Ball Expert 680；**lone_wolf 687**（作者表缺，payload 实测有）。

> 作者只列了 7 项，是旧版本；实际存档 `ai_playing_styles` 里出现过 `lone_wolf`。

### 外观表 PlayerAppearance.bin（64 B/条，与 Player.bin 逐条并行）

`+0` u32 卡号低 32；`+4` u32 `(style<<8)|(agent>>4)`；**`byte 58`（mask 4）是脸型 id**（作者 `APPEARANCE_FACE_OFF=58`）。

作者工具把 64 B 解成 **107 个字段、10 个分类**（完整表已导出到
`work\ef27-player-workshop\appearance-fields.json`，格式 `(分类, 字节偏移, bit 偏移, 宽度, 标志, 名称)`）：

| 分类 | 字段数 | 例子 |
|---|---|---|
| body | 14 | 颈长/颈围/肩高/肩宽/胸围/腰围/手臂/臂长/大腿/小腿/腿长/头长/头宽/头厚 |
| equip | 14 | 鞋色(左/右)、护腕、眼镜、袖子、长袖内衬、袜长、内裤、衣摆、脚踝绷带、手套、领口 |
| face | 15 | 下颌线/下颌高度、颧骨、太阳穴、下巴、肤色、脸颊、额头、笑纹、脸大小/高度 |
| eyes | 16 | 瞳孔、眼深、内外眼角、上下眼睑、虹膜颜色 |
| eyebrows | 11 | 眉宽/眉高/眉深、眉型、眉色 RGB、眉密度/粗细 |
| nose | 6 | 鼻高、鼻尖深、鼻孔宽、鼻深、鼻宽、鼻型 |
| mouth | 9 | 嘴位置/深度、唇大小/宽度、嘴角、下巴宽、上下唇型 |
| ears | 3 | 耳长等 |
| hair | 14 | 发型/发色等 |
| facialhair | 5 | 胡型/胡色等 |

模型 11 项（body 的前 11 条）就在 byte 8 bit0 起、每 4 bit 一个，与上面的 nibble 表一致。

## 卡面 / 动效设计层（VD + filenameConvTable + USM）

**PlayerVariationDetail.bin（VD）**：**168 B/条 = 3 × 56**（2026-12-13 实机验收）。

```
一条记录 168 B
├ 第 1 格 56 B  ← 卡号 + 设计名（**只有这一格会被游戏当成“记录”读**）
├ 第 2 格 56 B  ← 设计/系列 id（无名字：51/52/53/54、28526、842147616…；~92% 为 0）
└ 第 3 格 56 B  ← 恒 0（预留）
```

| 偏移（第 1 格内） | 内容 |
|---|---|
| `+0` u64 | 卡号 |
| `+8..12` | 标志（多数 0，少数 1/2/3/6/7/10/11/16/32；与设计名显示无关） |
| `+12..56` | 设计/系列名（**44 B**，ASCII，NUL 填充；`--design-name` 写这里） |

证据（2026-12-13 全量测量，14,529 条记录）：

- 基线 cpk 的 VD = 2,440,872 B = **168 × 14,529 整**，残尾 0；
- 14,484 条带名字的槽 **100%** 落在 168 的整数倍上；
- 第 3 格恒 0；第 2 格 1,203 组有值但**从无名字** —— 早年记的「1,224 个非卡槽 id（含 id=51）」就是这一格；
- 「整表按 id 排序会坏」的真正原因不是混了非卡槽，而是**排序把 168 B 的组打散了**（12-13 的回滚实验）。

> **曾经的 bug（已修，2026-12-13 实机验收）**：12-13 把 `_insert_vd` 从「追加 168 B」改成「追加 56 B」，
> 新记录按 `len % 3` 落进第 2/3 格 → 游戏按 168 B 读，**看不到这条卡号**，类型/系列文字就空白
> （字节 hex 全对也没用，因为记录没有对齐）。修法：`_insert_vd` 写整条 168 B 并按 168 对齐、
> `_drop_vd` 整条清零（不再抽掉 56 B）、`verify` 加 `vd_check`（记录数 / 残尾 / 名字错位）。
> 验收卡 89055978447105 的 `TESTDESIGN` 在游戏内正常显示，`verify` 报 `VD：14533 条记录、残尾 0、错位 0`。

设计名例子：`Epic Personal PC`（工坊卡）、`FC Barcelona 73-74`（经典队）、`Feyenoord 01-02`、
`UEFA Champions League 2008-09`（官方表里确实存在这个名字）。

**卡面/动效解析链（已解）**：

```
卡号 → 设计码（卡号 bits 40..47，8 bit）+ 期次（bits 28..43，16 bit）
     → filenameConvTable.csv 的 <设计>_<期次>_<槽>
     → 实际资源名（官方 <设计>_<期次>_<槽>_v.usm，或工坊 <hash>_v.usm）
     → PesConsole/Content/Movies/PlayerCard/<name>.usm（~mods 可覆盖）
```

- 槽位：静态层 `f01/f04/f06`，动效 `f02/f05/f10`（f02 = 主体动效，f05 辅助、f10 流光）；
- conv 表允许期次互借：`0500_270_f02 → 0500_266_f02`（同资源）；
- 工坊卡每个 agent 一个 hash：`0500_4078_f02 → c789e82971c2`；
- 老 agent 常常**连静态层也有 conv 行**（`0500_4078_f01 → pcm_b2d6eea1ed19_b`）：静态层可以按字面名
  `<设计>_<agent>_f04` 提供（A/B 已证生效），也可以加 conv 行指到哈希名；
- `~mods` 覆盖：`PCWorkshop_Movies_P.pak`（USM）、`CardFace`（5 层静态）、`PCWorkshop_Portraits_P`（立绘）。

> **工具已接入 conv（2026-12-13）**：`conv list/set/del` 直接改 cpk 里这张 csv（保留 BOM+CRLF、备份、发布）；
> `add --conv-from <源卡号>` / `--conv-hash` 在出卡的**同一次重打包**里补 `_f02` + `_f02_v` 两行，
> 并记进组件的 `conv` 字段（`apply` 重放时自动补回、`remove` 时自动删掉）。

## 卡面边框 = 两个按 agent 命名的资源（2026-12-13 实机定稿）

| 层 | 资源（放进 `~mods\CardFace` 容器，路径 `Variation2022/`） | 尺寸 | 从哪复制 |
|---|---|---|---|
| **大图卡框** | `<设计>_<agent>_f04` | 240×340 | 设计级 `_shared/<设计>_<期次>_f04.png` |
| **横版卡框** | `<设计>_<agent>_m06` | 180×120 | 设计级 `_shared/<设计>_m06.png` |

实测（卡 89041651530050，0500/4026）：**两个资源都不在时大图/横版都没框**；补上 `0500_4026_f04` + `0500_4026_m06`
之后**两个框都出来**。所以：

- 边框**不是** UI 画的（之前“大图边框由 UI 画、不吃 m06”的说法作废），也不是 conv 一行能解决的 ——
  游戏就是按字面名 `<设计>_<agent>_f04` / `_m06` 找文件，自编 agent 必须自己提供；
- conv 表只管影片（`_f02` / `_f02_v`），`_m06` 那行加不加都不影响（留着无害）。

**f04 有两种，选中性的**（自制卡用纯环，否则大图会多一层不想要的花纹）：

| 类型 | 例子 | 中心不透明率 | 全透明率 |
|---|---|---|---|
| 带中心花纹 | `0500_0_f04`（官方 Epic 默认） | **27.9%** | 56.9% |
| **纯环（推荐）** | `0500_316_f04` / `0500_318_f04` | **0.0%** | 98.5% |
| 纯环（备选） | `0500_258_f04` / `0500_301_f04` / `0600_*_f04` | 0.0% | 93–94% |

判据：`PIL` 读 alpha，算中心 1/3 区域 >200 的像素占比；**要 0%** 才是纯框。
`0500_0_f04` 那 27.9% 就是“半透明花纹”（用户称之为“半空纹”）。

> **备选（吹雪工坊的做法，暂不采用）**：真·工坊卡把 `f01/f03/f04/f05/f10` **全部映射到同一份
> `pcm_<hash>_b` 整卡材质**（例 `0501_4073_* → pcm_88291f2381a0_b`），框可能烤在这份材质里。
> 这条路要一次补十几行 conv，还得能产出那套 `pcm_*_b` 材质；我们没有材质生成器，主线仍走“复制设计级材质”。

## 数值域与写入门禁（2026-12-13 实测）

| 字段 | 有效域 | 证据 | 结论 |
|---|---|---|---|
| `form`（状态波动） | **0..2** | 47,594 条记录里只出现 0/1/2（3 仅 1 张 = 我们的测试卡） | 写 3 → 游戏显示**空白**；写 2 正常 |
| `injury`（抗受伤） | **0..2** | 同上 | 同上 |
| 增能槽 `booster0..2` | 真实 booster id（1..1022，`PlayerBooster.bin` 471 条） | 写 `107`（传球 +3）→ 显示；写 466/357/329（「条件生效」型）→ 空白 | 用**普通型号**，别用条件型；3 槽全满全库只有 1 张，未验证 |
| AI 比赛风格 | ❓ | 记录位（8 个全 1 / 只留 1 个）+ payload `ai_playing_styles`（8 条 / 1 条）都试过，**游戏仍不显示** | **未解**，另有读取位置或解锁条件待查 |

> 技巧、位置熟练度、有球/无球风格、国籍、俱乐部这些**写两处就显示**（记录位 + payload），只有 AI 风格例外。

### 写入门禁（`fields.check_write` 统一把关）

CLI 的 `add --set` 与 `update --set` 都走同一道门：**禁写字段直接报错、越域直接报错**，不再静默写脏数据。

**禁写（仍可读，`show` 里能看到）**

| 字段 | 原因 |
|---|---|
| `gk_flag`（415） | 415 是 **GK 适性（414..415）的高位**，不是门将标记；写它会改坏 `apt.GK` |
| `rarity`（566..568） | 被 `strength_a`（565..568）覆盖，两者写会互相打架；要改强弱就只能改 `strength_a` |
| `unk368` / `unk446` | 未解位，写 0 即可，别手动填 |

**有效域（官方 47,592 条实测，排除自制卡；超域拒写）**

| 字段 | 域 | 字段 | 域 |
|---|---|---|---|
| `form` | 0..2 | `injury` | 0..2 |
| `theme` | 0..33（写 63 会多出奇怪标签） | `celebration` | 0..342（写 511 → 越域） |
| `dribble_anim` | 0..2 | `strength_a` | 0..9 |
| `arm_dribble` / `arm_run` | 0..9 | `fk_pose` | 0..19 |
| `corner_pose` | 0..9 | `penalty_pose` | 0..7 |
| `nat_apps` | 0..300 | | |

> 写之前想确认某个值合不合法：`python -c "from lab.fields import RANGES; print(RANGES)"`
> 或者直接试 `--dry-run`，报错信息里会写清域和原因。

**仍未解 / 不确定（标注）**：

| 项 | 状态 |
|---|---|
| “设计名 → 5 层资源”的语义 | ✅ 已解（2026-12-11）：资源按卡号/（设计+期次）取，见 `ef27-card-face` §2；VD 里的设计名只影响 UI 的“类型”文本，不参与资源查找 |
| 工坊 hash 的生成规则 | ❓ 未解（只知道表里写死的映射） |
| USM 内容生成 | ❓ 未做（只能替换现成片） |
| 记录头是不是 USM 索引 | ✅ 已否：记录头 0..63 = 青年队/俱乐部 id；期次在卡号里 |

> **工具现状**：`add` 克隆模板的 **VD 记录**（跨设计会串名）；`--design-name` 写第 1 格 `+12..56`；
> 记录的第 2 格（设计/系列 id）沿用模板那条，**别清零**；追加永远按 168 B 对齐。

## 存档 parameters 对应

| 字段 | 下标 |
|---|---|
| 主位置 | 0（码表 0=GK…12=CF，同记录 `556..559`） |
| 位置适性 | 1..13（catalog APTITUDES 顺序） |
| 26 能力 | 14..32、34..40 |
| 弱足精度 / 使用频率 | 33 / 45 |
| 状态稳定性 / 伤病 | 41 / 42 |
| 年龄 / 身高 / 体重 | 46 / 47 / 48 |
| 持球 / 无球风格 | 61 / 62 |
| 技能标志 | `PARAMETER_BY_SKILL`（70..143） |

## 零基线出卡（2026-12-13，代码已接 + 实机验证）

`add --scratch` 不走任何模板/来源卡：

| 层 | 零基线内容 | 之后的写入 |
|---|---|---|
| `Player.bin` 400 B | 全 0 | 写卡号 + 5 个名字段 + `--set` 全部字段；零基线默认 `strength_a=8`、`strength_b=12`、`unk446=1` |
| `PlayerAppearance.bin` 64 B | **默认外观档**（`app\data\appearance-default.json`，整块 hex） | 写 `+0/+4` 头 + `model=` 11 nibble + `--set app.<字段>`（107 字段表） |
| `PlayerVariationDetail` 168 B | 全 0（3 格全 0） | `+0` 卡号 + `--design-name` 写 `+12..56`（44 B）；整条按 168 对齐追加 |
| 存档 payload | 24 键 schema + `parameters` 147 项全 0 | `type='NORMAL'`、`play_style=[0,0]`、`rarity=4`、`level_limit=36`、`subtype` 可用 `--subtype` 指定 |

组件里 `template_ref` 记 `scratch`，`apply` 重放时用零基线（不读 cpk、不读模板）。
可选借来源：`--appearance-from <卡号>`（可配 `--appearance-bytes A..B` 只留一段）、`--save-from <卡号>`。

## 零基线实机结论（2026-12-13，用户进游戏观察）

| 结论 | 证据 |
|---|---|
| 记录字段全部生效 | 卡号/名字/身高/体重/年龄/位置/能力/技能/AI 风格显示正常 |
| 外观 107 字段可写且生效 | 改 `hairstyle_overall` / `hair_color_rgb` 后发型发色变化明显 |
| **卡框来自存档** | 零基线记录 + 借 Kane 存档 payload → **有框**；同样记录 + 合成 payload → 无框 |
| `card_type/subtype` 两列**不足以**出框 | `card_type=BigTime, subtype=BigTime` 仍无框 |
| **类型（VD 设计名）不显示** | ❌ 旧结论，2026-12-13 已解决：真因是 VD 记录按 56 B 追加、没对齐 168 B 的组（字节对但游戏读不到），改回 168 B 整条后 `TESTDESIGN` 正常显示 |
| `strA` 与“有设计名”只是**相关**不是因果 | `strA`（`+8`）取值 0/1/2/3… 与有无名字无因果；官方 0500 卡多数是 0 |
| 外观全 0 不会崩，但没框、发型不同 | 早期 A/C 卡 |

**VD 设计名：已解（2026-12-13）**。判据只看一条 —— 记录是否落在 168 B 的组首；
落在第 2/3 格的名字游戏读不到（字节 hex 再对也没用）。`verify` 的 `vd_check` 会报「残尾 / 错位」。

## 2026-12-13 全量复核（47,594 条）

- 抽样/全量核对全部字段的取值域：身高 155..206 cm、体重 41..113 kg、年龄 15..50、合同日 ≤20280630、
  市场价值 ≤3,152,000、legacy_fee 99.9% 为 0、增能槽 2 恒 0、国籍/第二国籍 ≤312、国家队出场 ≤300、
  庆祝动作 ≤342、主题 99.9% 为 0、GK 4,980 张（10.5%）、左脚 23.9%、金球 84 张、惯用手 2,019 张。
- 结论：**除 `368..371` / `446..447` 与补位，400 B 的偏移全部成立**，可以「零基线合成」，
  不需要再克隆模板卡。
- 2026-12-13 已把上表以外的字段全部接进 `fields.py`：青年队 id、club2、合同到期日、任意球/角球/点球姿态、
  租借到期日、市场价值、legacy_fee、增能槽 1/2/0、第二国籍、国家队出场、带球手臂、跑动手臂、特殊卡主题、
  GK 标记、带球/跑动前倾、`strength_a/b`、带球动作、惯用手、国家队卡、金球标记、`unk368`/`unk446`；
  主位置支持名字（`--pos RWF` / `--set position=RWF`）。

## 仍未解（暂未发现影响）

- `368..371`（4 bit，16 种取值）：逐卡近乎均匀分布（4.7–8.1%），与 person/agent/位置/状态/弱足/主题/
  strength A/B 及常见校验和都不相关；**A/B（0 / 15 对比模板 14）卡面、详情、列表均无可见差异**；
- `446..447`（2 bit，取值 0/1/2，1 占 73%）：**A/B（0 / 2 对比模板 1）同样无可见差异**；
- ~~VD 设计名的显示~~：**已解 2026-12-13**（记录必须按 168 B 对齐，见「卡面 / 动效设计层」一节）；
- VD 记录的第 2 格（1,203 组有值，51/52/53/54、28526、842147616…，无名字）语义仍未知，
  但**不能因此整表排序**——排序会打散 168 B 的组，名字立刻全废。

> **已解、不要再当“未解”**：卡面 5 层模型（每卡 5 层 × 2 目录 = 10 个资源，`_`/`_b`/`_m` 180×180、
> `_l` 512×736、`f` 512×512，缺层按 f → `_l` → `_` 推导）在 **`ef27-card-face` §5** 已完整解出，
> 实现在 `work\ef27-card-redraw\redraw_shop.py`（通用层是 `work\ef27-base\libs\facepack.py`）；
> 外观表 64 B 也已解成 107 字段（见本 skill「外观表」节）。这两块都不是 cardlab 的缺口。

## 成长 / 等级 / 增能目录（已定位，暂不接入）

| 项 | 位置 |
|---|---|
| 升级经验曲线（36 级） | `Trians\efb27-player-editor\progression_catalog.json` 的 `xp_costs`，与 `native-progression.json` 的 `costs` 逐项一致；1 级 `exp_to_next=188` 实测吻合 |
| 每卡等级上限 | 存档 `level_info.level_limit`（40 最多，其次 1 / 29 / 27 / 25…）；**记录里没有等级/经验字段** |
| 训练分组 | `catalog.json` 的 `training_groups` |
| OVR 权重 | `catalog.json` 的 `ovr_weights`、`native-overall.json` |
| 增能目录（469 条：id → 名称/效果） | `progression_catalog.json` 的 `boosters`，正好配 288..317 三个增能槽 |

> 以上四项**仅记录，暂不接入 CLI**（`--set level_limit` / `--set booster0..2` 未做）。

## 边界

- **名字只能 ASCII**（`Player.bin` 名字是定长 ASCII 字段；中文用拼音/英文）。
- **数值可写**：身高/体重/国籍/年龄/脚/弱足/状态/伤病/位置/适性/风格/能力/技能/AI 风格/模型都能用 `--set` 自写；
  **禁写**：`gk_flag`（415 其实是 GK 适性高位）、`rarity`（被 strength_a 覆盖）、`unk368`/`unk446`（未解位）——
  由 `fields.check_write` 统一拦截；越域值（`form`>2、`theme`>33 等）也会被拒。**记录可以零基线合成**，不再依赖模板卡。
- **外观**：107 字段已解、可读可写（`--set app.<字段>`），但**取值语义**（哪个值对应什么长相/体型）没有映射表；
  零基线用随工具发布的默认档（`app\data\appearance-default.json`）。
- **仍要靠借的来源**：卡框（合成 payload 不出框，只能 `--save-from <真实卡>`）、
  跨 person 的 3D 脸、GLB 自制头模。
- **卡面不是缺口**：5 层模型已解（见 `ef27-card-face` §5），出包用 `pack4`（官方四槽 + 自补 `f04`）
  或 `facepack.py`（5 层 → 10 资源）。
- **卡面**：card-lab 不管卡面。补卡面一条命令（2026-12-11 实测），走**通用层** `work\ef27-base\libs\facepack.py`：
  `python -B work\ef27-base\libs\facepack.py --card <卡号> --from <模板卡号>` —— 把模板卡的整套 5 层
  原样搬成 10 个资源（5 层 × 2 目录）装进 `~mods\CardFace`，尺寸不重采样；`--revert` 卸载。
  自己的图用 `--frame <目录>`（`f.png` / `*_l.png` / `*_.png` / `*_b.png` / `*_m.png`）。
  注意这只是**立绘**，3D 头模不在这条链上（见上节）。
- 写回后 dt870 会明显变大（36.8 MB → 约 42.3 MB，重压 `Player.bin` 的压缩率不同，功能无影响）。
- **`reapply --rebuild` 是雷**：`local_mods` 的基线里没有工坊 CLI 造的卡，rebuild 会把它们冲掉；普通 `apply` 安全。
- 没有 AES/密钥需求；`native_cpk.pyd` + `live_publish` 就够。

## 排错

| 现象 | 先查 |
|---|---|
| 启动提示「需要更新」 | 三份 cpk 是否同一哈希、两处登记是否改全 |
| 卡在球队列表但面/数据空白 | cpk 两张表有没有这张卡（`verify`）；模板卡是否还在 |
| 卡没有“类型/系列名” | `verify` 看 VD 那行：**残尾 0 / 错位 0**；名字在组首第 1 格 `+12..56`（44 B）。落在第 2/3 格 = 不可见（旧 56 B 追加的坑） |
| 卡没有卡框 | 存档 payload 是合成的 → 没框；`--save-from <真实卡>` 借一整行才有框 |
| 卡根本不出现 | 存档三行是否齐（`list` 的 定义/实例 列） |
| 加进去升不了级 | 实例 `gameplayer_id.serial` 是否等于行 serial（`verify` 会报） |

## 实测（2026-12-11）

`add → verify → remove` 全过；模拟作者更新（从 cpk 删掉、组件保留）后 `apply` 重放并 `verify` 通过；
用户实机确认名字/数值正常显示。版本：工具 0.1，适配养成版 v2.1。

卡面（同日补）：`work\ef27-base\libs\facepack.py --card 89055610056649 --from 89055610058935` 出 10 个资源装进
`~mods\CardFace`，`cue4parse -l` 命中 10 条、导出与原卡**逐像素一致**；游戏内显示待验收。

## roster：批量造卡（2026-12-14）

```powershell
工坊CLI.cmd roster --plan app\data\rosters\barca2627.json --dry-run
工坊CLI.cmd roster --plan app\data\rosters\barca2627.json
```

用户最少只给名字；工具自动补：

1. `find_people` + ASCII 全名匹配 → person；
2. 用该 person 的**普卡**预填 39 记录字段 / 13 适性 / 26 能力 / 技能 / Com / 107 外观；
3. 没有普卡 → `draft.default_data(style)`；
4. 从现有卡导出 `_l/_` 到 plan 指定路径（默认 `images/<slug>_l.png`、`<slug>_.png`）；
5. 从 preset 补 f01/f04/m06/m01/f02；
6. 每卡独立 agent（2000..2100），不能重复。

plan 最简形态：

```json
{
  "design": "0601",
  "design_name": "FC Barcelona 26-27",
  "preset": "ST27",
  "players": ["JOAN GARCIA", "PEDRI"]
}
```

也可写对象并覆盖 `person/position/attrs/set/portrait/small/agent`。  
找不到 person：打印并写入 `<plan>.missing.json` 的 `people`；找不到 `_l/_`：写入 `images` 列表，卡面跳过、等手填图片。  
`--no-fetch-images` 关闭自动导图；`--no-save` 只写 cpk 不进球队；`--json` 输出摘要。

边界：

- 写组件和 cpk 只重打一次；存档/球队/卡面仍逐卡写，不是整批单事务；
- `pack4` 仍不读 preset，只有 `roster` 读；
- 新建设计只开放 0500/0501/0601；
- f02 只做 conv 映射，不生成新影片；
- b02 小图背景仍没有输入口。

## GUI 卡面边界（2026-12-14）

- GUI 与 CLI 共用 `app\data\cardface-presets.json` 的 4+1 组合；
- GUI 槽位顶部「一键配置 f01/f04/m06/m01 + f02」只填图/记录 f02，不自行生成影片；
- `app\data\resource-paths.json` 控制 f01/f04/m01/m06/b01/b07 的选图默认目录；
- **b02 没有槽位/输入口**：不能导入 b02 小图背景，只能等后续加槽位；
- **本地 USM 不能导入**：选 USM 按钮灰显，GUI 只能从影片库映射已有官方/工坊层；
- 预览已接入 f04 大图、m01/m06 横版；m01/m06 不改大图，f04 不改横版。
