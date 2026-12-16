---
name: ef27-growth-modding
description: ef27 养成版改包工作流入口：按任务路由到 AGENT、docs 和工具目录（加卡、造卡、卡面、教练、卡池、容器），不承载事实手册。
whenToUse: 接到任何 ef27 工作区任务，或不知道应先读哪份文档时。
---

# ef27 养成版改包 · 入口

先读 Studio 根目录 `AGENT.md`：它是唯一规则源（接手顺序、路径、审批、红线、验证）。

## 按任务去读

| 任务 | 主入口 |
|---|---|
| V3 迁移状态 / 覆盖率（已归档） | `docs\archive\V3迁移_状态与覆盖率.md` |
| 待办 | `docs\TODO.md` |
| 架构 / 依赖方向 | `docs\架构与依赖.md` |
| 资源依赖 / 更新敏感性 | `docs\资源依赖.md` |
| Studio 配置 / doctor / release | `docs\Studio管理接口.md` |
| 加卡 / 修升级 | `src\tools\add-card\README.md` |
| 造卡 / 卡池 / 自制卡 | `src\tools\player-workshop\README.md`、`src\tools\player-workshop\技术路线.md`、`src\tools\player-workshop\卡池.md` |
| 卡面 / 渲染 / 官方卡路线 | `src\shared\base\docs\卡面与层.md`、`src\tools\card-redraw\docs\官方卡路线.md` |
| 教练联动 / 增能 | `src\tools\coach-editor\README.md`、`src\tools\coach-editor\docs\coach-link-table.md` |
| 容器 / 导出 | `src\shared\base\docs\容器与导出.md` |
| 工具用法 / 版本 | 对应 `src\tools\<tool>\README.md`；版本查 `release.json` / `--version`；记录见 CHANGELOG |
| 历史 | `docs\archive\` 或各工具 `HISTORY.md` |

除工具读取的 AES key 外，本文件只做路由与边界，不写事实、版本、CLI 清单和当前状态。

## AES 密钥（工具读取来源）

```text
0x4552D45005DFE94964893F4925EC747D3D591401E060ED8B3D58BE5721C81295
```
