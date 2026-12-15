# 球员工坊（ef27 自制球员卡：GUI + CLI）

> **交接/接手请看**：`docs\PROJECT_HANDOFF.md`（项目根）。这里只写工具用法与流程。

自制球员卡的桌面工具：造卡（草稿 → 确认出卡）、改数据、换卡面、备份回滚。
同一套后端两种入口——**GUI**（`打开球员工坊.cmd`）和**命令行**（`工坊CLI.cmd`，原 `work\ef27-card-lab\`，
2026-12-12 并入本项目）。界面是自家外壳，卡面编辑页仍用「卡面重绘」那套移植过来的代码（已改名成本项目的模块）。

**2026-12-13 起**：单窗口；「新建球员…」打开右侧三步向导；草稿数据/建模/卡面共享同一份内存 Draft；
「确认出卡」走 `lab.commit` 统一事务（唯一写盘入口）；备份增加体检/保留/删除保护。

> **2026-12-13 18:48 冻结状态**：批次 1 已完成；批次 2 **只完成部分生产代码和隔离模拟，尚未完整验收**。
> `Draft.original` / changed-only `edit_payload` / 组件 edit+apply 重放仍未验证；批次 2 **不得标记完成**。
> 模拟环境绕过 `game_running()` 是 P0 安全隐患。接手先读
> [`docs\PROJECT_HANDOFF.md`](../../docs/PROJECT_HANDOFF.md) §14 和
> [`docs\SECOND_ROUND_TODO.md`](../../docs/SECOND_ROUND_TODO.md)。

## 启动

| 入口 | 命令 | 说明 |
|---|---|---|
| GUI | 双击 `打开球员工坊.cmd` | 入口 `app\main.py`，用游戏自带 `python\pythonw.exe`，不弹控制台 |
| CLI | `工坊CLI.cmd <子命令>` | 入口 `app\lab\cli.py`，用 `python\python.exe`（`-B`）；加 `--help` 看全部子命令 |

写入类操作（出卡 / 改数据 / 删卡 / 回滚 / 重打包）都要**完全退出游戏与网关**。

## 目录

```
work\ef27-player-workshop\
├─ 打开球员工坊.cmd        GUI 启动器
├─ 工坊CLI.cmd             命令行启动器（原 cardlab.cmd）
├─ README.md               本文（GUI + CLI 说明）
├─ 技术路线.md             完整链路：卡号结构 / 三层数据 / 出卡+上脸+卡面 / 坑
├─ Player.bin字段.md       摘要（完整解析规则在 skill ef27-card-lab）
├─ 参数映射与OVR.md        属性下标表 / OVR 预演公式（原 card-lab 的同名文档）
├─ app\
│   ├─ main.py             入口：顶栏 + 左栏三块 + 右侧两页
│   ├─ ui\                 界面
│   │   app.py              App 组合 + main()
│   │   layout.py           主界面控件（左栏 / 右栏预览槽位 / 动效块）
│   │   panels.py           选卡、搜索/筛选、状态栏
│   │   slots.py            槽位选图、日期角标、布局复位
│   │   drag.py             大图/小图/横版拖动缩放
│   │   preview.py          预览调度、动效播放
│   │   build.py            出包 / 安装 / 还原
│   │   movie.py            动效影片（整期共享）
│   ├─ core\                核心
│   │   common.py           路径 / 颜色 / 卡种短名 / 线程池 / ui-config
│   │   cards.py            卡表（存档读取 + 缓存）
│   │   shop.py             工坊原画 → 层、自制卡预览/出包
│   │   pack.py             容器打包（5 层 → 10 资源）
│   │   updates.py          更新包扫描（~mods 压不过 Download）
│   ├─ lab\                 造卡后端（GUI 通过它干活，也可直接命令行驱动）
│   │   store.py            cpk/存档读写、备份/回滚/轮转、批量、OVR 预演
│   │   fields.py           Player.bin 400 B 字段表（含位置码表 / 107 外观字段入口）
│   │   appearance.py       PlayerAppearance.bin 64 B 的 107 字段读写 + 默认外观档
│   │   template.py         自带模板包（freeze / load / alloc）
│   │   faces.py            头模 / 外观只读索引（faces 命令：RealFace + HairStrands + 64 B 外观块去重）
│   │   config.py           文档配置项（person 号段，读 app\data\lab\config.json）
│   │   cli.py              命令行（add/update/remove/batch/backups/rollback/pack4…）
│   └─ data\                持久数据
│       components\         自制卡组件（card-<卡号>.json，卡表就是它）
│       templates\          自带模板包（record/appearance/vd/save）
│       appearance-default.json  零基线默认外观（64 B hex）
│       resource-paths.json  选图对话框的默认目录（槽位 -> app\data\resources\...）
│       ui-config.json      界面开关
│       lab\state.json      上次重放哈希等
│       lab\config.json     文档配置项（person 号段；config --init 生成）
└─ cache\                   临时与缓存（删了会自动重建）
    logs\                   运行日志（含 workshop-add.log 每次出卡的完整输出）
    cards.json              卡表缓存
    face-index.json         头模索引缓存（faces 命令用，两份容器变了自动重建）
    backups\                每次写操作前的 cpk+存档备份（轮转：基线 1 份 + 最新 2 份）
    cards\                  出包失败时的暂存
