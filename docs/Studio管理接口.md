# Studio 管理接口（最小版）

本阶段范围：共享底座资源登记、四个工具的环境依赖声明、统一依赖清单、统一 Doctor、第一个接入 Release 的工具 `add-card`。
不新增 `deps` 子命令、不增加 lock 文件/复杂 schema/自动快照追踪/CI；不做复杂资源依赖图、全量快照追踪和自动更新模板/预设。

四个工具指 `add-card`、`card-redraw`、`coach-editor`、`player-workshop`；`movie-pack` 是共享底座模块，不是工具。

## 1. 配置文件

### `config/studio.example.toml` / `config/studio.toml`

- `studio.example.toml` 进 git，作为模板。
- `studio.toml` 是本机配置，已在 `.gitignore` 中忽略。
- 键名统一为 `paths.*`，支持 `{game_root}` 与 `{studio_root}` 占位符；其他路径必须是绝对路径或用占位符展开后的绝对路径。
- 当前键：`paths.game_root`、`paths.python`、`paths.cue4parse`、`paths.ffmpeg`、`paths.usmap`、`paths.oodle`、`paths.native_cpk`、`paths.retoc`、`paths.shared_base`，以及游戏/Studio 路径 `paths.save_db`、`paths.game_cpk_dir`、`paths.game_download_dir`、`paths.game_pak_dir`、`paths.game_mods_dir`、`paths.studio_resources`、`paths.studio_pc_resources`、`paths.game_releases_dir`。

### `config/release.example.json` / `config/release.json`

