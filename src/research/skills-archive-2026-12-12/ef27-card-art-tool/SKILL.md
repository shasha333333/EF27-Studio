---
name: ef27-card-art-tool
description: ef27offline 工坊卡面工具（换卡面 v1.0，已并入卡面重绘 tools）：替换工坊球员立绘并处理大图、横版和方图预览。
whenToUse: 用户要换工坊卡面、调预览布局、卡面黑图/影分身/比例不对，或回滚原版容器时。
---

> 技能目录：[`../README.md`](../README.md)。遇到跨领域问题时按目录中的职责边界选择主文档。

# 换卡面工具 v1.0（工坊 171 张卡）

> **2026-12-11 起已并入** `work\ef27-card-redraw\tools\`（GUI 仍是 `swapper.py`，启动器在卡面重绘根目录）；
> 新的「自制卡」卡面走 `ef27-card-face` §3.7 的 5 层模式，不再走本工具的 171 张母版。

> 长操作（单次 >30 秒或累计 >2 分钟）与大规模改动，先按 `ef27-growth-modding` 的「审批纪律」征得用户同意再动手。

位置 `work\ef27-card-redraw\tools\`，入口 `打开换卡工具.cmd`；核心 `swapper.py`（GUI）、`toolpack.py`（合成/打包）、`cardface.py`（卡框合成；**2026-11-28 起真实现搬到 `work\ef27-base\card-render\cardrender\cardface.py`，这里只是别名垫片**）、`composition.py`（卡号→设计）。

## 流程

1. 选目标卡（工坊立绘库 171 张）
2. 选人物图（抠图）+ 可选背景图
3. 预览：竖版大图 / 横版（游戏内显示）/ 方形纹理
4. 拖拽/滚轮/Spinbox 调布局（仅背景图模式）
5. 应用（游戏必须退出）→ 重启游戏生效
6. 自动备份 `previous\<时间戳>\`；原版在 `original\`

## 变体与槽位

尺寸、槽位分工、选图优先级的**事实统一写在 `ef27-card-types-render`**，这里只留本工具相关的两条结论：

- 方形槽位 1:1、横版槽位拉伸 1.36 倍 → 同一张 `_` 纹理不可兼得；**取舍：方图=横版压扁，保横版正确，方形略窄**（用户 2026-11-24 确认）。
- 10 个变体全替换才整体生效（F09 / M01–M06 mini 槽位）。

## 母版参数

- 竖版 512×736：背景 cover + 人物贴底
- 横版 720×528（官方列表卡 466×342=1.363），右侧人物窗口 **506**（528×0.96），`scale` 是窗口内放大裁切（20–200%）
- 方形 = 横版母版压扁
- 编码前必须 `frame.convert("RGB")`（RGBA 直接编码会像素错位 → 大图影分身 + 小图彩色棋盘格）

## GUI 坑

- 无背景图时禁用布局调整（否则残影）
- `_layout()` 统一入口：无背景返回 None，有背景才传给 build_full
- `refresh()` 合成分支提前 return → 目标卡预览必须画在 return 之前
- `settings.json` 必须存**绝对路径**并规范化，否则 `exists` 失败、预览空白

## 排错/回滚

| 现象 | 处理 |
|---|---|
| 启动 ~7s 后退出 | 容器被拒 → 还原 `original\` |
| 黑图/红图 | 通道顺序：`B,G,R,A`；A=0 透明、255 不透明 |
| 小图碎片/棋盘格 | 未按变体类型分流或未 convert RGB |
| 头/手被裁 | 母版合成后再缩放变体 |

回滚：`python -B work\ef27-card-redraw\tools\swapper.py --restore` 或复制 `original\PCWorkshop_Portraits_P.*` 回 `~mods`。

## 状态

v1.0 已冻结（2026-11-24，用户验收）；已知限制：仅工坊 171 张、小图与横版联动、队徽统一巴萨、官方卡不支持。

> 官方卡 / 任意卡种的"整张卡面自制"（底纹、人物、角标、关动态背景、批量）已另起工具与文档：见 **`ef27-card-face`**
> （`work\ef27-card-redraw\tools\make_card_face.py`、`batch_card_face.py`）。本工具仍是工坊 171 张卡的 GUI 换图方案。
官方**普卡**（pc1000 `Thumbnail/Player/<球员号>_`）的卡面替换已于 2026-11-26 用独立脚本
`work\ef27-card-redraw\tools\pc1000_portrait.py` 打通，做法见 `ef27-official-card-route`；工坊这套工具仍只管工坊 171 张。

## 「卡换卡」在字节层是怎么做的（2026-12-04 读码）

入口 `swapper.py --swap <目标卡号> <来源卡号>`（GUI 的「娱乐项」勾选框），唯一实现 `build()`（`swapper.py` 第 255 行起）。
**不是复制贴图，是原位移植**：

1. `Container()` 每次从 **`original\PCWorkshop_Portraits_P.*`（作者原版，545 MB）** 重建，不在当前 `~mods` 上叠加；
   索引来自 `data\`（`manifest.json` 资源路径、`chunk_blocks.json` 块区间、`streams.json` 块 offset/clen/ulen、`order.txt` 哈希顺序）。
2. `variants(pid)` 按卡号前缀扫 manifest，`Thumbnail/Player/`=P 目录、`Variation2022/`=V 目录，各 5 层（`_ / _b / _m / _l / f`），
   必须**正好 10 个**，缺一个直接报错 → 所以「只换不增」，给新卡号造资源这条路走不通。
3. 每个变体：块 `zlib.decompress` 拼成完整 uasset；**两张卡该变体长度必须相等**（`len(t) != len(d)` 报错），
   这是只能工坊卡之间换的根本原因。
4. `_diff_region()` 找两张卡字节不同的最长连续段（间隔 ≤4096 合并），夹到 `[2048, len-2048]`——
   **头 2048 B / 尾 2048 B 永远保留目标卡自己的**（格式与元数据）。
5. `new = 目标卡字节`，`[lo:hi]` 换成来源卡同一段 → 像素体换人、头尾不变。
6. `_try_compress()` 回压到**原块压缩预算**：没改的块直接沿用作者原压缩字节；改过的块按 `QUANT_BITS=(1..6)`
   降精度（`& (0xFF<<bits)`，跳过 `0xFF` 即不动 alpha）用 zlib level 9 压，直到 ≤ 原 `clen`，否则报「压缩超预算」；
   结果右侧补 0 到原长度、写回 ucas 同一偏移，**容器大小不变**。
7. utoc 哈希表：`hash_base + index*33` 处写 20 字节 `sha1(new)`，否则引擎哈希校验对不上。
8. `install()` 先备份 `previous\<时间戳>\` 三件套再写 `~mods`；`--restore` 从 `original\` 拷回。

**三条性质**：① 绝对不叠加（每次都从 original 重建，换 B 会把 A 冲掉）；② 只换不增（目标路径必须已存在）；
③ 「无损」指像素字节直拷，但触发重压的块会掉 1~6 个低位（报告里的 `max_bits`），未改动的块逐字节原样。
