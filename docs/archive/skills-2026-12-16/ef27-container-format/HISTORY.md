# ef27-container-format 历史记录

> 旧版 SKILL.md 与合并进来的内容都归档在这里；SKILL.md 只留当前规则。


---

## 归档：ef27-container-format 旧 SKILL.md（重构前全文）（2026-12-12 重构时从 SKILL.md 移入）

---
name: ef27-container-format
description: ef27offline UE4.26 IoStore v2 容器格式：TOC、头部、AES 回写和 mod 容器约束。
whenToUse: 用户要解析 utoc/ucas、重打包容器、AES 解密原生容器，或改容器后闪退/黑图/发布验证失败时。
---

> 技能目录：[`../README.md`](../README.md)。遇到跨领域问题时按目录中的职责边界选择主文档。

# 容器格式（UE4.26 IoStore v2）

> 长操作（单次 >30 秒或累计 >2 分钟）与大规模改动，先按 `ef27-growth-modding` 的「审批纪律」征得同意再动手。

## 三种容器长得一样，差在 flags 与内容

| | 原生 `game\pak\pc1000_*` | 工坊 `~mods\PCWorkshop_*` | 自制 mod（B 路线工具） |
|---|---|---|---|
| 头 | 标准 144 B TOC 头，MAGIC `-==--==--==--==-` | 同 | 同 |
| flags（偏移 80） | **0x0b** = Compressed\|Encrypted\|Indexed | 0x09 = Compressed\|Indexed | 0x09 |
| 块数据 | AES-256-ECB + zlib | zlib 明文 | zlib 明文 |
| 目录索引 | **加密**（3.45 MB 随机字节，zlib 解不开） | **明文**（开头就是 `\n\0\0\0../../../\0`） | 明文 |
| 额外 | — | Konami 自定义头 79,700 B | **包存储表 chunk（类型 10）** |

> 早期记录写"原生 TOC/目录索引明文"是错的：pc1000 实测 flags=0x0b、索引解不开（所以搜不到 `Thumbnail`）。
> pc3099 未复核，别想当然。

## TOC 布局（v2，通用）

| 偏移 | 内容 |
|---|---|
| 0 | 144 B 头：MAGIC(16) + version=2 + `hsz/entries/blocks/bsz/ncm/cml/blk/dis/partitions`（从 20 起 9 个 u32） |
| 80 | flags：bit0 Compressed、bit1 Encrypted、bit3 Indexed |
| 144 | `entries × 12`：chunk id |
| + | `entries × 10`：chunk 逻辑区间 `[start:5 BE][size:5 BE]` |
| + | `blocks × 12`：**块表** `[offset:5 LE][clen:3 LE][ulen:3 LE][method:1]` |
| + | `ncm × cml`：压缩方法名（`Zlib` + 补零） |
| + | `dis` 字节：目录索引（工坊=明文 FString 挂载点 + 目录/文件/字符串池；原生=密文） |
| 尾 | `entries × 33`：哈希 `SHA1(未压缩载荷) + 12×0 + 0x01` |

- 重打包只需重写 **块表 + 哈希表**，容器尺寸可变（重排 ucas 即可）。
- **TOC 里的 chunk 顺序必须与目录/头里的顺序一致**，否则加载器索引全错（retoc `pack-raw` 按 id 排序会闪退）。

## 自定义头（工坊/原生）

- 工坊头 79,700 B：`32B 前缀`（自身 chunk id + u32 count + 常量 0, 8, 0x0000c164, 0, count）+ N×8 B 包 id + N×16 B 元数据 + 12 B 尾。
- 原生 pc3099 头 65,536 B：同结构（补零到 64 KB）。
- 头部**不含偏移/大小**，只是目录；chunk 集合不变时可原样保留。

## AES 回写（原生，已验证）

- 密钥见主手册 `ef27-growth-modding` 末尾（唯一来源）。
- 原生块：解密 → zlib 解压 → 改载荷 → 压缩 → 补零到 16 B → AES-256-ECB → 截到 clen。
- pc3099 全 5,984 块「解密→重加密」逐字节 0 差异。

## B 路线的自制容器（未加密）

