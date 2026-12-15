---
name: ef27-growth-modding
description: ef27offline 养成版总入口：工作区结构、成本/审批/卫生纪律、网关 cpk 校验绕法、红线与子技能导航。
whenToUse: 用户提到 ef27offline / 养成版 / 改包 / 发布文件验证失败 / python 目录 / ~mods / AES 密钥，或不知道该读哪个子手册时先读这里。
---

# ef27 养成版改包 · 总入口

> **V3 迁移状态（2026-12-14，用户关闭窗口前记录）**
> - **环境纪律（2026-12-15 用户定）**：统一只用 V3 环境 `E:\PlayniteLibrary\common\Efb27Offine`（eFootball 6.2 / UE5.7）；V2.1 旧环境 `E:\PlayniteLibrary\common\ef27offline` 默认不访问、不读取、不复制；确需迁旧组件/查历史时**先向用户申请**，获批后才可访问。
> - 已完成并经隔离验证：cue4parse V3 参数、IoStore v2+v8/Oodle 读取、v8/Zen 写层（legacy 模板 + `retoc to-zen`）、3D 脸模写入、Appearance 孤儿块兼容（`store.appearance_layout` 跳过并保留第 33,349 块）、加卡器 v1.10、教练修改器存档/组件发布链；**加卡器与教练修改器均已游戏内验收（2026-12-15）**。
> - 未完成：球员工坊卡面槽位/完整验收与发行，其余工具。
> - 球员工坊进展（2026-12-15）：隔离根已跑通 造卡→写入（Player/VD/Appearance/conv）→发布→回滚（cpk+存档；组件按约定用 `remove` 清理）；live 已建 RODRI 卡 `107197551980767`（0601/agent 2030，verify 通过，发布一致）；`~mods\CardFace\CF980767_P` 已在 V3 游戏内挂载，5 层 10 资源显示正常；V3 `store._repack` 哈希名自检已修。
> - **TODO·工坊卡面槽位（2026-12-15 用户定，待修）**：大图卡框 f04 填错（用了 `0601_366_f04`，近全透明、游戏内不显示）；横板卡框 m06 填对但游戏内不显示；小图背景 b02、横板背景 m01 未填（f01/f09 也未写）。修完重打 `~mods\CardFace` 并游戏内复验。conv 改表独立验证、发行打包（retoc + templates_v3）也未做。
> - **影片包冻结（2026-12-15 用户定）**：`movie-pack` 之前就不太能用，先冻结不管（不自制 USM、不迁移 V3 影片索引/pak 写入）；**工坊替换动效走修改 conv**：往 `common/etc/playercard/filenameConvTable.csv` 写 `<设计>_<agent>_f02` / `_f02_v` 两行指向已有影片哈希，细节见 `ef27-card-face` §6。
> - TODO（不计入本次迁移）：教练第三增能槽（2026-12-14 未定位，先别猜）。
> - 覆盖率（`work\V2.1到V3环境差异与工具兼容覆盖率.md` 口径）：**24/30 = 80.0%**；加卡器 4/4、卡面重绘 4/5、教练修改器 4/4、球员工坊 3/4、影片包 0/4（已冻结，不计入后续目标；剔除后 24/26 = 92.3%）、local-mods 4/4、mod-pack 5/5。
> - V3 历史快照（2026-12-15 03:00 实测）：live cpk `dd2a7ca7…`；`work\ef27-base\libs\components` 1 个组件（`custom-link-1013`，live 已应用）；V3 存档 **93 教练**（旧快照；`607162` 恩里克、`933736` 安切洛蒂、`989711` 弗格森、`736020` 贝尼特斯、`927160` 米卢蒂诺维奇都在，`ability_id` 全为 4 位）/ 51 gameplayers / managed_cards 15,662；`app\data\components` 的 28 个 V2 旧组件已归档并移除（2026-12-15 用户定）：`_data\backups\ef27-player-workshop\components-v2-20261215\`，活动目录为空。
> - V3 当前（2026-12-15 晚）：live cpk `7401f707…`（live/Download/release 一致）；`work\ef27-base\libs\components` 1 个（`custom-link-1013`；`_data\local-mods\state.json` 的 applied_sha256 仍为加卡前 `dd2a…`，普通 apply 安全、不要 `--rebuild`）；工坊组件 1 个（RODRI `107197551980767`）；`~mods\CardFace\CF980767_P` 已装（卡框/背景 TODO 见上）；只读实测 coaches 86 / gameplayers 133 / managed_cards 15,663 / warehouse 0。
> - **TODO（不计入本次迁移）· 教练第三增能槽（2026-12-14 未定位）**：用户称教练增能槽有 **3 个**（游戏内可见；恩里克 控球+2/紧密控球+2/加速+2，安切洛蒂 进攻意识+2/控球+2/射门+2），当前修改器只按 `ability_id` 4 位 = [增能1, 增能2, Link1, Link2] 处理。已查存档 JSON、`Coach.bin`、`CoachBooster.bin`、`CoachVariationDetail`/`squads`/`growth_*`、`team-identities.json`、`Trians` 的 `coaches.json`、游戏 exe 控件名（只有 `uiCoachBoosterSlot_1/2`）均未找到第 3 项存储字段；按 CoachBooster id 反推候选是 419（加速+2）、33（射门+2）。**不确定就先停、先问用户，不要自行改工具。** 细节在 `ef27-coach-link-editing`。
> - 本工作区 `.dsh\skills` 已含 8 个 ef27 skill（V3）。AES key 读取：环境变量 → 本工作区 skill 手册（本文 §8 亦有）；不要把 key 写进新文件。加卡器发行包 v1.10 按用户确认内置 key。
> - 阶段记录：`work\V3迁移_阶段记录.md`（三阶段合并）；覆盖率见 `work\V2.1到V3环境差异与工具兼容覆盖率.md`。

## 0. 工作区结构（2026-12-11 重整后）

```
work\
├─ ef27-base\      底座（工具只准 import 这里）
│   ├─ card-render\   cardrender 渲染库
│   ├─ mod-pack\      modpack 打包库
│   ├─ movie-pack\    movielib / pak（2026-12-15 冻结）
│   ├─ libs\          live_publish · local_mods · reapply · savekit · facepack
│   └─ bin\           cue4parse\ · retoc\
├─ ef27-lab\       实验（client-temp / gateway-clone / workshop-pesdb / coach-link-probes / skills-archive）
├─ ef27-add-card\      加卡器 v1.10（V3 / UE5.7）
├─ ef27-card-redraw\   卡面重绘 v0.11（自制卡按钮暂时灰显，待办见项目 TODO.md）
└─ ef27-player-workshop\  球员工坊 v0.10：**单窗口 GUI + CLI**（`工坊CLI.cmd` → `app\lab\cli.py`；
    原 `ef27-card-lab` 已并入；`app\ui\` 向导/数据/建模页，`app\lab\` draft/commit/faces/backups/store/cli；
    持久数据 `app\data\`、缓存 `cache\`；交接见 `work\项目依赖关系.md` 与 `work\V3迁移_阶段记录.md`）
└─ ef27-coach-editor\  教练修改器 v0.5.1
```

