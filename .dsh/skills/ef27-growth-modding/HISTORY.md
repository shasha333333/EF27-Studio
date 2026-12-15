# ef27-growth-modding 历史记录

> 旧版 SKILL.md 与合并进来的内容都归档在这里；SKILL.md 只留当前规则。


---

## 归档：ef27-growth-modding 旧 SKILL.md（重构前全文）（2026-12-12 重构时从 SKILL.md 移入）

---
name: ef27-growth-modding
description: ef27offline 养成版总入口：工作区约定、成本纪律、边界和子技能导航。
whenToUse: 用户提到 ef27offline / 养成版 / 改包 / 发布文件验证失败 / python 目录 / ~mods / AES 密钥，或不知道该读哪个子手册时先读这里。
---

> 技能目录：[`../README.md`](../README.md)。遇到跨领域问题时按目录中的职责边界选择主文档。

# ef27 养成版改包总入口

工作目录 `E:\PlayniteLibrary\common\ef27offline`（发行版）。游戏用 **Konami 自定义容器头**，公开工具标准重打包会被拒。

## 成本纪律（务必遵守，2026-11-24 教训；2026-11-26 量化复查）

**用户 2026-11-26 明确：省钱是重中之重。** 实测一个会话（40 轮 / 704 步）花了：

| 项 | 量 |
|---|---|
| cacheRead（每步重算整段上下文） | **278M**，其中**后 1/3 的轮次占 57%** |
| 输出（模型写的字+推理） | 484k |
| 新增输入 | 322k |
| 末轮上下文 | ~725k token/步 |
| 工具调用 | edit×289, pwsh×263, read×98, write×81, read_image×31, grep×16 |

**贵的不是“算”，是“带着超长历史反复走步”。** 所以：

1. **一任务一会话，做完就收**：结论先落盘到 skill/更新说明，然后开新会话继续下一件事；不要一个会话拖几十轮。
   本项目已有 12 个 skill + 各工具 `HISTORY.md`，新会话读 skill 就能接上，不需要带历史。
2. **不擅自读图、也不擅自贴图**（2026-11-28 用户要求，硬规矩；2026-11-29 再强调）：`read_image`、截图、看预览 PNG
   **一律先问**，没有明确允许就不读，包括「只看一眼/只裁一小块」；**也不许把渲染出的 PNG 内嵌进回复**
   （`![](...)`／裁剪／放大／拼对照表都算），只给路径。`read_image` 一张 2700×1500 的图 = 上千 token，
   而且用户不希望模型自己看图下结论。需要看图时先说清：看哪张、要看什么、为什么非看不可。
3. **读文件精准化**：`read` 带 `offset/limit`，先用 `grep` 定位；**改完不要把整个文件读回**验证（用 `ast.parse`/小样本断言）。
4. **命令输出先筛**：`Select-Object -First/Last N`、只打结论行；完整输出写文件、正文只给路径。
5. **文档一次写对**：同一份 skill/说明别每轮补一段（会有 200+ 次 edit），先把要点想清楚再一次写入。
6. **长内容进文件、不进聊天**：正文只给结论 + 路径；不要在回复里复述已经写入文件的内容。
7. **验证批量化**：把多个检查写进一个脚本一次跑完，不要一步一验证、一步一截图。
8. **自查成本**（任何新会话都可跑）：
   ```
   node work\ef27-add-card\session_usage.mjs          # 最近一个会话
   node work\ef27-add-card\session_usage.mjs "" 10    # 只看最后 10 轮
   ```
   输出里「末步上下文」一直涨、后 1/3 的轮次占比过高 → 立刻收尾/开新会话。
9. 失败先**有界验证**（几十秒超时+看输出），不要盲跑长命令；同一命令不要连试多次。
10. 一轮只做一个目标，做完汇报；**不顺手扩范围**。
11. **发行打包只跑两条命令，只核 3 个数**（2026-11-29 用户反馈「每次打包花我 5 毛」后定）：
    ```
    python -B work\ef27-add-card\打包.py
    python -B _dist\_tools\pack_verify.py "<_dist\efb27养成版v<版本>--加卡器v<工具版本>.zip>"
    ```
    `pack_verify.py` 固定输出 8 行（大小 / SHA256 / 条目 / 顶层目录 / 根目录文件 / pyc / 运行时残留 / RESULT），
    **不要**再逐项 `Get-ChildItem` 列清单、不要重复读 skill 长段落、不要把条目列表贴进对话。
    **打包前必须问用户「当前养成版版本号」**（用户 2026-11-29 要求，每次都要问；它决定 zip 名
    `efb27养成版v<版本>--加卡器v<工具版本>.zip` 和「适配版本」那一行）；**v1.9.6 起 zip 根目录还要放用户的运行截图**。
    细节流程与产物核对见 `ef27-add-card-release`。

## 审批纪律（2026-11-25 用户要求）

以下操作**开始前必须先拿到用户明确同意**：先说清「要做什么、影响范围、预计耗时、怎么回滚」，等用户回复同意再动手；不要先做后报。

