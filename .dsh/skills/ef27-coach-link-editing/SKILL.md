---
name: ef27-coach-link-editing
description: ef27offline 教练联动（心有灵犀）与增能：教练修改器 v0.5.1（战术/增能/联动/头像）、三种改法、cpk 表结构与发布链、自定义联动区间、验证回滚；含原逆向篇的编码事实。
whenToUse: 要换教练 Link1/Link2、换/加增能、新建自定义联动、改战术，或排查「改了没生效 / 被网关拦 / 编辑器提示不在联动表里」时。
---

# 教练联动 / 增能（操作 + 编码）

> **V3 状态（2026-12-14）**：V3 工作环境是 `E:\PlayniteLibrary\common\Efb27Offine`。`coach_store` 的存档写入、
> 组件重放与 `live_publish` 已在隔离游戏根/存档副本验证；**游戏内效果已于 2026-12-15 验收**。
> `导出头像.py` 与 `portrait.png_for()` 已适配 V3：key 用环境变量/本工作区 `.dsh\skills` 回退（不访问 V2），缺缓存时按需 cue4parse 导出单张；
> `_data\cue` 已用 V3 刷新为 288 张（旧 281 张在 `_data\cue-v2-backup-20261214-2127`）。详见
> `work\V3迁移_阶段记录.md`。
> **当前 V3 存档（2026-12-14 实测）**：`coaches` 表 93 行（不是迁移记录里的 86）；恩里克 `607162`、安切洛蒂 `933736`、弗格森 `989711`、贝尼特斯 `736020`、米卢蒂诺维奇 `927160` 这 5 位作者个人教练都在，`ability_id` 均为 4 位。
> **TODO（不计入本次迁移，2026-12-14 未定位）**：用户称教练增能槽有 3 个，但当前数据只找到 2 个增能槽；第 3 项存储位置未定位，见 §8。