```

## 依赖

只引用 `work\ef27-base\`（`cardrender` 渲染库、`modpack` 打包库、`libs` 的
`native_cpk` / `live_publish` / `savekit` / `facepack`）。**不引用** `work\ef27-card-redraw\`、
`work\ef27-card-lab\`（后者已整体并入本项目的 `app\lab\`，目录已不存在）。
`core\shop.py` 里还留了一条工坊原画快照的**缓存兜底路径**（指向卡面重绘项目的 `_data\pc1000`，
约 557 MB）：要么把它拷到 `cache\pc1000`，要么删掉那条兜底。

## 流程（GUI）

**新建球员向导（2026-12-13 起，主入口；嵌入主窗口右侧）**：左栏块 1 的「新建球员…」或草稿区
「身份设置」把**右侧内容区**切到向导页（`app\ui\newplayer.py` 的 `WizardPage`，不是独立窗口；
右侧在「向导页」和「草稿编辑页 数据/建模/卡面」之间切换，见 `show_wizard()/show_edit()`）。三步：

1. **检索**：输入名字 / 14 位卡号 / person 号 → `store.find_people` / `store.person_cards`
   （不重复实现检索）。结果表 `Person · 名字 · 卡数 · 设计`；选中即按来源规则预填，
   命中显示「已存在 Person」，未命中显示「没有这个 Person」并允许继续新建。
2. **身份策略**：`复用已有 Person`（仅命中可选）/ `新建 Person`（配置号段内首个空号）；
   agent 自动/手动、设计、设计名（VD 类型文字）。这些就是草稿字段（agent/style/design_name），
   与数据页、卡面共用同一份，切换策略**只改身份决策、不动数据/技能/外观/建模**。
   分配预览**不占号、不登记**，正式生成时（第 7 步）再校验冲突。
3. **汇总确认**：球员 / 检索结果 / 最终策略 / 最终 Person / 预计卡号 / 三个来源卡 / 用户修改数 /
   建模摘要；底部「完成配置」只把设置留在内存草稿，**不写盘**。

向导不持有独立副本：切走/切回不销毁草稿，重开恢复上次检索与策略；点「完成配置」右侧自动切回
草稿编辑页（数据页），不写盘。

**左栏块 2 = 目标预览（2026-12-13 起）**：只看 `draft.search`，**不看**复用/新建决策——
命中且该 Person 有默认原画 → 显示原画 + `Person 号` + 名字；未命中 → 统一「新建 Person」占位图；
命中但无图 → 独立状态「Person 已存在，但暂无默认图片」。切 reuse/new 不重画；换检索对象/重开向导/
完成配置/丢弃草稿都会同步；选真卡时自动切回「编辑真卡」并展开下面的**卡面横版**（可折叠，
和目标是两个不同区域，不再共用一个槽）。

**旧流程（已被向导取代，仅作说明）**
1. 左栏块 1：**设计**（cpk 里的全部设计，下拉可选）→ agent（留空=自动，`store.free_agents` 判空）；**person**（可手填数字）；**名字**（ASCII）；**头像**（选图，当立绘 `_l`）；只读行拼出**模拟卡号**；
2. 草稿区出现「模拟卡号 / 名字 / 设计 / agent / person」，右侧「数据」「建模」页改配置（草稿只暂存内存）；
3. 「确认出卡」目前**暂未接写盘**（第 7 步统一接 `lab.commit`）；
4. 想放弃点「丢弃」，内存清空，不留任何文件。

**草稿数据页（2026-12-13 起）**：选中草稿后，数据页在「26 项属性」下面多一块「草稿字段」——
**39 项记录字段**（身体 / 位置 / 状态 / 风格 / 合同·身份 / 特殊，后两组默认折叠）、**13 项适性**、
**球员技巧**（可搜索勾选）、**Com Skill**；每项带来源徽标（人物卡 / 默认档 / 已改），改动**实时写进内存草稿**。
数据来自 `prefill.from_card`：同 Person、同设计、存档里有卡 → OVR 最高（并列取卡号小）那张；没有就回退默认档
（不跨设计借）。设计下拉改成 cpk 里实际存在的全部设计（0000/0100/0300/0301/0302/0303/0400/0500/0501/0600/0601/0700）。
**建模页（2026-12-13 起，右页第三个页签「建模」）**：
- **头模**：`faces.detail(person)` 枚举（组 / 源 agent / 官方或工坊 / 发丝 / 已打容器），选中写进 `draft.face`；
  目标资源名/容器名用**本卡 agent**，源 agent 只作记录（`face.source_agent`）。**注入未实现**，界面明说
  「只记在草稿里、不写 cpk」，不会伪装生效；「自定义头模」是占位。
- **外观**：三种来源（人物卡外观 / 默认外观档 / 自定义保留当前值）；切人物卡外观或默认档=**整组 107 字段覆盖**，
  覆盖前弹确认，来源标记整组改；自定义不覆盖。
- **建模参数**：颈长/颈围/肩高/肩宽/胸围/腰围/手臂/臂长/大腿/小腿/腿长 —— 就是 `appearance.fields` 的
  body 前 11 项（`MODEL_KEYS`），**唯一数据源、不另存 model**；数据页/外观编辑器里不重复出现。

**生成（第 7 步起，`lab.commit` 是唯一写盘入口）**：
`lab.commit.run(draft)` 顺序执行 **T1 校验 → T2 dry-run（同参）→ T3 卡面预置到 `cache\staging` →
T4 `add --scratch` 正式写 → T5 发布 `~mods\CardFace`（同名先备份）→ T6 `verify_components`**；
失败按阶段补偿：T3 删 staging、T4 由 CLI 回滚、**T5/T6 会删本次已发布的卡面 + `remove` 撤销本次生成的卡**
（`store.remove_many` 不删 `~mods`，卡面必须事务自己处理）。GUI 只有草稿区「确认出卡」一个入口，
向导「完成配置」不写盘；成功后才清草稿、刷新卡表并选中新卡。

**备份管理（2026-12-13 起）**：`工坊CLI.cmd backup-audit [--full]` 只读体检（配对/内容/保留状态）；
`backup-pin <stamp> [--reason]` / `backup-unpin <stamp>` 长期保留标记；
`backup-delete <stamp> [--apply]` 删除（默认 dry-run，**删除前强制重新核验**，受保护与内置恢复点由业务层拒绝）。
GUI「备份/回滚…」新增「保留」列与「核验 / 长期保留 / 解除保留 / 删除」按钮。
自动轮转（基线 1 + 最新 2）与 `rollback` **未改**；保留标记存 `cache\backups\pins.json`（与备份目录同域）。

**P1-6 / P1-7（2026-12-13 修）**：外观借用块改为按 `Player.bin` 索引取（不再按 32 位 word0 猜，
agent 差 16 的倍数会撞）；`seed_save()` 借来的 payload 会把 `gameplayer_id.id` 改成目标卡号
（`serial` 归 0），来源卡 payload 不动。

**头模 / 外观参数**（person 行右侧「头模…」或顶栏「头模/外观…」）：只读面板——列出该 person 的
**所有头模**（组 / agent / 官方或工坊 / 有没有同名发丝 / 是否已打过容器）和**所有外观组合**
（指纹 / 张数 / 设计 / 代表卡号），选中外观可看 107 个字段并一键复制；不写 cpk / 存档 / `~mods`。
2026-12-13 起先只有参数，**3D 预览在待办**。命令行等价：`工坊CLI.cmd faces --person <号>`。

**改已有卡**：卡表选卡 → 数据页改 →「应用数据修改」（写 cpk 名字 + 存档 `parameters`）；OVR 由游戏重算，
界面上的「预演」只是 ±5 参考。

**卡面**：卡表选卡 →「卡面」页换层 / 拖缩 / 动效 →「出包到 ~mods」，重开游戏生效；
「卸卡面」删掉该卡的容器。

**备份 / 回滚**：顶栏「备份/回滚…」看每次写操作的 cpk+存档配对备份，可一键回滚（回滚前会自动再备份当前状态）；
「整理」按「基线 1 份 + 最新 2 份」轮转。删卡也会打配对备份。

**批量删卡**：顶栏「批量删卡…」勾选 → 卸卡面 / 删卡。

## 命令行（原 cardlab）

```
工坊CLI.cmd find "DAVID VILLA"                 # 按名字找人：person / 卡数 / 有哪些设计
工坊CLI.cmd person 7444                        # 这个人的全部卡（设计、agent、OVR、在不在存档）
工坊CLI.cmd faces --person 7511                # 头模 + 外观组合（只读；--fields N 看 107 字段）
工坊CLI.cmd config                             # 看文档配置项（person 号段等）
工坊CLI.cmd add --player "DAVID VILLA" --style 80 [--agent 4001] [--dry-run]
                                               # 按球员出卡：模板自动挑该人同设计的卡