1. **单次操作预计 > 30 秒**：全量扫描/导出、重打包容器、大文件读写、启动游戏与网关、批量加卡。
2. **同一任务累计 > 2 分钟**：哪怕每步都很快，也要先报整体计划再累计执行。
3. **大规模改动**：批量写入或改写（>500 行/张卡、>20 个文件）、全表更新、批量删除、覆盖存档或备份、重打包、动发行文件（如整库导出、批量加/删卡、重建索引、批量改脚本或 skill）。
4. **影响面/耗时不明确的探索性操作**：先做 <30 秒的有界试跑，再按结果申请。
5. **打包发行包一律先问，而且每次都要问**（2026-11-27 用户要求，两次强调）：新建/覆盖 `_dist\` 下的版本目录、
   生成或覆盖 `.zip`，**每一次**都必须先**主动提醒用户**并报「打哪一版 / 从哪份副本 / 改了什么 / 输出到哪」等同意；
   **不存在"上次同意过"的常设授权**——同一版本改两笔就要问两次。也不许以「顺手重打一份」为理由自行打包。
   细则见 `ef27-add-card-release`。

6. **读图**：`read_image` / 截图 / 看预览 PNG **必须先拿到用户明确允许**（2026-11-28 用户要求）：
   先说要看哪张、看什么，等同意再读。**每次都要问，没有常设授权**，也不许用「只是想确认一下观感」当理由自行读图。
   **同一条也管「贴图」**（2026-11-29）：不许把渲染结果内嵌进回复，只给路径。

不需要逐次确认的：读**文本**文件、单文件编辑、<30 秒的语法检查/小样本冒烟测试（**图片不在内**：读图见上面第 6 条与「红线」第 6 条）。
用户拒绝 = 停止该方向、汇报现状，**不许换个姿势绕过**；也**不许把没同意的事混在"顺手"里做**。

## 工作区卫生（2026-11-29 用户要求，硬规矩）

**项目/工具目录的根层只放「代码 + 文档 + 启动器」。资源文件、截图、临时导出、缓存、备份、日志一律进一个总文件夹，不许再散落在项目根目录。**

- 反例（2026-11-29 已清掉）：`work\ef27-card-redraw\` 根部曾堆着 26 个 `export-*` 临时导出、11 张验收 PNG、
  `anim-cache\`（550 MB）、`backups\`（305 MB）、`_refactor-backup\`、`anim-test\`、`frames\`/`nations\` 等失效副本。
- 现在统一进 **`_data\`**（卡面重绘这套的标准布局，别的项目照抄这个思路、目录名可自定）：

  | 子目录 | 内容 |
  |---|---|
  | `_data\cache\{orig,anim,emblems}` | 运行缓存（`cardrender` 三个默认路径已指到这里） |
  | `_data\exports\` | cue4parse 临时导出 / 探测结果 |
  | `_data\shots\` | 预览与验收 PNG（**不要往根部丢图**） |
  | `_data\cards\` | 出包失败时的暂存（`_data\cards\<卡号>\`） |
  | `_data\backups\` | 存档备份 |
  | `_data\legacy\` | 失效副本（旧 `frames\`/`nations\`/旧 json） |
  | `_data\logs\` | `error.log` / `crash.log` |

- **写新脚本时**：产物路径走总文件夹（`redraw_common.DATA / CARDS_OUT / LOGS` 这类常量），别写 `HERE / 'xxx.png'`；
  一次性探测脚本也把输出指到 `_data\exports\` 或 `_data\shots\`。
- 报给用户的图**只给路径**（红线 6），路径也统一在 `_data\` 下，避免根目录被图淹。

## 工具目录定位规范（2026-12-11，照加卡器）

独立工具（加卡器 / 教练修改器 / 本地改动启动器）**不许把游戏根写死成 `..\..`**，
也**不许在项目根目录放 `.cmd`**（启动器只放各自 `work\<工具>\` 包里）。规则：

1. **启动器 `.cmd` 自己找根**：读 `root-path.txt`（上次选过的游戏根，里面 `python\pythonw.exe` 存在就用）
   → 从工具目录**往上最多 6 层**找 `python\pythonw.exe` → 都没有就 PowerShell `FolderBrowserDialog`
   弹窗让用户选游戏根（选对写回 `root-path.txt`）→ 再不行才报错提示放到 `work\` 下。
   写法照抄 `work\ef27-add-card\打开加卡器.cmd`：`setlocal enabledelayedexpansion` + `!VAR!`，
   **不要用括号块包 if/for/goto**（cmd 解析会岔）。
2. **Python 侧同一顺序**：环境变量（`EF27_<TOOL>_ROOT` / `EF27_GAME_ROOT`）→ `root-path.txt`
   → 往上 6 层找 `data\gateway\my-team.sqlite3`（以存档为判据）→ 弹窗 3 次 → 静默模式
   （`--selftest` / `--smoke`）兜底。解析出的根写进 `EF27_GAME_ROOT`，让被 vendor 的共享模块
   （`local_mods` / `live_publish` / `coach_link_edit`）共用，免得各算各的。
3. `root-path.txt` 是**机器本地状态**，不进发行包（`打包.py` 的 ignore 里必须包含它）。
4. **发行包只放面向用户的说明**（如 `使用说明.txt`：怎么装、怎么启动、每个页签怎么用、常见问题、
   卸载），**开发 README / 内部文档不进包**；打包脚本找不到说明文件就应当直接报错。
   说明只写**使用环境**（任意位置解压、首次选游戏根目录、覆盖安装、账号/存档注意事项），
   不要写开发环境的东西（`work\` 目录结构、`reapply.py` 命令、组件 json），
   也不要写本机经验（“移到 D 盘”“取消勾选总是询问”这类），换成通用的 Windows 说法
   （更多信息 → 仍要运行 / 右键属性解除锁定）。

参考实现：`work\ef27-coach-editor\app\coach_store.py` 的 `pick_root()`、
`work\ef27-add-card\addcard.py` 的 `_pick_root()`。

## Windows 拦截：区域（zone）判定（2026-12-10 实测）

双击本项目的 `.exe` / `.cmd` 被 Windows 拦时，先分清是**哪个闸门**：

| 弹窗 | 机制 | 触发条件 |
|---|---|---|
| 蓝色「Windows 已保护你的电脑 / 无法识别的应用」 | SmartScreen | `.exe` 未签名 + 无信誉 |
| 黄色「打开文件 - 安全警告 / 无法验证发布者」 | 附件管理器 | `.cmd` `.bat` `.exe` `.msi` `.vbs` `.ps1` 等「不安全类型」+ 被判定为**外来区域** |

**本机事实（E: 盘）**：`E:`（卷标「娱乐」、固定 NTFS；`HKLM\SYSTEM\CurrentControlSet\Services\disk\Enum` 只有两块
KIOXIA NVMe，**不是虚拟盘**）上的文件被当成 Internet 区域，**根因未完全定位**。文件本身**没有** `Zone.Identifier`
（`Get-Item -Stream *` 只有 `:$DATA`，上三级目录同样干净），但双击 `.cmd` 每次都弹，且弹窗**没有**
「打开此文件前总是询问」勾选框——区域不在文件上，系统无从记录「已允许」。

**实验记录（2026-12-10，注意第一条已被自己推翻）**：

- ~~`Shell.Application.CopyHere` 复制会带 `ZoneId=3`，说明来源卷带区域~~ ——**这条不成立**：C:→C: 的对照实验
  同样会被 `CopyHere` 加上 `[ZoneTransfer] ZoneId=3`，所以它是 CopyHere 自身的行为，**不能**用来判断来源区域；
- `Copy-Item`（CopyFile API）复制不产生 `Zone.Identifier`；
- **实测事实**仍然成立：从 E: 复制到 D: 的副本，双击时弹窗带「打开此文件前总是询问」，取消勾选后不再弹；
- 手工写 `Zone.Identifier`（`ZoneId=0 / 1 / 2` 全试过）**仍然会弹**，只是弹窗带上勾选框，`ZoneId=2`（受信任站点）也绕不过。

**已试过但无效的招（别再走）**：

- `HKCU\...\Policies\Associations\LowRiskFileTypes = ".cmd;.bat"`：值确认写入，E: 上照弹——附件管理器名单不是这条链的闸门；
- 最终用户改用 **D: 副本**（取消一次勾选）后不再弹；E: 原件不再追求静默。**未逐项区分**「重启资源管理器 / 设 1806」是否也起效。

**已实测的死循环（2026-12-10，别再试）**：给 E: 上的 `.cmd` 写 `ZoneId=0` → 弹窗带勾选框 → 取消勾选
「打开此文件前总是询问」并点「运行」→ Windows 把「已允许」落实为**删除该数据流**（复查：流真的没了）→
下次双击回落到卷级判定，照旧弹，而且**勾选框消失**（回到无流状态）。所以在 E: 上做文件级处理永远走不出这个环，
只有 LowRiskFileTypes（管理员 reg）或把入口放 D:/C: 才能真正静默。

**规矩**：

1. **生成会被双击的 `.cmd` / `.exe` 后，顺手写 `ZoneId=0`**，让弹窗至少带「打开此文件前总是询问」；不写则连勾选框都没有，每次必弹：

   ```powershell
   Set-Content -LiteralPath <文件> -Stream Zone.Identifier -Value "[ZoneTransfer]`r`nZoneId=0" -Encoding ASCII
   ```

2. 要**一次都不弹**只有两条路，都得用户自己动手：
   - 管理员执行 `reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Policies\Associations" /v LowRiskFileTypes /t REG_SZ /d ".cmd;.bat" /f`（撤销：同路径 `reg delete … /v LowRiskFileTypes /f`）；
   - 或把入口复制到 **D:/C:**（普通卷）双击——那里没有卷级判定。
