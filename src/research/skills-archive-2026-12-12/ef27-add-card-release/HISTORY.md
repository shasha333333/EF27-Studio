# 加卡器发行包历史

> 版本与验收的历史记录。当前操作规则以 [SKILL.md](SKILL.md) 为准。

## v1.9.5 打包要点（2026-11-29，历史）

1. **命令**：`python -B work\ef27-add-card\打包.py`（先 `--dir-only --out .tmp\pkgtest195` 试跑）。
   脚本产物是 `_dist\ef27-add-card-v1.9.5\`（255 文件 / 125,606,046 B）+ `_dist\efb27养成版--加卡器v1.9.5.zip`
   （53,411,589 B / `6A1DC3CF…` / 345 条目）。**v1.8 的目录与 zip 原样保留**。
   > ⚠️ **正式分发包不是脚本产物**：2026-11-29 用户往 `_dist\ef27-add-card-v1.9.5\` 根目录放了
   > `运行截图1.png`(467,039 B) / `运行截图2.png`(391,276 B)，并**自己重压**成
   > `_dist\efb27养成版v2.1--加卡器v1.9.5.zip`（54,004,440 B / `B59B9A1D…` / 347 条目 / 257 文件）。以它为准。
   > 以后再打包（v1.9.6 起）记得：**把 2 张截图重新放进新目录根，并按 `efb27养成版v2.1--加卡器v<版本>.zip` 命名**；
   > `打包.py` 目前不知道截图、也不会改 zip 名。
2. **`打包.py` 只改 4 处**：`OUT`/`ZIP`/`VERSION` 换 1.9.5，外加 `copytree` 的 `ignore_patterns` 增加 **`'__pycache__'`**。
   7 处代码适配、启动器/诊断.cmd 编码、依赖清单全部沿用 v1.8。
3. **这次踩到的坑（已修）**：第一次打包把 `app\cardrender\__pycache__\preview.cpython-312.pyc` 打进目录和 zip
   （zip 347 条目里多 2 条）。原因：`cardrender\` 是整目录 `copytree`，而源目录里残留了 `.pyc`。
   → ① 打包前清 `work\ef27-card-render\cardrender\__pycache__`；② `打包.py` 已把它加进 ignore；
   ③ 打完必须查 `zip 里 pycache/pyc 条目数 = 0`、`目录文件数 == zip 文件数`。重打后 255/255、0 条 pyc。
4. **随包新增配置文件**（都在 `cardrender\` 里，整目录复制自动带上）：
   `black-f01.json`（纯黑 f01 策略，默认 `{"mode":"stop"}`）、`epic-anim-still.json`（Epic 截帧兜底，默认 `enabled:false`）。
   包里 `.json` 现在是 9 个：anim-overrides / black-f01 / design-fallback / epic-anim-still / native-card-presets /
   native-layers / potm-agent-colors / potw-agent-colors / skip-static-bg。
5. **验证实测（本次）**：
   - 试跑包 `--dir-only` 256 文件 → 发现 `.pyc` → 清理 + 改 ignore 后重打 **255 文件 / 119.8 MB**；
   - 包内 `--version` → `ef27 加卡器 v1.9.5（2026-11-29）`；`--hidden` → 0；`--list` 正常出表（用副本存档）；
   - 包内 `app\addcard.py`：VERSION 1.9.5 / VERSION_DATE 2026-11-29 / **CACHE_VER `p12`** / CUE_KEY 已插（64 hex）/ CUE_TOOL 指 `app\`；
     `app\addcard_ui.py` 与源**逐字节一致**（76,105 B / `E40348C9…`）；
   - 包内 `ROOT` 解析 = 游戏根、`DB` 存在、`_setup_render_env()` 后 `EF27_GAME_ROOT`/`EF27_FFMPEG` 都指对；
   - `anim-map.csv` **9,901 行**（9,900 + 表头）、`native-layers.json` 2,860,247 B、`black-f01.json`/`epic-anim-still.json` 都在；
   - 两个 `.cmd` 仍 **GBK + CRLF**（2,159 B / 2,969 B）；`使用说明.txt` **10,570 B**、首行 `v1.9.5`、含【v1.9.5 变化】；
   - `app\` 下只有 `cardrender\` / `ffmpeg\`（34 文件）两个目录，**无** cache/logs/art-cache/backups/settings；
   - zip：**正式产物 347 条目 / 257 文件 + 90 目录 / 根目录 5 文件（3 原文件 + 2 张截图）/ pycache 0 条 / 单顶层目录**；
     目录 257 文件与 zip 一致（脚本原始产物是 345 条目 / 255 文件，无截图）。
6. **回滚**：删掉 `_dist\ef27-add-card-v1.9.5\`、`_dist\efb27养成版v2.1--加卡器v1.9.5.zip`（以及脚本产物 `efb27养成版--加卡器v1.9.5.zip`）即回到 v1.8；v1.8 及更早产物都没动。

## v1.8 打包要点（2026-11-29，历史）

1. **命令**：`python -B work\ef27-add-card\打包.py`（可先 `--dir-only --out .tmp\pkgtest18` 试跑）。
   产物 `_dist\ef27-add-card-v1.8\`（**248 文件 / 119.4 MB**，根目录 3 文件 + `app\`）+
   `_dist\efb27养成版--加卡器v1.8.zip`（**52,989,853 B / SHA256 `40B53EF4DAF413FDD4347377A87B791B55BA223764F9FE41AB37F9A06FA9C62C` / 337 条目**，单顶层目录 `ef27-add-card-v1.8\`）。
2. **本次没改打包逻辑**：`打包.py` 只换了 VERSION/OUT/ZIP（1.8），7 处适配、启动器/诊断.cmd 编码、依赖清单全部沿用 v1.7。
3. **随包数据跟着渲染库走**：`app\cardrender\anim-map.csv` = **9,900 行**（合并了更新包）、`native-layers.json` = **39,379 卡 / 2,860,247 B**。
   打之前确认 `work\ef27-card-render\cardrender\` 里是这两份新数据，不是旧副本。
4. **验证实测（本次）**：
   - 试跑包 `--version` → `ef27 加卡器 v1.8（2026-11-29）`；
   - 包内 `app\addcard.py`：VERSION 1.8 / VERSION_DATE 2026-11-29 / `CACHE_VER="p8"` / CUE_KEY 已插（64 hex）/ CUE_TOOL 指 app / `EF27_GAME_ROOT` 补丁在；
   - `anim-map.csv` 9,900 行、`native-layers.json` 39,379 卡、`potw/potm-agent-colors.json` 均在；
   - 两个 `.cmd` **GBK + CRLF、无 BOM**（2159 B / 2969 B）；`使用说明.txt` 首行 `v1.8`、含【v1.8 变化】；
   - `app\` 下只有 `cardrender\` 与 `ffmpeg\` 两个目录（无 cache/logs/art-cache/backups/settings）；
   - zip 337 条目 / 单顶层目录 / 根目录 3 文件 / **无** cache·logs·nations·settings·club-edits·root-path；
   - 源 → 包：`addcard.py` 99,226 B → 103,230 B（pad 了 CUE_KEY 与适配），`addcard_ui.py` 74,782 B 逐字节一致。
5. **回滚**：删掉 `_dist\ef27-add-card-v1.8\` 与 `_dist\efb27养成版--加卡器v1.8.zip` 即回到 v1.7；v1.7 及更早的产物都没动过。

## v1.7 打包要点（2026-11-29，历史）

1. **命令**：`python -B work\ef27-add-card\打包.py`（先 `--dir-only --out .tmp\pkgtest17` 试跑）。
   产物 `_dist\ef27-add-card-v1.7\`（**213 文件 / 121,688,775 B**）+ `_dist\efb27养成版--加卡器v1.7.zip`
   （**52,568,227 B / SHA256 `C1B66C57…FE5AF1` / 281 条目**）。布局仍是「根目录 3 文件 + `app\`」。
2. **新增 `EF27_GAME_ROOT` 补丁（v1.6 的一个真 bug）**：`cardrender\{preview,render,usm,layers,anim_preview,compose_card}.py`
   原来都是 `ROOT = HERE.parents[2]`。开发目录里指到仓库根没问题，但包内 `app\cardrender` 往上 2 层是**包目录**，
   于是 `cue4parse -i <ROOT>/game` 指向不存在的目录 → 退出码 1 → 加卡器**静默退回低精度**（v1.6 用户的"高精度预览"其实没工作）。
   v1.7 改成：
   ```python
   ROOT = Path(os.environ.get('EF27_GAME_ROOT') or HERE.parents[2])
   ```
   并在 `_setup_render_env()`（`打包.py` 注入的那段）里加 `os.environ.setdefault("EF27_GAME_ROOT", str(ROOT))`。
   注意：`_setup_render_env()` 必须在 `import cardrender` **之前**跑（`redraw_modules()` 里已经是这个顺序，别调换）。
3. **`打包.py` 的 VERSION_DATE 补丁改成正则**：原来写死 `'VERSION_DATE = "2026-11-28"'` 再在它下面插 `CUE_KEY`；
   升版后源码日期变了，`str.replace` 匹配不到 → **CUE_KEY 静默丢失**（包内 `_cue_key()` 退回到不存在的主手册 → None）。
   现在用 `re.sub(r'VERSION_DATE = "[^"]+"', …)` 并断言 `CUE_KEY` 已插入，匹配失败直接 `SystemExit`。
4. **`_load_cardface()` / `anim_modules()` 改成优先 `cardrender`（2026-11-29 复核发现，v1.7 已修）**：
   这两个函数原来先 `sys.path.insert(0, ROOT/work/ef27-card-tool)` 再 `import cardface` / `import anim_preview`。
   在开发机上这会把 `work\` 的**兼容垫片**拉进来（垫片再加载 `work\ef27-card-render\cardrender`），
   于是**打包后的工具照样依赖本机 `work\`**；干净机器上则直接 `ImportError`（低精度预览、动效全废）。
   现在都是先 `redraw_modules()`（导入 `cardrender`，其 `__init__` 会把 `cardface/preview/render/anim_preview/usm`
   注册成顶层模块），再 `from cardrender import cardface / anim_preview`；只有共享库缺失才退回老路径。
   **验证方法（可重放）**：把 `work\ef27-card-tool`、`work\ef27-card-redraw`、`work\ef27-card-render`
   三个目录临时改名成 `.bak`，跑 `.tmp\probe_clean.py <app 目录>`（断言四个模块 `__file__` 都在 `app\` 下 +
   高精度两张卡 + 低精度一张卡），跑完再改回来。v1.7 实测 `ALL FROM PACKAGE = True`。
5. **`nations\` 要在打包后再清一次**：跑上面的探针会生成 `app\cardrender\nations\<国家>_ll.png`（国旗缓存），
   之后目录会比 zip 多文件（213 vs 215）。`打包.py` 复制时已 ignore `nations`，但**探针跑在成品目录上**要手动删，
   否则"目录与 zip 不一致"。
6. **新增随包数据**（都在 `cardrender\` 目录里，整目录复制即可，不用改 `打包.py`）：
   `potm-agent-colors.json`、`frames\boosters\booster-catalog.json`、`frames\boosters\booster-grades.json`。
7. **验证实测（本次）**：
   - 试跑包 `--version` → `ef27 加卡器 v1.7（2026-11-29）`；`--hidden` 0；`--list` 正常出表；
   - 包内 `addcard.py`：VERSION 1.7 / VERSION_DATE 2026-11-29 / `CACHE_VER="p8"` / CUE_KEY 已插（64 位 hex）/ CUE_TOOL 指向 app；
   - **包内高精度预览**：POTW `52871852853061` → `app\art-cache\p8_…_full.png` 135,934 B；POTM `53980759634885`（agent 390）→ 137,302 B，
     框沿采样 RGB ≈(91,84,17) 柠檬（= `3_1_6`），说明 cue4parse + 期次配色在包里都对；
   - 两个 `.cmd` 均 **GBK + CRLF、无 BOM**；`使用说明.txt` 首行 `v1.7`、含【v1.7 变化】；
   - zip：281 条目 / 单顶层目录 / 根目录只有 3 个文件 / **无** `cache/ logs/ art-cache/ backups/ settings.json club-edits.json root-path.txt nations/`；
     zip 内 `app\addcard.py` 与目录逐字节一致。
8. **回滚**：删掉 `_dist\ef27-add-card-v1.7\` 与 `_dist\efb27养成版--加卡器v1.7.zip` 即回到 v1.6 状态；
   v1.6 / v1.5.1 / v1.5 的目录与 zip 都没动过。

## v1.6 打包要点（2026-11-28，历史）

1. **命令**：`python -B work\ef27-add-card\打包.py`（先用 `--dir-only --out .tmp\pkgtest16` 试跑，验证后再出正式包）。
   产物 `_dist\ef27-add-card-v1.6-BUG高精度预览失效\`（**209 文件 / 115.7 MB**）+ `_dist\efb27养成版--加卡器v1.6-BUG高精度预览失效.zip`（**52,534,219 B / 277 条目**）。
2. **补丁从 6 处减到 5 处**：根目录探测不再是补丁——`_pick_root()` 写进源码（`EF27_ADD_CARD_ROOT` → `root-path.txt`
   → **6 层内**往上找 `data\gateway\my-team.sqlite3` → 弹窗让用户选 → 兜底 `HERE.parent.parent`），
   开发目录与 `app\` 布局共用一套。其余 5 处不变（`CUE_KEY`、`_cue_key` 顺序、`CUE_TOOL`、`MASTER_SKILL`、`_setup_render_env`）。
3. **启动器从源码转 GBK**：`work\ef27-add-card\打开加卡器.cmd`（UTF-8/LF）→ `write_launcher()` 换 CRLF 再 `encode('gbk')`。
   脚本**自适应布局**（`%~dp0app\addcard.py` 存在就用包内路径，否则用平铺），python 往上找 6 层，
   找不到用 `FolderBrowserDialog` 让用户选并写 `app\root-path.txt`；不再做「把 `%~dp0addcard.py` 换成 app\ 版」的字节补丁。
   ⚠️ 源模板在开发目录里常是 **LF**（编辑工具只能写 LF），**绝不能把 LF 版直接交给用户**；必须过 `write_launcher()`
   （CRLF + GBK）。开发目录自己双击会报 `'fined' is not recognized`，测试请用 `work\加卡器-开发.cmd`（CRLF+GBK）。
4. **诊断.cmd**：`write_diag()` 取 `_build\ef27-add-card-v1.0.0\诊断.cmd` 的 GBK 字节，把 python 搜索从 3 层补到 6 层，
   并在「弹窗选到目录」分支加 `>"%HINT%" echo !PICKED!`（主程序据此认目录）。两处都是字符串匹配，改不到就 `WARN` 继续。
5. **渲染库复制要忽略运行时缓存**：`copytree(PKG, app/'cardrender', ignore=ignore_patterns('nations','orig-cache',
   'emblems','anim-cache','_shared','_miss.json','_empty.json'))`。`nations\` 是国旗缓存（`render.py: NATIONS = HERE/'nations'`），
   **v1.5.1 曾把 18 个国旗 PNG 打进包，v1.6 已排除**（首次渲染时用包内 key 重新导）。
6. **验证（本次实测）**：试跑包 `--version` → v1.6；从 `.tmp\pkgtest16\app` 正确推断 `ROOT`；`CUE_TOOL`=app、
   `EF27_FFMPEG`=app\ffmpeg、`_skip_table()` 解析正确；`--list`（副本存档）出表；包内 GUI 冒烟 **4.8 s**；
   两条 cmd 均为 **GBK + CRLF + 无 BOM** 且含 6 层 loop；zip 277 条目 / 单顶层目录 / 根目录仅 3 文件 /
   无 cache·logs·nations·settings 残留。

## v1.5.1 打包要点（2026-11-28，历史：根目录 3 文件布局首次落地）

1. **命令**：`python -B work\ef27-add-card\打包.py`（`--dir-only` 只出目录）。
   产物 `_dist\ef27-add-card-v1.5.1-BUG高精度预览失效\` + `_dist\efb27养成版--加卡器v1.5.1-BUG高精度预览失效.zip`；
   `--out <dir>` 可试跑不覆盖成品。
2. **布局（用户 2026-11-28 要求：根目录只留启动/诊断/说明）**：

   ```
   ef27-add-card-v1.5.1-BUG高精度预览失效\
     打开加卡器.cmd / 诊断.cmd / 使用说明.txt      ← 根目录只有这三个
     app\
       addcard.py / addcard_ui.py / workshop_art.py / *.json / card-index.dat
       cue4parse.exe / cardrender\ / ffmpeg\
       （cache\ art-cache\ logs\ backups\ settings.json 运行时也落在 app\）
   ```

   `addcard.py` 里所有 `HERE` 相对文件跟着进 `app\`，代码不用改；**仍然必须解压到 `<游戏目录>\work\` 下**。
3. **包内 6 处适配**（`patch_addcard()`，每处都有 `SystemExit` 断言，匹配不到就报错而不是静默跳过）：
   `CUE_KEY` 常量、`_cue_key()` 的 env→CUE_KEY→主手册顺序、`CUE_TOOL` 指 `HERE`、`MASTER_SKILL` 置空、
   `_setup_render_env()` + `redraw_modules()` 认 `HERE/cardrender`、**`ROOT = _find_game_root(HERE)`**
   （`app\` 比开发目录多一层，改为**往上找 `data\gateway\my-team.sqlite3`**，兜底 `parents[2]`）
   ＋ 启动时「找不到存档」检查（文案里带版本号，与 `VERSION` 常量同源校验）。
4. **两个 .cmd 的编码别混**（都 CRLF，都不带 BOM）：
   `打开加卡器.cmd` 是 **UTF-8**（`write_launcher()` 解码→补 `%~dp0app\addcard.py`→UTF-8 写回）；
   `诊断.cmd` 是 **GBK**（`write_diag()` 取 `_dist\_build\ef27-add-card-v1.0.0\诊断.cmd` 的字节，
   它本来就是 `app\` 布局；找不到才退回 v1.5 包那份并补 `app\` 前缀），**不要统一成 UTF-8**，中文提示会乱码。
5. **清理**：`build()` 出完目录后删 `app\cache`、`app\art-cache`、`app\logs`、`app\backups`、
   `settings.json`、`club-edits.json`、`root-path.txt`，再压 zip。
6. **验证（本次实测）**：`--version` → `ef27 加卡器 v1.5.1（2026-11-28）`；
   `import addcard` 的 `ROOT` = 游戏根目录、`DB/PREVIEWS/PRESETS` 全 `True`、`CUE_TOOL` = `app\`、
   `_setup_render_env()` 后 `EF27_FFMPEG` 指 `app\ffmpeg\ffmpeg.exe`；`--list` 对副本存档出表（37 列不报错）；
   包内 GUI 冒烟（养成版 python + `EF27_ADD_CARD_DB=.tmp\dbcopy6`，`.tmp\pkg_gui_smoke_151.py`）**4.8 s** 正常退出；
   zip 301 条目 / 单顶层目录 / 根目录只有 3 个文件 / 无 cache·logs·settings 残留 / zip 内 `app\addcard.py` 与目录哈希一致。
7. **坑**：
   - `shutil.rmtree(_dist\ef27-add-card-v1.5.1-BUG高精度预览失效)` 偶发 `WinError 32`（刚跑过 GUI 冒烟、句柄没释放或被杀软扫描），
     重试一次 `Remove-Item -Recurse -Force` 即可。
   - **`_dist` 与 `work\`（新建目录）可写，但 `work\ef27-add-card\` 这个工具目录在 DSH workspace-write 下不可直写**
     （pwsh 的 `Set-Content` / `File.WriteAllBytes` 都 `Access denied`）；改 `work\ef27-add-card\*` 用编辑工具（或提权）。
   - `python` 走 pwsh 时**别用管道捕获输出**（沙箱禁命名管道，报 `\\.\pipe\LOCAL\... denied`），
     用 `Start-Process -RedirectStandardOutput` 落文件再读。
   - v1.5 的 zip 是另一个工具压的（2 个 Stored、55 个目录条目），v1.5.1 走 `shutil.make_archive`
     （全 Deflate、76 个目录条目）→ 同为 225 个文件，zip 小 75 KB、条目 +21，**不是内容缺失**。

## v1.5 打包要点（2026-11-28，历史：无 `app\` 层的临时布局）

1. **命令**：`python -B work\ef27-add-card\打包.py`（`--dir-only` 只出目录；`--out .tmp\pkgtest` 试跑不覆盖成品）。
   脚本从 `work\ef27-add-card` 取主程序与数据，从 `work\ef27-card-render\cardrender` **整目录**取渲染库，
   从 `work\ef27-card-render\ffmpeg-files.txt`（34 个文件名）到 `C:\Program Files\Shotcut` 取 ffmpeg 共享构建，
   并对 `addcard.py` 打 5 处补丁（`CUE_KEY`、`_cue_key()` 顺序、`CUE_TOOL` 指包内、`_setup_render_env()`、启动时根目录检查）。
2. **布局**：**没有 `app\` 层**，工具目录直接在 `<游戏目录>\work\` 下；`ROOT = HERE.parents[1]` 天然指到游戏根。
   包内 `cardrender\` + `ffmpeg\`；`诊断.cmd` 用 v1.0.0 的字节把 `app\` 前缀去掉。
3. **使用说明**：用 `work\ef27-add-card\使用说明模板.txt`，**UTF-8**，章节结构照 v1.0.0
   （v1.5 变化/使用前/怎么放/怎么用/配置/安全提示/目录说明/出问题/免责）。别再写 GBK 短文本。
4. **清理**：压 zip 前删 `cache/`、`art-cache/`、`logs/`、`settings.json`、`club-edits.json`、`root-path.txt`。
5. **验证（本次实测）**：`--version` → v1.5；`--list` 出表；高精度 `89135067044780_full.png`；
   动效 `0501_278_f02_v` 75 帧（用**包内 ffmpeg** 解）；GUI 冒烟 3.9 s；复制到 `work\_testv15` 换目录启动正常；
   zip 280 条目、单顶层目录、51.7 MB。
6. **ffmpeg 说明**：离线能拿到的最小集合 = Shotcut 共享构建 34 文件 / 87.5 MB（zip 后约 31.6 MB）；
   另一个候选 Shutter Encoder 要 120 MB。ffmpeg 7+ 没有 `-vsync`，`usm.decode()` 已做 `-fps_mode` 回退。