- 发布命名的统一配置；`release.example.json` 进 git，`release.json` 是本机配置、不进 git。
- 字段：`format`、`author`、`edition_version`。
- 每次加载 Studio 配置时，会读取 `paths.game_root\growth-update.json` 的 `version`；与配置不同就自动写回 `release.json` 的 `edition_version`（当前为 `V3.1`），无需手工维护。
- 提供 ZIP 命名占位符：`{edition_version}`、`{tool_name}`、`{author}`；当前统一命名为 `养成版{edition_version}--{tool_name}{version}@{author}.zip`。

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
    "usmap":     {"kind": "file", "studio_key": "paths.usmap", "file": "eFootball-6.2.usmap", "sha256": "..."},
    "native_cpk": {"kind": "file", "studio_key": "paths.native_cpk", "file": "native_cpk.pyd", "sha256": "..."},
    "cardrender": {"kind": "base", "base_key": "paths.shared_base", "file": "card-render/cardrender"},
    "cardrender.anim-map": {"kind": "data", "base_key": "paths.shared_base", "file": "card-render/cardrender/anim-map.csv",
                            "sha256": "...", "mode": "auto", "generator": "src/shared/base/card-render/update_anim_map.py"}
  }
}
```

- `kind=python`：Python 可执行文件；检查版本。
- `kind=python_package`：通过 `paths.python` 执行只读命令读取模块 `__version__`；只记录版本，不记录 SHA256。
- `kind=file`：检查文件存在、文件名（如声明）与 SHA256；只记录 SHA256。
- `kind=base`：共享底座代码/目录；检查目录存在，不哈希代码（版本由 git 管理）。
- `kind=data`：共享底座数据文件或目录；检查 SHA256（目录按相对路径+逐文件 SHA256 合成），并记录 `mode`（`auto`/`manual`）、`generator`、`source`；`exclude` 用于排除运行期缓存目录（例如 `frames/anim-still`）。
- 版本和 hash 的期望值只由本清单维护，Doctor 只检查、不自动修改。
- `usmap` 固定到具体文件名 `eFootball-6.2.usmap`，不做 glob 搜索。
- `kind=python`/`python_package`/`file`：缺失或版本/hash 不一致为 FAIL。
- `kind=data`：缺失为 FAIL；hash 变化为 WARN（需要人工确认/维护的资源，或需要刷新内置生成物后更新清单）。
- `game_paths` 声明只检查路径是否存在；缺失为 FAIL。

### `src/tools/<tool>/release.json`

四个工具都有 `src/tools/<tool>/release.json`，均具备 Release 所需的 `package_root`/`entry`/`version_check`/`commands.pack`/`forbidden` 字段。当前只有 `add-card` 实际发过版（1.12），其余工具已接入构建与校验流程但尚未发版。

| 字段 | 说明 |
|---|---|
| `id` / `name` / `version` | 工具 ID、发布显示名（用于 `{tool_name}`）与版本。本阶段保留多处版本号，Release 预检比对 `release.json`、`addcard.py`、`打包.py`，不一致为 FAIL。 |
| `package_root` | ZIP 解压后包根目录模板（支持 `{version}`）。version_check 与 pack_verify 的 cwd 都是它。 |
| `entry` | 相对 `package_root` 的启动入口文件，例如 `app/addcard.py`。 |
| `version_sources` | 版本源文件与正则（用于预检一致性），当前为 `addcard.py` 与 `打包.py`。 |
| `version_check.command` | 在 `package_root` 下执行的版本查询命令模板；`python` 令牌解析为 `paths.python`。 |
| `version_check.expected` | 包含匹配，支持 `{version}`；add-card 用 `v{version}（`。 |
| `commands.pack.command` | 打包命令模板，支持 `{output}`（staging 目录）与 `{version}`。`python` 令牌解析为 `paths.python`；cwd 为工具源码目录。 |
| `commands.pack.output` | 最终 ZIP 的位置模板（支持 `{output}`/`{version}`）；可指向 staging 内，也支持固定位置（Studio 复制到 staging）。 |
| `config` | 工具实际读取的配置文件与字段映射。`file` 相对工具目录；`fields` 为 `{配置字段: paths.*}`；`format` 支持 `text_line`/`json`；`relative_to` 用于 JSON 中相对某 Studio 路径的值（`tool-paths.json`）；`env` 声明会覆盖它的环境变量及映射（可带 `resolve: cue_tool`）。 |
| `dependencies` | 依赖 ID 数组，不在 release.json 中重复版本/hash。 |
| `shared_base` | 共享底座资源 ID 数组（代码组件与数据资源）；每个工具只声明实际使用的。 |
| `game_paths` | 从 Studio 配置读取的游戏目录/文件，写 `paths.*` 键名；Doctor 检查路径存在。 |
| `forbidden` | 包内禁止出现的文件/目录模式（如 `__pycache__`、`*.pyc`、`root-path.txt`、`settings.json`、`cache/`）。 |
| `doctor` | `null` 或 `{"command": "..."}`；`null` 时 Doctor 显示 `专属检查：未配置，未执行`，检查项状态为 `skip`（照常提示，不参与退出码与 `--strict` 判定）。 |

add-card 当前声明的 `config`：

- `root-path.txt`：字段 `game_root` -> `paths.game_root`；环境覆盖 `EF27_ADD_CARD_ROOT`、`EF27_GAME_ROOT`。
- `../../shared/base/tool-paths.json`：字段 `cue4parse` -> `paths.cue4parse`、`ffmpeg` -> `paths.ffmpeg`；值相对 `paths.game_root`；环境覆盖 `EF27_CUE4PARSE`、`EF27_CUE_TOOL`、`EF27_FFMPEG`。

另外三个工具也声明了各自的环境配置：

| 工具 | 环境配置文件 | 依赖声明要点 |
|---|---|---|
| card-redraw | `root-path.txt`、`../../shared/base/tool-paths.json` | cardrender/modpack/movie-pack、templates；cue4parse/ffmpeg/usmap/retoc/oodle/native_cpk 等 |
| coach-editor | `app/root-path.txt`、`../../shared/base/tool-paths.json` | cardrender/modpack/libs；cue4parse/usmap/oodle/native_cpk 等 |
| player-workshop | `root-path.txt`、`app/root-path.txt`、`../../shared/base/tool-paths.json` | cardrender/modpack/movie-pack/libs、templates；cue4parse/ffmpeg/usmap/retoc/oodle/native_cpk 等 |

`config` 只登记游戏环境相关配置文件；`settings.json` 等纯 UI 状态不纳入。

球员工坊发行包把共享底座按开发树相对位置放在包根 `src/shared/base`（card-render、mod-pack + templates/templates_v3、bin/retoc、movie-pack 所需 py、libs），并携带 `tool-paths.json`；`app/data/components` 清空、`app/data/lab/state.json` 与 `root-path.txt` 不打包。`roots.py`/`store.py` 会识别包内底座，并从包位置向上找游戏根。

### 共享底座资源

工具侧声明在各自 `release.json` 的 `shared_base`，资源定义在 `dependencies.json`。当前关键数据文件与生成/刷新方式：

| 资源 ID | 生成/维护 | 当前使用工具（由 release.json 推导） |
|---|---|---|
| `cardrender.anim-map` | 运行时由 `cardrender.runtime_map` 从 CPK 自动提取；内置回退表由 `update_anim_map.py` 生成（排除两条本机定制映射） | add-card、card-redraw、player-workshop |
| `cardrender.native-layers` | `card-redraw/tools/build_index.py` 从容器目录索引生成，人工重建 | add-card、card-redraw、player-workshop |
| `cardrender.native-card-presets`、`anim-overrides`、渲染规则 JSON、`frames` | 人工/作者资源维护；`frames/anim-still` 为运行时缓存 | add-card、card-redraw、player-workshop |
| `cardrender.potw/potm-colors` | 人工/取样维护（开发目录首选表与包内副本） | add-card、card-redraw、player-workshop |
| `libs/save-backup.json` | 统一存档备份保留策略：`keep_baseline`（最老初始份数）+ `keep_latest`（最新份数）；人工维护 | add-card、coach-editor、player-workshop |
| `modpack.templates`、`modpack.templates_v3` | 作者工具/人工维护；V3 由官方关卡提取 + retoc to-legacy | card-redraw、player-workshop |

共享底座自身依赖的外部工具/文件：`cue4parse`、`ffmpeg`、`usmap`、`oodle`、`retoc`、`native_cpk`，以及 Python 包 `Pillow`/`numpy`/`cryptography`（具体由各工具声明实际使用）。AES key 只走环境变量/skill，不进清单。

### anim-map 运行时表

- 实现：`src/shared/base/card-render/cardrender/runtime_map.py`；`anim_preview.name_map()` 统一从这里取表。
- 顺序：`game\cpk\dt200_console_all.cpk`，再按文件名顺序读 `game\ProgramData\KONAMI\eFootball\ST\Download\dt*.cpk`，后者覆盖前者。
- 签名：基础包 + Download 包集合、文件名、大小、`mtime_ns`；任一变化或包增删即重建。
- 缓存：默认 `card-render/cache/anim-map-runtime.json`（开发树；发行包为 app 下 cache，忽略于 git）；可用 `EF27_CARD_ANIM_MAP_CACHE` 覆盖。
- 本机实测（游戏自带 Python 3.12.14）：冷启动首次读取约 0.83 s（含 native_cpk 导入）；本地缓存命中约 0.01 s。
- 定制映射保留：运行时表包含 CPK 里的本机定制行；内置回退表 `anim-map.csv` 排除 `0601_2030_f02`、`0601_2030_f02_v`，由 `update_anim_map.py` 生成。
- 回退：读取失败时使用内置 `anim-map.csv`，`runtime_map` 状态 `fallback=true`；add-card 启动时触发加载，回退时窗口标题和状态栏显示“正在使用旧表”。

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
- `doctor --tool <tool>` 只检查：Studio 公共配置、该工具声明的 `dependencies` 与 `shared_base`、`game_paths`、配置文件（和其环境变量覆盖）、该工具声明的专属检查；不检查其它工具的依赖。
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

Manifest 字段：`tool_id`、`version`、`git_commit`、`worktree_status`、`build_environment`、`dependencies`（Python/包记 `version`，文件/数据型记 `sha256`）、`files`（path/size/sha256，含 staging 内所有文件但不含 manifest 自身）。

## 3. 工具能力对照表

| 工具 | 版本查询 | 启动入口 | 打包脚本 | 动态输出 | 可声明只读检查 | 本阶段 Release |
|---|---|---|---|---|---|---|
| add-card | `--version`（输出含前缀/日期） | `addcard.py` | `打包.py` | `--out`/`--zip` | 无（`doctor: null`） | 已接入（1.12 已发；1.13 代码就绪未发） |
| card-redraw | `redraw_ui.py --version` / 包内 `app/启动.py --version` | `redraw_ui.py`（包内 `app/启动.py`） | `打包.py` | `--out`/`--zip`/`--dir-only` | 无 | 已接入，未发 |
| coach-editor | `app/coach_editor.py --version` | `app/coach_editor.py` | `打包.py` | `--out`/`--zip`/`--dir-only`/`--with-portraits` | `--selftest` 非只读且无退出码协议 | 已接入，未发 |
| player-workshop | CLI `--version`（版本统一为 0.12） | `app/main.py` / `app/lab/cli.py` | `打包.py`（随包带 retoc、templates、templates_v3、libs） | `--out`/`--zip`/`--dir-only` | `status`/`verify`（退出码 0/1） | 已接入，未发 |

## 4. 已知边界

- 四个工具都已具备 Release 构建/校验字段；当前实际发过版的只有 add-card（1.12，tag 与产物保留不动）。卡面重绘 0.12、教练修改器 0.5.1、球员工坊 0.12 尚未发版。
- add-card 的 `settings.json` 是 UI 状态，不纳入配置对比。
- `oodle` 已作为文件依赖纳入清单；目前明确用于 mod-pack/coach/workshop 读 V3 IoStore。cue4parse 是否还依赖 Oodle 未进一步确认。
- 现有 `dist/ef27-add-card-v1.11*` 保留不动；1.12 首次按新流程发版。
- 正在使用的 `dist/add-card-v1.12/` 是本次 Studio 收紧发行目录之前的产物，仍包含包内构建目录；按要求不重新发版、不改动 tag 与产物，后续发版起发行目录不再包含构建目录。