3. **DSH 沙箱限制**：注册表写入整体被拒（连 `HKCU\Software` 新建键都 Access denied，提权后同样），`C:`/`D:` 也不在可写范围。
   所以「改注册表」「复制到别的盘」只能由用户执行，模型只管在**工作区内**生成文件 + 写区域流。
4. **Defender 路径排除不免这个弹窗**：`E:\PlayniteLibrary\common\ef27offline` 是 12-09 为免查杀加的排除，对 SmartScreen / 附件管理器无效。
5. 排查用语：弹窗**有没有**勾选框 = 区域是「文件级」还是「卷级」；`Get-Item -Stream *` 有没有 `Zone.Identifier` 可直接验证。

## 网关完整性校验与 cpk 改包（2026-12-10 打通）

**网关校验的是 live cpk 的哈希登记，不是「cpk 一律不许改」**。启动时它把 `dt870` 的 SHA256
和 `data\gateway\pc-installed.json` 的 `live_cpk_sha256` 比对，不一致就提示「需要更新」并锁大厅。

**绕法（已实机验证）**：改 `game\cpk\dt870_console_win.cpk` 后，

1. 复制到 `game\ProgramData\KONAMI\eFootball\ST\Download\dt870_console_win.cpk`；
2. 复制到 `data\studio\pc-native\releases\d1295335996c49f384825664e6d5da44\dt870_console_win.cpk`；
3. 改 `data\gateway\pc-installed.json` 的 `live_cpk_sha256`；
4. 改上面那个 release 目录 `manifest.json` 的 `live_source_sha256` / `live_cpk_sha256` / `live_cpk_bytes`。

这两个 json **都不在** `release-startup.txt` / `release-manifest.json` 清单里（清单里 `data/gateway/`
只有 `growth-series.json`），所以能改；`runtime/pc_growth_gateway.pyd` 在清单里，**不能**打补丁。

已验证的判据：

- 增能表 `CoachBooster.bin` 的 944 从 +2 改 +5 → 游戏教练页显示 **+5**；把 dt200 改回 2、dt870 留 5，
  游戏仍显示 +5 → **客户端读 dt870**，dt200 只是基础包（改它不用改哈希，但会被 dt870 覆盖）；
- 联动表 `CoachLink.bin` 改 957 的核心风格 4→18 → 游戏内联动变成「自由侧翼 → 偷猎者」，
  新增自定义 id 1006 也能出现在列表里；
- 联动/增能的**文案按 id 写死**，改表不改字，验收看触发条件/数字，不看文字。

现成工具：`work\ef27-base\libs\live_publish.py`（同步三份 + 两处登记）、
`work\ef27-lab\coach-link-probes\set_link_live.py`（一条命令写联动并发布）。
实验记录：`work\ef27-gateway-clone\README.md`。教练专题见 `ef27-coach-link-editing`。

**仍然是死路**（别再试）：

- 往 `Download` 加新包（`pc9299` → 网关校验失败，2026-11-30 结论不变）；
- `~mods` 压 `Download\pc9xxx` 里的更新包卡面；
- **把 cpk 放进 `~mods`**：2026-12-11 实测，同名 `dt870_console_win.cpk` 副本放进 `~mods` 后游戏照旧读现网包
  （`~mods` 是 UE IoStore 挂载器，只认 `.pak/.utoc/.ucas`）；
- **往 `game\cpk` 加新编号 cpk**（如 `dt880_console_win/all.cpk`，内容 944=+7）：游戏也不加载，
  显示仍是现网的 +5 → 挂载列表是写死的/由 version.bin 驱动，不是按目录扫描；
- 自己起网关：启动器的 8086 占用检查只看 `/health` 的 `app/version`（可回放），
  但客户端 gate 请求是 **AES256 定长密文**（`pes-custom-encrypt: AES256`），
  `pc_growth_gateway.pyd` 只是 loader 桩（`No module named '_pc_growth_gateway'`），
  全量复刻成本极高，不继续。

**操作纪律**：改 cpk/Download 在沙箱下要 `danger-full-access`；必须先完全退出游戏与网关；
官方更新会覆盖 dt870，届时重跑发布脚本即可（备份在 `_data\backups\`）。

## 红线

1. AES 密钥只本地用，不外传（见文末）。
2. 不要在 `python\` 下产生 `__pycache__`：一律 `& .\python\python.exe -B -` 且 `$env:PYTHONDONTWRITEBYTECODE='1'`。
3. 不要批量删 `python\`、`runtime\`、`studio\`（`release-startup.txt` 有哈希校验）。
4. 改 `data\` 前退游戏+网关（8086），先备份；`release-*`/`*.sig` 不动。
5. `~mods`、`game\pak` 不在启动校验清单。**`ProgramData\...\Download\pc9xxx` 也不在清单**（2026-11-30 核对：
   `release-startup.txt` / `release-manifest.json` 里都没有 Download 条目）；真正的拦路虎是**启动时网关会校验
   Download 目录内容**——往里面加 `pc9299` 实例包实测直接校验失败并已回滚。所以更新包里的卡**资产层改不了**
   （`~mods` 同名资源压不过它们），只剩数据层路线，见 `work\ef27-card-redraw\更新包卡面-方案.md`。
6. **没有用户明确允许，不许读图，也不许往回复里贴图**（2026-11-28 首订；2026-11-29 用户再次强调「不许随意截图」）：
   `read_image` / 截屏 / 看预览 PNG 一律先问，每次都要问；**同理不许把渲染出来的 PNG 内嵌进回复**
   （Markdown `![](...)`、裁图、放大图、拼对照表都算）——**只给文件路径，由用户自己打开看**。
   判读卡面观感这类事由用户自己看，模型只负责出图到磁盘和给路径。


## 改文件别用 PowerShell 拼含反引号的文本（2026-11-29 踩过两次）

PowerShell 的**反引号是转义符**：`` `0 `` → NUL、`` `e `` → ESC、`` `n `` / `` `r `` / `` `t `` → 换行 / 制表。
而本项目的 skill / md / 代码里**到处是 markdown 行内代码的反引号**，用 `$t.Replace("…")` 拼这类文本，
会把反引号后面那个字符吃掉或变成控制符：文件里出现 NUL（`ast.parse` 直接报
`source code string cannot contain null bytes`）或 ESC（路径少一个字母、整行变味、`edit` 再也匹配不上）。