工坊CLI.cmd add --name "MY PLAYER" --template 卡号 [--dry-run]   # 旧路径：手动指定模板
工坊CLI.cmd add --player X --style 80 --set height=180 --set age=25 --set ability.speed=90 --set com.trickster
                                               # 已解字段自写；未解位（368..371 / 446..447）写 0 即可（A/B 无可见影响）
                                               # 可用：height weight nation age foot wf_usage wf_acc form injury
                                               #      position club style_in style_out celebration rarity
                                               #      apt.CF=2  ability.speed=90  skill.HEADER  com.trickster
                                               #      model=6,9,2,9,9,7,10,5,9,10,3
工坊CLI.cmd add --template 卡号 --style 80 --agent 4023 --name "X" --clear both --set skill.HEADER
                                               # 清空模板继承的 技能/Com Skill 后再加，可精确增删
                                               # --unset skill.X / com.X 单项清；--clear skills|com|both 全清
工坊CLI.cmd add --player X --style 80 --dry-run   # 只看会生成什么卡号，不写盘
工坊CLI.cmd list                               # 组件清单（cpk / 定义 / 实例 三态）
工坊CLI.cmd adopt 89055610056649               # 把已有的自制卡登记成组件（迁移用）
工坊CLI.cmd update 89055610056649 --name "NEW" --attr speed=95   # 改名字 / 属性（写 cpk + 存档）
工坊CLI.cmd update <卡号> --set nation=236 --set apt.CF=2 --set skill.HEADER --set app.hair_color_r=200
                                                  # 改任意已解字段（和 add 同一套 --set 语法，记录+存档同改）
