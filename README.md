# EF27-Studio

ef27 养成版离线改包工具集（V3 / eFootball 6.2 / UE5.7）。

## 目录

```text
EF27-Studio\
├─ README.md / AGENT.md
├─ .dsh\skills\           唯一入口 skill（任务路由；保留工具读取的 AES key）
├─ docs\                  现行文档 + archive\ 历史归档
├─ src\
│  ├─ tools\              可独立运行/发行的工具
│  │  ├─ add-card\        加卡器
│  │  ├─ card-redraw\     卡面重绘
│  │  ├─ coach-editor\    教练修改器
│  │  ├─ player-workshop\ 球员工坊
│  │  └─ studio\          Studio 统一管理（doctor / release）
│  ├─ shared\
│  │  └─ base\            共享底座（card-render / mod-pack / movie-pack / libs / bin）
│  └─ research\           历史探针与归档，不进发行
├─ config\                Studio 配置
├─ data\                  根级运行数据/备份（不进 git）
├─ dist\                  发行包产物（不进 git）
└─ root-path.txt          本机游戏根配置（不进 git）
```

## 文档入口

- 当前待办：`docs\TODO.md`
- 架构与依赖：`docs\架构与依赖.md`
- 资源依赖：`docs\资源依赖.md`
- V3 迁移状态/覆盖率（已归档）：`docs\archive\V3迁移_状态与覆盖率.md`
- Studio 接口：`docs\Studio管理接口.md`
- 历史：`docs\archive\`
- Agent 规则：`AGENT.md`

## 环境与根路径

- 游戏环境（本机）：`E:\PlayniteLibrary\common\Efb27Offine`（eFootball 6.2 / UE5.7）。
- 游戏根由 `root-path.txt` 提供：根目录一份，各工具目录内也各有一份（都不进 git）。
- 解析顺序：环境变量 `EF27_GAME_ROOT`（或工具专用变量）→ 工具目录 `root-path.txt` → 根目录 `root-path.txt` → 报错。
- 共享底座、缓存、备份、发行产物都在 `EF27-Studio` 下；游戏存档、CPK、`game\`、`studio\tools`、`runtime` 仍从游戏根读取。
- 工具只依赖 `src\shared\base`，工具之间零依赖；每个工具可单独启动、单独打包、单独发行。

## 常用入口

```text
src\tools\add-card\打开加卡器.cmd
src\tools\card-redraw\打开卡面重绘.cmd
src\tools\coach-editor\打开教练修改器.cmd
src\tools\player-workshop\打开球员工坊.cmd
src\tools\player-workshop\工坊CLI.cmd --version
```

命令行等价：用游戏自带 `python\python.exe -B` 运行各入口脚本。

## 数据与产物

- `data\`：根级备份、local-mods 状态等。
- `dist\`：各工具发行 ZIP；当前 Release 不生成解压副本或 manifest，历史产物保留。
- 每个工具自己的 `_data\`、`cache\`、`backups\` 仍留在工具目录内，均不进 git / 发行包。
- `src\research\` 是历史探针存档，路径可能仍是旧布局，按需手动更新，不进入发行包。

## 安全提示

完整规则见 `AGENT.md`。写 CPK/存档前先完全退出游戏与网关并备份；AES key 只从环境变量或主 skill 手册读取；读图、截图、贴预览图前先确认。
