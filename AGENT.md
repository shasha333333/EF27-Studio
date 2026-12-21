# EF27-Studio · Agent 工作规范

## 接手先读

1. `README.md`
2. `docs\TODO.md`
3. `docs\架构与依赖.md`
4. `docs\资源依赖.md`
5. `docs\Studio管理接口.md`（涉及 Studio 配置/Release 时）
6. 对应工具说明：`src\tools\<tool>\README.md`
7. 工具接口：`docs\工具接口文档.md`（CLI / Python / 文件接口）

历史过程、旧方案和旧实验在 `docs\archive\` 或各工具 `HISTORY.md`。

## 文档权威表

| 想知道 | 唯一入口 |
|---|---|
| 现在做什么 | `docs\TODO.md` |
| 项目结构、依赖方向、路径推导 | `docs\架构与依赖.md` |
| 游戏资源来源、刷新与敏感性 | `docs\资源依赖.md` |
| V3 迁移状态与覆盖率（已归档） | `docs\archive\V3迁移_状态与覆盖率.md` |
| Studio 配置、依赖清单、doctor、release | `docs\Studio管理接口.md` + `config/` + 各工具 `release.json` |
| 某工具怎么用、行为、约束 | `src\tools\<tool>\README.md` |
| 工具版本/参数 | `release.json`、`--version`、`--help`；版本记录看 `CHANGELOG.md` |
| 跨工具领域事实（卡面、容器、serial 等） | `src\shared\base\docs\` 或实现它的共享模块目录 |
| 历史为什么这样 | `docs\archive\`、工具 `HISTORY.md` |

## 事实归属规则

- `.dsh\skills` 只做入口路由；**不写事实、版本、CLI 清单、当前状态，也不放 HISTORY**。
- 主 skill 文件中的 AES key 是工具现有读取路径，原地保留，不复制、不迁移。
- 工具行为/用法/约束归 `src\tools\<tool>\README.md`；随工具代码一起维护。
- 版本号归 `release.json` 与代码版本源，参数归 `--help`，变更记录归 `CHANGELOG.md`。
- 历史 V3 迁移状态与覆盖率归 `docs\archive\V3迁移_状态与覆盖率.md`（已归档）；现行待办归 `docs\TODO.md`；通用纪律归本文件。
- 更新一个工具时，不改 `.dsh\skills`；只有任务路由或工具边界变化才改入口 skill。
- 历史文档只追溯，不随新结构更新旧路径；现行文档禁用 `work\ef27-*` 旧布局引用。

## 结构约束

- `src\tools\` 下各工具互相独立：不互相 import、不互相写数据；每个工具可单独运行、打包、发行。
- 共享代码只放 `src\shared\base\`，依赖方向固定：`tools → shared\base`。
- `src\research\` 只放历史探针与归档，不进发行包。
- 根层只放代码、文档、启动器；运行数据放根级 `data\`、`dist\`，工具自身缓存/备份放各自目录（`_data\`、`cache\`、`backups`）。根层 `root-path.txt`、`data\`、`dist\` 与各类运行时产物不进 git / 发行包。
- 游戏环境本机固定用 V3：`E:\PlayniteLibrary\common\Efb27Offine`（eFootball 6.2 / UE5.7）。V2.1 旧环境 `E:\PlayniteLibrary\common\ef27offline` 默认不访问；确需时先申请。

## 路径规则

- 游戏根：环境变量（`EF27_GAME_ROOT` 或工具专用变量）→ 工具目录 `root-path.txt` → 根目录 `root-path.txt` → 直接报错。
- 源码禁止硬编码 `E:\PlayniteLibrary\...`；用 `Path(__file__)` 推导 `STUDIO`（= `EF27-Studio` 根）。
- 旧布局 `work\ef27-*` 只可能出现在 `docs\archive\`、`src\research\` 或历史归档中；新代码不要再引用。
- 缺依赖/缺配置直接报错，不静默回退到旧环境或猜测路径。

## 审批与成本纪律

- 长操作（单次预计 >30 秒，或同任务累计 >2 分钟）、大规模改动、覆盖备份、发行打包、读图/截图/贴图前，先说明要做什么、影响范围、预计耗时、如何回滚，等用户同意。
- 不确定的数据格式、槽位、规则或方案取舍：先停下问，不猜、不硬做。
- 一个任务一个会话；结论先落入对应文档/阶段记录，再开新会话。
- 读文件先 `grep` 定位，再带 offset/limit 读；命令输出先筛选；文档一次写对；不擅自读图。
- 会话花费自查：`node src\tools\add-card\session_usage.mjs`。
- 出现报错、权限拒绝、文件/数据与预期不符、验证失败等意料外情况：立即停下说明，不自行绕行或扩大改动。

## 执行与审查纪律

- 用户已给出明确动作（如发版某工具、改某字段）：按最小闭环直接执行——只读必需的配置/版本源，修改，执行，报结果；不要先做全仓巡检。
- 审查必须服务于具体决策。例行操作前不做 `git status/log/show`、README、历史提交、完整脚本、目录枚举等“先全面看看”；仅当任务本身是审查，或出现歧义/报错时才扩围，并说明要回答的问题。
- 命令自带预检就不要再手动重复：`studio release` 已包含 Doctor 和版本源检查，不再单独运行 `doctor` 或人工复述；失败后再看报错定位。
- 文档、CHANGELOG、通用说明只在需要修改或与当前动作直接相关时读取，不为例行操作翻旧账。
- 用户说“工作流视角/流程轻便”时，评估对象是人的实际步骤、交接、等待和返工，不是代码行数、内部重构量或调用多 Agent 工作流。

## 操作纪律

- 写 CPK/存档前：确认游戏与网关完全退出，并先备份；改完做只读校验。
- 写存档前统一调用 `src\shared\base\libs\save_backup.py`；保留策略读 `src\shared\base\libs\save-backup.json`（当前：最老初始 1 份 + 最新 2 份）。
- 改 `dt870` 必须同步三份副本 + 两处哈希登记；细节见 `docs\架构与依赖.md`。
- 修改后更新 `docs\TODO.md` 或对应阶段记录；状态以代码和验证结果为准，不凭文档推断。
- 读图、截图、看预览 PNG、贴图：先问。
- AES key 只从环境变量或当前工作区 `.dsh\skills\ef27-growth-modding\SKILL.md` 读取；不打印、不复制进其它文件。
- 用 `python\python.exe -B` + `PYTHONDONTWRITEBYTECODE=1`；`python\` 下不产生 `__pycache__`。
- 生成会被双击的 `.cmd`/`.exe` 后写 `ZoneId=0`；`root-path.txt` 是机器本地状态，不进发行包。

## 验证

- 路径/搬目录类改动：至少做语法检查与只读冒烟（`--version`、`--help`、只读 `status/verify`），除非用户明确说只改路径、不要测试。
- 涉及写 CPK/存档的改动：先隔离根验证，再经确认写 live。
- 发行包：按 `docs\Studio管理接口.md` 的 Release 流程；当前 Release 只读 ZIP 目录项校验并发布 ZIP，不解压、不运行包内代码、不记录哈希。
