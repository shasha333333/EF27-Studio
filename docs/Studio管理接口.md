# Studio 管理接口（最小版）

本阶段范围：统一依赖清单、统一 Doctor、第一个接入 Release 的工具 `add-card`。
不新增 `deps` 子命令、不增加 lock 文件/复杂 schema/自动快照追踪/CI。

## 1. 配置文件

### `config/studio.example.toml` / `config/studio.toml`

- `studio.example.toml` 进 git，作为模板。
- `studio.toml` 是本机配置，已在 `.gitignore` 中忽略。
- 键名统一为 `paths.*`，支持 `{game_root}` 占位符；其他路径必须是绝对路径或用占位符展开后的绝对路径。
- 当前键：`paths.game_root`、`paths.python`、`paths.cue4parse`、`paths.ffmpeg`、`paths.usmap`。

### `config/dependencies.json`

依赖 ID 的定义和期望状态只维护在这里；`release.json` 只写依赖 ID。

```json
{
  "format": "ef27-studio-dependencies-v1",
  "dependencies": {
    "python":    {"kind": "python", "studio_key": "paths.python", "version": "3.12.14"},
    "pillow":    {"kind": "python_package", "module": "PIL", "version": "13.0.0"},
    "numpy":     {"kind": "python_package", "module": "numpy", "version": "2.3.5"},
    "cue4parse": {"kind": "file", "studio_key": "paths.cue4parse", "file": "cue4parse.exe", "sha256": "..."},
    "ffmpeg":    {"kind": "file", "studio_key": "paths.ffmpeg", "file": "ffmpeg.exe", "sha256": "..."},
    "usmap":     {"kind": "file", "studio_key": "paths.usmap", "file": "eFootball-6.2.usmap", "sha256": "..."}
  }
}
```

- `kind=python`：Python 可执行文件；检查版本。
- `kind=python_package`：通过 `paths.python` 执行只读命令读取模块 `__version__`；只记录版本，不记录 SHA256。
- `kind=file`：检查文件存在、文件名（如声明）与 SHA256；只记录 SHA256。
- `usmap` 固定到具体文件名 `eFootball-6.2.usmap`，不做 glob 搜索。
- 依赖缺失、版本/hash 不一致在 Doctor 中为 FAIL。

### `src/tools/<tool>/release.json`

当前接入工具：`src/tools/add-card/release.json`。

| 字段 | 说明 |
|---|---|
| `id` / `version` | 工具 ID 与版本。本阶段保留多处版本号，Release 预检比对 `release.json`、`addcard.py`、`打包.py`，不一致为 FAIL。 |
| `package_root` | ZIP 解压后包根目录模板（支持 `{version}`）。version_check 与 pack_verify 的 cwd 都是它。 |
| `entry` | 相对 `package_root` 的启动入口文件，例如 `app/addcard.py`。 |
| `version_sources` | 版本源文件与正则（用于预检一致性），当前为 `addcard.py` 与 `打包.py`。 |
| `version_check.command` | 在 `package_root` 下执行的版本查询命令模板；`python` 令牌解析为 `paths.python`。 |
| `version_check.expected` | 包含匹配，支持 `{version}`；add-card 用 `v{version}（`。 |
| `commands.pack.command` | 打包命令模板，支持 `{output}`（staging 目录）与 `{version}`。`python` 令牌解析为 `paths.python`；cwd 为工具源码目录。 |
| `commands.pack.output` | 最终 ZIP 的位置模板（支持 `{output}`/`{version}`）；可指向 staging 内，也支持固定位置（Studio 复制到 staging）。 |
| `config` | 工具实际读取的配置文件与字段映射。`file` 相对工具目录；`fields` 为 `{配置字段: paths.*}`；`format` 支持 `text_line`/`json`；`relative_to` 用于 JSON 中相对某 Studio 路径的值（`tool-paths.json`）；`env` 声明会覆盖它的环境变量及映射（可带 `resolve: cue_tool`）。 |
| `dependencies` | 依赖 ID 数组，不在 release.json 中重复版本/hash。 |
| `forbidden` | 包内禁止出现的文件/目录模式（如 `__pycache__`、`*.pyc`、`root-path.txt`、`settings.json`、`cache/`）。 |
| `doctor` | `null` 或 `{"command": "..."}`；`null` 时 Doctor 显示 `专属检查：未配置，未执行`，检查项状态为 `skip`（照常提示，不参与退出码与 `--strict` 判定）。 |

add-card 当前声明的 `config`：

- `root-path.txt`：字段 `game_root` -> `paths.game_root`；环境覆盖 `EF27_ADD_CARD_ROOT`、`EF27_GAME_ROOT`。
- `../../shared/base/tool-paths.json`：字段 `cue4parse` -> `paths.cue4parse`、`ffmpeg` -> `paths.ffmpeg`；值相对 `paths.game_root`；环境覆盖 `EF27_CUE4PARSE`、`EF27_CUE_TOOL`、`EF27_FFMPEG`。

## 2. 命令

入口：`src/tools/studio/cli.py`（用游戏自带 python `-B` 运行）。

```text
python -B src\tools\studio\cli.py doctor
python -B src\tools\studio\cli.py doctor --tool add-card
python -B src\tools\studio\cli.py doctor --tool add-card --strict --json
python -B src\tools\studio\cli.py release add-card
```