`Trians\eFootball-PC大小头像生成工具\portrait_kit\iostore.py` 从零写 v2 容器：
header 144 + chunk ids + ranges + blocks + `Zlib` + **明文索引**（挂载点 `../../../`）+ sha1 元数据；
另外多写一个 **chunk 类型 10 的包存储表**（`uasset.py: package_header()`）——这是"能加载"的关键，缺了就是"能启动、不生效"。

我们自己的 `toolpack.py` **只改块表 + 哈希表、不写目录索引、不写包存储表**，所以只能给已有容器换内容，不能用来做 B 路线打包。
块表/哈希槽的具体改法与两条路线对比见 `ef27-official-card-route`。

## 踩坑

| 现象 | 原因/处理 |
|---|---|
| 启动 ~7 秒后退出 | 容器被拒（头部/偏移不匹配）→ 还原备份 |
| 启动 10 秒内无窗口 | 容器损坏 → 对比备份哈希还原 |
| `retoc pack-raw` 后闪退 | TOC 顺序被排序，必须保持原顺序 |
| 标准头容器放 `~mods` 能启动但不生效 | 缺包存储表 / chunk id / 目录索引（见 `ef27-official-card-route` §2.2） |
| 原生容器搜不到资源路径 | 目录索引是密文（flags 0x0b）；工坊容器才是明文 |


---

## 归档：ef27-cue4parse-export SKILL.md（2026-12-12 重构时从 SKILL.md 移入）

---
name: ef27-cue4parse-export
description: ef27offline CUE4Parse 只读导出：资源定位、导出调用和 mod 挂载检查。
whenToUse: 需要从游戏容器导出官方卡面或其它资源（PNG/JSON/字体/USM）、列出资源路径，或想知道某类资源在哪条路径下时。
---

> 技能目录：[`../README.md`](../README.md)。遇到跨领域问题时按目录中的职责边界选择主文档。

# CUE4Parse 只读导出

> 长操作（单次 >30 秒或累计 >2 分钟）与大规模改动，先按 `ef27-growth-modding` 的「审批纪律」征得用户同意再动手。

## 工具与约束

