---
name: ef27-card-types-render
description: ef27offline 卡种判定与渲染搭配：卡种编码、资源优先级、槽位职责和卡框规则。
whenToUse: 需要判断某张卡是什么卡种、卡面预览/游戏里到底用哪张资源、换卡面该动哪几个槽位，或排查"预览黑卡/卡面显示错图"时。
---

> 技能目录：[`../README.md`](../README.md)。遇到跨领域问题时按目录中的职责边界选择主文档。

# 卡种与卡面渲染搭配

> 长操作与批量改动先按 `ef27-growth-modding` 的「审批纪律」。
> 本篇只回答**卡种从哪来、卡面用哪张图、该动哪几个槽位**，这三件事以本文为唯一出处（`ef27-card-art-tool` 与 `ef27-official-card-route` 只引用、不重复写）。
> 写盘见 `ef27-official-card-route`；分层/组合/动态层/整卡面自制见 `ef27-card-face`。

## 0. 一分钟决策

| 你要做的 | 看 |
|---|---|
| 判断某张卡是什么卡种、游戏里显示什么名 | §1、§2 |
| 预览配色 / 分族对不上 | §3 |
| 换卡面该取哪张原图 | §4 |
| 某个槽位到底能不能换 | §5 |
| 工坊自制卡取不到图 | §6 |
| 预览成了一张黑卡 | §7 |

## 1. 11 个卡种（按 Player ID 编码判定）

`card_type_code = (player_id >> 40) & 0xFF`。实测池内取值（14,965 张模板）：

| code | 卡种 | 池内数量 | 备注 |
|---|---|---|---|
| `0x00` | Standard 普卡 | 1,272 | 单资源 `Thumbnail/Player/<球员号>_` |
| `0x10` | **Legendary**（传奇） | 254 | 游戏内显示「传奇」，2026-11-26 验收 |
| `0x30` | **Trending-POTW**（状态火热 POTW） | 2,353 | 原生 class = Trending |
| `0x31` | **Trending-POTM** | 770 | 同上 |
| `0x32` | **Trending-POTS** | 325 | 同上 |
| `0x33` | **Trending-POTD** | 160 | 同上 |
| `0x40` | **Featured**（精选） | 303 | 原生 class = Featured，与游戏内同名、**不偏移** |
| `0x50` | **Epic** | 958 | 原生 class = Legendary；游戏内显示 Epic（2026-11-26 验收） |
| `0x51` | **Epic-BigTime** | 168 | 原生 class = Epic；游戏内显示 Epic-BigTime（同日验收） |
| `0x60` | **Highlight** | 7,665 | 原生 class = Featured；游戏内显示 Highlight（同日验收「高光同理」） |
| `0x61` | **Highlight-ShowTime** | 737 | 原生 class = Highlight；游戏内归高光族 |

- 覆盖表：`work\ef27-add-card\card-type-codes.json`（只写需要纠正的 code，其余回退存档 `card_type`）。
- **BigTime / Epic 已定案（2026-11-26 游戏内验收）**：`0x50` 显示 **Epic**、`0x51` 显示 **Epic-BigTime**，高光族同理
  （`0x60` Highlight / `0x61` Highlight-ShowTime）。之前觉得"分不清"是因为**存档/原生 class 用的是另一套低一档的名字**
  （80=Legendary、81=Epic、96=Featured、97=Highlight），见 §2；位域本身分得很清（`0500` vs `0501`）。
- 判断"这张卡能不能换卡面、该换哪些层"**不要只看 `card_type`**，要看 ①卡号位域算出的设计码 ②容器里实际有哪些资源
  （`work\ef27-base\card-render\cardrender\native-layers.json`）。
- **有卡无图**：`89139361874801`（亨利）、`89138019852950`（Elkan Baggott）在**所有容器里 0 条卡面资源**，
  设计码 `0501`，既没有 `_`/`_l` 也没有 `f01/f09/m01`（这两张也不在原生 class 表里）。
  它们不按这些路径取图，补整套层也不生效（实测结论见 `ef27-card-face` §8）→ 纹理层无解，只能在数据层（卡号↔设计映射）解决。
