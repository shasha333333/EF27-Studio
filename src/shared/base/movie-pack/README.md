# ef27-movie-pack（影片 pak：格式已拆完 + **能覆盖官方影片**）

> **冻结（2026-12-15 用户定）**：本模块不再迁移/尝试（不自制 USM、不做新影片 pak）；
> 工坊/自制卡替换动效统一走修改 conv。本文仅供追溯。

2026-11-29 建；同日把索引逐字段对完；**同日晚上打通并游戏内验收**。

目标：**把自定义动态背景（USM 影片）打进游戏**。

> **2026-11-29 用户定案（动效语义）**：`f02` = 主体动效、`f05` = 辅助动效、`f10` = 卡面流光。
> **换 USM 只换 f02**：`movielib.build_pak()` 会强制 `DEFAULT_SLOT='f02'`（target 写 `_f05` 也落成 f02）；
> GUI 的「动效影片」块也标注了这一点。见 src\shared\base\docs\卡面与层.md §8.19。

状态（2026-11-29 晚）：**通了**。`~mods` 里放一个**合法**的影片 pak，就能覆盖 `game\pak\pc7000` 里的
同名 `*.usm` —— 实测把阿扎尔（`88045755863174` / `0500-316`）的 `0500_316_f02_v.usm` 换成 281 那段
（300 帧）后，**游戏里卡面动效确实变了**。不需要改 955 MB 的 pc7000，游戏更新也冲不掉。

> **旧结论已作废**：2026-11-29 白天那六轮「pak 能进游戏但覆盖无效」，根因不是优先级，而是
> `maker.py` 当时生成的 pak **根本不合法**（见下面「两处致命格式坑」），引擎从来没挂载过它们。
> 同理，src\shared\base\docs\卡面与层.md §8.13 里「ManaTexture 覆盖全黑」那条也是被同一个 bug 带偏的。

## 两处致命格式坑（2026-11-29 定位，已修）

| # | 错在哪 | 症状 | 正解 |
|---|---|---|---|
| 1 | 目录索引（FDI）里**目录名不带 `/` 结尾、没有父目录链** | 包"挂上了"，但**一个文件都看不见**（引擎按 `目录 + 文件名` 拼路径 → `...introWEPES_CI.usm`） | 目录名一律 `.../` 结尾，并写完整父链：`/`、`A/`、`A/B/`、`A/B/C/`（`maker.dir_chain()`）；FDI 和 PHI 里的目录表都照此写 |
| 2 | **索引区末尾那 1 字节是「索引已加密」标志**，而且它前面 16 个 0 必须是**明文** | 明文包写 `0x01` → 引擎按密文解密；加密包把那 16 个 0 也加密 → 引擎解密长度错位。**两种结果一样：索引解出垃圾，包等于没挂** | 尾 = `密文(16 对齐)` + `16 个明文 0` + `标志字节`（`0x01` 加密 / `0x00` 明文）；footer 的 SHA1 仍算**明文索引** |

- **"游戏能启动"不能证明包被挂载** —— 不合法时引擎静默跳过。判定办法见下。
- `--verify-rebuild` 现在只当**结构自检**：我们统一补零、目录链规整，不再追求与原包逐字节相同。

## 怎么判定"包到底挂没挂上"（不用进游戏，约 2 秒）

`cue4parse -l` 会**按路径重复列出**同一个文件（它不去重）。所以：

```
基线：*WEPES_CI.usm → 2 条（pc0000/pc7000 各一份 + 作者 EfIntro_P.pak 一份 → 实测 2 条）
装了合法包后：3 或 4 条
```

2026-11-29 实测对照：`EfIntro_P.pak` 的 `WEPES_CI.usm` 基线 2 条 → 克隆包挂上后 **4 条**；
`PCGrowth_StockMiniMovies_P.pak` 的 30 个文件 → 克隆后 **1→2 条**；我们自己的影片包
`0500_316_f02_v.usm` → **1→2 条**。看不到重复 = 包没挂上，先查格式，别急着进游戏。

## 容器格式（UE4 pak v11，Konami 把索引段加密）

