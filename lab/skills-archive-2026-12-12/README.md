# dsh skills 导航

这些技能服务于 ef27offline 工作区。先按任务选择一个主技能；只有遇到跨域步骤时再跟随其“相关技能”链接。涉及数据事实冲突时，以各技能明确标注的权威来源为准。

## 任务入口

| 任务 | 主技能 | 范围 |
|---|---|---|
| 全局约定、工作区、变更边界 | [ef27-growth-modding](ef27-growth-modding/SKILL.md) | 总入口、成本与工作区纪律、目录导航 |
| 判断卡种、资源和槽位 | [ef27-card-types-render](ef27-card-types-render/SKILL.md) | 编码判定、资源优先级、卡框和槽位职责 |
| 预览或制作完整卡面、动态层 | [ef27-card-face](ef27-card-face/SKILL.md) | 具体层名、渲染、动效、自制卡 5 层模式与卡面工具（原 card-tool 已并入 tools） |
| 给官方卡换头像 | [ef27-official-card-route](ef27-official-card-route/SKILL.md) | `~mods` 主路线与原生容器备选路线 |
| 操作工坊 171 张卡的专用换图工具 | [ef27-card-art-tool](ef27-card-art-tool/SKILL.md) | 换卡面 v1.0（已并入卡面重绘 tools）；不涵盖官方卡 |
| 导出游戏资源 | [ef27-cue4parse-export](ef27-cue4parse-export/SKILL.md) | CUE4Parse 只读用法与约束 |
| IoStore 容器实现细节 | [ef27-container-format](ef27-container-format/SKILL.md) | TOC、AES 和容器格式 |
| 加卡和球队实例存档 | [ef27-add-card](ef27-add-card/SKILL.md) | 数据、CLI/GUI、实例语义与排错 |
| 制作或审查加卡器发行包 | [ef27-add-card-release](ef27-add-card-release/SKILL.md) | 打包依赖、发行步骤与验证 |
| 命令行造一张新卡 / 重放 | [ef27-card-lab](ef27-card-lab/SKILL.md) | 写 dt870 主表 + 发布 + 存档、组件式重放；卡面交给 `ef27-card-face` 的自制卡模式 |
| 造卡考古 / 证据链 | [ef27-self-made-workshop-card](ef27-self-made-workshop-card/SKILL.md) | 12-03/12-04「只写存档不认」的证据、发布足迹、存档 SQL 与回滚；动手造卡看 ef27-card-lab |
| 卡池入池或建池 | [ef27-card-pool](ef27-card-pool/SKILL.md) | 池表、事务和验证 |
| 改教练联动 / 增能 / 战术 | [ef27-coach-link-editing](ef27-coach-link-editing/SKILL.md) | 独立「教练修改器」v0.5.1（战术/增能/联动/头像）、组件化跨更新、改 cpk 与哈希登记同步、验证回滚 |
| 联动/增能编码与逆向 | [efootball-coach-link-reverse-engineering-skill.md](efootball-coach-link-reverse-engineering-skill.md) | CoachLink/CoachBooster 位域、位置位表、旧实验证据 |

## 职责边界

- **卡种与资源事实**集中维护在 `ef27-card-types-render`；卡面工具文档引用这些规则，不另造优先级。
- **容器格式**集中维护在 `ef27-container-format`；路线选择与操作流程归 `ef27-official-card-route`。
- **只读导出**归 `ef27-cue4parse-export`；需要写入容器时转到官方卡路线或容器格式技能。
- **加卡源代码规则**归 `ef27-add-card`；发行包副本适配与打包归 `ef27-add-card-release`。
- **教练联动/增能**：`ef27-coach-link-editing` 管「怎么改、怎么发、怎么验」；编码与逆向事实只在
  `efootball-coach-link-reverse-engineering` 维护。改 cpk 必须同步哈希登记（见 `ef27-growth-modding` 的
  「网关完整性校验」节）。
- 版本日志和旧验收记录放在同目录的 `HISTORY.md`；执行时先按 `SKILL.md` 当前规则操作，只有需要追溯原因或历史结果时再读日志。