- 兜底规则（都在加卡器里实现）：
  - 同 code 内的子类（`0x60` 里 36 张 DB 标 Epic）仍以存档值为准
  - `work\ef27-add-card\showtime-designs.json` 手工指定
  - 存档标 Highlight 但设计族不是 Highlight 的，按设计族修正
  - **不要按设计族整族覆盖卡种**
- **卡种只影响预览配色，不参与选图**：换卡面时不需要按 11 个卡种分叉。

## 2. 两套名字：存档/原生 class vs 游戏内显示名（2026-11-26 已验收）

卡号高位字节在**原生卡主数据**里就是 `class_value`，可逐张核对：
`runtime\root\outputs\reference\card-class-table.csv`（70,642 行，`player_id,card_class,class_value`）。

- `class_value` **等于**卡号高位字节（实测取值 0/16/48–51/64/80/81/96/97/112）。
- 池内 14,965 张里 14,818 张在这张表里，与存档 `managed_cards.card_type` **100% 一致（0 例外）**；
  差别只有"不在表"：70 张原版（多为新卡，含上节「有卡无图」的亨利与 Baggott）+ 77 张自制卡。
- 表里**没有 BigTime / ShowTime**——这两个是游戏内显示层的说法。

**同一字节、两套名字差一档**（存档与原生表用前一套，游戏 UI 用后一套）：

| 高位字节 | 设计族 | 原生 class（= 存档 `card_type`） | 游戏内显示（已验收） |
|---|---|---|---|
| `0x50` | 0500 | Legendary | **Epic** |
| `0x51` | 0501 | Epic | **Epic-BigTime** |
| `0x60` | 0600 | Featured | **Highlight** |
| `0x61` | 0601 | Highlight | **Highlight-ShowTime** |
| `0x10` | 0100 | Legendary | **Legendary（传奇）**——同名，不偏移 |
| `0x40` | 0400 | Featured | **Featured（精选）**——同名，不偏移 |
| `0x30–0x33` | 0300–0303 | Trending | **Trending-POTW / POTM / POTS / POTD**（状态火热 + 子类） |

- **命名规律 =「系列 + 子类」**：高位字节的高 nibble 是大系列（0 Standard / 1 Legendary / 3 Trending / 4 Featured / 5 Epic / 6 Highlight），
  低 nibble 是子类（0 = 基础；1 = 特殊子系列，`0501`=BigTime、`0601`=ShowTime；`0300–0303` = POTW/POTM/POTS/POTD）。
  名字只看这一个字节，与存档 `card_type` 字符串无关。
- `work\ef27-add-card\card-type-codes.json` 已按**游戏内显示名**写入
  `48–51 = Trending-POTW/POTM/POTS/POTD`、`80=Epic`、`81=Epic-BigTime`、`96=Highlight`、`97=Highlight-ShowTime`
  （只写要覆盖的 code；`64` 不写 —— 回退存档 `Featured` 正好与游戏内「精选」同名）。
- **卡框形状与两套名字无关**：卡框是 UI widget `PlayerCardFrontInfo`，只有 6 个 kind state
  （`data\studio\pc-source\pc-card-widgets.json`；映射见 `studio\pc-resources\native-card-dispatch.json`：
  Legendary/Epic → 同一 state 1，Featured/NTFP/Highlight → 同一 state 4，**BigTime → 单独 state 5**）。
  所以**卡框形状**上 Legendary 与 Epic 一样、Featured 与 Highlight 一样，只有 BigTime 的形状是单独一套。
  这只是「形状 / kind state」，**不等于分族** —— 分族见 §3。
  **名字朝向与卡框配色行也是按卡种/设计码定的**，但注意两点（2026-11-28 更正）：
  ① 精选 **Featured 是竖排**（官方 `kind_states.Featured = 4`），横排只有普卡/Epic/BigTime/传奇；
  ② 配色行是 `<高nibble>_<子类nibble>_<变体>`，**中间位是子类**——`3_0_0` 绿=POTW、`3_1_0` 青=POTM、
  `3_2_0` 橙金=POTS、`3_3_0` 金=POTD、`5_1_0`=BigTime、`6_1_0`=ShowTime；旧写法 `3_0_3` 只对 POTD 碰巧同色。
  详情以 `ef27-card-face` §3.2 / §3.3 为唯一出处，本文不重复。