```
[记录] × N        每条 = 53 B 头 + payload
    头 = u64 0 | u64 size | u64 size | u32 0 | SHA1(payload)[20] | u32 0 | u8 0

[索引]  FString mount（含结尾 /，如 ../../../PesConsole/Content/Movies/）
        u32  count
        u64  seed
        u32  1 + (u64 off, u64 size, SHA1[20])        ← PHI（绝对偏移）
        u32  1 + (u64 off, u64 size, SHA1[20])        ← FDI（绝对偏移）
        u32  (12*N) + N×(u32 flags, u32 记录偏移, u32 大小)   ← 编码条目区（我们的格式；官方 pc7000 是变长）
        补 0 到 16

[PHI]   u32 count + N×(u64 FNV 路径哈希, u32 值) + 目录表      ← 官方 pc7000 的条目变长，见下
[FDI]   目录表：u32 nDirs + 每目录 (FString **以 / 结尾**, u32 文件数 + 每文件 FString 名 + u32 条目偏移)
        各自补 0 到 16

[尾部]  16 B **明文** 0 + 1 B 标志（0x01 = 索引加密 / 0x00 = 明文）
[footer] 204 B = magic 0x5A6F12E1 | version 11 | u64 索引偏移 | u64 索引大小
                 | SHA1(索引**明文**) | 5×32 B 压缩法名字槽（无压缩就全 0）
```

- **路径哈希**：FNV-1a 64，初值 `0xcbf29ce484222325 + seed`，喂**小写相对路径的 UTF-16LE**。
- **加密**：只有 `index+PHI+FDI` 这段被 AES-256-ECB 加密（各自补零 → 总长 16 对齐）；footer SHA1 算明文。
- 作者包（`EfIntro_P.pak`）不补零、索引区 `isz` 不 16 对齐，照样能挂载 → 补零是我们的规整习惯，不是硬要求。

## 出包与验收（可复用）

```powershell
# 1) 出包：mount 与目标基础包一致，payload 换成要播的 USM
& .\python\python.exe -B src\shared\base\movie-pack\maker.py --build .tmp\ZZMv316_P.pak `
    "PlayerCard/0500_316_f02_v.usm=<新.usm>" `
    --mount "../../../PesConsole/Content/Movies/" --seed 0x770e347a
# 2) 只把这一个 .pak 放进 game\PesConsole\Content\Paks\~mods\（无 utoc/ucas）
# 3) cue4parse -l '*0500_316_f02_v.usm' → 出现 2 条 = 挂上了
# 4) 进游戏看动效；不对就删这一个文件（秒回滚）
```

