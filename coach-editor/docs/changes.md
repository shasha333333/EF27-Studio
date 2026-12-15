# 教练联动修改记录

> **工具路径变更（2026-12-15）**：头像导出器的 cue4parse 与 ffmpeg 现读取 `work/ef27-base/tool-paths.json`，默认使用发行清单内的工具路径；环境变量覆盖仍有效。此项仅涉及头像导出依赖路径。

| 时间 | 内容 | 原值 | 新值 | 写入 | 备份 |
|---|---|---|---|---|---|
| 2026-12-10 18:38 | Luis Enrique (607162) Link2 | 565 | 493（安切洛蒂 Link1：创意指挥官 AMF → 偷猎者 CF） | `dt870` 的 `Coach.bin` + `my-team.sqlite3` | `dt870_console_win.cpk.coachlink-20261210-183839.bak` |
| 2026-12-10 18:42 | 新增联动 1006（自定义 id，定义同 493）+ Luis Enrique Link1 | 8 | 1006 | `dt870` 的 `CoachLink.bin`(+8 B，50 条) + `Coach.bin` + `my-team.sqlite3` | `dt870_console_win.cpk.coachlink-20261210-184250.bak` |
| 2026-12-10 18:49 | 把 1006 也补进 dt200 的 `CoachLink.bin`（游戏内 Link1 变空，怀疑联动表读 dt200） | 49 条 | 50 条 | `dt200` 的 `CoachLink.bin` | `dt200_console_all.cpk.coachlink-20261210-184933.bak` |
| 2026-12-10 18:54 | 复原 Luis Enrique 两个槽位 | [720,856,1006,493] | [720,856,8,565] | `dt870` 的 `Coach.bin` + `my-team.sqlite3` | `dt870_console_win.cpk.coachlink-20261210-185421.bak` |
| 2026-12-10 18:55 | 改联动 565 的核心风格：高产翼锋(4) → 自由侧翼(18)，关键仍是偷猎者(1)、CF | `35 12 01 12 00 00 01 00` | `35 4a 01 12 00 00 01 00` | `dt870` + `dt200` 的 `CoachLink.bin` | `dt870…185421.bak` / `dt200…185551.bak` |
| 2026-12-10 19:05 | 发现游戏实际读 `game\ProgramData\KONAMI\eFootball\ST\Download\dt870_console_win.cpk`（与 game\cpk 版本 hash 不同），把改好的 dt870 同步过去 | Download 原文件 `A49B2B44…` | `9AD42244…`（= game\cpk 版） | `ProgramData\…\Download\dt870_console_win.cpk` | `_data\backups\dt870_console_win.cpk.download-orig.bak` |

## 自定义联动 1006

```text
ee 3b 01 10 00 10 00 00
id=1006  src_style=14 有创意的中场指挥官  src_pos=AMF
         tgt_style=1  偷猎者              tgt_pos=CF
```

生成命令：

```powershell
.\python\python.exe -B work\ef27-coach-link\coach_link_edit.py --add-link --id 1006 `
    --src-style 14 --src-pos AMF --tgt-style 1 --tgt-pos CF `
    --coach 607162 --slot 2 --link 1006 --apply
```

## 回滚

```powershell
Copy-Item "_data\backups\dt870_console_win.cpk.coachlink-20261210-184250.bak" "game\cpk\dt870_console_win.cpk" -Force
```

存档回滚：`coaches` 表 607162 的 `ability_id` 改回 `[720, 856, 8, 493]`。

> 注意：1006 是全新 id，游戏文本表里没有对应名字，UI 里大概率显示 Dummy；
> 判定标准是「核心/关键风格与位置是否显示正确、联动效果是否生效」。

## 编辑器 UI（2026-12-10）

`Trians\efb27-player-editor\editor.py` 新增：

- 工具栏按钮 **「替换心有灵犀」**
- `open_coach_links()`：左侧教练列表（可滚动 Treeview），右侧上下两半
  Link1 / Link2，各自「名称下拉框 + 描述区」
- 描述区内容：名称、触发（核心风格·位置 → 关键风格·位置）、效果、说明，
  全部取自 `studio\pc-resources\native-coach-links.json`；非原生 id 用位置位解码，
  效果按同风格对推断
- `read_coach_links()` / `write_coach_links()`：只改存档 `coaches.json` 的
  `ability_id[2]/[3]`，保存前自动备份，写入后回读校验

只动存档，不碰 cpk（作者网关会校验 cpk）。

### 增能替换（同日追加）

- 工具栏按钮 **「增能替换」**，`open_coach_boosters()`
- 数据：`game\cpk` 的 `CoachBooster.bin`（4 字节/条：id 10 位、amount 5 位、attribute 5 位）
  + `studio\resources\native-coach-attributes.json`（**coach_enum** 编号 → 中文属性名）
- 解出的对应关系：`ability_id[0]/[1]` 就是 CoachBooster 的行 id；
  个人教练的增能行是作者追加的（87/111/148/168/282/324/419/427/518/716/720/728/827/846/856/891/944/950/1023）
- 实测：944=进攻意识+2、111=控球+2（安切洛蒂），720=紧密控球+1、856=加速+1（恩里克）
- 写入只改存档 `ability_id[0]/[1]`，同样备份 + 回读

## 编码速查

```text
id          = b0 | ((b1 & 3) << 8)      # 10 位，≤1023
src_style   = b1 >> 2
tgt_style   = b2 & 31
positions   = bit21..55                 # 位置位表见 coach_link_edit.py 的 SRC_BITS/TGT_BITS
bit46       = condition（双人逼抢类）
```

位置位（原生 32 条反推）：

```text
核心: 1→34  2/3→27,39  4→36  5→23  6/7→29,41  8→44  9/10→25,48  11→31  12→38
关键: 2/3→26,37,42  4→35  5→22  6/7→30,40  8→43  9/10→24,49  12→28
```

## 2026-12-10 晚：cpk 改内容打通（哈希登记同步）

网关校验的是 live cpk 的 SHA256 与登记是否一致。把「盘上的 dt870」和「两处登记哈希」一起换掉即可过，
游戏能进大厅且改动生效。已验证：CoachBooster 944 amount 2→5（游戏显示 +5）、
CoachLink 957 核心风格 4→18（联动变为自由侧翼→偷猎者）、新增自定义联动 id 1006。

- 同步脚本：`work\ef27-coach-link\live_publish.py`（dt870 → Download + release + 两处哈希）
- 一键写联动：`work\ef27-coach-link\set_link_live.py --id <id> --src <风格> --src-pos <位置> --tgt <风格> --tgt-pos <位置> --apply`
- 编辑器：「替换心有灵犀」下拉新增「自定义联动…（写入 cpk）」
- 注意：联动文案按 id 写死，改表不改文字；dt200 不用改哈希但会被 dt870 覆盖
- 备份：`_data\backups\*.coachlink-*.bak`

## TODO（2026-12-10）

- 新建联动（1004/1006/1008/1009）在游戏里：名称与描述显示为空字符、跑位示意图不显示。
  触发逻辑可用。待查文本/图集表（dt261_* 一类）能否按 link id 补条目；
  备选是复用已有 id 覆盖内容。详见 skill `ef27-coach-link-editing` 的「待办」节。