**现行造卡架构（2026-12-13 起，别再按旧模板克隆链理解）**：
检索 person（名字表）→ 三步向导（嵌入主窗口右侧）→ **一个内存 `Draft`**（数据/建模/卡面共享，
每字段带来源 person_card/default/user）→ 「确认出卡」→ `lab.commit.run` 统一事务
（T1 校验 → T2 dry-run 同参 → T3 `cache\staging` 预置卡面 → T4 `add --scratch` → T5 发布 `~mods` →
T6 `verify_components`；T5/T6 失败会删本次卡面 + `remove` 撤销本次卡）。
头模只记录选择、**不注入**；卡框 f04/m06 仍走 pack4；离线 CPK compact 不做。

**批量造卡入口**：`工坊CLI.cmd roster --plan <名单.json>`；名单可只写名字，工具自动补 person、普卡数据、
`_l/_` 图片、preset 卡面与 agent（2026-12-14，详见 `ef27-card-lab`）。

**GUI 现状**：一键配置 `f01/f04/m06/m01 + f02` 已接入 preset；b02 仍无输入口；本地 USM 不能导入，
动效只能 conv 映射已有影片（详见 `ef27-card-face` §11）。

**安全基线**：写 cpk/存档前退游戏+网关；`game\*`/`data\` 根在沙箱下需提权写；
恢复点 `20261213-160821`（推荐）与 `20261211-121959`（原始基线）受 pins + 内置双重保护；
`20261213-165822`（用户生成 Frenkie 前）**已加 pin**；`20261213-160831` **已误删、不存在**；
轮转/rollback 未改（rollback 不含 `~mods`）。
当前现场：cpk `aa16e597…`、3 个组件（Frenkie/Yamal/Messi）、verify 全过；
**批次 1 完成；批次 2 部分实现、未完整验收，不得标记完成**。

> **P0 冻结警告（2026-12-13 18:48）**：`EF27_CARD_LAB_SIMULATION=1` 会让 `game_running()` 返回 False，
> 这是安全校验旁路；未加路径边界前禁止在 live 环境使用。changed-only/`Draft.original` 真实 GUI 保存、
> 组件 edit+apply 重放均未验证。接手先读 `work\项目依赖关系.md` 与 `work\V3迁移_阶段记录.md`。

工具之间**零依赖**；结构总览见 `work\项目依赖关系.md`。

## 1. 成本纪律（用户 2026-11-26：省钱第一）

1. **一任务一会话**，结论先落盘到 skill/HISTORY，再开新会话。
2. **不擅自读图、不贴图**：`read_image`/截图/看预览 PNG 每次先问；回复只给路径。
3. 读文件精准化：先 `grep` 定位，`read` 带 offset/limit。
4. 命令输出先筛（`Select-Object -First/Last`），长输出落文件只给路径。
5. 文档一次写对，别每轮补一段。
6. 会话花费自查：`node work\ef27-add-card\session_usage.mjs`。

## 2. 审批纪律（开始前先问，不要先做后报）

以下操作开始前必须先得到用户明确同意；先说清「要做什么、影响范围、预计耗时、怎么回滚」，等同意再动手：

1. **长操作**：单次预计 >30 秒，或同一任务累计 >2 分钟。
2. **大规模改动**：批量写入/删除或全表更新、覆盖存档/备份、修改发行文件、批量改脚本/skill。
3. **打包发行包**：每次都问，不存在"上次同意过"的常设授权（重打前按需先问当前版本号）。
4. **读图/贴图**：`read_image`、截图、看预览 PNG、把图贴进回复，每次都问，无默认授权。
5. **不确定的数据格式、槽位/规则、影响范围或方案取舍**：马上向用户提问，不猜测、不硬做，也不先斩后奏。

**有任何意料外的情况马上停止，申请问我**（用户 2026-12-15）：遇到报错、权限拒绝、文件/数据与预期不符、目标路径不存在、验证失败等，立即停下说明情况，不要自行绕行、猜测继续或扩大改动。用户拒绝 = 停止该方向，不许换个方式绕过，也不许把未同意的事混在"顺手"里做。

不需要逐次确认：读**文本**文件、单文件小改、<30 秒且无副作用的语法检查/小样本冒烟（**图片除外**）。

> **会话级例外（2026-12-13 用户设定）**：该会话是 `danger-full-access` + 审批关闭（DSH 不再弹确认框）。
> 这只改变"能不能问"，**不改变上面这些纪律**：大改动仍然要先在对话里说一声、改前先备份、改完跑 `verify`。

## 3. 工作区卫生

- 根层只放代码/文档/启动器；资源、截图、缓存、备份、导出进 `_data\`。
- 独立工具自己找游戏根：环境变量 → `root-path.txt` → 上溯 6 层 → 弹窗选；`root-path.txt` 是机器本地状态，不进发行包。
- 生成会被双击的 `.cmd`/`.exe` 后写 `ZoneId=0`（至少让弹窗带「总是询问」）；要完全不弹只能管理员配 `LowRiskFileTypes` 或放 D:/C:。
- **写 `game\` 被拒但 `work\`/`_data\` 正常**（`PermissionError`/「拒绝访问」）：先分清两种原因——
  1) **完整性标签**缺失：`icacls <目录>` 里少了 `Mandatory Label\Low Mandatory Level`。
     修法（需完全权限跑一次）：`icacls "<目录>" /setintegritylevel (OI)(CI)Low`；改回 `Medium`。
     2026-12-11 在 `~mods\CardFace` 上踩过，连同 DACL 一起看。
  2) **当前 agent 沙箱的写白名单**（2026-12-13 实测本机）：python 子进程写 `game\`、`game\cpk`、
     `game\PesConsole`、`game\ProgramData`、`data\`（根）全部 `Errno 13`，而 `work\`、`_data\`、
     `data\gateway` 正常 —— 这时改 DACL 没用，**必须提权重跑那条命令**（`sandbox_permissions` +
     一句说明）。判据：同一脚本换目录就成功 = 沙箱白名单；全盘都拒 = 标签/DACL。
- 2026-12-14 本机 V3 工作区权限：`pwsh` 一启动就报 `windows-acl workspace grant failed ... Win32 5`，是 `Efb27Offine` 根目录的 Windows 文件权限（缺 WRITE_OWNER）问题；用 `diagnose-windows-sandbox-acl` 修 root 后 pwsh 可跑。报告/回滚脚本在 `Efb27Offine\_data\acl-recovery-20261214\`（回滚会撤销给当前用户加的完全控制）。
- 别用 PowerShell 拼含反引号的文本（`` `e `` → ESC 已踩过）；改 md/代码用 `edit` 或 Python UTF-8 读写。
- 沙箱下 pwsh **抓不到子进程的管道输出**（`\\.\pipe\... 拒绝访问`）：让 python 用
  `Start-Process -RedirectStandardOutput <文件>` 落盘再读，别用 `|` 管道。