工坊CLI.cmd show 89055610056649 [--json] / templates [--json] / --version
工坊CLI.cmd remove 89055610056649              # 从 cpk + 存档删掉（--keep-save 只删 cpk）
工坊CLI.cmd apply                              # 作者更新后重放全部组件
工坊CLI.cmd status / verify                    # 三份副本+登记 / 逐卡自检
工坊CLI.cmd backups / rollback [--stamp S] / backup-prune        # 配对备份 / 回滚 / 轮转
工坊CLI.cmd batch --card ID --attr speed=90 / remove-many ID ... # 批量改 / 批量删
工坊CLI.cmd pack4 --card 8905004001XXXX --design 0501 [--f04 copy|--f04-file X]  # 官方四槽打包
工坊CLI.cmd ovr --position CF --attr speed=95  # OVR 预演（±5）
工坊CLI.cmd agents                             # agent 占用/空闲（4000..4095）；分配新号前必看
工坊CLI.cmd conv list --design 0500 [--agent 4078]   # 动效换算表（只读）
工坊CLI.cmd conv set 0500_4005_f02 c789e82971c2 [--dry-run]   # 加/改一行（备份+发布）
工坊CLI.cmd conv del 0500_4005_f02             # 删一行
工坊CLI.cmd add --scratch ... --conv-from 89055610058935      # 出卡时同一次重打包补 _f02/_f02_v
```

### 自带模板（不找 person、不找卡，直接写填）

先把自己满意的一张卡冻结成模板，之后出卡只给名字/字段：

```
工坊CLI.cmd template freeze --from <卡号>              # 默认名 default；--force 覆盖
工坊CLI.cmd template freeze --from <卡号> --person 100000001   # 固定 person：同一自创球员的多个版本
工坊CLI.cmd template list / template show
工坊CLI.cmd add --name "ZHANG SAN" --set height=180 --set ability.speed=90
```

- 模板包在 `app\data\templates\<名>\`：`record.bin`(400 B) / `appearance.bin`(64 B) /
  `vd.bin`(**56 B，只是记录的第 1 格**，套进 168 B 记录时另两格沿用模板/置 0) /
  `save.json`（managed_cards payload + card_type/subtype + growth_members 行）/ `template.json`（策略）。
- 出卡时**不读 cpk 找模板卡、不读存档找 payload**：直接按模板字节插三张表，卡号按策略算
  （默认 person 从 45001 起每卡一个新号，agent 固定取来源卡的号）。
- 组件里记 `template_ref`；`apply` 重放时用模板包，**来源卡不在了也能重放**；模板包丢了会明确报错
  （重新 `template freeze`）。`--template-name` 可切换别的模板。
- 想改「每卡新 person / 固定 person + agent 序列」：freeze 时给 `--person-start` / `--person` / `--agent-start`。
- 3D 脸仍按 `SK_<person><ep00|ep01>v<agent>_Face` 找：新号没有资源就回退默认脸，要真脸用
  `facemodel.py` 借同人/别人的脸改名。

### 零基线出卡（不借任何来源卡，2026-12-13）

```
工坊CLI.cmd add --scratch --name "ZHANG SAN" --design 0501 --person 100000001 --agent 4021 `
  --set height=170 --set weight=67 --set position=RWF --set wf_acc=3 `
  --set ability.speed=92 --set skill.HEADER --set com.trickster --set model=6,9,2,9,9,7,10,5,9,10,3 `
  --design-name "UEFA Champions League 2008-09" --set app.hairstyle_overall=1 --set app.hair_color_r=20
```

