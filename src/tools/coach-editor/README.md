# ef27 教练修改器（独立工具）

从球员修改器里拆出来的独立教练工具：
**战术 / 增能 / 联动 / 头像预览**。
自带依赖（`app\vendor\`），可以单独打包分发，不依赖其他工具目录；运行时仍需要游戏环境（Python、`runtime\native_cpk.pyd`、cue4parse 等）。

启动：双击 **`src\tools\coach-editor\打开教练修改器.cmd`**（无控制台），或
```powershell
python -B src\tools\coach-editor\app\coach_editor.py
python -B src\tools\coach-editor\app\coach_editor.py --selftest   # 不开窗，打印数据统计
```

## 目录

```
src\tools\coach-editor\
  app\coach_editor.py       界面（tkinter，配色对齐加卡器）
  app\coach_store.py        存档 / cpk 表 / 组件
  app\portrait.py           头像预览（读 ~mods 明文容器里的贴图）
  app\vendor\               local_mods / live_publish / coach_link_edit / modpack（自带副本）
  _data\portraits\          头像 PNG 缓存
  同步依赖.py               把上面的 vendor 副本从主目录刷新过来
  打包.py                   出 dist\ef27-coach-editor-v<版本>\ 和 .zip
```

## 目录定位（跟加卡器同一套）

**启动器 `.cmd` 自己就会找**，不依赖死写相对路径：

1. 读 `app\root-path.txt`（上次选过的游戏根），里面 `python\pythonw.exe` 存在就用；
2. 否则从工具目录**往上最多 6 层**找 `python\pythonw.exe`；
3. 都找不到 → PowerShell 弹窗选游戏根目录（含 `python` 与 `data\gateway`），选对了写回 `app\root-path.txt`；
4. 再不行才报错，提示配置游戏根（环境变量或 `root-path.txt`）。

Python 侧（`coach_store.pick_root()`）是同一套顺序，只是判据换成存档
`data\gateway\my-team.sqlite3`：环境变量 → `root-path.txt` → 上 6 层 → 弹窗 → 静默兜底。
解析出的根会写进 `EF27_GAME_ROOT`，vendor 里的 `local_mods` / `live_publish` / `coach_link_edit`
共用同一个根。

## 四个区域

| 区域 | 能做什么 | 写到哪 |
|---|---|---|
| **战术**（第一个页签） | 6 项熟练度 0~99 | 存档 `coaches.json` 的 `possession / short_counter / long_counter / side_attack / long_ball / overload` |
| **增能** | 替换「增能 1 / 增能 2」；**新建增能**（只在编号区间内取号）；**修改增能**（在已有条目里滚动选择，改加成量/属性） | 替换 → 存档 `ability_id[0]/[1]`；新建/修改 → cpk `CoachBooster.bin` + 组件 |
| **联动** | 替换 Link1 / Link2；**新建联动**（核心/关键风格与位置、双人）；下方显示 **名称 / 触发 / 效果 / 说明** | 替换 → 存档 `ability_id[2]/[3]`；新建 → cpk `CoachLink.bin` + 组件 |
| **头像** | 选中教练时显示头像缩略图（右侧上方，不在页签里） | 只读预览，不改任何文件 |

## 新建 / 修改的编号规则

- 增能页和联动页各有一行「新增编号区间」，默认都是 **1010–1020**；
- 区间**默认灰掉锁住**（防止误改），勾选旁边的「解锁」（鼠标悬停有提示）后才能编辑并保存；
- **只能在区间内取号**（下拉里只列区间内空号），避开作者后续可能占用的号段；
- 「上次新增 +1」会记住（`_data\settings.json`），越过区间尾绕回开头；区间满了会提示改区间。

## 联动位置只能选该风格允许的

新建/修改联动时，「核心位置 / 关键位置」都是**下拉框**，选项来自
`studio\pc-resources\native-playing-styles.json` 里该风格的 `positions`（游戏自己的触发位置）：

- 只保留 `coach_link_edit.GROUPS` 支持的组合（CB / LB+RB / DMF / CMF / LMF+RMF / AMF / LWF+RWF / SS / CF）；
- **没有「不限」**：每个风格只列它允许的位置组；守门员风格（positions 只有 GK）固定显示 `GK`
  （编码上不写位置位，和游戏里 967 那种 GK 联动一致）；
- 例如「18 自由侧翼」只能选 LMF、RMF / LWF、RWF；「1 偷猎者」只能选 CF；
- 换风格会自动重建位置下拉；改已有联动时若原记录的位置超出该风格允许范围，会额外显示一个「（当前，超出允许）」选项，避免一改就把原值弄丢。

## 修改增能 / 修改联动- 「修改增能…」「修改联动…」都是**可滚动的列表**，选中一条后带出当前值，改完确定即写同名组件并重放；
- 顶部有开关 **「只改我自己加的」**（默认勾选）：只列组件里我们自己管的条目（当前增能 944/1011/1023、联动 565/957/1006/1008/1009）；
  取消勾选才能改作者原生条目；
- 改原生条目时会先把该 id 从旧组件里摘出来（`detach`），避免同一 id 两个组件给不同值而冲突；
- 跨作者更新保留，因为落的是组件而不是整包。

## cpk 改动怎么跨作者更新（组件 + 启动器）

作者更新会把 `game\cpk\dt870_console_win.cpk` 整包换掉（连带登记哈希）。所以这里**不存改好的包**，
只按**组件**存「哪张表哪条 id 改成什么」，更新后启动前重放。这套东西在
`src\shared\base\libs\`（组件库 + 启动器），**文档统一在本篇**。

- 一个组件 = `components\<id>.json`，本工具「新建/修改」增能、联动时自动生成；
- 走 `~mods` 的改动（卡面/影片/外观）不进这里，照旧用 `src\shared\base\mod-pack` 打包；
- 启动：双击 **`src\shared\base\libs\启动养成版-自动应用改动.cmd`**（先重放再拉起游戏；
  `set NO_LAUNCH=1` 只修复不启动；目录定位同本工具，读 `root-path.txt` → 上 6 层找 python → 弹窗选根）。

组件格式：

```json
{
  "format": "ef27-cpk-component-v1",
  "id": "coach-booster-944",
  "title": "增能 944 改为 +5",
  "kind": "cpk-native",
  "version": 1,
  "enabled": true,
  "order": 10,
  "tables": ["common/etc/pesdb/CoachBooster.bin"],
  "edits": {"booster": [{"id": 944, "amount": 5, "attr": 1}]},
  "dist": {"shareable": true, "note": "..."}
}
```

- `kind`：`cpk-native`（重放）/ `mod-pak`、`save-db`（只列出来，不重放）；
- `enabled: false` 后 `--rebuild` 就不再放这条；`order` 决定重放顺序，**同一 id 两个组件给不同值会报冲突**；
- 联动 `record` 是 8 字节十六进制，可用 `src\tools\coach-editor\app\vendor\set_link_live.py --dry-run` 生成后抄。

常用命令：

```powershell
python -B src\shared\base\libs\reapply.py              # 需要就重放；已应用约 0.1 秒跳过
python -B src\shared\base\libs\reapply.py --status     # 组件清单 + 盘上/登记/两份副本一致性
python -B src\shared\base\libs\reapply.py --dry-run    # 看会改什么（按组件列出）
python -B src\shared\base\libs\reapply.py --rebuild    # 从基线快照重放（停用组件后用）
python -B src\shared\base\libs\reapply.py --restore    # 退回上一版包（或 --restore <备份>）
python -B src\shared\base\libs\reapply.py --export <组件id>   # 单组件打成可分发的 zip
```

更新后自动做的事：发现盘上哈希 ≠ 上次应用后的哈希 → 把作者原版留成基线
（`_data\local-mods\base\`）→ 备份当前包（`_data\backups\local-mods\`，留最近 20 份）→ 重放启用组件 →
同步 `Download` 与 release 目录两份副本 → 重写 `pc-installed.json` 的 `live_cpk_sha256` 和 release
`manifest.json` 的三个 live 字段 → 校验三份副本 + 登记同哈希 → 写 `state.json`；
每天首次真重放时备份存档（含 `-wal`/`-shm`），存档丢了会从最近备份恢复。

| 目的 | 做法 |
|---|---|
| 停用一个组件 | 该 json 设 `"enabled": false` → `--rebuild` |
| 改坏了退回上一版 | `--restore`（最近一份）或 `--restore <备份路径>` |
| 整包退回作者原版 | 拷 `_data\local-mods\base\<包名>` 回 `game\cpk\` → `--rebuild` |
| 不再自动应用 | 直接双击 `启动养成版游戏.exe` |

**边界（做不到的）**：作者新增未知的网关校验检测不到（会「需要更新」）；游戏若重排联动/增能位域，
记录会「格式合法、语义错」；存档被**换成别的档**（不是删掉）检测不到。所有异常都是 fail-closed——
在写盘/发布前停，游戏保持作者原版。切 `.cmd` / `安装.cmd` 必须是 GBK；重放只在游戏和网关都退出时做。

## 联动效果怎么来的

原生文本表只覆盖联动 1–32（`native-coach-links.json` 里还有 `Dummy` 占位条目，直接跳过）。
作者追加的 445/489/…/1004 和自定义 1006+ 没有文本，于是按「核心/关键风格 + 位置」找最像的原生模板：

- 核心风格相同 **+4**，关键风格相同 **+4**，两侧位置每重合一个 **+2**；
- 至少命中一侧风格才认（分数 < 4 视为未知）；
- 显示成 `突破传球（同类 突破传球A）`，括号里是参照的原生联动。

规则实现在 `app\coach_store.py` 的 `infer_effect()`；解码表本身见 `src\tools\coach-editor\docs\coach-link-table.md`。

## 头像预览怎么来的

教练没有 2D 头像文件，游戏用的是贴图 uasset：
`/Game/Assets/ui/Data/Symbol/Coach/coach_<coach_id>_.uasset`。

两条来源，工具按顺序用：

1. **`_data\cue\coach_<id>_.png`（主力）**：`导出头像.py` 调 cue4parse 把 291 张全导出（含加密原生包），
   存档 89 位教练里 **81 位有图**，其余 8 位是个人教练、游戏里没有单独 symbol；
2. **明文容器现场解码**：`~mods\PCWorkshop_Coaches_P.utoc` 这类未加密的，直接读贴图解出 PNG。

游戏更新后重跑一次导出：

```powershell
set EF27_AES_KEY=0x...        # 或 --key 0x...
python -B src\tools\coach-editor\导出头像.py
```

必须带 `-g GAME_UE4_26`，否则新版 cue4parse 会在 `global_console_win.utoc` 上报
`Couldn't find chunk 0x00000000 | 5` 直接退出（脚本里已处理）。