- 往 `~mods` 装包：**一次只装一个、记好名字、装完能立刻删**。
- 本会话对 `game\` 的写入受策略限制，安装需要一次「完全权限」授权（这是 DSH 的域策略，不是文件权限问题；
  2026-11-29 顺手用 `diagnose-windows-sandbox-acl` 修过一次 ACL，报告在 `.dsh-acl-report\`）。

## CLI 工具（2026-11-29，一条命令搞定）

`cli.py`（双击 `影片工具.cmd` 看用法）。全部只读操作不需要动手改游戏；只有 `install/apply` 会写 `~mods`。

```
python src\shared\base\movie-pack\cli.py periods [--design 0500]     # 基础包里有哪些影片期次
python src\shared\base\movie-pack\cli.py info 0500/316               # 这一期播哪段、影响你队里多少张卡
python src\shared\base\movie-pack\cli.py extract 0500/316 [-o x.usm] # 取原片（压缩条目会回落历史缓存）
python src\shared\base\movie-pack\cli.py build 0500/316 新片.usm     # 出 pak（自检通过才放行）
python src\shared\base\movie-pack\cli.py apply 0500/316 新片.usm     # 出包 + 装进 ~mods
python src\shared\base\movie-pack\cli.py movies [--slot f05] [--grep 0500]   # 影片库：全部 406 支 / 按槽位 / 按名字
python src\shared\base\movie-pack\cli.py fetch 0501_295_f02_v.usm    # 取某一支到 _data\movies\
python src\shared\base\movie-pack\cli.py status [--scan]             # 看装了哪些；--scan 用 cue4parse 判挂载
python src\shared\base\movie-pack\cli.py uninstall --all             # 一键还原（只删本工具打的，作者包不动）
```

### 影片库：现成能选的片子有 406 支（2026-11-29）

不预导出（全套 ~1.2 GB），只**扫索引做目录**，选中哪支再取那一个：

| 来源 | 数量 | 说明 |
|---|---|---|
| `pc7000_console_win.pak` | 226 支 | 官方动效（`0500_*` / `0501_*` 等，含 f02/f05/f10/b08/m06） |
| `~mods\PCWorkshop_Movies_P.pak` | 150 支 | 工坊影片（`<hash>_v.usm`） |
| `~mods\PCGrowth_StockMiniMovies_P.pak` | 30 支 | 养成版小卡动效 |

按用途分类（`catalog()` 的 `tag`）：**官方卡面动效 133 支**（`<设计>[_<期次>]_<槽>_v.usm`）/
**官方·其它 93 支**（`Extra_Epic`、`EREwipe`、`EmblemEffect` 这类非卡面动效）/
**工坊·自制 180 支**（`<hash>_v.usm`）。**其中 182 支当前被 `~mods` 覆盖**（目录里会标出来）。

**取片优先级**（`movielib.fetch`）：① 直接读**基础包/工坊包的原始条目**（`maker.extract`，**绕开 ~mods**，
拿到的永远是原片）→ ② 历史解压缓存 `_data\cache\anim\src\` → ③ `cue4parse -f raw` 兜底
（**只有这时可能取到 ~mods 的覆盖版本**，函数会标明）。

- **别用 cue4parse 直接整理"原片"**：会走 `~mods` 覆盖。实测导 `0500_316_f02_v.usm` 拿到的是 281 的字节
  （2,301,024 B），因为 `ZZMv316_P.pak` 正盖着它 —— 目录里会标 `← 已被 ~mods 覆盖`。
- GUI 里的入口：卡面重绘 v0.8.0「动效影片」块 → **从库里选…**（带过滤，双击/回车取用，
  官方排在前面，覆盖状态也会标出来）。

- `TARGET` 三种写法都认：**14 位卡号** / `0500/316` / `0500_316`（可加 `_f02` 指定槽位，默认 f02）。
- 别名会自动查 `anim-map.csv`；`info` 会告诉你**这一期影响你队里哪几张卡**（读存档副本，只读）。
- `build` 的 mount/seed **自动取自目标影片所在的基础包**，不用手填；出包后打印自检结果。
- `install` 写 `~mods` 失败会提示"游戏还开着？"并给出手动路径；`status --scan` 是"命中和名条目数"
  （>1 = 已挂载），不用进游戏。
- 产物默认在 `_data\out\`、`_data\exports\`；`EF27_MODS_DIR` 可以把安装目录指到别处（测试用）。

## 工具

| 文件 | 作用 |
|---|---|
| `maker.py` | **读写主线**：`--build` 出 pak、`--list` 看记录/目录、`--verify-rebuild` 结构自检、`extract()` 取影片 |
| `moviepak.py` | 只读：扫记录（校验 SHA1）、切索引、判明文/加密、AES-ECB 解密、读 mount |
| `pak_dump_index.py` | 只读：把 index / PHI / FDI / 编码条目区解密落盘（`_data/blobs/`） |
| `pak_footer_probe.py` | 只读：批量扫一目录的 pak，解析 footer + index 头 |
| `patch_base_movie.py` | **已停用**：改 pc7000 的「追加+改指」。见下 |
| `_data\probe_*.py` / `diff_pak.py` / `bisect_test.py` / `roundtrip_test.py` / `make_preview.py` | 一次性排查与预览脚本（作用见 src\shared\base\docs\卡面与层.md §8.14 的表） |
| `_data\` | `out\` 产物、`compare\` 对照图、`backups\` 备份、`exports\` 临时导出、`blobs\` 解密段、`*.txt` 扫描报告 |

**`patch_base_movie.py` 为什么停用**：它假设 pc7000 的编码条目区是固定 12 字节（`0xE0000000, offset, size`）。
实测 pc7000 **不是**：295 条挤在 67,892 字节里、**变长**（压缩条目带分块信息，首条 `0xE0801060` 解出
`Encrypted` 标志 + 块信息），FDI 里的值是指向条目区的**字节偏移**（316 = `61156`，不是 `12×n`）。
要改 pc7000 得先把 UE 的 packed entry 编码啃下来 —— 而 `~mods` 覆盖已经能用，**这条路不需要了**。
（`probe_entries.py` 保留了当时的量测代码，将来要动 pc7000 从它接着查。）

## 一张卡播哪段影片：解析路径（2026-11-29 实测）

```
卡号 player_id
  ├─ bits 44-47 → 设计码 nibble → '0500'      ← 位域算法，不是表
  ├─ bits 28-43 → 期次 / agent → 316
  └─ 层名 = '<设计>_<期次>_f02_v'              → 0500_316_f02_v
        │
        ├─① 别名换算  filenameConvTable.csv
        │     游戏内：game\cpk\dt200_console_all.cpk → common/etc/playercard/filenameConvTable.csv
        │     导出副本：src\shared\base\card-render\cardrender\anim-map.csv（9,862 行，before → after）
        │     实测 0500_316_f02 **没有别名叫** → 原名直接用（有别名的例子：0500_310_f02 → 0500_281_f02）
        │
        ├─② ManaTexture  Thumbnail/Player/Variation2022/<层名>.uasset（~2 KB，IoStore/pc1000）
        │     指向 /Game/Movies/PlayerCard/<层名>
        │
        ├─③ FileManaMovie  Movies/PlayerCard/<层名>.uasset（在 .pak 里，路径与影片同级）
        │     FilePath 明文 = 'PlayerCard/<层名>.usm'
        │
        └─④ 真正被打开的文件  PesConsole/Content/Movies/PlayerCard/<层名>.usm
              物理位置：game\pak\pc7000_console_win.pak（295 条，0500 只占 18 个期次）
              ← 我们就是在这里用 ~mods 的**同名** .usm 覆盖它
