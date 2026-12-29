# 卡面重绘

官方卡 / 自制卡的卡面图层替换与出包工具；GUI 与 CLI 共用 `build.py` 出 `~mods\CardFace` 容器。

## 入口

- GUI：双击 `打开卡面重绘.cmd`
- CLI：`python -B build.py --help`；常用检查 `python -B build.py <卡号> --check`
- 依赖：`src\shared\base\card-render`、`src\shared\base\mod-pack`、底座模板
- 发行：Studio Release，配置见 `release.json`，接口见 `docs\Studio管理接口.md`

## 当前文档

- 变更记录与历史用法：`CHANGELOG.md`
- GUI 选项 → 读取链路 → 生效范围：`选项与生效范围.md`
- 官方卡换头像/卡面的 A/B 路线：`docs\官方卡路线.md`
- 卡面视觉事实、层来源与优先级：`src\shared\base\docs\卡面与层.md`
- V3 迁移状态与验收记录（已归档）：`docs\archive\V3迁移_状态与覆盖率.md`

安全门与操作纪律见 `AGENT.md`（写 CPK/存档前退游戏与网关、先备份）。
