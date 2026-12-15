---
name: ef27-card-pool
description: ef27offline 卡池数据：入池、新建金币池、`serial=0` 候选语义、三表事务与验证。
whenToUse: 要往招募池里加卡、新建/改卡池（人数/价格/放回/权重）、查某卡在不在池里，或排查「入池后游戏里看不到」时。
---

# 卡池（入池 / 建池）

> **V3 状态（2026-12-14）**：本轮未迁移/验证卡池入池和建池流程；V2 的脚本/索引不要直接当 V3 结论用。
> V3 已读到的关键表：managed_cards 15,662 行；是否入池/权重仍以当前 V3 存档和实际脚本为准。

> 原始资料（别人给的《自制卡和卡池》原文 + 完整脚本）在 `HISTORY.md`；本机只核对过表结构与数据，
> **真正跑过入池脚本的是原作者，第一次用先 `preview`**。

## 1. 两条路别混

| 目的 | 靠什么 |
|---|---|
| 已有卡放进池 / 新池 | 改 SQLite（本文）——需要完整卡号 + 源池候选 payload + 目标池 ID |
| 造全新卡号 / 换一套资源 | 不是卡池的事：`ef27-card-lab`（造卡）+ `ef27-card-face`（卡面） |

## 2. 核心语义：`serial=0` 只属于「池候选」

- `growth_members.payload`（候选）：`gameplayer_id.serial` **必须是 0**（原版脚本会校验，非 0 直接拒）。
- `gameplayers`（实例）：`gameplayer_id = {"id": 卡号, "serial": 行 serial}`——写 0 会「能显示、升不了级」
  （网关 `GrowthError: 该球员尚未签下`），见 `ef27-add-card`。
- 完整卡号 = 一张具体版本的卡；同一球员不同版本卡号不同。

## 3. 表

| 表 | 关键字段 | 说明 |
|---|---|---|
| `growth_pools` | `id, agent_id, name, activity, enabled` | `agent_id` 唯一；`activity=0` = 普通金币池 |
| `growth_members` | `pool, card, payload` | 池成员；payload 是候选 JSON（serial=0） |
| `growth_state` | `key, value` | `pool-settings:<池ID>`：抽数/价格/放回/权重/banner/pack_uuid… |
| `managed_cards` | `card_id, payload, card_type…` | 候选目录，用于核对卡号/卡型 |
| `excluded_catalog_ids` | `card_id, reason` | 排除名单——被排除的卡不要入池 |
| `gameplayers` / `growth_consumed` | `(id,serial)` / `(pool,card,acquired_at)` | 实例 / 抽取记录；**入池不动这两张** |

`pool-settings` 的 `draw_counts` 每个数量对应 `draw_prices` 一个键（`[1,10]` ↔ `{"1":0,"10":0}`），
`replacement` = 放回，`weights` 按卡号给权重。

## 4. 入池流程（先 preview 再 apply）

1. 退游戏 + 网关；用副本或先备份（`my-team.before-<时间戳>.sqlite3`）；
2. 校验：目标池存在、卡不在排除名单、源池有该卡、候选 payload 格式（`id` 对、`serial=0`、147 个 int、
   有 `level_info`）、目标池没有重复；
3. 单事务 `INSERT INTO growth_members(pool,card,payload)`，写完 `PRAGMA integrity_check`；
4. 验证：目标池计数 +1、`gameplayers` 不变、池内卡片能抽到。

完整可运行脚本（含备份/预览模式）已归档到 `HISTORY.md`，拷出来改 4 个变量即可。

## 5. 新建金币池（三张表一个事务）

`growth_pools` 插一行 → `growth_state` 写 `pool-settings:<id>`（banner/价格/抽数/放回/权重）→
`growth_members` 批量插候选（同样 `serial=0`）。任何一步失败整事务回滚。

## 6. 坑

- **先 preview**：本机没实际跑过对方脚本，直接 apply 前先看计划输出。
- 排除名单（`excluded_catalog_ids`）与 `PlayerDeleteList.bin` 都要查；被排除的卡入了池也不显示。
- `growth-catalogue.json` 是目录来源，原版同步可能重建名单，入池后核对一次。
- 池候选与实例 payload 不能混用（见 §2）。

## 7. 历史

原文、完整脚本、字段实测记录（8 个池 / 11,425 条成员 / 6 条排除）见 `HISTORY.md`。