- **卡面队徽（EmblemClub / EmblemNationality）跟卡种无关**：它由卡数据里的归属字段决定
  （`initial_base_team_id` / `initial_base_national_team_id`），机制与探针见 `ef27-add-card` 的「已知限制」。

## 3. 分族：Epic 与 BigTime 一族，Legendary 自成一族（2026-11-27 定案）

「族」是预览**配色 / 卡框合成**的分组（`work\ef27-base\card-render\cardrender\cardface.py` 的 `family()`；
旧路径 `work\ef27-card-redraw\tools\cardface.py` 只是别名垫片），
判定依据是**游戏内显示名**（经 `card-type-codes.json` 映射后的值）在 `-` 前的前缀：

| 族（family key） | 覆盖卡种 | 池内张数 | 配色 | 框素材 |
|---|---|---|---|---|
| **Epic** | Epic `0x50` + **Epic-BigTime `0x51`** | 958 + 168 = **1,126** | 青→紫 | `epic.png` |
| **Legendary** | 传奇 `0x10`（**独立一族**） | **254** | 金棕 | `epic.png` |
| Highlight | Highlight `0x60` + Highlight-ShowTime `0x61` | 7,665 + 737 | 青→紫 | `epic.png` |
| Trending | `0x30–0x33`（POTW/POTM/POTS/POTD） | 2,353+770+325+160 | 金棕 | `trend.png` |
| Featured | `0x40` | 303 | 青→紫 | `epic.png` |
| Standard | `0x00` | 1,272 | 灰 | `epic.png` |

- `family()` 只做「`-` 前前缀归一」：`Epic-BigTime → Epic`、`Highlight-ShowTime → Highlight`、`Trending-POTW → Trending`；
  **`Legendary` 原样返回，不会被并进 Epic**。
- **⚠️ 禁止按原生 class 分族**：`card-class-table.csv` 里 `80=Legendary`、`81=Epic` 是**低一档的旧名**，
  直接拿它当族名会把 958 张 Epic 并进 254 张 Legendary。必须先过 `card-type-codes.json` 换成游戏内显示名，再交给 `family()`。
- 分族与 kind state 是两层：state 只管卡框形状（§2），不参与分族。所以 Legendary 与 Epic **形状相同、配色不同**；
  BigTime 与 Epic **形状不同、配色同族**。
- 下拉/列表里的短名（`BigTime`、`ShowTime`）只用于显示，`family()` 收不到它们（预览传的是全名 `TYPE_FULL`）；
  `DEFAULT_PALETTE` 里留的同色兜底键不影响分族结果。

## 4. 卡面资源选取优先级（官方卡）

按 14 位卡号在 `Variation2022/` 下取图，优先级从高到低：

1. `<卡号>_l`（**大图，通常才是卡面/抠图**）
2. `<设计>_f01_<卡号>_`
3. `<设计>_m01_<卡号>_`
4. 最大那张图
5. 回退普卡头像：`Thumbnail/Player/<卡号低 28 位>_`

## 5. 槽位分工（换卡面时该动哪张）

| 资源 | 尺寸/格式 | 角色 | 换不换 |
|---|---|---|---|
| `Variation2022/<卡号>_` | 180×180，PF_BC7 | 列表小图 | ✅ 已实测 |
| `Variation2022/<卡号>_l` | 240×340，PF_BC7 | **卡面人物大图**（透明底、整卡画布） | ✅ 已实测（B 路线 512×736 也可） |
| `<设计>_f01_<卡号>_` | 240×340，PF_B8G8R8A8 | 底纹（0300/0301 上是**整张卡面**，人物已烘入） | ✅ 已实测 |
| `<设计>_f09_<卡号>_` | 240×340，PF_B8G8R8A8 | 日期/活动角标 | ✅ 同 f01 |
| `<设计>_m01_<卡号>_` | PF_BC7，180×120 | **横版列表卡（466×342）的背景**——不是小图背景（小图 180×180 的原生背景是 `b02` 240×340，见 `ef27-card-face` §3.6.1）。横版预览见 `ef27-card-face` §3.12（`preview.land_preview()` / GUI「横版预览」） | ❓ BC7 未解 |
| 普卡：`Thumbnail/Player/<球员号>_` | 180×180，PF_DXT5 | 普卡头像（单资源） | ✅ 已实测 |