### Doctor 退出码

| 情况 | 默认 | `--strict` |
|---|---:|---:|
| 全部 OK | 0 | 0 |
| 有 WARN，无 FAIL/ERROR | 0 | 1 |
| 有 FAIL | 2 | 2 |
| 命令/配置错误（含自定义检查执行错误） | 3 | 3 |

- JSON 输出包含：`tool`、`strict`、`overall`、`exit_code`、`checks`（每项 `id/status/message/details`）、`summary`。
- `status` 取值：`ok`、`warn`、`fail`、`error`、`skip`（`skip` 只提示，不影响整体状态/退出码/`--strict`；`summary` 单独计数）。
- `doctor --tool add-card` 只检查：Studio 公共配置、add-card 声明的依赖、add-card 声明的配置文件（和其环境变量覆盖）、add-card 声明的专属检查；不检查其它工具的依赖。
- `doctor` 不带 `--tool` 时只检查 Studio 公共配置。
- 配置文件实际值与 Studio 配置不一致，或环境变量覆盖值与 Studio 配置不一致时报告 WARN，并在 message/details 中写明来源（`file:...` / `env:...`）、实际值、Studio 键和期望值。
- 自定义专属检查退出码：`0=OK`、`10=WARN`、`20=FAIL`、其它=执行错误（Doctor 退出码 3，Release 预检阻断）。
- 专属检查要求：不写文件、不修复环境、不执行业务写入。当前 add-card 为 `null`。
- 密钥类环境变量（名字含 KEY/TOKEN/SECRET/PASSWORD/AES）的值会在日志、JSON 输出和错误文本中替换为 `***`；manifest 不记录环境变量值。

### Release（`studio release add-card`）

执行前需手动完成：修改 `release.json` 版本号、更新 `src/tools/add-card/CHANGELOG.md`、提交 git commit。命令从第 4 步开始：

1. 检查工作树干净，记录当前 commit。
2. Doctor 预检（只接受无 FAIL/ERROR；WARN 不阻断）。
3. 比对 `release.json`、`addcard.py`、`打包.py` 版本，不一致即失败。
4. 确认正式发行目录 `dist/<id>-v<version>/` 不存在、目标 tag `<id>-v<version>` 不存在。
5. 创建短名 staging 临时目录（`dist/s<随机>/`，避免触碰 Windows 路径长度上限）。
6. 调用 `commands.pack`，将 `{output}` 指向 staging；打包前检查声明输出路径不存在（存在直接报错，不删除）；打包命令非 0 退出码即失败。
7. 清理 staging：只保留声明的最终 ZIP（及其父目录），打包产生的构建目录等临时产物不进入发行目录。
8. 在 staging 生成 `<zip>.sha256`（内容为 `<hex>  <zip文件名>`）和 `release-manifest.json`。
9. 解压最终 ZIP 到独立临时目录，定位 `package_root`，在 `package_root` 作为 cwd 执行版本检查（包含匹配）和 `pack_verify`（检查 entry、forbidden、目录名）。
10. 校验 ZIP、`.sha256`、manifest 完整性（manifest 自身不参与自身 SHA256，也不在 files 清单中）。
11. 整体移动 staging 到正式发行目录；正式发行目录只含 ZIP、`.sha256`、`release-manifest.json`。
12. 创建指向实际构建 commit 的 git tag。
13. tag 创建失败：把正式目录移回 staging 并报告失败；回滚失败：明确报告正式目录/ staging 残留路径与人工恢复方法。

Manifest 字段：`tool_id`、`version`、`git_commit`、`worktree_status`、`build_environment`、`dependencies`（Python/包记 `version`，文件型记 `sha256`）、`files`（path/size/sha256，含 staging 内所有文件但不含 manifest 自身）。

## 3. 工具能力对照表

| 工具 | 版本查询 | 启动入口 | 打包脚本 | 动态输出 | 可声明只读检查 | 本阶段 Release |
|---|---|---|---|---|---|---|
| add-card | `--version`（输出含前缀/日期） | `addcard.py` | `打包.py` | `--out`/`--zip` | 无（`doctor: null`） | 已接入（1.12） |
| card-redraw | 无 `--version` | `redraw_ui.py` | `打包.py` | 无 | 无 | 未接入 |
| coach-editor | 无 `--version` | `app/coach_editor.py` | `打包.py` | 无 | `--selftest` 非只读且无退出码协议 | 未接入 |
| player-workshop | CLI `--version`（0.2；源码另有 0.10/0.11） | `app/main.py` / `app/lab/cli.py` | 无 | — | `status`/`verify`（退出码 0/1） | 未接入 |

## 4. 已知边界

- 本阶段只让 add-card 接入 Release；其余工具没有 release.json。
- add-card 的 `settings.json` 是 UI 状态，不纳入配置对比。
- cue4parse 的 Oodle 依赖尚不能仅凭现有文档/文件确认；按本次决定，依赖清单不包含 `oodle`（Oodle 目前明确用于 mod-pack 读 V3 IoStore）。
- 现有 `dist/ef27-add-card-v1.11*` 保留不动；1.12 首次按新流程发版。
- 正在使用的 `dist/add-card-v1.12/` 是本次 Studio 收紧发行目录之前的产物，仍包含包内构建目录；按要求不重新发版、不改动 tag 与产物，后续发版起发行目录不再包含构建目录。