- 三张表零基线：record = 卡号 + 5 个名字段 + `--set` 全部已解字段（零基线默认 `strength_a=8`、
  `strength_b=12`、`unk446=1`）；外观表 = 默认外观档 + `model` 11 nibble + `--set app.<字段>`；
  VD = 卡号 + `--design-name`（`+12..56`，44 B）。
- 存档 payload 按 24 键 schema 合成（`type=NORMAL`、`play_style=[0,0]`、`rarity=4`、`level_limit=36`、
  `card_type` 按设计段推；`subtype` 用 `--subtype` 指定）。
- 可选借来源：`--appearance-from <卡号>`（配 `--appearance-bytes 14..38` 只留一段）、`--save-from <卡号>`。
- `--pos` 可写名字（GK/CB/LB/RB/DMF/CMF/LM/RM/AMF/LWF/RWF/SS/CF），`--design 0501` 等价 `--style 81`。

**2026-12-13 实机结论**：

| 层 | 结果 |
|---|---|
| 记录（身高/体重/年龄/位置/能力/技能/AI 风格） | ✅ 正常显示 |
| 外观 107 字段 | ✅ 可写且生效（改发型/发色肉眼可见） |
| **卡框** | ⚠️ 只在**借真实卡存档**（`--save-from`）时出现；合成 payload 无框（`card_type/subtype` 两列不够） |
| **类型（VD 设计名）** | ✅ 2026-12-13 修好：VD 是 **168 B/条 = 3×56** 的记录表，之前按 56 B 追加会落进第 2/3 格、游戏读不到；改回 168 B 整条后 `TESTDESIGN` 实机显示正常 |

**按球员出卡的规则**（2026-12-12）：person 必须已存在，否则拒绝（换头模/身体数据未支持）。
模板在后台自动挑「该 person 在同设计下、存档里有的卡」，OVR 高优先——界面上不用选模板，
但它决定了 cpk 记录里的身体数据和 VD 槽的设计名，所以**设计必须和模板一致**（跨设计克隆未支持）。
`--template` 只留给旧路径和排障用。

