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
