# EF27-Studio

面向 Windows 的 eFootball 离线编辑工具集，适用于 eFootball 6.2（UE 5.7）养成版。

> 应作者要求，球员工坊不予发布。

## 工具入口

| 工具 | 用途 | 启动文件 |
| --- | --- | --- |
| [加卡器](src/tools/add-card/) | 添加模板卡、管理持有实例 | 打开加卡器.cmd |
| [卡面重绘](src/tools/card-redraw/) | 调整卡面和预览效果 | 打开卡面重绘.cmd |
| [教练修改器](src/tools/coach-editor/) | 编辑战术、增能和联动 | 打开教练修改器.cmd |
| [Studio](src/tools/studio/) | 环境检查与打包 | cli.py |

## 本地准备

1. 使用自己的游戏安装目录和配套 Python 环境。此仓库提供源码，不含游戏本体、存档、密钥或外部工具的可执行文件。
2. 参考 [路径配置示例](config/studio.example.toml) 创建本地文件 `config/studio.toml`，设置游戏目录，并按需准备 [依赖清单](config/dependencies.json) 中的外部工具。
3. 在启动工具的终端设置 `EF27_GAME_ROOT`，或根据工具提示选择游戏根目录。部分资源功能依赖额外的本地配置，公开版不提供内部手册。
4. 修改存档或游戏资源前，退出游戏和网关并备份原始数据。建议先在隔离副本中验证。

请勿在提交、问题报告或截图中包含本机路径、密钥、存档或个人配置。
