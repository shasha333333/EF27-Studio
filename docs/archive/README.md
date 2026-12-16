# docs/archive

本目录只放**历史文档与快照**，不随新的目录结构更新正文路径；旧文档里的 `work\...`、失效 skill 名都保留原样，仅用于追溯。
归档副本中的 AES key 已脱敏为 `0x<redacted>`。

## 本目录内容

| 文件 | 说明 |
|---|---|
| `V3迁移_阶段记录.md` | V3 迁移三阶段过程、现场快照与工坊验收记录 |
| `V2.1到V3迁移兼容性测试记录.md` | V2.1→V3 工具兼容性测试与只读深测证据 |
| `V3迁移_状态与覆盖率.md` | V3 迁移状态与覆盖率（2026-12-16 归档；迁移范围标记全覆盖，剩余项转入 `docs\TODO.md`） |
| `现状评估报告.md` | Studio 统一管理立项评估、决策与实施报告 |
| `ef27-libs-方案.md` | 2026-12-11 一层依赖整改方案（已执行） |
| `efootball_v6.2_container_format_research.md` | V2.1→V3 外部资料整理（含推测与之后证伪项） |
| `card-redraw-更新包卡面-方案.md` | 更新包（Download\pc9xxx）卡面的历史方案与验证 |
| `card-redraw-待办-2026-12-11.md` | 卡面重绘旧待办原文；未完成项已并入 `docs\TODO.md` |
| `coach-editor-changes.md` | 教练联动修改历史与验证记录 |
| `player-workshop-技术路线-旧.md` | 球员工坊旧版简明路线；现行内容见 `src\tools\player-workshop\README.md` / `技术路线.md` |
| `skills-2026-12-16/` | 重构前 `.dsh\skills` 全量快照（8 个 SKILL + 8 个 HISTORY + README） |

## 现行文档对应

- 项目结构/依赖：`docs\架构与依赖.md`
- 资源依赖：`docs\资源依赖.md`
- 待办：`docs\TODO.md`
- V3 迁移状态/覆盖率：已归档为 `docs\archive\V3迁移_状态与覆盖率.md`

## 旧布局 → 现行路径（读历史文档时用）

| 历史路径 | 现行路径 |
|---|---|
| `work\ef27-add-card` | `src\tools\add-card` |
| `work\ef27-card-redraw` | `src\tools\card-redraw` |
| `work\ef27-coach-editor` | `src\tools\coach-editor` |
| `work\ef27-player-workshop` | `src\tools\player-workshop` |
| `work\ef27-card-lab` | `src\tools\player-workshop`（已并入） |
| `work\ef27-base` | `src\shared\base` |
| `work\ef27-lab` | `src\research` |
| `work\ef27-local-mods` | `src\shared\base\libs` |
| `work\ef27-coach-link` | 已并入 `src\tools\coach-editor` / `src\shared\base\libs` |
| `_dist` | `dist` |
| `work\项目依赖关系.md` | `docs\架构与依赖.md` |
| `work\项目资源依赖盘点_2026-12-15.md` | `docs\资源依赖.md` |
| `work\V2.1到V3环境差异与工具兼容覆盖率.md` | `docs\archive\V3迁移_状态与覆盖率.md`（原 `docs\当前状态与覆盖率.md`） |
| `work\V3迁移_阶段记录.md` | `docs\archive\V3迁移_阶段记录.md` |

旧 skill 名（`ef27-card-face`、`ef27-card-lab`、`ef27-container-format` 等）在新文档中已不再作为权威入口；对应内容分别按现行文档维护，原全文见 `skills-2026-12-16/`。