- 工具：`work\ef27-base\bin\cue4parse\cue4parse.exe`（0.2.0 / CUE4Parse 1.2.2），**必须保留同级整个 `native\` 目录**
- 路径：工具目录、输出目录用纯 ASCII；原中文路径启动报 `0xC0000142`
- AES key：从主手册 `ef27-growth-modding` 末尾读取，本地传参，**不要打印/外传**

## 正确调用（一次约 1.4–1.9 秒）

```powershell
$root = (Resolve-Path '.').Path
$tool = (Resolve-Path 'work\ef27-base\bin\cue4parse').Path
$key = [regex]::Match((Get-Content '.dsh\skills\ef27-growth-modding\SKILL.md' -Raw), '(?i)0x([0-9a-f]{64})').Groups[1].Value
Push-Location $tool
try {
  & '.\cue4parse.exe' -i (Join-Path $root 'game') -k $key -g GAME_UE4_27 `
      -p '*Thumbnail/Player/Variation2022/*<卡号>_*' -o '.\export-x' -f png
} finally { $key = $null; Pop-Location }
```

- `-p`：精确路径或通配符；`-l` 只列出匹配
- 输出保留 `PesConsole/Content/...` 挂载路径

## 卡面资源命名（重要）

| 资源 | 路径 | 内容 |
|---|---|---|
| **特色卡完整卡面** | `Thumbnail/Player/Variation2022/<设计>_f01_<14位卡号>_.png` | 含设计层的整张卡面（240×340） |
| 同卡其它变体 | `Variation2022/<卡号>_.png`、`<设计>_m01_...` | |
| 普卡头像 | `Thumbnail/Player/<卡号低28位>_.png` | 180×180 头肩抠图（透明底） |

> 易错：用低 28 位去 `Thumbnail/Player/` 只能拿到普卡头像；特色卡必须用 **14 位卡号** 查 `Variation2022`。

## 卡住的三种原因（务必避免）

| 错误 | 现象 | 正确 |
|---|---|---|
| `-i` 传单容器/临时目录 | 卡在 `Loading ...` | `-i` 必须是完整 `game` 根目录，用 `-p` 定向 |
| `-g GAME_UE4_26` | 卡住或 global Loader chunk 报错 | 必须 `GAME_UE4_27` |
| `Start-Process`+重定向 / PowerShell 管道 | 进程阻塞（墙钟 546s、CPU 0.75s） | ASCII 工具目录内直接 `& '.\cue4parse.exe' ...`，不接管道 |
| 残留多个 cue4parse 进程 | 互相干扰 | 先 `Stop-Process -Name cue4parse` |

正常输出包含 `Total assets: 344454`、`Added wildcard: ...`、`Processed N packages`；**30 秒无输出即判定参数/调用方式错误，不要等**。

## 已验证导出的例子

`133543_`（哈兰德）、`3258379_`（亨利）、`106652359466145_`、`89059368115344_`、`52845277743527`（→ `0300_f01_...` 完整卡面）。

## 2026-11-28 新确认可导出的资源（做卡面渲染/预览用）

| 要什么 | `-p` 模式 | `-f` | 说明 |
|---|---|---|---|
| 卡框蒙版 | `*effect/PlayerCard/Textures/T_PlayerCardFrame*` | png | Epic/Trend/Highlight 三张，与作者 `卡框\*.png` SHA1 相同 |
| 卡框配色表 | `*effect/PlayerCard/BluePrints/DT_PlayerCardFrameColor*` | json | 47 行，键 `<设计码高nibble>_<y>_<z>`，行内含 FA/FB 颜色 |
| **游戏字体** | `*UI/Font/eFootball*` | raw | 产出 `.ufont`，magic 是 `OTTO`/`00010000` = **OTF/TTF 本体**，改扩展名即可 |
| **队徽** | `*Symbol/Emblem/e_<6位队号>_r*` | png | 6,688 个；`_r` 真实、`_f` 幻想 |
| 动效影片 | `*Movies/PlayerCard/*.usm` | raw | 320 个，`CRID`；解码见 `ef27-card-face` §2.3 |
| 卡面组件纹理 | `*UiPlayerCard/Tex*` | png | `UiPlayerCardInfo_eFootballLogo`（e 标志）、`RarityStar_0..5`、`BoosterSlot` 等 |
| 设计级底图 | `*Variation2022/<设计>_<agent>_<槽>` / `<设计>_0_<槽>_<例子卡号>_` | png | agent 级**不带卡号后缀**（Kepa `0600_1266_f01` = Arsenal 泡泡底） |
| m01（BC7） | `*Variation2022/*_m01_*` | png | `-f png` 会自己解 BC7；**不用**自己写解码器 |

> CPK 里的命名换算表不归 cue4parse 管：`common/etc/playercard/filenameConvTable.csv` 要用
> `Trians\efb27-删卡器V1.5.0\程序\cpk.py dump game\cpk\dt200_console_all.cpk ...` 导出（见 `ef27-card-face` §2.2）。
> **别只 dump 基础包**：游戏读的是**更新包** `game\ProgramData\KONAMI\eFootball\ST\Download\dt870_console_win.cpk`
> 里的同名表（多 38 行，2026-11-29 实测），两份要合并（更新包覆盖）。

## `-l` 的隐藏用法：判定「mod pak 到底挂没挂上」（2026-11-29）

`-l` **不去重** —— 同一个路径如果来自多个 pak，会**重复列出**。所以拿一个**基础包里也存在的文件**去扫：

- 基线 N 条 → 装了合法 mod 包后 N+1 条 = 包挂上了；
- 条数不变 = 包没挂上（引擎**静默跳过**，**"游戏能启动"不等于"已挂载"**）。

实测样本：`*WEPES_CI.usm` 基线 2 条 → 克隆包挂上后 4 条；`*0500_316_f02_v.usm` 1→2 条。
这是验证自建 pak 最快的办法（只读、约 2 s），比进游戏看效果快一个数量级。细节见 `ef27-card-face` §8.14。

## 想列/取「游戏里已存在的 .usm」别整批导出（2026-11-29）

全量约 1.2 GB，而且没必要。用 `work\ef27-base\movie-pack` 的影片库：

- `cli.py movies [--slot f05]`：只扫容器索引列目录（406 支，不落盘）；
- `cli.py fetch <名字>`：按需取一支到 `_data\movies\`（优先直读基础包/工坊包原始条目，绕开 `~mods`）。

**别用本工具整批导「原片」**：它会走 `~mods` 覆盖 —— 实测导 `0500_316_f02_v.usm` 拿到的是覆盖后的 281 字节
（2,301,024 B），不是原始的 13.86 MB。