`add` 的选项：`--short`（短名，默认名字大写）、`--template <卡号>`（克隆来源，默认 Kane `89055610058935`）、
`--person <号>`（默认自动取下一个空闲）、`--no-save`（只进 cpk，不进球队）。

补卡面（`~mods` 资源，走通用层 `work\ef27-base\libs\facepack.py`）：

```
python -B work\ef27-base\libs\facepack.py --card 89055610056649 --from 89055610058935
```

**名字规则**：`Player.bin` 的名字是 **ASCII 定长**字段，中文写进去游戏显示不出来。中文球员请用拼音/英文
（如 `ZHANG SAN` / `ZHANGSAN`）。存档里另有 JSON 名字，但游戏读的是 cpk。

**它到底改了什么**

| 层 | 位置 | 改动 |
|---|---|---|
| cpk | `common/etc/pesdb/Player.bin` | 插一条 400 B 记录（克隆模板卡，改卡号 + 三个名字位段） |
| cpk | `common/etc/pesdb/PlayerVariationDetail.bin` | 追加一条 **168 B 记录**（3×56，按 168 对齐；只写第 1 格：卡号 + `+12..56` 44 B 设计名） |
| 发布 | `game\cpk` → `Download` + release | 三份同步 + `pc-installed.json` / `manifest.json` 两处哈希登记 |
| 存档 | `managed_cards` / `growth_members` / `gameplayers` | 卡定义、池成员、实例（实例与 serial 交给加卡器） |

备份在 `cache\backups\`（cpk 整份 + 存档配对，轮转：基线 1 份 + 最新 2 份）。

### 头模 / 外观组合：只读枚举（2026-12-13）

```
工坊CLI.cmd faces --person 7511             # 这个人有哪些头模、几套外观
工坊CLI.cmd faces --name "MESSI"            # 命中多个球员会列出 person 让你改 --person
工坊CLI.cmd faces --person 7511 --fields 1  # 第 1 种外观的 107 个字段
工坊CLI.cmd person 7511 --faces             # 卡表 + 头模/外观摘要
```

- **头模** = `RealFace/SK_<person><组>v<agent>_Face`，组由设计段推出（0500→ep00、0501→ep01、Legend→lg00）。
  官方包 `pc3600` 529 个、工坊包 `PCWorkshop_Models_P` 86 个，**同一个人可以有多份**（梅西 12 份：
  ep00 267/287/4091/4092、ep01 6/28/256/257/271/283/291、lg00 0）。`[发丝]` = 还有同名
  `HairStrands/SK_..._Face`，跨 person 借脸时要一起改名。
- **外观** = cpk 的 `PlayerAppearance.bin` 64 B 块（与 Player.bin 逐条并行）。同一个人的不同卡常常是
  不同一套（梅西 9 种），按 `+8..64` 去重列出；`代表` 就是可以借的卡号（`--appearance-from <代表卡>`）。
- 索引缓存在 `cache\face-index.json`（两份容器 size/mtime 变了自动重建，`--refresh` 强制重扫）；
  官方包用 `retoc` 列目录，约 1~2 s。**这三个命令不写 cpk / 存档 / ~mods**。

### 配置项（文档配置）

`app\data\lab\config.json`（不存在就按默认值跑；`工坊CLI.cmd config --init` 生成可编辑的一份）：

```json
{"format": "ef27-workshop-config-v1",
 "person_range": {"start": 45001, "end": 45100}}