### 3.1 环境与路径规范（2026-12-15 用户定）

- **只用 V3 工作区**；不访问、不复制 V2.1 旧环境（确需访问先申请，见顶部环境纪律与红线 6）。
- **不硬编码绝对路径**：脚本用 `Path(__file__).resolve().parents[N]` 推导根（本项目脚本 `parents[3]` = 游戏根，按脚本层级核对）；可覆盖项走环境变量（如 `EF27_GAME_ROOT`）；用户路径按 `root-path.txt` 规则。
- **缺依赖直接报错，不回退**：目录、备份、key 手册缺失时用 `SystemExit` 明确说明，不静默去旧环境或写死路径里找；AES key 读取顺序 = 环境变量 → 当前 `.dsh\skills\ef27-growth-modding\SKILL.md`（发行包按用户确认内置）。
- **实验/探针脚本同样遵守**（`ef27-lab` 不例外）。
- **改后验证与发行**：先做无副作用的语法/key 解析验证；重打发行包按 §2 审批，打完跑 `pack_verify`，新哈希写进阶段记录。

## 4. 网关校验与 cpk 改包（2026-12-10 打通）

网关只比对 **live cpk 的 SHA256 与登记**，不是"cpk 不许改"：

1. 改 `game\cpk\dt870_console_win.cpk`；
2. 复制到 `game\ProgramData\KONAMI\eFootball\ST\Download\dt870_console_win.cpk`；
3. 复制到 `data\studio\pc-native\releases\<当前 release>\dt870_console_win.cpk`；
4. 改 `data\gateway\pc-installed.json` 的 `live_cpk_sha256`；
5. 改 release `manifest.json` 的 `live_source_sha256` / `live_cpk_sha256` / `live_cpk_bytes`。

