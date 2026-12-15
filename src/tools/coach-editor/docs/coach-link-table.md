# CoachLink.bin 解码表（dt200/dt870 通用）

记录 8 字节：`id = b0 | ((b1&3)<<8)`，`source_style = b1>>2`，`target_style = b2&31`，位置字段 = bit21..55。

> 原始版 `originals\dt200_console_all.cpk` 的 CoachLink.bin **只有 32 条**（256 字节）；
> 现在游戏里的 49 条是作者自己补的 17 条（445/489/493/565/612/623/676/727/750/777/801/817/924/953/957/967/1004）。
> 下表的 `base` = 原生 32 条，`追加` = 作者补充。
>
> 位含义：`bit46` 是原生字段，仅出现在 18/22/29 三条，正好对应
> `native-coach-links.json` 里 `condition_mode=1` 的三条（双人逼抢类）。
> `bit32`（489/777/817）和 `bit45`（967）只出现在作者补充的记录里，
> 原生 32 条没有对应样本，因此没有原生语义可校验，按作者数据对待即可。

| Link ID | 核心风格 | 关键球员风格 | 核心位置 | 关键位置 | 备注 |
|---:|---|---|---|---|---|
| 1 | 20 指挥官 (Orchestrator) | 1 偷猎者 (Goal Poacher) | DMF | CF | base |
| 2 | 20 指挥官 (Orchestrator) | 4 高产翼锋 (Prolific Winger) | CMF | LWF/RWF | base |
| 3 | 14 有创意的中场指挥官 (Creative Playmaker) | 11 进攻型后卫 (Attacking Full-back) | LWF/RWF | LB/RB | base |
| 4 | 14 有创意的中场指挥官 (Creative Playmaker) | 6 影子前锋 (Hole Player) | AMF | LMF/RMF | base |
| 5 | 19 传中专家 (Cross Specialist) | 3 禁区之狐 (Fox in the Box) | LMF/RMF | CF | base |
| 6 | 11 进攻型后卫 (Attacking Full-back) | 3 禁区之狐 (Fox in the Box) | LB/RB | CF | base |
| 7 | 15 组织大师 (Build Up) | 4 高产翼锋 (Prolific Winger) | CB | LWF/RWF | base |
| 8 | 7 全能中场 (Box-to-Box) | 1 偷猎者 (Goal Poacher) | CMF | CF | base |
| 9 | 14 有创意的中场指挥官 (Creative Playmaker) | 4 高产翼锋 (Prolific Winger) | AMF | LWF/RWF | base |
| 10 | 14 有创意的中场指挥官 (Creative Playmaker) | 1 偷猎者 (Goal Poacher) | AMF | CF | base |
| 11 | 14 有创意的中场指挥官 (Creative Playmaker) | 1 偷猎者 (Goal Poacher) | LWF/RWF | CF | base |
| 12 | 4 高产翼锋 (Prolific Winger) | 3 禁区之狐 (Fox in the Box) | LWF/RWF | CF | base |
| 13 | 4 高产翼锋 (Prolific Winger) | 22 站桩式中锋 (Target Man) | LWF/RWF | CF | base |
| 14 | 4 高产翼锋 (Prolific Winger) | 13 组织型前锋 (Deep-lying Forward) | LWF/RWF | CF | base |
| 15 | 6 影子前锋 (Hole Player) | 1 偷猎者 (Goal Poacher) | SS | CF | base |
| 16 | 14 有创意的中场指挥官 (Creative Playmaker) | 3 禁区之狐 (Fox in the Box) | LMF/RMF | CF | base |
| 17 | 13 组织型前锋 (Deep-lying Forward) | 5 传统十号位置 (Classic No. 10) | CF | AMF | base |
| 18 | 9 破坏型中场 (The Destroyer) | 9 破坏型中场 (The Destroyer) | CMF | CMF | base 未知位 [46] |
| 19 | 13 组织型前锋 (Deep-lying Forward) | 6 影子前锋 (Hole Player) | CF | AMF | base |
| 20 | 13 组织型前锋 (Deep-lying Forward) | 3 禁区之狐 (Fox in the Box) | CF | CF | base |
| 21 | 13 组织型前锋 (Deep-lying Forward) | 22 站桩式中锋 (Target Man) | CF | CF | base |
| 22 | 9 破坏型中场 (The Destroyer) | 9 破坏型中场 (The Destroyer) | DMF | DMF | base 未知位 [46] |
| 23 | 13 组织型前锋 (Deep-lying Forward) | 6 影子前锋 (Hole Player) | CF | CMF | base |
| 24 | 13 组织型前锋 (Deep-lying Forward) | 5 传统十号位置 (Classic No. 10) | SS | CMF | base |
| 25 | 13 组织型前锋 (Deep-lying Forward) | 6 影子前锋 (Hole Player) | SS | AMF | base |
| 26 | 13 组织型前锋 (Deep-lying Forward) | 6 影子前锋 (Hole Player) | SS | CMF | base |
| 27 | 13 组织型前锋 (Deep-lying Forward) | 3 禁区之狐 (Fox in the Box) | SS | CF | base |
| 28 | 13 组织型前锋 (Deep-lying Forward) | 22 站桩式中锋 (Target Man) | SS | CF | base |
| 29 | 9 破坏型中场 (The Destroyer) | 9 破坏型中场 (The Destroyer) | CMF | DMF | base 未知位 [46] |
| 30 | 19 传中专家 (Cross Specialist) | 22 站桩式中锋 (Target Man) | LWF/RWF | CF | base |
| 31 | 5 传统十号位置 (Classic No. 10) | 3 禁区之狐 (Fox in the Box) | SS | CF | base |
| 32 | 5 传统十号位置 (Classic No. 10) | 1 偷猎者 (Goal Poacher) | AMF | CF | base |
| 445 | 7 全能中场 (Box-to-Box) | 11 进攻型后卫 (Attacking Full-back) | CMF | LB/RB | 追加 具名联动 |
| 489 | 20 指挥官 (Orchestrator) | 1 偷猎者 (Goal Poacher) | DMF/CMF | CF | 追加 未知位 [32] 具名联动 |
| 493 | 14 有创意的中场指挥官 (Creative Playmaker) | 1 偷猎者 (Goal Poacher) | AMF | CF | 追加 具名联动 |
| 565 | 4 高产翼锋 (Prolific Winger) | 1 偷猎者 (Goal Poacher) | LWF/RWF | CF | 追加 具名联动 |
| 612 | 7 全能中场 (Box-to-Box) | 8 靠山 (Anchor Man) | CMF | CMF | 追加 未知位 [46] 具名联动 |
| 623 | 7 全能中场 (Box-to-Box) | 18 自由侧翼 (Roaming Flank) | DMF/CMF | LMF/RMF | 追加 具名联动 |
| 676 | 14 有创意的中场指挥官 (Creative Playmaker) | 1 偷猎者 (Goal Poacher) | AMF | CF | 追加 具名联动 |
| 727 | 6 影子前锋 (Hole Player) | 6 影子前锋 (Hole Player) | AMF | LMF/RMF | 追加 具名联动 |
| 750 | 7 全能中场 (Box-to-Box) | 18 自由侧翼 (Roaming Flank) | DMF/CMF | LMF/RMF | 追加 具名联动 |
| 777 | 6 影子前锋 (Hole Player) | 13 组织型前锋 (Deep-lying Forward) | LMF/RMF | CF | 追加 未知位 [32] 具名联动 |
| 801 | 14 有创意的中场指挥官 (Creative Playmaker) | 1 偷猎者 (Goal Poacher) | AMF | CF | 追加 具名联动 |
| 817 | 20 指挥官 (Orchestrator) | 1 偷猎者 (Goal Poacher) | DMF/CMF | CF | 追加 未知位 [32] 具名联动 |
| 924 | 7 全能中场 (Box-to-Box) | 11 进攻型后卫 (Attacking Full-back) | CMF | LB/RB | 追加 具名联动 |
| 953 | 20 指挥官 (Orchestrator) | 6 影子前锋 (Hole Player) | DMF/CMF | LMF/RMF | 追加 具名联动 |
| 957 | 4 高产翼锋 (Prolific Winger) | 1 偷猎者 (Goal Poacher) | LWF/RWF | CF | 追加 具名联动 |
| 967 | 16 进攻型守门员 (Attacking GK) | 6 影子前锋 (Hole Player) | - | LWF/RWF | 追加 未知位 [45] 具名联动 |
| 1004 | 14 有创意的中场指挥官 (Creative Playmaker) | 1 偷猎者 (Goal Poacher) | LWF/RWF | CF | 追加 具名联动 |

## 个人教练（10 人）联动槽位

| coach_id | Link1 (:0) | Link2 (:1) |
|---:|---|---|
| 607162 | 1004 | 565 |
| 638557 | 967 | 612 |
| 700226 | 676 | 445 |
| 703538 | 727 | - |
| 736020 | 817 | 750 |
| 821220 | - | 801 |
| 933736 | 493 | 924 |
| 989711 | 953 | 777 |