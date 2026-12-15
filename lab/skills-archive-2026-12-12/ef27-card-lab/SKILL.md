---
name: ef27-card-lab
description: ef27offline 造卡命令行（cardlab）：把自制工坊卡写进游戏真正读取的 dt870（Player.bin 400B + PlayerVariationDetail 168B）、同步三份副本与两处哈希登记、补存档三行；组件式重放，跨作者更新。
whenToUse: 要新造一张球员卡、把新卡号变成游戏里能显示的卡、作者更新后把自制卡补回来，或排查「脚本说成功但游戏里没这张卡 / 卡在列表里但空白」时。
---

> 技能目录：[`../README.md`](../README.md)。跨领域按职责边界选主文档。
> 工具在 `work\ef27-card-lab\`；证据与考古在 `ef27-self-made-workshop-card`；
> 卡面在 `ef27-card-face`（自制卡 5 层模式，v0.10.9 起 GUI 支持）。

# ef27 造卡机（cardlab v0.1）

## 一分钟结论

**新卡号要游戏认，必须同时做三层**（缺一层就空白/默认值）：

1. **cpk**：`dt870_console_win.cpk` 的 `common/etc/pesdb/Player.bin` 插一条 400 B（克隆模板卡、改 `+8` 卡号与
   `88/149/210/271/332` 名字位段），`PlayerVariationDetail.bin` 追加一槽 168 B；
2. **发布**：`game\cpk` → `Download` + release 目录三份同步，改写 `pc-installed.json` 与 release `manifest.json`
   的 `live_cpk_sha256` / `live_source_sha256` / `live_cpk_bytes`（走 `base\libs\live_publish.py`）；
3. **存档**：`managed_cards`（`published-record:<id>`）+ `growth_members`（serial 0）+ `gameplayers`（实例，
   serial 由 `base\libs\savekit.py` 分配并推进 `growth_state.serial`）。

## 用法

```
cardlab.cmd add --name "ZHANG SAN" [--short ZHANGSAN] [--template 卡号] [--person N] [--no-save] [--dry-run]
cardlab.cmd adopt <卡号>       # 把已存在的自制卡登记成组件
cardlab.cmd list / status / verify
cardlab.cmd remove <卡号>      # cpk + 存档一起删（--keep-save 只删 cpk）
cardlab.cmd apply              # 作者更新整包换掉 dt870 后，把组件重放回去
```

前置：游戏与 8086 网关**完全退出**；`add` 会自动备份 cpk（`_data\backups\card-lab\`）和存档。

## 组件（跨作者更新）

`work\ef27-card-lab\components\card-<卡号>.json`，格式 `ef27-card-component-v1`：

```json
{"format":"ef27-card-component-v1","id":"card-89055610056649","card_id":89055610056649,
 "name":"Test Clone","short":"CLONE","template":89055610058935,
 "style":80,"agent":4078,"person":45001,"version":1,"enabled":true}
```

`apply` 只读组件、按模板卡重新克隆；模板卡被更新掉时自动换同设计同 agent 的另一张工坊卡。
**不保存改好的包**，所以作者更新后一条命令回来。

## 边界

- **名字只能 ASCII**（`Player.bin` 名字是定长 ASCII 字段；中文用拼音/英文）。
- **数值改不了**：新卡是整条克隆模板卡（OVR/位置/国籍/技能都跟模板）；`+16..+88` 字段语义未解。
- **卡面**：card-lab 不管卡面；要显示立绘用卡面重绘的「自制卡」模式（5 层 × 2 目录，见 `ef27-card-face` §3.7）。
- 写回后 dt870 会明显变大（36.8 MB → 约 42.3 MB，重压 `Player.bin` 的压缩率不同，功能无影响）。
- **`reapply --rebuild` 是雷**：`local_mods` 的基线里没有 card-lab 的卡，rebuild 会把它们冲掉；普通 `apply` 安全。
- 没有 AES/密钥需求；`native_cpk.pyd` + `live_publish` 就够。

## 排错

| 现象 | 先查 |
|---|---|
| 启动提示「需要更新」 | 三份 cpk 是否同一哈希、两处登记是否改全 |
| 卡在球队列表但面/数据空白 | cpk 两张表有没有这张卡（`verify`）；模板卡是否还在 |
| 卡根本不出现 | 存档三行是否齐（`list` 的 定义/实例 列） |
| 加进去升不了级 | 实例 `gameplayer_id.serial` 是否等于行 serial（`verify` 会报） |

## 实测（2026-12-11）

`add → verify → remove` 全过；模拟作者更新（从 cpk 删掉、组件保留）后 `apply` 重放并 `verify` 通过；
用户实机确认名字/数值正常显示。版本：工具 0.1，适配养成版 v2.1。