> 工具 `work\ef27-coach-editor\`（v0.5.1，入口 `打开教练修改器.cmd`）：`app\coach_editor.py`（界面）+
> `coach_store.py`（数据/存档/cpk）+ `portrait.py`（头像）+ `app\vendor\`（live_publish / local_mods / coach_link_edit）。
> 原 `ef27-coach-link` 已并入：`live_publish` 在 `ef27-base\libs`，编辑逻辑在 `app\vendor\`，探测脚本在
> `ef27-lab\coach-link-probes\`。编码细节的全文见 `HISTORY.md`。

## 1. 三张表（dt870 里游戏真正读的那份）

| 表 | 结构 | 用途 |
|---|---|---|
| `Coach.bin` | 176 B/教练 | 教练本体；4 个 10-bit 槽位 bits 160/148/128/138 = [增能1, 增能2, Link1, Link2]（与存档 `ability_id` 对应） |
| `CoachLink.bin` | 8 B/条 | 联动定义：源风格+位置 → 目标风格+位置（+条件位） |
| `CoachBooster.bin` | 4 B/条（id 10 bit + amount 5 bit + attribute 5 bit；高 12 bit 为 0） | 增能定义：id / 加成量 / 属性下标；V3 `dt870` 当前 73 条（含作者追加行） |

- `dt200` 是基础包、**改它不用改哈希但会被 `dt870` 覆盖**——要生效必须改 `dt870` 并走发布链。
- 文案（联动名/描述）**按 id 写死**在客户端，改表不改字；验收看触发条件与数字，不看文字。

## 2. 三种改法（按风险从低到高）

1. **只改存档**（`data\gateway\my-team.sqlite3` 里教练记录的联动词段）：不动 cpk、不碰哈希；
   只影响这一档，换档就没了。
2. **改 cpk 表 + 发布**（持久、所有人都生效）：改 `dt870` → `ef27-base\libs\live_publish.py` 同步三份 +
   两处登记（`Download`、release 目录、`pc-installed.json`、release `manifest.json`）。**必须先完全退出游戏与网关**。
3. **编辑器「自定义联动/增能」**：写 `work\ef27-base\libs\components\<id>.json`（只记意图），由
   `local_mods.apply()` 重放并发布；作者更新覆盖 dt870 后能补回来。新建 id 区间默认 **1010–1020**（锁定）。

`set_link_live.py`（在 `app\vendor\`）是「一条命令写联动并发布」的现成脚本。

## 3. 编码要点（原逆向篇精简）

- 位置：`GK, CB, LB, RB, DMF, CMF, LMF, RMF, AMF, LWF, RWF, SS, CF`（0–12），记录里是位域；
- 一条联动的 8 字节 = 源风格/源位置/目标风格/目标位置 + 条件标志；
- 增能 = `(id, amount, attr)`：`attr` 是属性下标（对应 `progression_catalog.json`）；
- 生效优先级：存档里的槽位 > cpk 默认；同 id 定义改了，已存档的实例不会自动跟着变（除重放槽位）。

## 4. 编辑器（v0.5.1）

页签：战术 / 增能 / 联动 / 头像预览。修改走滚动列表 + 「只改我自己加的」开关；新建走编号区间
（默认 1010–1020，锁定，避免和原版/别人撞号）。头像靠 cue4parse 导出：V2 旧环境是 `GAME_UE4_26`，
V3 由 `cue_env` 自动选 `GAME_UE5_7` + usmap。

## 5. 验证

1. 启动游戏前确认三份 cpk 同哈希、两处登记已改（`live_publish` 会报）；
2. 进游戏教练详情页看联动/增能是否变化（看数值与触发条件）；
3. 不生效先查：改的是不是 dt870、槽位有没有写进 `Coach.bin`、存档里的槽位是否覆盖了 cpk。

## 6. 回滚

- 组件式：删/停用对应 `components\<id>.json`，再 `reapply`（或编辑器里恢复默认槽位）；
- 直接改表：用 `_data\backups\` 里的 `dt870_console_win.cpk.*.bak` 覆盖回去，再发布一次（三份 + 两处登记）。
- **`reapply --rebuild` 会从基线重建、把非组件的改动冲掉**（例如 card-lab 造的卡），别随手跑。

## 7. 坑

- 改 cpk 不动哈希登记 → 启动提示「需要更新」并卡住；这是最常见的翻车点。
- 作者更新会整包换 dt870：组件重放能补回自定义项，但直接改表的内容要重做。
- 编辑器提示「不在联动表里」= id 超过原表范围且没有对应定义；先建定义再挂。

## 8. 第三增能槽（TODO，不计入本次迁移）

- 用户称游戏内教练有 **3 个增能槽**：
  - 恩里克 `607162`：控球+2、紧密控球+2、加速+2
  - 安切洛蒂 `933736`：进攻意识+2、控球+2、射门+2
- 当前工具只认存档 `ability_id` 4 位 = [增能1, 增能2, Link1, Link2]：
  - 恩里克 `[720, 856, 1004, 565]`：720=控球+2、856=紧密控球+2，1004/565 是联动
  - 安切洛蒂 `[944, 111, 493, 924]`：944=进攻意识+2、111=控球+2，493/924 是联动
- 若第三项也是 `CoachBooster.bin` id，按效果反推唯一候选：
  - 加速+2 → **419**（作者追加行，amount=2，attr=16）
  - 射门+2 → **33**（原生行，amount=2，attr=7）
- 已查、**没有**发现 419/33 或任何 5 位/额外槽的位置：
  1. 存档 `coaches` JSON：全部 90 个存档文件只出现标准字段；93 位教练 `ability_id` 全为 4 位；无重复键/额外键；`initial_base_team_id`（恩里克 108、安切洛蒂 0）、`age`、`sell_gp`、`type`、战术都不匹配。
  2. `Coach.bin`：只有 4 个槽位；恩里克/安切洛蒂的记录在任何位偏移都搜不到 419/33（10-bit 窗口）；无同名重复记录。
  3. `CoachBooster.bin`：419/33 只是定义行，高 12 bit 全 0，没有任何教练指向它们。
  4. 其余表：`CoachTactics.bin`/`CoachTacticsFormation.bin` 为空；`CoachDeleteList.bin` 是删除表；`CoachVariationDetail.bin` 是 27 条 Manager Pack 名称；`squads`/`growth_*` 也只有 4 位 `ability_id`。
  5. 作者侧：`team-identities.json` 的 `coach_boosters` 只有 `slot0/slot1`；`Trians\efb27-player-editor\coaches.json` 是 4 位；游戏 exe 只有 `uiCoachBoosterSlot_1/2`；`native-coach-layout.json` 只有 4 个槽位。
- 结论：**不知道第 3 个增能存在哪个字段**；按用户要求，不确定就马上停并问用户（用户答“游戏内”可见，但未给具体界面/字段）。**不要自行改 `coach_store.py` / `coach_editor.py` 的槽位模型，等用户给出处。**

## 9. 历史

原 `ef27-coach-link-editing` 全文、逆向篇（位域/位置表/旧实验）、1006–1009 自定义联动实验记录、逐条 changes 表，
都在 `HISTORY.md`。
