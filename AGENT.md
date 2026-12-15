# EF27-Studio · Agent 工作规范

## 接手先读

1. `README.md`
2. `docs\TODO.md`
3. `docs\项目资源依赖盘点_2026-12-15.md`
4. `docs\项目依赖关系.md`、`docs\V3迁移_阶段记录.md`

## 结构约束

- `src\tools\` 下四个工具互相独立：不互相 import、不互相写数据；每个工具可单独运行、打包、发行。
- 共享代码只放 `src\shared\base\`，依赖方向固定：`tools → shared\base`。
- `src\research\` 只放历史探针与归档，不进发行包。
- 运行数据：根级放 `data\`、`dist\`；工具自身缓存/备份放各自目录（`_data\`、`cache\`、`backups\`）。`data\`/`dist\` 与各类运行时产物不进 git。

## 路径规则

- 游戏根：环境变量 → 工具目录 `root-path.txt` → 根目录 `root-path.txt` → 直接报错。
- 源码禁止硬编码 `E:\PlayniteLibrary\...`；用 `Path(__file__)` 推导 `STUDIO`（= `EF27-Studio` 根）。
- 旧布局 `work\ef27-*` 只可能出现在 `docs\`、`src\research\` 或历史归档中；新代码不要再引用。
- 缺依赖/缺配置直接报错，不静默回退到旧环境或猜测路径。

## 操作纪律

- 写 CPK/存档前：确认游戏与网关完全退出，并先备份；改完做只读校验。
- 大改动、批量写入/删除、覆盖备份、发行打包：先说明方案、影响范围、预计耗时、回滚方式，确认后再做。
- 修改后更新 `docs\TODO.md` 或对应阶段记录；状态以代码和验证结果为准，不凭文档推断。
- 读图、截图、看预览 PNG、贴图：先问。
- AES key 只本地读取，不打印、不复制进其它文件。
- 不访问 V2.1 旧环境（`E:\PlayniteLibrary\common\ef27offline`）；确需时先申请。
- 不确定的数据格式、槽位、规则或方案取舍：先停下问，不猜、不硬做。
- 用 `python\python.exe -B` + `PYTHONDONTWRITEBYTECODE=1`；`python\` 下不产生 `__pycache__`。

## 验证

- 路径/搬目录类改动：至少做语法检查与只读冒烟（`--version`、`--help`、只读 `status/verify`），除非用户明确说只改路径、不要测试。
- 涉及写 CPK/存档的改动：先隔离根验证，再经确认写 live。
- 发行包：打完跑 `pack_verify`，记录新哈希。
