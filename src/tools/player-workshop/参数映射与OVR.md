# 球员参数映射与 OVR 公式（2026-12-11 实测）

> GUI 的「数值编辑」靠这篇：存档里的 `parameters` 数组就是游戏读的属性来源，OVR 由它重算。

## 1. 复盘：改存档到底生效什么

实验（测试卡 89055610056649，三张表同改 `uniform_number 9→77`、`_overall 86→99`）：

| 观察 | 结论 |
|---|---|
| 球衣号显示 77 | 存档是**活数据**，游戏读它 |
| OVR 仍 86 | `_overall` 只是缓存字段，**OVR 由 `parameters` 重算** |

历史快照对比（12-04 vs 现在，15447 张卡）：`managed_cards.payload` **0 张变化**；
`gameplayers.json` 有 12 张变化，变化键 = `games / goal / assist / parameters /
_careerplan_base_parameters / level_info / _level_training_curve / play_style / initial_booster_id_list`。

→ **三处 payload 的角色**：`managed_cards.payload` = 卡定义（静态）；`growth_members.payload` = 卡池候选；
`gameplayers.json` = **实例（游戏真读真写）**。要改数值，主线是 `gameplayers.json`。

## 2. `parameters` 下标 → 属性（147 长数组，属性在 14..40）

| 下标 | 属性 | 下标 | 属性 |
|---|---|---|---|
| 14 | offensiveAwareness 进攻意识 | 28 | curl 弧度 |
| 15 | defensiveAwareness 防守意识 | 29 | gkCatching（守门，非门将恒 40） |
| 16 | gkAwareness（门将，非门将恒 40） | 30 | gkClearing |
| 17 | dribbling 盘球 | 31 | gkReflexes |
| 18 | ballControl 控球 | 32 | gkReach |
| 19 | tightPossession 紧逼控球 | 33 | **未知**（非属性，值很小，如 3） |
| 20 | finishing 射门 | 34 | speed 速度 |
| 21 | lowPass 低传 | 35 | physicalContact 身体接触 |
| 22 | loftedPass 高传 | 36 | balance 平衡 |
| 23 | heading 头球 | 37 | kickingPower 踢球力量 |
| 24 | ballWinning 抢球 | 38 | acceleration 加速 |
| 25 | aggression 侵略性 | 39 | jump 跳跃 |
| 26 | defensiveEngagement 防守参与 | 40 | stamina 体力 |
| 27 | setPieceTaking 定位球 | | |

推导方式：`runtime\root\outputs\reference\external-attrs\*.json`（7093 张卡的具名属性）与存档 45 张
重叠卡逐个比对，26 个具名属性全部唯一定位（仅 5 个门将位因非门将恒 40 而并列于 16/29–32）。

## 3. OVR 公式

`runtime\root\outputs\reference\ovr_weights.json`：每个位置一组
`{abilities: {属性名: 权重}, intercept}`，`OVR = round(Σ 权重×属性 + intercept)`。

校验：45 张重叠卡里 **34 张完全一致**，11 张差 ±1（取整/隐藏项差异；`floor` 只有 22 张对 → 用 round）。

**实机复核（2026-12-11）**：把测试卡 `offensive_awareness/finishing` 改成 99、`speed` 改成 95，
游戏里 OVR 从 86 变成 **101**（公式按 CF 算 106、按 AMF 算 101）。说明：

- 属性改动**确实生效**（存档写 → 游戏重算），这是 GUI 数值编辑的前提；
- 公式只能当**预演参考（±5）**，游戏内数值才是准；位置权重可能还有隐藏项，别拿公式当判定。

## 4. 给 GUI 的结论

- 数值编辑 = 写 `gameplayers.json.parameters[14..40]`（三处 payload 同步更新，保持一致）。
- OVR 可**本地预演**（±1），改属性时界面能实时显示预计 OVR，不必开游戏试。
- 门将 5 个属性在非门将卡上恒为 40，界面按位置灰显。
- `_overall` / `level_info` 里的字段照写但别指望它们决定显示。
- 能力位已解（见 `技术路线.md` 的解析规则），记录与存档同时写；只有 `368..371` / `446..447` 未知，照抄模板。
