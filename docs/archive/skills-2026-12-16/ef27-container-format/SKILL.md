---
name: ef27-container-format
description: ef27offline 容器与只读导出：IoStore v2/v8（pak/utoc/ucas）与 Konami CPK 的结构、AES、mod 容器约束，以及 cue4parse 导出/挂载检查（含 V3/UE5.7）。
whenToUse: 解析或重打包 utoc/ucas、读/改 Konami CPK（dt200/dt870）、做 ~mods 包、用 cue4parse 导资源或判断 mod 挂没挂上时。
---

# 容器与导出（IoStore v2/v8 / Konami CPK / cue4parse）

> **V3 状态（2026-12-14）**：`modpack.iostore.Container` 已支持 TOC v2/v8 与 Oodle 解压（V3 明文容器可读）；
> V3 写层不是改 TOC 版本号：`modpack.build.write_mod` 走“V3 legacy 模板 → `retoc to-zen --version UE5_7`”生成 v8
> / `SoftPackageReferencesOffset` 容器，`.pak` 用 V3 工坊 stub。旧 `write_container` 仍只写 v2。
> `retoc` 在 `Efb27Offine\work\ef27-base\bin\retoc`；V3 `to-legacy` 的输入目录必须同时有 `global_console_win.utoc/.ucas`
> （ScriptObjects）。cue4parse 参数由 `cardrender.cue_env` 自动选 V3 `GAME_UE5_7` + `eFootball-6.2.usmap`。

> 字节级偏移表、逐字段解码记录、旧实验（ManaTexture 黑屏、CPK 封装实验）见 `HISTORY.md`；
> 本机可用的现成实现：`work\ef27-base\mod-pack\modpack\`（iostore/uasset/cityhash）与
> `work\ef27-base\mod-pack\pack.py`。

## 1. 三种容器，别混

| 类型 | 文件 | 说明 |
|---|---|---|
| UE IoStore v2 | `.pak` + `.utoc` + `.ucas` | 游戏/`~mods` 的 mod 容器；`.pak` 小壳、`.utoc` 目录、`.ucas` 数据 |
| Konami CPK | `dt200_console_all.cpk` / `dt870_console_win.cpk` | 玩家数据表（pesdb/*.bin 等）；每张表再套 **ESYS** 封装（8 字节头 + 压缩/加密） |
| 工坊/自定义头容器 | `PCWorkshop_*.utoc/ucas` | 作者工具产物；结构与 IoStore 同族，但头/索引细节是作者改过的 |

## 2. IoStore v2 TOC（读容器时先对这里）

- 头：magic + version + header size / entry 数 / block 数；
- entry 表：每条 22 字节（chunk id + 段信息）；
- block 表：每条 12 字节 —— `offset / clen / ulen`（`clen` 压缩后、`ulen` 解压后）；
- 尾部：**hash 槽**，每条 33 字节（`retoc` 的 `hash_slots`）；
- 数据在 `.ucas` 里按 block 偏移读，`zlib` 解压（`modpack.iostore` 已封装）。
- 改容器 = 改 entry/block/hash 槽 + 写 ucas（`expand_test.py` 演示块预算扩容）。

## 3. Konami CPK

- `native_cpk.pyd` 提供 `Cpk(raw)` / `read(name)` / `unwrap(blob)` / `wrap(plain, orig)`（**逐字节还原原文件**）/
  `replace({name: blob})`；不需要 AES；
- 表名在 `common/etc/pesdb/`（`Player.bin` 400 B/条、`PlayerVariationDetail.bin` 168 B/槽、`Coach.bin` 176 B/条…）；
- **改 `dt870` 必须同步三份副本 + 两处哈希登记**（`live_publish`），否则网关判「需要更新」；
- 死路：`~mods` 放 `.cpk`、`game\cpk` 加新编号、往 `Download` 加 `pc9xxx`。

## 4. AES

原生 UE 容器加密；解密/重打包用 `work\ef27-base\bin\retoc\retoc.exe --aes-key <key>`（或 cue4parse `-k`）。
**密钥只本地用**（见 `ef27-growth-modding` 文末）。自己出的 `~mods` 容器**不加密**。

## 5. ~mods 打包约束（踩过的坑都在这）

- 只支持**单 export 的 Texture2D**；模板必须单层 mip（或像素已清零）、不能引用别的资源包；
- 一律写成 **BGRA8 未压缩单层**（真无损，体积=宽×高×4，容器内再 zlib）；
- 容器名：字母/数字/下划线、**必须 `_P` 结尾**、≤18 字符（`CF<后6位>_P`），不能和已装 mod 重名；
- 影片 pak 的 FDI 目录名必须 `/` 结尾并带完整父链；索引区尾 = 密文 + **16 个明文 0** + 标志字节（`0x01` 加密 / `0x00` 明文）；
- 判定「挂没挂上」：同名资源在 `cue4parse -l` 里**重复列出**（基线 1 条 → 装了 2 条）。

## 6. cue4parse 只读导出（原 `ef27-cue4parse-export`）

```
work\ef27-base\bin\cue4parse\cue4parse.exe -i <game> -k <AES> -g GAME_UE4_27 \
    -p "*Thumbnail/Player/*<卡号>_*" -o <out> -f png
-l <utoc>     # 列资源（判挂载、找路径）
```

- 一次导出约 1.4–1.9 秒；**别整批导**（`.usm` 千万别全导，卡死主因）；
- 命名：每卡 `Variation2022/<设计>_f01_<卡号>_`、`<卡号>_l`、`<卡号>_`；工坊卡 `<卡号>_{_b,_m,_l,f}`；
- 卡住的三种原因：整批 `.usm`、`~mods` 里同名 mod 干扰（先临时改名）、输出目录不可写；
- 导出前把**自己装的** `CF_*` 容器临时改名，否则会把 mod 当原版导出来。

## 7. 坑

- 容器名 ≥19 字符不挂载（实测）；`~mods` 递归扫描子目录，但名字仍要短。
- 读原生容器要提权（`retoc`）；改完容器闪退/黑图先查 hash 槽与块表。
- 工坊容器的索引只在**快照未变**时可信（`~mods` 里的活动容器被改过就会读错）。

## 8. 历史

TOC 逐字段表、ESYS 细节、ManaTexture/CPK 黑屏实验、cue4parse 全部失败案例，见 `HISTORY.md`。