现成工具：`work\ef27-base\libs\live_publish.py`（三份同步 + 两处登记）。**改包前必须完全退出游戏与网关，先备份。**

**动效/设计层的名字换算表也在 cpk 里**：`common/etc/playercard/filenameConvTable.csv`（9,900 行）。
自编 agent（4001 段）的卡要出 USM，必须往这张表加 `<设计>_<agent>_f02` / `_f02_v` 两行（值指向已有影片哈希）；
只把影片塞进 `~mods` 不生效。A/B 已实机验证，细节见 `ef27-card-face` §6。

**卡面“类型文字”来自 VD**：`common/etc/pesdb/PlayerVariationDetail.bin` 是 **168 B/条 = 3×56** 的记录表，
只有第 1 格（`+0` 卡号、`+12..56` 44 B 设计名）被游戏当记录读；按 56 B 追加会落进第 2/3 格 → 名字写了也不显示
（2026-12-13 实机验收：改回 168 B 整条后正常）。细节与 `verify` 的 `vd_check` 见 `ef27-card-lab`。

**卡面框 = 两颗按 agent 命名的资源**（2026-12-13 实机）：`Variation2022/<设计>_<agent>_f04`（240×340 大图框）
+ `_m06`（180×120 横版框），复制自设计级材质；**f04 要选中心透明率 100% 的“纯环”版**，否则会叠出花纹。
游戏不借设计级、也不是 UI 画的。详见 `ef27-card-face` §5。

**可写字段有门禁**（2026-12-13）：`gk_flag`/`rarity`/`unk368`/`unk446` 禁写；`form`/`injury` 只 0..2、
`theme` 0..33、`celebration` 0..342 等按官方实测域卡口（`fields.check_write`）。