**正确做法**：改 skill / 中文文档 / 含反引号的代码，用 `edit` 工具做**字面替换**；
必须脚本化时用 Python `io.open(..., encoding='utf-8')` 读写（或 .NET `[IO.File]::WriteAllText` +
`UTF8Encoding($false)`），替换串里**不要出现反引号**；改完用
`python -B -c "import ast; ast.parse(open(p, encoding='utf-8').read())"` 或
`[IO.File]::ReadAllBytes` 数一遍 NUL/ESC 校验。


## 启动游戏

- 启动后**按两次回车**（启动器提示），否则可能卡住/退出。
- 完全退出 = eFootball.exe 结束 **且** 8086 释放。

## 当前状态提醒（2026-11-30）

> **版本号与最新记录以各子篇为准**：本段只是索引，`ef27-card-face` 开头的「当前状态」是最新一条
> （2026-11-30 起），`ef27-add-card-release` 的版本指纹表是加卡器版本的唯一出处。

- **2026-12-11：卡面重绘解锁「自制卡」+ v0.10.9 包**——自制卡走新 `redraw_shop.py` 的 5 层模型
  （`_`/`_b`/`_m`/`_l`/`f` × 两个目录 = 10 资源，一张图自动补全），槽位变成「整卡面 f / 立绘 _l / 小图 _」，
  出包直接写 `~mods\CardFace`；GUI 范围键不再禁用（`ui_layout.py` 里 `state='disabled'` 已去掉，v0.10.6 漏了这一步），
  切官方/自制会重建槽位行。**预览**：从工坊容器快照（`_data\pc1000\original\PCWorkshop_Portraits_P.ucas` +
  `index\*`，按块读，BGRA）取原画，35 ms/卡并缓存；`compare()` 按（卡号 + 图片 mtime）缓存，拖拽 0 ms。
  自制卡**跳过**更新包检测与整期影片块（`_update_hit` / `_movie_refresh` 里 early return），选卡 ~10 ms。
  前提是卡号已在 cpk 主表（card-lab 造的满足）。产物：`_dist\efb27养成版v2.1--卡面重绘v0.10.9.zip`
  （300 文件 / 51.4 MB / SHA `A05F4B18…`，`pack_verify` OK）。