## 新建增能 / 新建联动

不直接改 cpk，而是写组件到 `src\shared\base\libs\components\`，再交给
`local_mods.apply()` 重放 + 同步哈希登记：

```
components\custom-booster-<编号>.json
components\custom-link-<编号>.json
```

这样作者更新覆盖 live 包后，`启动养成版-自动应用改动.cmd` 会把它们自动放回去；
分发时 `reapply.py --export custom-link-1006` 可以单独打包。

- 编号自动取 1004 起的空号，可手改；**必须先退出游戏和网关**；
- 新建 id 在游戏里名称/描述可能为空（文案按 id 写死），触发效果正常。

## 存档写入

- 每次写盘前快照到 `_data\backups\coach-editor\my-team-<时间>.sqlite3`（含 `-wal`/`-shm`）；按统一配置保留最老初始 1 份 + 最新 2 份（`src\shared\base\libs\save_backup.py` + `save-backup.json`）；
- 写前检查 8086 与 `eFootball.exe`，游戏在运行就拒绝；写后回读校验。

## 打包

```powershell
python -B src\tools\coach-editor\打包.py                    # 只打程序（约 52 KB）
python -B src\tools\coach-editor\打包.py --with-portraits    # 连 _data\cue 头像一起（约 8 MB）
```

**发行走 Studio 统一 Release**：接口见 `docs\Studio管理接口.md`，工具声明见 `release.json`。
实际构建产物在 `dist\`；版本号以 `release.json` / `VERSION` 预检为准。

**包里只放面向用户的 `使用说明.txt`，本 README（开发文档）不进包**；
`使用说明.txt` 缺失时 `打包.py` 会直接报错。改了界面/流程记得同步更新它。
`root-path.txt`、`_tmp`、`__pycache__` 同样不进包。

## 已知边界

- 联动只能选表里已有 id 或新建（1..1023）；新建记录没有原生文案；
- 头像预览只覆盖明文容器里有的教练（当前 10 位），其余占位；
- 战术数值 0~99，超出拒绝；改了 cpk 要重启游戏才生效；
- 增能 3 的数值超过 **20** 会失效，游戏直接不显示该项；20 为手测可用上限，修改器 UI 限制为 1~20，见下文「增能 3（外挂附带属性）」。

## 联动 / 增能数据事实

> V3 迁移状态与验收记录（已归档）见 `docs\archive\V3迁移_状态与覆盖率.md`；工具历史与实验记录见
> `docs\archive\skills-2026-12-16\ef27-coach-link-editing\HISTORY.md` 与
> `docs\archive\coach-editor-changes.md`。

### 三张表（dt870 里游戏真正读的那份）

| 表 | 结构 | 用途 |
|---|---|---|
| `Coach.bin` | 176 B/教练 | 教练本体；4 个 10-bit 槽位 bits 160/148/128/138 = [增能1, 增能2, Link1, Link2]（与存档 `ability_id` 对应） |
| `CoachLink.bin` | 8 B/条 | 联动定义：源风格+位置 → 目标风格+位置（+条件位） |
| `CoachBooster.bin` | 4 B/条（id 10 bit + amount 5 bit + attribute 5 bit；高 12 bit 为 0） | 增能定义：id / 加成量 / 属性下标；V3 `dt870` 当前 73 条（含作者追加行） |

- `dt200` 是基础包、**改它不用改哈希但会被 `dt870` 覆盖**——要生效必须改 `dt870` 并走发布链。
- 文案（联动名/描述）**按 id 写死**在客户端，改表不改字；验收看触发条件与数字，不看文字。

### 三种改法（按风险从低到高）

1. **只改存档**（`data\gateway\my-team.sqlite3` 里教练记录的联动词段）：不动 cpk、不碰哈希；只影响这一档，换档就没了。
2. **改 cpk 表 + 发布**（持久、所有人都生效）：改 `dt870` → `src\shared\base\libs\live_publish.py` 同步三份 + 两处登记。**必须先完全退出游戏与网关**。
3. **编辑器「自定义联动/增能」**：写 `src\shared\base\libs\components\<id>.json`（只记意图），由 `local_mods.apply()` 重放并发布；作者更新覆盖 dt870 后能补回来。新建 id 区间默认 **1010–1020**（锁定）。

### 编码要点

- 位置：`GK, CB, LB, RB, DMF, CMF, LMF, RMF, AMF, LWF, RWF, SS, CF`（0–12），记录里是位域；
- 一条联动的 8 字节 = 源风格/源位置/目标风格/目标位置 + 条件标志；
- 增能 = `(id, amount, attr)`：`attr` 是属性下标（对应 `progression_catalog.json`）；
- 生效优先级：存档里的槽位 > cpk 默认；同 id 定义改了，已存档的实例不会自动跟着变（除重放槽位）。

### 验证与回滚

1. 启动游戏前确认三份 cpk 同哈希、两处登记已改（`live_publish` 会报）；
2. 进游戏教练详情页看联动/增能是否变化（看数值与触发条件）；
3. 不生效先查：改的是不是 dt870、槽位有没有写进 `Coach.bin`、存档里的槽位是否覆盖了 cpk。

- 组件式：删/停用对应 `components\<id>.json`，再 `reapply`（或编辑器里恢复默认槽位）；
- 直接改表：用 `_data\backups\` 里的 `dt870_console_win.cpk.*.bak` 覆盖回去，再发布一次（三份 + 两处登记）；
- **`reapply --rebuild` 会从基线重建、把非组件的改动冲掉**（例如 card-lab 造的卡），别随手跑。

### 坑

- 改 cpk 不动哈希登记 → 启动提示「需要更新」并卡住；这是最常见的翻车点。
- 作者更新会整包换 dt870：组件重放能补回自定义项，但直接改表的内容要重做。
- 编辑器提示「不在联动表里」= id 超过原表范围且没有对应定义；先建定义再挂。

### 增能 3（外挂附带属性，2026-12-22 定位并接入）

界面里的「增能 3」不在存档 `ability_id` 四槽里（存档仍只有 `[增能1, 增能2, Link1, Link2]`），
也不是 `Coach.bin` 的第 5 个槽。它是作者用 `dinput8.dll` 钩子外挂在游戏根
`data\client\pc-team-effects.bin` 里的额外属性加成：

- `dinput8.dll` 的 `pc_team_records_replace` 读入 `coach_extra[1024][26]`；
  `pc_team_coach_extra(booster_id, 属性下标, out)` 返回额外加成，教练详情和数值计算都会用到。
- **按 CoachBooster id 绑定，不是按 coach_id 绑定**：同一档里所有第一增能用了该 id 的教练都会带上同一份附带属性。
  例如 930 的 `CoachBooster.bin` 原生定义是 `+2 控球`，附带表里另有 `+2 紧密控球`，界面合起来显示成多项增能。
- 文件格式 `PCTEAM01`：24 字节头（magic 8B、version u32=1、条数 u32、offset `0x10` 的正文 FNV-1a64），
  后接 `条数 × 40B` 记录：`type u32 + id u32 + payload 32B`。`type=3` 才是教练增能附带，`id` 是 CoachBooster id；
  payload 前 26 字节是 26 个 PC 教练属性列的额外加成（有符号 int8），后 6 字节为 padding。
  **改已有 type 3 行 payload 后必须重算 FNV-1a64（对 offset `0x18` 到 EOF）并写回 offset `0x10`**，否则钩子拒绝加载。
- PC 属性列顺序取自 `dinput8.dll` 的 `labels.4`（不是 `coach_enum` 顺序，也不是移动端 accessor 顺序）：
  `0 进攻意识、1 控球、2 盘球、3 紧密控球、4 地面传球、5 空中传球、6 射门、7 头球、8 定位球、9 弧线、10 速度、11 加速、12 脚下力量、13 跳跃、14 身体接触、15 身体控制、16 体力、17 防守意识、18 抢球、19 积极性、20 防守参与、21 守门意识、22 接球、23 解围、24 扑救反应、25 扑救范围`。
- 原件 type 3 非零附带（2026-12-22 恢复后的干净状态）：

  | 第一增能 id | 附带属性 |
  |---:|---|
  | 168 | +2 体力 |
  | 324 | +2 射门 |
  | 537 | +1 跳跃 |
  | 720 | +2 加速 |
  | 728 | +2 加速 |
  | 930 | +2 紧密控球 |
  | 944 | +2 射门 |

修改器当前行为（`app\extra_boosters.py` + `app\coach_editor.py`）：

- 每次刷新都重读 live 的 `pc-team-effects.bin`；type 3 有非零附带的 id 组成保护表，不做内存缓存。
- 教练 `ability_id[0]` 在表内：增能 1 置灰锁定、候选过滤掉表内 id；信息板和槽位显示「增能 3」，可编辑「数值 → 字段」；
  不在表内：整行隐藏增能 3。
- 「保存到存档」一次提交：增能 1/2 槽位有变化写 `my-team.sqlite3`，增能 3 有变化写 `pc-team-effects.bin`
  （先备份到 `data\backups\coach-editor\pc-team-effects-*.bin`，只改已有 type 3 行，不增删条目；重算文件内 FNV），随后重读刷新。
  `修改增能…` 仅从候选列表过滤保护 id，按钮本身不禁用。
- **增能 3 的数值上限：手测 20 可用；超过 20 会失效，游戏直接不显示该增能**。UI 限制 1~20（Spinbox 和保存校验）；
  底层 int8 虽能写到 31，不要绕过 UI 写大值。保存后需完全退出并重进游戏才生效。