**3D 外观 = 一张表 + 一份资源**（2026-12-12 打通）：`common/etc/appearance/PlayerAppearance.bin` 是
64 B/条、与 `Player.bin` 逐条并行的外观表（`+0`=卡号低 32 位，`+4`=`设计<<8 | agent>>4`），建卡/删卡必须同步
插删，否则全部错位；脸资源是 `RealFace/SK_<person><ep00|ep01>v<agent>_Face.uasset`（0500→ep00、0501→ep01），
官方在 `pc3600_console_win.utoc`、工坊在 `~mods\PCWorkshop_Models_P.utoc`。两件都做到，自制新卡就能出真脸；
细节与打包注意事项见 `ef27-card-lab` 的「3D 头模 / 卡面」一节。

**仍然是死路（别再试）**：往 `Download` 加新 `pc9xxx` 包；给 `~mods` 放 `.cpk`；往 `game\cpk` 加新编号 cpk；
自己起假网关（客户端 gate 请求是 AES 定长密文，`pc_growth_gateway.pyd` 是壳）；改 `runtime\` 里的签名/哈希清单。

## 5. 红线

1. AES 密钥只本地用，不外传、不复制到其它文件（见文末）。
2. `python\` 下不产生 `__pycache__`：`& .\python\python.exe -B` + `$env:PYTHONDONTWRITEBYTECODE='1'`。
3. 不批量删 `python\`、`runtime\`、`studio\`（`release-startup.txt` 有哈希校验）；`release-*`/`*.sig` 不动。
4. 改 `data\`、`game\cpk` 前退游戏+网关，先备份；本机沙箱下 `game\*` 与 `data\` 根默认**不可写**
   （`work\`、`_data\`、`data\gateway` 可写），写 cpk 要提权重跑，见 §3。
5. 没有明确允许不读图、不贴图（`![](...)`/裁剪/拼图都算）。
6. 默认只用 V3 环境，不访问 V2.1 旧环境 `E:\PlayniteLibrary\common\ef27offline`；特别需要时先向用户申请。

## 6. 目录速查（只列常用的）

| 路径 | 内容 |
|---|---|
| `game\cpk\` / `game\ProgramData\...\Download\` | Konami CPK / 更新包（Download 目录被网关校验，别加包） |
| `game\PesConsole\Content\Paks\~mods\` | UE mod 包（启动不校验；递归扫描子目录） |
| `data\gateway\my-team.sqlite3` | 存档（`managed_cards` / `gameplayers` / `warehouse`…） |
| `work\ef27-base\` | 渲染 / 打包 / 影片 / libs / bin（工具依赖的唯一层） |
| `_dist\` | 发行包产物 + `_tools\pack_verify.py` |
| `runtime\root\outputs\reference\` | 名字表、verified-card-update 等作者参考数据 |
| `Trians\eFootball-PC大小头像生成工具\` | 作者头像工具（路线 B 参考实现） |

## 7. 子 skill 导航

| 想做什么 | 读这篇 |
|---|---|
| 加卡 / 修「升不了级」/ 发行包 | `ef27-add-card`（含发行流程） |
| 造一张游戏里没有的新卡（命令行） | `ef27-card-lab`（CLI 已并入工坊：`work\ef27-player-workshop\工坊CLI.cmd`，见该目录 README） |
| 自制卡 GUI（新建/加卡面/改数据/预览） | `work\ef27-player-workshop\README.md` |
| 卡面（换层/预览/动效/自制卡/工具链） | `ef27-card-face` |
| 官方卡换头像（两条路线） | `ef27-official-card-route` |
| 卡池入池 / 建池 | `ef27-card-pool` |
| 教练联动 / 增能（操作 + 编码） | `ef27-coach-link-editing` |
| 容器格式 / IOStore / 只读导出 | `ef27-container-format` |
| **接手/交接（必读）** | `work\项目依赖关系.md` + `work\V3迁移_阶段记录.md` |

## 8. AES 密钥（唯一来源）

```
0x4552D45005DFE94964893F4925EC747D3D591401E060ED8B3D58BE5721C81295
```

用途：解密原生 UE 容器块（`retoc --aes-key`）、cue4parse `-k`。

## 9. 历史

本文件重构前的内容（2026-11/12 的状态流水、旧目录表、Windows 区域实验、旧死路记录）已全文归档到同目录 `HISTORY.md`。