```

| 项 | 含义 |
|---|---|
| `person_range` | **自造 person 的自动分配号段（含端点）**：`add --scratch` / 自带模板在没给 `--person` 时只在这个区间内自增；用完直接报错，**不会**自动扩到区间外（2026-12-13 用户定，防止自造 person 影响面扩大）。显式 `--person` 不受限，CLI 会给一行警告。 |

看当前生效值 `工坊CLI.cmd config`；改号段只改这个文件，下次运行即生效。

## 动效（USM）怎么走（2026-12-12 实机确认）

工坊卡（agent≥4000）的影片不在 pc7000，而在 `~mods\PCWorkshop_Movies_P.pak`，
挂载点 `../../../PesConsole/Content/Movies/PlayerCard/`，条目名是**哈希** `c<12位hex>_v.usm`。
游戏按 `<设计>_<agent>_f02` 去 cpk 里的 `common/etc/playercard/filenameConvTable.csv` 查哈希，再去找文件。

→ **自编 agent 要出动态，必须往这张表加两行**（`_f02` / `_f02_v`，值指向已有影片哈希）。
只把 USM 塞进 `~mods` 不生效。**2026-12-13 起这条已接进 CLI**：`conv set` 单改一行、`add --conv-from <源卡号>`
出卡时一并补（同一次重打包，组件里记 `conv`，`apply` 重放自动补回、`remove` 自动删）。

**卡框是两个资源，不是 conv 行**（2026-12-13 实机定稿）：

```
~mods\CardFace\<容器>\Variation2022\<设计>_<agent>_f04    240×340  大图框（复制 设计级 <设计>_<期次>_f04）
~mods\CardFace\<容器>\Variation2022\<设计>_<agent>_m06    180×120  横版框（复制 设计级 <设计>_m06）
```

游戏按**字面名**找这两个文件，缺一个就少一个框。**选纯环 f04**（中心 1/3 不透明率 = 0）：
`0500_0_f04` 中心 27.9% 是“半空纹”的来源，`0500_316_f04` 才是纯框。细节见 `ef27-card-face` §5。

## 3D 头模：一张外观表 + 一份脸资源（2026-12-12 实机打通）

自制新卡要出真脸，必须**同时**做两件事（卡面走另一条链，见上文）：

1. **外观表**：`cpk` 里的 `common/etc/appearance/PlayerAppearance.bin` 是 64 字节/条、和 `Player.bin`
   逐条并行的表（条数/顺序必须一致）。每条 `+0` = 卡号低 32 位，`+4` = `(设计<<8) | (agent>>4)`，
   后面是外观参数。**建卡时要在同一位置插一块，删卡同步删**；只插 Player.bin 不插这张表 = 默认脸。
2. **脸资源**：`RealFace/SK_<person><ep00|ep01>v<agent>_Face.uasset`（0500→ep00、0501→ep01）。
   官方脸在 `pc3600_console_win.utoc`，工坊脸在 `~mods\PCWorkshop_Models_P.utoc`；新卡号没有资源时，
   复制同人一份脸改名成目标名，用 `modpack` 打成 IoStore 包（容器名 `Xxx_P`，保留原包 imports）放进 `~mods`。

实测：XAVI F1（89034940482402，0500/4001/866）补外观块 + 改名 `SK_866ep00v4001_Face` 后，游戏内显示哈维。

**工具已接入**：`add` 自动插外观块、`remove/remove-many` 自动删块、`verify` 检查对齐；
历史错位用 `工坊CLI.cmd repair-appearance --dry-run` 看统计、去掉 dry-run 修复。
脸资源用 `python -B work\ef27-base\libs\facemodel.py --card <新卡号> [--from <同人卡号>]`：
自动选源（工坊包优先，其次官方 `pc3600`）、改名、打 `PCFace_<person>v<agent>_P` 进 `~mods`。

## 造一张完整自制卡：四步（2026-12-13 实战流程）

```powershell
# 0) 选号：agent 必须空闲（不撞官方/吹雪卡）
工坊CLI.cmd agents

# 1) 数据：cpk 四张表（Player / VD / 外观 / conv）+ 存档三行，一次重打包
工坊CLI.cmd add --scratch --name "LAMINE YAMAL" --design 0500 --agent 4026 --person 162114 `
  --design-name "FC Barcelona 08-09" --conv-from <任意工坊卡号> `
  --set height=170 --set position=RWF --set apt.CF=2 --set ability.dribbling=95 ...
#    --conv-from/--conv-hash 会自动补 _f02 / _f02_v，并在该设计有设计级 m06 时补 _m06

# 2) 卡面 5 层（_ / _b / _m / _l / f）→ ~mods\CardFace
python -B work\ef27-base\libs\facepack.py --card <新卡号> --frame <图目录>
#    或 --from <模板卡号> 整套搬

# 3) 卡框两个资源（缺一个就少一个框；f04 要选纯环）
#    Variation2022/<设计>_<agent>_f04  ← 设计级 <设计>_<期次>_f04（中心不透明率 0 的版本）
#    Variation2022/<设计>_<agent>_m06  ← 设计级 <设计>_m06

