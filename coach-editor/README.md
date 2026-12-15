# ef27 教练修改器（独立工具）

**当前版本 v0.5.1**（2026-12-11）。从球员修改器里拆出来的独立教练工具：
**战术 / 增能 / 联动 / 头像预览**。
自带依赖（`app\vendor\`），可以单独打包分发，不依赖其他 `work\` 目录。

启动：双击 **`work\ef27-coach-editor\打开教练修改器.cmd`**（无控制台），或
```powershell
python -B work\ef27-coach-editor\app\coach_editor.py
python -B work\ef27-coach-editor\app\coach_editor.py --selftest   # 不开窗，打印数据统计
```

## 目录

```
work\ef27-coach-editor\
  app\coach_editor.py       界面（tkinter，配色对齐加卡器）
  app\coach_store.py        存档 / cpk 表 / 组件
  app\portrait.py           头像预览（读 ~mods 明文容器里的贴图）
  app\vendor\               local_mods / live_publish / coach_link_edit / modpack（自带副本）
  _data\portraits\          头像 PNG 缓存
  同步依赖.py               把上面的 vendor 副本从主目录刷新过来
  打包.py                   出 _dist\ef27-coach-editor-v<版本>\ 和 .zip
```

## 目录定位（跟加卡器同一套）

**启动器 `.cmd` 自己就会找**，不依赖死写相对路径：

1. 读 `app\root-path.txt`（上次选过的游戏根），里面 `python\pythonw.exe` 存在就用；
2. 否则从工具目录**往上最多 6 层**找 `python\pythonw.exe`；
3. 都找不到 → PowerShell 弹窗选游戏根目录（含 `python` 与 `data\gateway`），选对了写回 `app\root-path.txt`；
4. 再不行才报错并提示放到 `work\` 下。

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
`work\ef27-local-mods\`（组件库 + 启动器），**文档统一在本篇**。

- 一个组件 = `components\<id>.json`，本工具「新建/修改」增能、联动时自动生成；
- 走 `~mods` 的改动（卡面/影片/外观）不进这里，照旧用 `work\ef27-mod-pack` 打包；
- 启动：双击 **`work\ef27-local-mods\启动养成版-自动应用改动.cmd`**（先重放再拉起游戏；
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
- 联动 `record` 是 8 字节十六进制，可用 `work\ef27-coach-link\set_link_live.py --dry-run` 生成后抄。

常用命令：

```powershell
python -B work\ef27-local-mods\reapply.py              # 需要就重放；已应用约 0.1 秒跳过
python -B work\ef27-local-mods\reapply.py --status     # 组件清单 + 盘上/登记/两份副本一致性
python -B work\ef27-local-mods\reapply.py --dry-run    # 看会改什么（按组件列出）
python -B work\ef27-local-mods\reapply.py --rebuild    # 从基线快照重放（停用组件后用）
python -B work\ef27-local-mods\reapply.py --restore    # 退回上一版包（或 --restore <备份>）
python -B work\ef27-local-mods\reapply.py --export <组件id>   # 单组件打成可分发的 zip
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

规则实现在 `app\coach_store.py` 的 `infer_effect()`；解码表本身见 `work\ef27-coach-link\coach-link-table.md`。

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
python -B work\ef27-coach-editor\导出头像.py
```

必须带 `-g GAME_UE4_26`，否则新版 cue4parse 会在 `global_console_win.utoc` 上报
`Couldn't find chunk 0x00000000 | 5` 直接退出（脚本里已处理）。

## 新建增能 / 新建联动

不直接改 cpk，而是写组件到 `work\ef27-local-mods\components\`，再交给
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

- 每次写盘前快照到 `_data\backups\coach-editor\my-team-<时间>.sqlite3`（含 `-wal`/`-shm`）；
- 写前检查 8086 与 `eFootball.exe`，游戏在运行就拒绝；写后回读校验。

## 打包

```powershell
python -B work\ef27-coach-editor\打包.py                    # 只打程序（约 52 KB）
python -B work\ef27-coach-editor\打包.py --with-portraits    # 连 _data\cue 头像一起（约 8 MB）
```

**发行只能跑这个脚本，不要手工压 zip / 手工复制目录。**
产物：`_dist\ef27-coach-editor-v<版本>\`（解压到游戏的 `work\` 下，双击里面的
`打开教练修改器.cmd`）和 `_dist\efb27-coach-editor-v<版本>.zip`。版本号在 `打包.py` 的 `VERSION`。

**包里只放面向用户的 `使用说明.txt`，本 README（开发文档）不进包**；
`使用说明.txt` 缺失时 `打包.py` 会直接报错。改了界面/流程记得同步更新它。
`root-path.txt`、`_tmp`、`__pycache__` 同样不进包。

## 已知边界

- 联动只能选表里已有 id 或新建（1..1023）；新建记录没有原生文案；
- 头像预览只覆盖明文容器里有的教练（当前 10 位），其余占位；
- 战术数值 0~99，超出拒绝；改了 cpk 要重启游戏才生效。