- 卡框/评分/队徽/名字/位置是**系统按卡数据渲染**的，不在这几张纹理里。
- 卡面分层、6 种卡级组合、动态层（`*_v` → ManaTexture → USM）、整卡面自制的工具链与验收结论，
  统一写在 **`ef27-card-face`**；本文只管"卡种从哪来、选哪张图"，不重复那部分。
- 卡号的位域：bits 40-47 = 设计家族（`0x50`→`0500` 等）、bits 28-39 = 设计编号、低 28 位 = 球员编号；
  **现成解析器**：`work\ef27-base\card-render\parse_card_id.py`（`parse_card_id` / `make_card_id`，带 CLI）。
  2026-11-29 实测 15,447 张：15,440 张可无损还原；**7 张卡 bit 48 置位**（Benzema/Salah/Rice/Ibrahimović/
  Ben White/Neymar/Messi，`id = 常规卡号 | 1<<48`，含义未明，解码仍取 `>>40 & 0xFF` 不受影响）。
  style 低 nibble 只出现过 0–3（bit 42/43 恒 0）、bit 47 恒 0；agent 在 `0x50` 上打满 4095；person 实际用到 27 位。
  设计码可在 `studio\resources\native-card-presets.json`（605 条）精确命中，得到该卡的确切层组合。

## 6. 自制卡走同一条链

工坊卡只换图源：`workshop_art.py` 直读容器快照 → 否则 cue4parse 扫 `~mods` 导出 `<卡号>_l.png` → 否则模拟卡面。取到图后过 `_cutout_white()` 抠图，再铺卡种渐变 + 卡框。
注意容器纹理是 **BGRA**（`R=byte2 G=byte1 B=byte0 A=byte3`），与换卡面工具写入的 `B,G,R,0xFF` 不同。

## 7. 坑：f01 纯黑层

- 部分设计码（如 `0501`）的 `_f01_` 是**纯黑底图**；旧选择器优先 f01 → 预览成黑卡。
- 处理：用 `_png_is_black()` 先排除"不透明且平均亮度 < 12"的候选；全黑则改用模拟卡面；命中旧黑缓存要删掉重导。
- 实测：87 个含 f01 的导出里 **13 个是黑的**。

## 已定案：POTW 卡框颜色按期次表（2026-11-29 用户拍板）

**结论**：POTW（`0x30`，2,452 张）的颜色**直接读期次表**，运行时不猜：
`cardrender\potw-agent-colors.json`（`{agent: 行号}`，217 期）——`render.potw_row()` 先按
`(player_id >> 28) & 0xFFF` 查表，命中就返回、**完全不看画布**；表里没有的新期次才退回
`potw_match()` 卡面取色（外圈 6% 饱和像素的圆均值色相 + 均值 S/V，在 `POTW_ROWS` 里按
`色相距离(°/180) + 0.6*ΔS + 0.4*ΔV` 取最近；样本 <150 或色相偏差 >48° 回退 `3_0_0`）。