- **2026-12-11：三件套重打包（版本 +0.0.1，养成版 v2.1）**——加卡器 **v1.9.7**
  （`efb27养成版v2.1--加卡器v1.9.7.zip`，54,196,361 B / SHA `50186C8E…`）、卡面重绘 **v0.10.5**
  （`efb27养成版v2.1--卡面重绘v0.10.5.zip`，53,910,388 B / SHA `B8A90478…`，已把 card-tool 合并后的 `tools\` 与 8 个垫片打进去）、
  教练修改器 **v0.5.1**（`efb27-coach-editor-v0.5.1.zip`，56,252 B）。三包 `pack_verify` 全 OK，
  包内冒烟通过（加卡器 `--version`、重绘 `build --check` / `import redraw_ui` / `import make_card_face`、教练 `--selftest`）。
- **2026-12-11：目录重整（底座 / 实验 / 工具三层，工具零互依赖）**——`work\ef27-base\`（card-render / mod-pack /
  movie-pack / libs{live_publish, local_mods, savekit} / bin）；`work\ef27-lab\`（client-temp、gateway-clone、
  workshop-pesdb、coach-link-probes）；工具只剩 `ef27-add-card`、`ef27-card-redraw`（已并入 card-tool，
  脚本在 `tools\`、数据在 `_data\pc1000\`）、`ef27-card-lab`、`ef27-coach-editor`（已并入 coach-link）。
  `card-lab` 改用 `base\libs\savekit`，不再 import 加卡器。四个工具均已冒烟通过；三个 `打包.py` 的 patch 对已同步但**未重跑打包**。
- **2026-12-11：造卡打通（cpk 主数据表路线成立，实机验收）**——把新卡写进**游戏实际读的 `dt870`**：
  `Player.bin` 插 400 B（克隆工坊卡，改卡号+名字）、`PlayerVariationDetail.bin` 追加 168 B 槽，
  再 `live_publish` 同步三份 + 两处哈希登记，存档补三行（定义/池成员/实例）。用户确认**名字与数值正常显示**。
  12-04 的「cpk 主数据表这条线关闭」**作废**（当时只测了游戏不读的 dt200）。工具 `work\ef27-card-lab\`（命令行，
  组件式：`add/adopt/list/remove/apply/status/verify`），卡面还空白。详见 `ef27-self-made-workshop-card` §11。
- **2026-12-11：教练修改器拆成独立工具 v0.5 + 本地改动组件化**——
  `work\ef27-coach-editor\`（战术/增能/联动/头像，`app\vendor\` 自包含，
  `_dist\ef27-coach-editor-v0.5\` + `efb27-coach-editor-v0.5.zip`）；
  所有 cpk 原生改动落成 `work\ef27-base\libs\components\*.json`，启动前重放、跨作者更新不丢。
  同轮实测否掉两条路：`~mods` 放 cpk 不加载、`game\cpk` 加 `dt880` 也不加载（见上「死路」）。
  头像靠 cue4parse（第三方只读库）导出，**必须 `-g GAME_UE4_26`**。

- **2026-12-10：cpk 改内容打通（哈希登记同步）**——网关只比对 `dt870` 与登记哈希，
  改包后同步 `Download` + release 目录 + `pc-installed.json` / `manifest.json` 两处哈希即可过校验并生效；
  实机验证了增能 +5 与联动 957 改风格。细节见上面「网关完整性校验与 cpk 改包」、
  `ef27-coach-link-editing`、`work\ef27-gateway-clone\README.md`。

- **2026-12-04：造卡这条线判死（其中「cpk 主数据表」那条已于 12-11 打通，见上）**——「游戏内工坊新建」的说法作废：
  玩家包里没有 `studio\web\`（作者的 PC 工坊编辑器），根目录只有 `启动养成版游戏.exe` + `养成版实时修改器.exe`。
  发布产物在 `data\studio\pc-native\releases\<32位hash>\`（`players.json` 60.9 MB **加密**、`manifest.json` 21.4 MB 逐卡绑定、
  `retired-previous-records.json`、两份 cpk、`custom-resources\`、`PesConsole\`）；
  `player_runtime.decrypt` 实测只对官方进程开放。存档侧那几条 SQL 已能生成并在副本跑通
  （`work\ef27-workshop-pesdb\emit_sql.py` / `verify_sql_dryrun.py`），但它只让卡进列表，显示数据补不出来。
  详见 `ef27-self-made-workshop-card` §10 与 `work\ef27-workshop-pesdb\发布足迹与数据库指令.md`。
  **另记**：当前 `my-team.sqlite3` 主文件比真实状态旧一笔（`-wal` 有未 checkpoint 的删除，主文件 15,448 / WAL 感知 15,447），
  备份必须带 `-wal`。

- **2026-11-30：更新包里的卡换不了（已检测 + 标记 + 置灰）**——`~mods` 压不过
  `ProgramData\KONAMI\eFootball\ST\Download\pc9xxx`，实测同为 `0601`/ShowTime 的三张卡：基础包那张替换**生效**，
  `pc9258` / `pc9270` 两张**不生效**。判定模块 `work\ef27-card-redraw\update_paks.py`（只读 `.utoc` 明文头
  chunk id，启动扫一次、按卡号缓存）；GUI 里卡名加 `⚠`、选图/清除/日期/出包全置灰。
  存档 142 张命中 10 张（`pc9270` 7、`pc9267` 2、`pc9258` 1）。绕行方案见 `work\ef27-card-redraw\更新包卡面-方案.md`。

- **2026-11-30：卡面重绘 GUI 到 v0.10.4 并已打包**——`_dist\ef27-card-redraw-v0.10.4\` +
  `_dist\efb27养成版v2.1--卡面重绘v0.10.4.zip`；版本号在 `work\ef27-card-redraw\redraw_common.py` 的 `VERSION`
  （打包脚本 `打包.py` 同值）。**静态版目录已撤销**（2026-11-30 复查：`work\` 下只剩 `ef27-card-redraw\` 与
  `ef27-card-render\`，`ef27-card-redraw-static-0.9.0\` 已不在），改用 `ui-config.json` 的 `movie_block` /
  `hide_movie_toggle`（右上角勾选框 / Ctrl+M 也能切）屏蔽「动效影片」块，动效预览（f02/f05/f10）不受影响。

- **影片 pak 已打通（2026-11-29 晚，游戏内验收）**：`~mods` 里放**合法的**影片 pak 可以**覆盖**
  `game\pak\pc7000` 里的同名影片——实测把阿扎尔 `0500/316` 的动态背景换成另一段片子成功，
  **不用改 955 MB 的 pc7000**。之前"覆盖不掉基础包"的结论**作废**：当时 `maker.py` 生成的 pak 根本不合法。
  两处 bug：①**FDI 目录名必须 `/` 结尾、并带完整父目录链**（否则引擎按 `目录+文件名` 拼出
  `...introWEPES_CI.usm`，包挂上了但一个文件都看不见）；②**索引区尾部 = 密文(16 对齐) + 16 个**明文** 0 +
  1 字节标志**（`0x01` 加密 / `0x00` 明文）——原来一律写 `0x01`、又把那 16 个 0 也加密进去，
  明文包和加密包都会被引擎解成垃圾。
  判定"挂没挂上"**不用进游戏**：同名文件在 `cue4parse -l` 里会**重复列出**（基线 1 条 → 装了新包 2 条）。
  细节与可复用命令见 `ef27-card-face` §8.14 与 `work\ef27-base\movie-pack\README.md`。
  往 `~mods` 装自制包的老规矩不变：**一次只装一个、记好名字、装完能立刻删**。

- **2026-11-29 晚：卡面重绘 GUI v0.8.6（后又到 v0.10.4，见上）** —— **动效语义定案**：`f02` 主体动效 / `f05` 辅助动效 / `f10` 卡面流光；
  **换 USM 只换 f02 并标注**（`movielib.build_pak` 强制 f02，GUI 标题/状态/确认框都写明），预览默认也改成先 f02、
  f10 不再当背景（39/136 张默认层变化）。见 `ef27-card-face` §8.19。
- **2026-11-29 晚：卡面重绘 GUI v0.8.5** —— **重建 `native-layers.json`**（38,191 → **39,379** 张；存档缺卡 84 → **0**，
  van Dijk/Sara 的槽位不再误报不可换；清单要用 cue4parse `-l` 重列后跑 `build_index.py`）+ **动效下拉收窄**
  （去 `_m06`/`_m02`、去被本期次映射取代的设计默认）+ **全卡种审计**（其余卡种没有同类换算表缺口）。见 `ef27-card-face` §8.18。
- **2026-11-29 晚：卡面重绘 GUI v0.8.4** —— **换算表补更新包**：`anim-map.csv` 原来只 dump 基础包 `dt200`（9,862 行），
  漏了更新包 `ProgramData\...\Download\dt870_console_win.cpk` 里的 38 行（37 行 `0601_<期次>_f02 → 0601_493_f02`），
  新期次 ShowTime（van Dijk 555 / Sara 524）因此回落成 period 0 的舞台；现在 **9,900 行**，两张卡都变成 `0601_493_f02_v`。
  **游戏每次更新都要重新 dump + 合并**，命令见 `ef27-card-face` §2.2，结论与回归见 §8.17。
- **2026-11-29 晚：卡面重绘 GUI v0.8.3** —— **动效层名解析修复**：索引里的 ManaTexture 名（`0601_f10_v` / `0601_b08_v` /
  `0600_b08_v`）以前直接进下拉、选中读不出（`SystemExit` 还会打死预览线程），现在按 `filenameConvTable` 的设计级键
  换成真影片名（`→ 0300_f10_v / 0300_b08_v`）；**原卡预览零变化**（136 张 + 90 合成样本 bg/ov/像素全一致），
  细节与回归数字见 `ef27-card-face` §8.16。v0.8.2 的**存档读取四条修复**见同篇 §8.15。
- **2026-11-29 晚：卡面重绘 GUI v0.8.2** —— **存档读取四条修复**（存档缺失不再静默读旧拷贝、WAL 读得到、
  同 id 多行取最小 serial、`card_row` 每卡不再重拷 40 MB 且读失败写 `_data\logs`），细节与回归数字见
  `ef27-card-face` §8.15；v0.8.1 的右栏「**动效影片（整期共享）**」块：`选 USM…` / `从库里选…` →
  `出包并安装` → `已装包` / `还原动效包`；状态行显示 期次·影片名·所在包·影响张数，
  **选中影片直接进新版预览**（原版仍播卡原来那层，正好对照）。逻辑抽到 `work\ef27-base\movie-pack\movielib.py`
  （与 `cli.py` 共用一份）。影片库 406 支、**槽位下拉默认 `f05`**（`MOVIE_SLOT_DEFAULT`）。
  **单卡换不了**（影片按 设计码+期次 共享，见 `ef27-card-face` §8.14）。

- **2026-11-29 卡面重绘 GUI 到 v0.7.2**（`work\ef27-card-redraw\redraw_ui.py` 的 `VERSION`）：v0.5.1~0.5.4 修横版预览
  （拖动一帧就停、每帧重新解码替换图、联动单向、联动开关默认开且隐藏）；**v0.6.0 放开大图**——`_l` 不用先替换也能拖，
  原版也吃 `layout['_l']`，没换图只拖坐标也能出包（`_do_build` 用原版 `_l` 按 layout 重排写容器）。
  **只动 `redraw_ui.py` 与 `cardrender\{face,preview}.py`；默认 layout 下画面逐像素不变。** 细节在 `ef27-card-face` §8.7/§8.8。

- **2026-11-29 加卡器 v1.9.6 已打包（当前版本）**：`_dist\ef27-add-card-v1.9.6\`（257 文件 / 126,465,135 B ≈ 120.6 MB，
  根目录 5 文件 = 3 个原文件 + 2 张运行截图）+ `_dist\efb27养成版v2.1--加卡器v1.9.6.zip`
  （54,196,423 B / SHA256 `C3B9AFED…15EC71` / 346 条目）。
  v1.9.6 = 只改 `preview._is_dark()`（判黑从只看 R 通道改成按亮度 `L`），**加卡规则与存档格式未动**。
  v1.9.5（预览链五轮修复）与 v1.8（动效解析路径更新：`anim-map.csv` 合并更新包 9,900 行、
  `native-layers.json` 重建 39,379 张、f02 主体 / f05 辅助 / f10 流光的预览默认层）保留。
  版本指纹与打包步骤见 `ef27-add-card-release`。
- **2026-11-29 加卡器 v1.7 已发布并冻结**：`_dist\ef27-add-card-v1.7\`（213 文件 / 116.1 MB）+
  `_dist\efb27养成版--加卡器v1.7.zip`（52,568,227 B / SHA256 `C1B66C57…FE5AF1` / 281 条目）。
  **用户要求「暂时冻结」：v1.7 工作副本与两个产物都不再改动，修 bug/加功能另起 v1.8；解冻前不接"顺手改"。**
  本版 = 预览正确性 + 性能：合并导出 + 换卡插队、POTW/POTM 期次配色表、Highlight/ShowTime 青紫渐变、
  增能图标按原生 category + 空槽 136 画灰、Trending 名字抬升判据改「agent≥340 或带增能」、设计码列按数值排序，
  `CACHE_VER` 到 **p8**。**加卡/存档逻辑未动。**
  **重要修复**：v1.6 包里高精度预览其实是坏的——渲染库 `ROOT` 按仓库布局推断，包内指到了包目录，
  `cue4parse -i` 找不到 `game\` → 退出码 1 → 界面静默退回低精度；另外 `_load_cardface/anim_modules` 还依赖
  本机 `work\` 的垫片。v1.7 用 `EF27_GAME_ROOT` + 优先 `cardrender` 两处修好，干净机器实测通过。
  **v1.5 / v1.5.1 / v1.6 已按要求改名加 `-BUG高精度预览失效` 标注（只改名、内容零改动、未重打包）**，
  见 `ef27-add-card-release` 的「版本命名」。
- **2026-11-28**：卡面渲染已解耦到 `work\ef27-base\card-render\cardrender`（唯一实现，旧路径是垫片），
  加卡器 **v1.6** 布局：预览两档精度 + 动态背景（包内自带 ffmpeg），**包根目录只留
  打开加卡器.cmd / 诊断.cmd / 使用说明.txt，其余在 `app\`**，仍然必须解压到游戏 `work\` 下；
  **找存档/找 python 都是「往上 6 层 + 弹窗让用户选」**（选完记进 `app\root-path.txt`）；
  两个手填配置 `skip-static-bg.json`、`design-fallback.json` 现在就在 `cardrender\`（与渲染器同目录，改完即生效），
  旧位置 `work\ef27-card-redraw\*.json` 自 v1.5 起**不再被读**。
- **2026-11-28 静态底修复（渲染器）**：`compose_layers` 里「本期 agent 级 `f01`/`m01`」曾被
  `_allow_design_fallback()` 连带挡住，而那张表只列了 `0500`，于是 POTM/POTS/Featured/Highlight 等
  没有每卡 `f01` 的卡整张退成深色。已拆成 `_shared_bg()`（本期自己的，**不看 gate**）+
  `_design_bg()`（借设计级 `_0_f01/m01`，受 gate，命中后叠 `_apply_overlay`）。
  缓存样本深色从 134/336 → 108/340。**剩下的（Featured 6/18、Highlight 7/14 等）必须借设计级才有底**，
  属观感政策、待用户拍板；POTS 8 / POTD 7 是容器里真没有底。
- **v1.6 之后工作副本的预览批量扫描**（`preview._batch_scan()`）与 C 方案合并导出（`fetch_bundle`）
  都已进 **v1.7** 包（`_dist\ef27-add-card-v1.6-BUG高精度预览失效\` 不含）。

- **官方卡换头像两条路线都已游戏内验收**：主线 **B**（`~mods` 打包，BGRA8 真无损、可分发、不需密钥），备选 **A**（改原生 pc1000，需密钥）。细节全在 `ef27-official-card-route`。
- **原生容器**：`pc1000_console_win.ucas` = 2,374,729,872、utoc 是 4:05 那份，但**那份 utoc 本身已含早期测试写入**（槽 40660 记的是哈兰德版载荷）。2026-11-26 20:13 用 `work\ef27-card-redraw\tools\restore_package.py 162114 ... --apply` 把普卡亚马尔（162114）的原始包字节写回并同步该槽，回读与 `.tmp\pc1000probe\std_162114_.uasset` 逐字节一致。以后别再把"utoc 大小/日期对得上"当成容器干净的证据——要比对包字节或哈希槽指向谁。
- `work\` 目录曾被 Windows 文件权限挡住写入，已用 `diagnose-windows-sandbox-acl` 修过（备份在 `.dsh-acl-report\`）。

## 目录速查

> **2026-12-11 目录重整**：`work\` 只剩「**1 底座 + 1 实验 + 4 个可发行工具**」——
> `work\ef27-base\`（card-render / mod-pack / movie-pack / libs / bin）、`work\ef27-lab\`（client-temp、gateway-clone、
> workshop-pesdb、coach-link-probes）、`ef27-add-card`、`ef27-card-redraw`（已并入原 card-tool）、`ef27-card-lab`、
> `ef27-coach-editor`（已并入原 coach-link）。工具之间**零依赖**；结构总览见 `work\项目依赖关系.md`。

| 路径 | 内容 |
|---|---|
| `game\PesConsole\Content\Paks\~mods\` | UE mod 包 |
| `game\pak\` | 原生 IoStore 容器（不在校验清单） |
| `game\cpk\` | Konami CPK |
| `game\ProgramData\KONAMI\eFootball\ST\Download\` | pc9xxx（**不在** `release-startup.txt`/`release-manifest.json` 清单，但网关启动校验会查目录内容，别往里加包） |
| `data\gateway\my-team.sqlite3` | 存档（`managed_cards` 等） |
| `efb27-player-editor\` | **球员能力修改器（作者 v5.0）**：`editor.py` 是本体（tkinter，5,690 行；本地只改过 `GAME` 兜底路径 + 5 条教练战术中文名，与 `Trians\efb27-player-editor\editor.py` 差 12 行）。**入口**：`打开球员修改器.cmd` + `launch_editor.py`（找游戏根 → 按 `GatewayStop.cs` 规则关 8086 网关 → 用签名的 `python\pythonw.exe -I -S -B editor_launcher.py` 起编辑器），绕开未签名的 `球员修改器.exe`（2026-12-10 已改名 `.bak`）；`桌面版-打开球员修改器.cmd` 是路径写死版，供放 C:/D: 用（见「Windows 拦截」）。数据：`progression_catalog.json`（增能/等级曲线）、`修改记录\<sha256(存档绝对路径)[:16]>\`（`球员修改.json` / `本身技巧修改.json` / `附加技巧修改.json` + `最新修改后存档.sqlite3`）、`experiments\backups\` 改前快照。存档侧要点：`gameplayers.json` 的 `parameters[147]`、`_careerplan_base_parameters`（加点前基础值）、`level_info`；改能力时两者一起写，否则游戏内加点会被顶掉。**根目录解析顺序**（2026-12-10 补齐，原作者 `Launcher.cs` 只有「唯一兄弟目录 / 弹窗」两段且不记忆）：`EFB27_EDITOR_GAME_ROOT` → 本目录 `root-path.txt` → 上一级目录 → 上一级里唯一的养成版兄弟目录 → 弹窗选择并把结果写回 `root-path.txt` |
| `work\ef27-base\card-render\` | **卡面渲染共享库（2026-11-28 解耦，唯一实现）**：`cardrender\` 里是 `preview/render/face/compose_card/layers/anim_preview/usm/cardface` + `frames\` + `native-layers.json` + `anim-map.csv` + `anim-overrides.json` + `native-card-presets.json`，同目录 `manifest.json` 是打包清单、`ffmpeg-files.txt` 是随包 ffmpeg 的文件表。加卡器与换卡面工具都 `import cardrender`；旧路径（`work\ef27-card-redraw\*.py`、`work\ef27-card-redraw\tools\{cardface,compose_card}.py`）只剩别名垫片 |
| `work\ef27-card-redraw\` | **卡面重绘【v0.11】（当前唯一入口；自制卡范围按钮暂时灰显，待办见项目根 `TODO.md`；含 f02/f05/f10 动效预览、整期换片、`update_paks.py` 更新包检测）**：`build.py`/`redraw_ui.py` 等工具脚本在这里（**v0.7.1 起 `redraw_ui.py` 是 103 行入口薄壳**，`App` = `redraw_{panels,slots,drag,preview,build,movie}.py` 六个 mixin + `redraw_common/cards.py`，文件地图见 `ef27-card-face` §8.10）；**版本号看 `redraw_common.py` 的 `VERSION`（`打包.py` 同值）**；渲染模块在 `work\ef27-base\card-render\cardrender\`（2026-12-11 起根层与 `tools\` 都没有垫片）；启动 `打开卡面重绘.cmd`；装包到 `~mods\CardFace\`；发行包 `_dist\ef27-card-redraw-v0.10.9\` + `efb27养成版v2.1--卡面重绘v0.10.9.zip`（2026-12-11；自制卡模式见 `ef27-card-face` §3.7）。右栏「动效影片（整期共享）」块可用 `ui-config.json` 的 `movie_block` / `hide_movie_toggle`（右上角勾选框 / Ctrl+M）屏蔽，动效预览不受影响；**静态版 `ef27-card-redraw-static-0.9.0\` 目录已不在**（2026-11-30 复查）。更早的 v0.3~v0.8.x 细节见 `ef27-card-face` 顶部「当前状态」+ §3.12 + §8.3~§8.19 |
| `work\ef27-card-redraw\tools\` | **只剩索引重建与官方卡原生容器路线**（2026-12-11 第二轮：swapper / make_card_face / batch_card_face / composition / toolpack 及两个垫片已删）；数据在 `..\_data\pc1000\`（`index\` 索引、`original\` 原生容器、`frames\`、`expand-test\`；`previous\` 已删） |
| `work\ef27-add-card\` | 加卡器 **v1.9.7（2026-12-11 已打包，适配养成版 V2.1；v1.9.6 / v1.9.5 / v1.8 / v1.7 及更早保留）**：`addcard.py` 数据 + `addcard_ui.py` 深色界面（`backups\` 存档备份、`league-zh.json` 联赛中文名、`club-zh-extra.json` 队名补充）；发行包 `_dist\ef27-add-card-v1.9.7\` + `efb27养成版v2.1--加卡器v1.9.7.zip`（**必须解压到游戏 `work\` 下**；早于 v1.9.5 的是历史包），重打用 `打包.py`；v1.5/v1.5.1/v1.6 已改名加 `-BUG高精度预览失效`（高精度预览在包内失效），v1.0.0 冻结。**冻结时用户把 `work\` 改名成了 `work1\`**（内容不变，`work1\ef27-add-card\addcard.py` = 98,134 B / `5188CB50…`），动手前先看哪个目录在（**2026-11-29 复查：只存在 `work\`，`work1\` 已不在**，`work\ef27-card-redraw\打开卡面重绘.cmd` 在） |
| `work\ef27-base\mod-pack\` | **通用 `~mods` 打包库**（模板克隆 + IoStore 写入；任意资源路径、`pack.py` CLI、`--verify` 读容器；已验收技能图标与教练头像） |
| `work\ef27-card-lab\` | **造卡命令行 v0.1（2026-12-11 打通，实机验收）**：`cardlab.py`（add/adopt/list/remove/apply/status/verify）+ `components\card-<卡号>.json`（只存意图，作者更新后 `apply` 重放）+ `cardlab.cmd` 启动器 + `cardlab_store.py` 核心 + `README.md`。写 `dt870` 的 `Player.bin`(400B/条) 与 `PlayerVariationDetail`(168B/槽)，`live_publish` 三份同步 + 两处登记，存档三行（定义/池成员/实例）。卡面交给 `ef27-card-redraw` 的「自制卡」模式（v0.10.9 起，5 层 × 2 目录）；名字只能 ASCII |
| `work\ef27-base\libs\` | **本地 cpk 改动的组件库（跨作者更新，2026-12-11）**：`components\<id>.json` 只存「哪张表哪条 id 改成什么」；`reapply.py` 重放并同步三份副本 + 两处哈希登记（`--rebuild` 从基线、`--restore` 回退、`--export` 单组件分发）；入口 `启动养成版-自动应用改动.cmd`（**在本目录内**）。**文档已整合到 `work\ef27-coach-editor\README.md`** |
| `work\ef27-coach-editor\` | **教练修改器 v0.5.1（独立工具，2026-12-11）**：`app\`（`coach_editor.py` / `coach_store.py` / `portrait.py`）+ `app\vendor\` 自包含依赖；页签 战术 / 增能 / 联动 + 头像预览；新建走编号区间（1010–1020，默认锁定）、修改走滚动列表 + 「只改我自己加的」开关；入口 `work\ef27-coach-editor\打开教练修改器.cmd`；`导出头像.py`（cue4parse，需 `-g GAME_UE4_26`）、`同步依赖.py`、`打包.py`（发行只许跑它） |
| `work\ef27-base\movie-pack\` | **影片 pak（2026-11-29 打通，游戏内验收）**：`maker.py`（读+写：`--build` 出单片 pak、`--list`、`--verify-rebuild` 结构自检、`extract()` 取 stored 影片）、`moviepak.py`、`pak_dump_index.py`、`pc1000.py`。**格式两处关键**：FDI 目录名带 `/` 结尾 + 完整父链；索引区尾 = 密文 + 16 个明文 0 + 标志字节（`0x01` 加密 / `0x00` 明文）。**合法 pak 能覆盖 `game\pak` 里的同名影片**（不用改 pc7000）；判定挂载看 `cue4parse -l` 是否重复列出。**命令行入口 `cli.py`**（`info` / `movies` / `fetch` / `build` / `apply` / `status --scan` / `uninstall --all`，双击 `影片工具.cmd` 看用法）。`patch_base_movie.py`（改 pc7000）已停用。详见 `ef27-card-face` §8.14。**逻辑层** `movielib.py`（GUI 与 CLI 共用：`catalog` / `fetch` / `build_pak` / `install` / `uninstall_all` / `slot_of`），库里取出的片子落 `_data\movies\` |
| `runtime\root\outputs\reference\` | 作者参考数据（名字表、verified-card-update） |
| `Trians\eFootball-PC大小头像生成工具\` | **作者头像生成工具（路线 B 参考实现）**：一张人物图 → `~mods\<name>_P.pak/.utoc/.ucas`，BGRA8 真无损；入口 `make_portraits.py 配置.json [--png-only]` |

## 关键脚本

| 路径 | 作用 |
|---|---|
| `work\ef27-base\bin\retoc\retoc.exe` | IoStore 工具（需提权；`--aes-key` 解原生容器） |
| `work\ef27-card-redraw\tools\pc1000_portrait.py` | **普卡卡面替换**（pc1000 原地改像素，`<球员号> <图片> [--apply]`） |
| `work\ef27-card-redraw\tools\restore_package.py` | **把某张卡的原生包原样写回**（还原因测试写坏的卡；`<球员号> <包.uasset> [--current 当前包] [--blocks 块号] --apply`，不重编码像素） |
| `work\ef27-card-redraw\tools\pc1000_special.py` | **特殊卡卡面替换**（Variation2022，PF_BC7，`<卡号> <图片> [--variant _l] [--apply]`） |
| `work\ef27-card-redraw\tools\expand_test.py` | **块预算扩容**（append 新密文 + 改块表 offset/clen）；`--apply` 才写盘，状态存 `_data\pc1000\expand-test\` |
| `work\ef27-card-redraw\tools\set_image.py` | 按扩容后的预算把新图写进卡（BC3，180×180）；写 ucas 原偏移 + 同步哈希槽 |
| `work\ef27-card-redraw\tools\quality_probe.py` | BC3/BC7 编码 PSNR 对比（含自写 BC7 mode6 解码器） |
| `work\ef27-card-redraw\tools\还原.py`（启动器在 `ef27-card-redraw\还原.cmd`） | 回滚 expand_test 的改动（拷回 utoc + 截断 ucas） |
| `work\ef27-add-card\addcard.py` | 加卡器 |
| `work\ef27-base\bin\cue4parse\cue4parse.exe` | 官方资源导出（见 ef27-cue4parse-export） |
| `work\ef27-add-card\session_usage.mjs` | **会话花费自查**：`node work\ef27-add-card\session_usage.mjs`（每轮 cacheRead / 工具分布 / 上下文大小） |

## 子 skill 导航（按任务找）

| 你想做什么 | 读这篇 | 备注 |
|---|---|---|
| 换球员大/小头像（要无损、要分发） | `ef27-official-card-route` §2 | **主线 B**：作者工具 `Trians\eFootball-PC大小头像生成工具\` |
| 只改某张卡、不碰 `~mods` | `ef27-official-card-route` §3 | 备选 A：改原生 pc1000（需密钥） |
| 判断卡种 / 该换哪张资源 / f01 黑层 | `ef27-card-types-render` | **选图优先级与槽位的唯一出处** |
| **整张卡面自制**（换底纹/人物/角标、关动态背景、批量） | `ef27-card-face` | **层组合/工具链/验收结论的唯一出处**：`make_card_face.py`、`batch_card_face.py` |
| **图形化卡面重绘**（选卡→拖拽摆人像→完全渲染预览→出包/还原） | `ef27-card-face` §6 + `work\ef27-card-redraw\README.md` | 2026-11-27 新建，装到 `~mods\CardFace\`；容器名 18 ✅ / 19 ❌（2026-11-28 同卡 A/B 复测）；**任何渲染定位改动先读 `ef27-card-face` §3 开头的「渲染定位准则」**（官方控件表优先，禁凭印象填坐标，验收给数值） |
| 换工坊 171 张卡的卡面（GUI） | `ef27-card-art-tool` | 槽位结论引用 `ef27-card-types-render`，不重复写 |
| 加卡进球队 / 修「升不了级」 | `ef27-add-card` | |
| **造一张新卡**（cpk 主表 + 存档 + 重放） | `ef27-card-lab` | 写 dt870 的 `Player.bin`/`PlayerVariationDetail`、三份同步 + 两处登记、存档三行；卡面在 `ef27-card-face` 的自制卡模式 |
| 造卡考古 / 证据链 | `ef27-self-made-workshop-card` | 12-03/12-04「只写存档不认」的证据、发布足迹与回滚；**12-11 已打通**，动手用 card-lab |
| 打加卡器发行包 | `ef27-add-card-release` | |
| 卡池入池 / 建池 | `ef27-card-pool` | |
| **改教练联动 / 增能**（含自定义联动、改 cpk 与哈希登记） | `ef27-coach-link-editing` | 编码/位域查 `efootball-coach-link-reverse-engineering` |
| 容器 utoc / AES / 重打包格式 | `ef27-container-format` | 只放格式事实；怎么改看官方卡那篇 |
| 只读导出官方资源 PNG | `ef27-cue4parse-export` | |

## AES 密钥（唯一来源，工具从这里读）

```
0x4552D45005DFE94964893F4925EC747D3D591401E060ED8B3D58BE5721C81295
```

用途：解密原生 UE 容器块（`retoc --aes-key`）、cue4parse `-k`。勿外传、勿复制到其它文件。

## 2026-12-13 晚：工作区卫生补两条（沙箱写白名单 / 管道输出）

- **沙箱写白名单**（本机实测）：python 子进程写 `game\`、`game\cpk`、`game\PesConsole`、`game\ProgramData`、
  `data\`（根）全部 `Errno 13`；`work\`、`_data\`、`data\gateway` 正常。这与 2026-12-11 的「完整性标签」是两回事，
  判据：同一脚本换目录就成功 = 沙箱白名单；全盘都拒 = 标签/DACL。写 cpk 的命令要提权（`sandbox_permissions`）。
- **pwsh 管道**：沙箱下 `python ... | Select-Object` 会因为命名管道被拒而整体失败；改成
  `Start-Process -RedirectStandardOutput <文件>` 落盘再读。
- 同晚：VD（`PlayerVariationDetail.bin`）= 168 B/条已在 `ef27-card-lab` 定稿（类型文字问题解决），
  本条只记环境影响，不重复细节。

## 2026-12-13 18:48：批次 2 冻结（安全优先）

- 批次 1 完成；批次 2 部分生产代码 + 部分隔离模拟，未完整验收，**不得标记完成**。
- P0：`EF27_CARD_LAB_SIMULATION=1` 旁路 `game_running()`；未加路径边界前禁止 live 使用。
- `Draft.original`/changed-only `edit_payload`、组件 edit+apply 重放、full=True clear 语义均未验证。
- live cpk `aa16e597…`；Cheikh Niasse height 189 / hair 11；`181824` 未保护。
- 模拟现场 `cache\simulation\batch2` 保留；新会话先读 `work\项目依赖关系.md` 与 `work\V3迁移_阶段记录.md`。