# 4) 3D 脸
python -B work\ef27-base\libs\facemodel.py --card <新卡号>

# 5) 自检
工坊CLI.cmd verify
```

顺序要点：**第 1 步必须游戏与网关都退出**（要写 cpk + 存档）；2/3/4 只写 `~mods`，但同样要退游戏才能覆盖旧容器。

## 边界

- 名字只能 ASCII（`Player.bin` 是 ASCII 定长；中文名游戏不读）。
- 存档是活数据：改 `gameplayers.json` 的属性和球衣号立即生效；`_overall` 只是缓存，OVR 由 `parameters` 重算。
- cpk 里的数值字段已解（见 skill 解析规则），`--set` 可写；但 **`gk_flag` / `rarity` / `unk368` / `unk446` 禁写**，
  且 `form`/`injury` 只用 0..2、`theme` 0..33、`celebration` 0..342 等实测域（越域会被 `check_write` 直接拒）。
- **零基线出卡**（`add --scratch`）已实机跑过：记录/外观/类型文字都正常；卡框与存档 payload 无关，
  只看 `~mods\CardFace` 里的 `f04`/`m06` 两个资源（见上）。
- 卡面容器在 `~mods\CardFace`，压不过 Download 里的更新包。
- **`reapply --rebuild` 是雷**（会把自制卡冲掉），普通 `apply` 安全。

## 待办

1. **卡面设计层（f04 / m06）做成 GUI 可选 + 预览**（2026-12-13 定）：CLI 只负责“给定文件正确写入”；
   GUI 给下拉框（只列**纯环** f04，标注尺寸 / 透明率）+ 实时预览，避免选中带中心花纹的版本
   （`0500_0_f04` 中心 27.9% 不透明 = 那层“半空纹”）。规则见 `ef27-card-face` §5。
2. **自制卡预览逻辑仍有问题**（从卡面重绘移植过来的），现象待补；排查入口：
   `core\shop.py` 的 `compare / land_preview / small_preview` 与 `main.py` 的 `_ART_ALIAS`。
3. **GUI 草稿流程还没接上已验证的路线**：块 1 现在是设计+agent+person+名字+头像，出卡仍走五层 + 模板原画；
   要补的是「5 层 + `f04`/`m06` 卡框 + conv 两行 + 影片 pak」这一整套（CLI 侧已全部打通：
   `add --conv-from/--conv-hash`、`pack4 --f04-file`、`facepack --frame`），GUI 只需组装参数。
4. 草稿目前只支持一张；多草稿未做。
5. 自绘半透明 `f04`、自绘 `f09` 实测不显示（原因待查）→ 目前用复制现成设计级材质的办法绕过。
6. **AI 比赛风格写两处都不显示**（记录位 + `ai_playing_styles` 都试过）—— 未解，可能还有第三个读取位置。
7. **跨 person 的 3D 脸**：`facemodel.py` 目前强制源 person 相同，需要加 `--face-from`。
8. **头模可视化预览**（2026-12-13 定，暂缓）：GUI 的「头模/外观…」和 CLI 的 `faces` 目前只给**参数**
   （组/agent/来源/发丝、外观指纹/张数/代表卡/107 字段）。要看到"长什么样"得解 uasset 网格 +
   SRO/BaseColor 贴图自己渲染（工具链里没有），或先做贴图缩略图（需批准读图）。
   真正的**注入**（`--face-from` / `--source-agent` → 组件 `face` 字段 → apply 重放 `~mods` 容器）仍未做。

## 已解决（2026-12-13，别再当待办）

- **类型（VD 设计名）不显示** → VD 是 168 B/条 = 3×56，只有第 1 格被当记录读；56 B 追加会错位。
  已改 `store._insert_vd/_drop_vd` 并按 168 对齐，`verify` 有 `vd_check`。
- **合成存档没有卡框** → 证伪：卡框来自 `f04`/`m06` 资源，与 payload 无关；
  payload 只影响类型文字 / 星级 / 技巧 / 增能这些列表。
- **状态波动 / 抗受伤 空白** → 是 `form`/`injury` 写成 3 越域，改成 0..2 即显示（已加写入门禁）。
- **增能 空白** → 用了「条件生效」型 id；换普通型（如 107）即显示。