- 表的位置：开发目录 `work\ef27-base\card-render\potw-agent-colors.json`（外层，优先读）；
  发行包里读 `cardrender\potw-agent-colors.json`（`打包.py` 整目录复制 `cardrender\` 会带上）。
  改表改**外层那份**（`render.potw_table()` 按 mtime/size 自动重载，不用重启进程）。
- **不要改回「只用取色」**：动效/关静态底时会先用深色画布合成一次，取色判不出颜色，
  2026-11-29 507/508 那批绿框就是这么来的（早期还会把「判不出＝绿」写进按卡号缓存，永久错）。

- 参与匹配的行（`POTW_ROWS`）：`3_0_0` 绿 120° / `3_0_6` 黄绿 72° / `3_0_3` 金 43° /
  `3_0_10` 橙金 42° / `3_0_2` 紫 261° / `3_0_7` 蓝 208° / `3_0_9` 红 356° / `3_0_12` 深绿 150°。
- 全池 223 期（每期取 person 最小的卡为代表，217 期有 f01）实测分布：
  **绿 137 / 紫 39 / 金 31 / 深绿 6 / 蓝 3 / 橙金 1 / 无 f01 6（agent 14–19）**。
- 取样记录就是**表本身**（`potw-agent-colors.json`，53 KB：每期色相 / S / V / 样本数 / 判定行 /
  紫绿像素计数）；逐期模拟卡、联系表、`report.csv` 在 `work\ef27-base\card-render\_trace\potw-agents\`。
- **已知紫卡验证**：`Djed Spence 52913191907177`（agent 509，游戏内确认紫 `5A00FF`）→ 判紫，
  渲染卡框 `(52,8,144)→(63,0,180)`；`3_0_2` 起始色 `5A00FF` 与实测一致。
- 与 `ef27-card-face` §3.3 对齐：颜色本质是**促销版本**（绿=普通周、紫=当周欧冠主题…），
  一期 POTW = 一个 agent；表是自动量出来的，等价于按 agent 登记，但**不用手工维护**。
- **低精度路径没有这个判定**：`cardface.decorate_card` 不拿卡号/底图，POTW 仍按 `Trending` 的 `3_0_0` 画绿；
  高精度（`render_high_res` → `render.render`）才按取色走。
- **坑：取样不可信时不能写缓存**（2026-11-29 踩过，507/508 那批绿框；现在只影响「表未命中」的回退路径）：
  动效路径会先用「关掉静态底」的深色画布合成一次再画卡框，`potw_row` 在那块画布上取不到饱和像素 →
  判不出 → 回退绿，早期实现把这个「绿」按卡号记进了 `_POTW_CACHE`，于是同一张卡后面正常渲染也永远绿。
  现在 `n < 150` 的取样**不写缓存**，异常也不写；`addcard.CACHE_VER` 同时是缓存版号，
  渲染逻辑一改就 +1（p4 起），旧 `*_full.png` 自动失配。
- 调参只改 `render.py` 的 `_potw_hsv()` / `potw_match()` / `POTW_ROWS`，别去动 `color.json`。

## 已定案：Highlight / ShowTime 卡框取色（2026-11-29 用户拍板）

**结论**：Highlight（`0x60`）与 ShowTime（`0x61`）的卡框都是「**上青 → 下紫**」渐变——
四角＝上两角 `3CDCFF`、下两角 `B432FF`，两族同色。

- 官方 `frames/color.json` 的 `6_0_0` / `6_1_0` 是**纯紫 `B432FF`、四角同色**，与游戏内观感不符 →
  `cardface.py` 用 `GRADIENT_OVERRIDE` / `GRADIENT_ROWS` 在**取色时**压掉。**不要去改 `color.json`**：
  那是从游戏导出的原始表，留着和游戏对照用。
- 三条路径都压到了：`palette()` → `colors()`（低精度 `decorate_card`）、`palette4()`（无行号时）、
  `palette4_row('6_0_0'/'6_1_0')`（`render.py` 高精度按行取色）。实测 `render.py` 对 `0x60`/`0x61`
  算出的正是 `6_0_0`/`6_1_0`，两条都命中；其余卡种不受影响（`5_0_0` 仍是金 `DCAA5F`）。
- 卡框**贴图**没动：Highlight 族走 `frames/highlight.png`（`FRAME_BY_TYPE`），ShowTime 经 `family()`
  归到 Highlight 也走它；「贴图有没有对上」与配色是两件事，要改贴图另说。

## 8. 相关

| 任务 | skill |
|---|---|
| 卡面替换（普卡/特殊卡，写盘） | `ef27-official-card-route` |
| 加卡器实现（选图/预览/数据源） | `ef27-add-card` |
| 只读导出这些资源 | `ef27-cue4parse-export` |
| 容器格式/块表/AES | `ef27-container-format` |