```

- **它不是"一张卡 → 一支影片"的表**：名字是**算出来的**，表只负责两件事：
  ① **别名换算**（同一支片子被多期共用时，`filenameConvTable.csv` / `anim-map.csv`）；
  ② **少量预设**（`studio\resources\native-card-presets.json`，605 条，逐 design/agent 列 f01/f02/f04/f05/f10 的文件名）。
  另外每个 FileManaMovie 资产里还内嵌着 `FilePath` 字符串（③）——也是"写死的"，但逐资产。
- **共享粒度 = (设计码, 期次)**，不是单卡：2026-11-29 实测换掉 `0500_316_f02_v` 后，**这一期所有卡一起变** ——
  用户队里 **20 张**（Hazard、George Best、Maldini、Shevchenko、Cannavaro、Kaká、Gullit…），
  模板池里 **44 张**。`0500` 在用户队里共 77 张、分布在 30 个期次，所以"换一期"≈ 换掉其中一批人。
- **单卡专属动态背景：不可行（2026-11-29 已证伪，别再试）**。证据：
  ① `native-layers.json` 里 38,191 张卡的**每卡层只有 `f01`/`m01`/`f09`**，`f02/f05/f10` 这类动效层
  **一条每卡资产都没有**；② 动效层按 `anim[设计码] = {design: [...], variants: {期次/agent: [...]}}` 组织，
  粒度只到「设计码」和「期次」；③ 卡数据 payload（30 个键，实测 Hazard）**没有任何**指向动效层/影片的字段；
  ④ `Movies/PlayerCard/0500_316_f02_v.uasset`（FileManaMovie，`FilePath` 就在它里面）不在 pc0000/pc7000 的
  名录里 → 在 IoStore（pc1000），要改成 utoc/ucas 覆盖，但**改了也只影响整期**。
  → 想要"单卡动效"只剩两条极端的路：改**卡号位域**（period 一变，卡框/设计一起变，不是同一张卡了），
  或照工坊那套做**自制卡**（`<hash>_v` 的 ManaTexture 是每卡的，见 src\shared\base\docs\卡面与层.md §4），都不是"改现有卡"。
- **另一个"改引用"的思路（2026-11-29 量过，未做）**：② 和 ③ 里都有**等长改名位**——
  ③ FileManaMovie 的 `FilePath` 是 `PlayerCard/0500_316_f02_v.usm`（29 字符），
  ② ManaTexture 的软引用是 `/Game/Movies/PlayerCard/0500_316_f02_v`（37 字符），
  都能等长替换成别的期次（如 `0500_281_f02_v`，pc7000 里现成），**包只有 1.3~2.1 KB、零素材**。
  门槛在工具：两个资产都只在 **IoStore**（`pcXXXX.utoc/ucas`），而 `src\shared\base\mod-pack` 目前**只支持单 export 的
  Texture2D**（见 `src\shared\base\mod-pack\说明.md`「边界」），`FileManaMovie` 不是贴图写不了，要扩库才行。
  粒度仍是**整期**，救不了单卡；收益是"不遮蔽官方 `.usm`、可指向现成影片、不占体积"。
- 量测/统计脚本：`_data\trace_anim_path.py`（只读；查别名行、算区间覆盖、列受影响卡号）。
  存档是 WAL，直接以 ro 打开会失败 —— 先拷一份再读（`EF27_SAVE_DB` 指向副本）。

## 影片名怎么定位 / 怎么取官方原片

**卡号 → 设计码 / 期次**（`native-layers.json` 里没有这张卡也能算）：

```
design = '0%x0%x' % ((cid >> 44) & 0xF, (cid >> 40) & 0xF)   # 0x5013... → '0500'
period = (cid >> 28) & 0xFFFF                                 # → 316
影片名 = '<design>_<period>_f02_v.usm'
```

例：`88045755863174` = `0x5013c0009086` → 0500 / 316 → `0500_316_f02_v.usm`（阿扎尔）。

**必须查别名表**（`src\shared\base\card-render\cardrender\anim-map.csv`，9,862 行；游戏自己用的换算）：

```
0500_310_f02 → 0500_281_f02
0500_296_f02 → 0500_281_f02
```

写到 310 那个名字，引擎永远不会去找。**影片按「设计码 + 期次」共享**：换一段 = 整期（每期 11 张）一起变。

**官方影片在哪**：`game\pak\pc0000_console_win.pak`（3936 条，mount `../../../`）、
`game\pak\pc7000_console_win.pak`（295 条，mount `.../Content/Movies/`）、`ProgramData\...\Download\pc9xxx`（少量）。
`pc7000` 里 0500 只下列期次：`0/256/266/281/291/292/293/295/309/313/316`（18 个文件），**没有 310**。

**取原片**：`maker.extract(pak, name)` 返回 `(payload, 记录偏移, 大小)`，只支持**未压缩(stored)**条目。
pc7000 里 316/309/313/256 是 Zlib 压缩条目（块表未啃），但
`src\tools\card-redraw\_data\cache\anim\src\<层名>\PesConsole\Content\Movies\PlayerCard\<层名>.usm`
里有历史解压缓存可直接用（阿扎尔 316：240×344、**1603 帧**、13.86 MB）。

**导出对比**：`usm.info(bytes)` 看分辨率/帧数 → `usm.video_stream(bytes)` 出 `.m2v` →
`dist\ef27-add-card-v1.7\app\ffmpeg\ffmpeg.exe -i x.m2v -c:v libx264 -crf 26 x.mp4`；
4 帧拼图用 `-vf "select='eq(n\,0)+eq(n\,N)+…',tile=4x1" -frames:v 1`。产物放 `_data\compare\`。
`_data\make_preview.py` 能直接出「改前/改后」的帧表 + 合到卡面上的效果图。

**已知同字节的片子**：`0500_281 / 291 / 293` 完全相同（sha1 `2137691902ad`，2,301,024 B，300 帧），
拿它们互相当 A/B 会"看着一模一样"。

## 试机记录（2026-11-29）

| 轮次 | 动作 | 结果 |
|---|---|---|
| 1–3 | 明文索引 / 换全新名 / 三件套同 stem | 游戏起不来 → 明文索引 + 无 0x01 处理 |
| 4 | 索引 AES 加密（旧尾布局） | 能进游戏 ✅（但包其实没挂上，见第 7 轮） |
| 5 | 目标 `0500_281_f02_v.usm`（阿扎尔同设计的别期） | 无变化 —— 但 281/291/293 三份字节完全相同，本来就"换了个寂寞" |
| 6 | 目标 `0500_316_f02_v.usm`，payload 用 281 那段 | 无变化 ❌（当时以为 = 覆盖失败，实际是包不合法） |
| **7** | **修好两处格式后**，mount/seed 与 pc7000 一致，payload 用 281 那段 | **游戏内动效变了 ✅ 验收成功** |

第 4~6 轮全部栽在同一个 bug 上：包不合法 → 引擎静默跳过 → "能进游戏"被误当成"已挂载"。

## 待办

1. **自制 USM（内容端）**：现在只能换**现成**片子。要自己产出动效，得写 muxer ——
   `cardrender\usm.py` 是解码端（`@SFV` 里是 MPEG-1/2 基本流，块布局 `id(4)+size(4)+24 B 子头+数据从 off+32`），
   反向封装即可；目标 240×344。**格式侧已无未知数，风险只在 Sofdec 兼容性**。
2. 打包工具化：把「选卡 → 选 USM → 出 pak → 装 ~mods」做成一个小 GUI/脚本，
   复用 `maker.build`（现在它是经过验收的实现）。
3. （可选）啃 pc7000 的 packed entry 编码 —— 只有将来要"改基础包"时才需要，见 `probe_entries.py`。

## 注意

- **沙箱坑**：`python.exe` 的 stdout **不能接管道/重定向**（`| Select-Object`、`> file`、`2>&1` 都会
  `Access to the path '\\.\pipe\...' is denied`）。要么直接打屏，要么让脚本自己 `write_text` 落盘。
- 官方影片名 = `<设计>_<期次>_<槽>_v.usm`（18 字符）；工坊/自制 = `<hash>_v.usm`（17 字符）。
  **索引里的名字 = 游戏请求的路径名**，USM 内部的 `filename` 是另一回事。
- `game\PesConsole\Content\Movies` 磁盘上不存在，影片全在 pak 里。
- 索引哈希是**明文索引**的 SHA1（与"是否加密存储"无关）。
- 当前 `~mods` 里装着的测试包是 `ZZMv316_P.pak`（316 播 281 的片子）；正式用之前记得换成自己的内容或删掉。
