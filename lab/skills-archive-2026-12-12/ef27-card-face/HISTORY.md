# 卡面工具实测与版本记录

> 版本与验收的历史记录。当前操作规则以 [SKILL.md](SKILL.md) 为准。

## 8. 实测记录

| 日期 | 项目 | 结果 |
|---|---|---|
| 2026-11-26 | `_l` 512×736 覆盖特殊卡（B 路线） | ✅ 生效（`_l` 是整卡画布人物层，不透明会盖住底纹/框） |
| 2026-11-26 | POTW `0300` 换 `f01` | ✅ 整卡面替换（人物已烘在 f01 里） |
| 2026-11-26 | BigTime `0501` 换 `f01` + 关动态 | ✅ 整卡面自制（牺牲动态） |
| 2026-11-26 | 11 张不同卡种批量 | ✅ 基本符合预期（缺图卡例外） |
| 2026-11-26 | 给"缺图卡"补整套 `0501` 层 | ❌ 游戏内不生效 |
| 2026-11-27 | `0501` 三槽同容器（`f01`+`_l`+`_`） | ✅ 游戏内生效（卡 `89133456301399`） |
| 2026-11-27 | **`~mods` 子目录** | ✅ 游戏递归扫描 |
| 2026-11-27 | 容器名 19 字符 | ❌ 不加载（2026-11-28 同卡 A/B 补全边界：18 ✅ / 19 ❌） |
| 2026-11-27 | USM 提取（`cue4parse -f raw`） | ✅ 320 个 `Movies/PlayerCard/*.usm`，magic `CRID` |
| 2026-11-27 | 换动效（改 FileManaMovie FilePath） | ❌ 游戏内无变化 |
| 2026-11-28 | **USM 本地解码** | ✅ `@SFV` 内是 MPEG-1/2，`ffmpeg -f mpegvideo` 可解；`0501_f10_v` 75 帧 0.19 s |
| 2026-11-28 | **两段式动态预览** | ✅ 背景 f02/f05（`_l` 遮罩）+ f10（滤色）；6~9 ms/帧；主 GUI 与独立播放器都已接 |
| 2026-11-28 | **底图三级回落** | ✅ 每卡 / agent（Kepa `0600_1266_f01` = Arsenal 泡泡底）/ 设计默认（球场、红绿斜纹） |
| 2026-11-28 | **真实卡框 + 47 行配色 + 真实字体 + 按队号取队徽** | ✅ 蒙版与作者文件 SHA1 相同；取行规则见 §3.3（**已改成 `<高>_<子类>_<变体>`**） |
| 2026-11-28 | **官方控件表布局**（240×339）+ 名字横/竖/斜 | ✅ `pc-card-widgets.json` 直接给出所有 x/y/w/h/size/angle；Featured 实为竖排（state 4） |
| 2026-11-28 | **普卡版式**（球场底 + `_` 头像层 + 名字条 + 5 星 + e 标志） | ✅ 判据改为**卡号高位字节 0x00**（旧「没有 `_l`」会把 POTW/POTM 误判成普卡） |
| 2026-11-28 | **原生星级纹理** `UiPlayerCardInfo_RarityStar_0..5` | ✅ 下标 = 亮起颗数；缺失才退回自绘 |
| 2026-11-28 | **增能槽梯形突起** | ✅ `frame_overlay(boosters=False)` 抠掉 y286~330/x40~200；普卡不画 |
| 2026-11-28 | **Trending 名字位置（-32 + pivot + 居中）** / **Featured 竖排** | ✅ 有增能 -32；POTM/POTW 无增能**不抬**；POTS/POTD 无增能 -32；绕框中心转、框内垂直居中（修原 ~20px 偏低，见 §3.2）、`kind_states.Featured=4` |
| 2026-11-28 | **促销版卡框色**（POTW 欧冠紫 / POTM 柠檬绿） | ✅ `frames/promo-colors.json` 按 `<子类>_<agent>`，见 §3.3 |
| 2026-11-28 | **精选底图 = 球场 + 设计层 f04** | ✅ `preview.overlay_asset()`；联赛名/徽标仍未定位 |
| 2026-11-28 | **增能格数 = 非零个数、点亮 = 卡的可选池** | ✅ `[0,0,0]` 无栏 / 1 个 1 格 / 2 个 2 格 / 3 个仍 2 格（上限 2）；同 id 在别的卡亮、在赖斯灰（见 §3.8） |
| 2026-11-28 | **国家队卡放矩形国旗**（`Symbol/Nationality/<_nation_id>_ll` → 3:2 旗面 + 细白边） | ✅ 坑位同俱乐部徽；用户要求不用圆形。游戏里的完整旗面纹理资源里没有（只有圆形图），预览是摊平的放大版，见 §3.5 |
| 2026-11-28 | **增能槽图标用原生资产** `CmnIconBooster_1..5` + `_Empty` | ✅ 落在 `BoosterSlot_1/2`（93/122,293,24×24）；`render.draw_boosters()`；等级映射缺省 1 级 |
| 2026-11-28 | **日期角标可自绘**（`render.draw_date_badge`） | ✅ 官方 `Text_Date` 规格 + 用 191 张 `f09` 实测标定（17px / 中心 120,228 / 1px 描边），bbox 与游戏完全一致；GUI 输入框已接，只改「新版」栏 |
| 2026-11-28 | **预览调度：静态优先 + 缺图负缓存** | ✅ `_Runner` 三级队列、动效不点不解码、`_miss.json` 挡住重复探测：`compose_layers` 4.3 s→**11 ms**、`compare` 8.2 s→**120 ms**、切卡 6.7 s→**0.5 s**（见 §3.9） |
| 2026-11-28 | **按卡种默认值 / 配置记忆关闭** | ✅ `settings.json` 不再读/写；Standard 动效关、POTD/ShowTime/Epic 全开（含关静态底）、其余除关静态底全开 |
| 2026-11-28 | **BT 梅西静态底被黑 f01 盖住** | ✅ `0501_f01_89129429769559_` 是 meanL=0 的纯黑占位层，`compose_layers` 原来直接铺它 → 换/播动效时底纹全黑；现在**原版** f01 先过 `_is_dark()`。（注：当时写的「让位给 m01 齿轮」已被 2026-11-28 晚的更正推翻，实际走 agent f04 / 动态帧。）用户换的 f01 仍照用 |
| 2026-11-29 | **booster 定义表（`progression_catalog.json`）** | ✅ 471 条 id→效果（418 有中文名，51 条仍叫 `Windows 增能 · 编号 N`，含最常见的 `136` 且效果为空）；`parameters[144/145]` 与 `initial_booster_id_list` 在 136 行实例 + 15,447 张模板上 **0 处不一致**、第三元素全 0；模板 **3,206 张自带增能** → 加卡器会继承，见 §3.8.1 |
| 2026-11-29 | **增能槽图标语义（用户确认）** | `booster_1` 蓝 最常见 / `booster_2` 绿 POTW 绿卡 / `booster_3` 橙 群体增能（特殊条件触发）/ `booster_4` 紫 / `booster_5` 黄 / `booster_empty` 未点亮，见 §3.8 |
| 2026-11-29 | **增能图标颜色打对（定案 + 落地）** | ✅ 原生 `category`(bit 296) → `native_to_icon [1,2,3,4,0,5]`：CMN→1(蓝,133) / LIVEUPDATE→2(绿,30) / CATEGORY→3(橙,232) / SPECIAL→4(紫,8) / EMPTY→empty / EDGE→5(黄,15)；生成 `booster-grades.json` 418 条，`render.booster_grades()` 直接生效；`_booster_icon(0)` 改取 `booster_empty.png`。渲染采样验证 96→橙、56→紫、104→绿、250→黄、1→蓝。见 §3.8.2 |
| 2026-11-29 | **Trending 名字抬 -32 判据改成「agent≥340 或带增能」** | ✅ `cardface._name_shift(type, has_booster, agent)`；`TRENDING_NEW_ASSET_AGENT=340`；`_agent_of(card_id)=(id>>28)&0xFFF`；`decorate_card(..., card_id=)` / `render` 的 info 都带上卡号。实测：agent 300 无增能→0、339→0、340→-32、500 无增能→-32、POTS agent100 无增能→0（**旧规则会抬**）、非 Trending→0（§3.2） |
| 2026-11-29 | **空增能槽 = `136`，画灰色** | ✅ 用户判定「第二个字段填 136 就是空」；`render.EMPTY_BOOSTER_IDS={136}` + `booster_grade_of()` → grade 0；`draw_boosters` 改走该函数。实测 `[136,133]` = 灰(36,36,36) + 橙(101,75,42)、`[136]` = 单格居中灰、`[0,0,0]` 仍不画。`CACHE_VER` p7→p8 |
| 2026-11-29 | **POTM 卡框改按期次取变体（43/94 期）** | ✅ 从设计级 f01 外沿环带取色归档：`exact` 37（±4 命中≥25）+ `hue` 5 + `verified` 1（390=3_1_6）+ `_low` 51 不启用；新增 `potm-agent-colors.json` + `render.potm_row()`；渲染实测 390/401→柠檬、348→紫、349→红、506→仍青；`CACHE_VER` p6→p7（§3.3.2） |
| 2026-11-29 **v0.3** | **小图整块空白（迁移回归）** | ✅ `cardrender\face.small_canvas` 重写时漏了 `fill_zoom/fill_dx/fill_dy`，`small_preview()` 每次 TypeError 被 GUI 静默吞掉；补上参数 + 改了 `_fill_canvas()`（缩放不留边、平移不露缝），预览/出包 `prepare('_')` 现在吃同一套布局 |
| 2026-11-29 **v0.3** | **小图布局串卡 + 反复闪** | ✅ `self.layout` 一份全局 dict → 改成 `_layouts[卡号]`（切卡各记各的、切回来还在）；滚轮/松手/双击/换背景不再调 `_request()`（那会先贴「加载中」占位图，滚一格闪一次）；`_refresh_small` 用 after 合并事件、`_small_seq` 代次防旧图回弹；新增「复位布局」按钮 |
| 2026-11-29 **v0.3** | **大图拖动/缩放** | ✅ 主画布绑定拖动/Shift 微调(×0.25)/滚轮(0.03、0.3–3.0)/双击复位；拖动中只重画新版那栏（`compose_layers` + 缓存的原版 → `preview.pair_of()`，实测 **11.7 ms/帧**，30 ms 合并）；松手/滚轮停手 350 ms 才发 `soft`（不贴占位图）整卡重算；`_big_seq` 防旧布局结果覆盖 |
| 2026-11-29 **v0.3** | **日期角标：原图 f09 被整层删掉** | ✅ `89129966765504` 的 f09 是「大贴纸 + 日期」（bbox 14,115~235,261，85% 像素在日期带外），旧逻辑整层跳过 → 贴纸消失；改成 `date_f09()` 只擦日期带（纯日期层整带清、贴纸层只清白色字），贴纸带外差异 **0**、残留旧字像素 0（原 445/804） |
| 2026-11-29 **v0.3** | **日期没写进容器** | ✅ `_do_build()` 把 `date_f09()` 作为 f09 资源写进包（只填日期不换图也能出包）；实测 1 个资源 327,554 B；没有 f09 槽位的卡只提示、不报错 |
| 2026-11-29 **v0.3** | **原版栏日期也被改掉** | ✅ 两层原因：① `_hide_own_mods()` 从没匹配上文件名（见 §7），装过包后原版导出的是 mod 图；② 动效预览的 `before_under` 漏传 `date=False`，左栏底座画了新日期。修完：`before_under` 与「无日期底座」逐字节一致 |
| 2026-11-29 **v0.3** | **换 `_l` 后旧人物轮廓阴影** | ✅ `_tick` 两栏共用原 `_l` 遮罩；现在 `person_mask(..., image=, layout=)` 走同一 `portrait_canvas` 变换，新版/原版各一套。同一帧红图合成：误用旧遮罩 28,299 红像素 vs 新遮罩 21,346，差 6,953 = 旧轮廓被"保护"的那块 |
| 2026-11-29 | **小图原生背景 = `b02`，不是 `m01`** | ✅ 参考素材（`.tmp\cueprobe\ex-bundle\...\Variation2022`）实测：`b02` 240×340、24.2% 不透明、bbox 固定 `(89,11)-(229,152)`；`m01` 180×120、100% 不透明 → **横版头像背景**。工具现默认 m01 cover 是作者吹雪的做法（可用、非原生），见 §3.6.1 |
| 2026-11-29 | **T19：b02 原生小图背景接入** | ✅ `preview.small_bg_b02()` 裁 `B02_WINDOW` → `_cover` 180×180；三张卡实测 180×180 全不透明、`_` 头像完整；GUI 下拉「b02 底纹（原生）」、`build.py --small-bg b02`；Featured `70380286909783` 的 m01/f01 都是 None、b02 正常出底 |
| 2026-11-29 | **精选 `0400` 的真实组合** | ✅ cue4parse 导 `0400_0/1/43` + 存档 2 张 Featured：每卡只有 `_`/`_l`，期次共享层 = `b01`(暗底)+`b02`(小图)+`b07/b07_max`+`b08`(线稿)+`f01_<代表卡>_`+`f04`(+`f04_max`)+`f10`(静态流光)+`m01/m01_max`(+`m03`/`f06`)；`0400_*_f05` 静态图是**纯黑占位**（均亮 0）；现渲染只吃 f01+f04 → 缺层，见 §1.3 / T20 |

### 8.1 2026-11-28 代码改动清单（换会话前必读）

| 文件 | 改了什么 | 注意 |
|---|---|---|
| `work\ef27-card-tool\cardface.py` | `_name_state()` 按官方 kind_states（Featured=4）；`_name_shift(card_type, has_booster)` **有增能 -32 / POTM·POTW 无增能 0 / POTS·POTD 无增能 -32** + `NAME_DX=2`；斜排名字按 `pivot(0.5,0.5)` 以框中心贴图、框内垂直居中；`_kind_colors()`（精选青）；`promo_colors()`/`promo_color()`；`frame_overlay(..., boosters, flat)`；`decorate*` 透传 | 这些进 `_cache`，改完要重开进程（缓存键已含 boosters/flat）；`_has_booster()` 参与名字上移判断 |
| `work\ef27-card-redraw\preview.py` | `HALF_BG=True`、`SKIP_STATIC_BG`、`_is_standard_card()`、`overlay_asset()`/`_apply_overlay()`、`person_mask()`；`_standard_canvas` 改成 `_` 直接叠；**`compose_layers` 对原版 f01 先 `_is_dark()`**（黑占位层不再当底）。2026-11-28 晚新增 `epic_agent_f04()` / `anim_bg_still()` / `epic_design_bg()` / `_is_stub_texture()`，并按「f01 → agent f04 → 动态帧 → 设计 f04」排；m01 分支已删 | 普卡只认 0x00；动效底座用 `compose_layers(text=False, full=False)`；用户换的 f01 不过黑层检查 |
| `work\ef27-card-redraw\render.py` | 取行 `<hi>_<sub>_0`；`card_row()` 加 `boosters`（**`any()` 判非零**，原来判「有键」恒真，见 §3.8）与 `booster_ids`；**`draw_boosters()`** 按 `BoosterSlot_1/2` 画原生增能图标；`draw_stars()` 用原生纹理；`promo_color` → `flat` | POTW 绿/POTM 青/POTS 橙金/POTD 金 |
| `work\ef27-card-redraw\redraw_ui.py` | 排序下拉（入库顺序 `serial` 升/降、OVR）；名字表兜底；「底纹只铺上半张」「开动态时关静态底」两个勾选；Legendary 例外；索引缺卡也入列（135 张） | 勾选状态不持久化 |
| `work\ef27-add-card\addcard.py` | 建卡行加 `"boosters": any(initial_booster_id_list)`；两处 `decorate_card(..., boosters=...)` 透传（预览的梯形突起 / Trending 名字上移按官方走） | 加卡器预览不画增能图标 |
| `work\ef27-card-redraw\anim_preview.py` | `layers_for()` 索引为空时回退 `all_layers()` 按设计码前缀 | 普卡 `0000_b03/b08/f02/f10/m02/m06` 靠它 |
| `work\ef27-card-redraw\layers.py` | **`design_of()` 修正**：`'%04x'` → `'%02x%02x'`（`0050`→`0500`、`0061`→`0601`） | 旧值是错的；索引缺卡的槽位路径/动效查找全靠它 |
| `work\ef27-card-redraw\face.py` | `bg_canvas(..., half=False, feather=36)` + `_top_half()` | |
| 新文件 | `frames\kind-colors.json`（精选 `69BEDB→35AAD2`）、`frames\promo-colors.json`（`1_390`=`C8FF00`、`0_509`=`5A00FF`）、`frames\stars\`（6 张原生星级）、`frames\boosters\`（原生增能图标 `booster_1..5` + `booster_empty`） | 运行时读取，不用重导 |
| **`render.py`（2026-11-28 晚）** | `flag()`/`flag_rect()`/`flag_badge()` 国家队矩形国旗；`DATE_TEXT` + `draw_date_badge()` + `render(..., date=True)`；`_cue()` 改成**日志文件**跑 cue4parse（沙箱下 `capture_output=True` 会撞命名管道被拒）；`_missing` 俱乐部/国籍取不到的负缓存 | 国旗坑位同俱乐部徽；日期 17px 是拿 f09 标定的，别改成控件表的 13 |
| **`preview.py`（2026-11-28 晚）** | `_miss()/_miss_add()/clear_miss()` 缺图负缓存（`orig-cache\_shared\_miss.json`，只在 `returncode==0` 时记）；`compose_layers(..., date=True)`；`compare()` 的 before 传 `date=False` | 这是 4.0 s → 11 ms 的来源；换游戏版本要 `clear_miss()` |
| **`redraw_ui.py`（2026-11-28 晚）** | `_Runner` 三级优先队列；`_show_loading()`/`_show_small_loading()`；`_static_cid`/`_anim_want`/`_anim_names_cid` 守卫；范围两键「官方卡\|自制卡」（自制 `disabled`）；`load_cards()` 磁盘缓存 + `custom = ((id>>28)&0xFFF)>=4000`；**配置记忆关闭 → `OPT_DEFAULT`/`OPT_DEFAULTS` 按卡种套默认值**；「日期角标」改成日/月/年三输入框 + 真实月天数校验；f09 直接替换折叠；槽位顺序 小图→人物→底纹；一键还原；普卡禁播动效、POTD 强制关静态底 | 同一卡种内切卡不重置、换卡种重套默认值；改完必须重开 GUI |
| 新文件（晚） | `work\ef27-card-redraw\settings.json`（**已废弃、被忽略**，可删）、`orig-cache\_shared\_miss.json`、`nations\<id>_ll.png` | 都可删，删了自动重建 |
| **`render.py`（2026-11-29）** | `booster_grades()` 文档改成「原生 category → native_to_icon」；`_booster_icon(0)` 取 `booster_empty.png`；`draw_boosters` 取 grade 去掉 `or 1`（0 不再被抬成 1）；`render()` 的 `info` 多了 `card_id` | 配套数据：`frames\boosters\booster-grades.json`（418 条）、`booster-catalog.json`（schema 2，含 native_category/icon） |
| **`cardface.py` / `addcard.py`（2026-11-29）** | Trending 名字抬 -32 改判据：`_name_shift(card_type, has_booster, agent)` + `TRENDING_NEW_ASSET_AGENT=340` + `_agent_of()`；`decorate_card(..., card_id=None)`（也认 `card['card_id']/['id']`）；`NO_SHIFT_WHEN_NO_BOOSTER` 删除。addcard 两处低精度 `decorate_card` 传 `card_id=row.get("card_id")`，`CACHE_VER` p5→p6 | 没有卡号时 agent=None → 退回「只看增能」；老期次 POTS/POTD 无增能**不再抬**（这是改动的可见差异） |
| **`render.py` / 新数据（2026-11-29）** | 新增 `potm_table()` / `potm_row(card_id)`（按 mtime 重载，表缺失回落 `3_1_0`）；`render()` 里 `hi==3 and sub==1` 走期次表。新增 `EMPTY_BOOSTER_IDS={136}` + `booster_grade_of()`，`draw_boosters` 改用它（136→灰色空槽）。新文件 `potm-agent-colors.json`（开发目录 + `cardrender\` 副本，43 期已定 / 51 期 `_low`）；`addcard.CACHE_VER` p6→p7→**p8** | 生成方法见 §3.3.2；`_low` 里的期次不要手动硬塞，先用游戏内截图核对；136 算「有增能」但槽位可自行填装 |

### 8.2 2026-11-28 晚 本轮收获（换会话必读）

**新事实 / 结论**

- **0501 的 f01 可能是纯黑占位**（BT 梅西 `89129429769559` meanL=0、alpha 全 255）：`compose_layers` 必须对**原版** f01 先 `_is_dark()` 跳过，否则静态底和动效底座都会变黑；用户主动换的 f01 不跳过。
- ~~**每卡 m01 是半张，但朝上/朝下不固定**~~ → **2026-11-28 作废**：m01 只是列表/横版图，不参与大卡面；
  `m01-orientation.json` 与 `_mirror_bg(..., bottom=True)` 都不再被调用（保留代码仅为历史）。
- **Trending 名字**：官方 `PlayerType_3_Booster` 与 `BoosterNone` 都是 `Translation (2,-32)`，但游戏内 **POTM/POTW 无增能不抬**，POTS/POTD 无增能仍 -32。斜排名字要绕 210×35 框中心（pivot `.5,.5`）贴图、框内垂直居中，并加 `x+2`；漏 pivot 会整体低约 20px。
- **Highlight（0x60）payload 里没有 `player_name`**：`render.card_row()` 必须用 `player_editor_names.json.gz`（先 14 位卡号、再低 28 位）兜底，否则 state 4 竖排分支拿不到名字、预览无名字；ShowTime `0x61` 有名字。
- **动效预览两栏都播**：原版/新版各用各的底座，同一个 USM 层；`SKIP_STATIC_BG`/`HALF_BG` **两边同时生效**；日期自绘仍只改新版（原版 `date=False`）。开动效不再把整张对比图换成单卡，只替换右栏。
- **小图背景**：默认 `m01`、缺失退 `f01`；`small_preview()` 以前在没换 `_` 时直接 resize 原版、**fill 被忽略**（所以 f01/m01/深灰都不显示）；现在原版 `_` 也走 `face.small_canvas(fill=...)`。m01 是 3:2，cover 进 180×180；成品仍只在换 `_` 时写入。
- **单增能槽要居中**：官方 `BoosterSlot_1` 状态 `Translation=16`，1 格时 x 93→109；2 格仍是 93/122。
- **日期角标**：GUI 改日/月/年三输入框（月下拉、年 2/4 位、`calendar.monthrange` 校验）；f09 直接替换入口默认折叠；~~日期仍是预览自绘，**没写进 f09 成品**（T15）。输入日期后新版不再显示原版 f09（T14）~~ → **2026-11-29 v0.3 已改**：写进 f09 成品、原版栏保留原日期，见 §8.3。
- **一键还原**：只清 `~mods\CardFace` 下全部 `.pak/.utoc/.ucas`，不碰根目录作者包、不碰暂存 `cards\`；游戏运行时会拦住。
- **`settings.json` 已废弃**（不读不写）；卡种默认值/小图背景都在代码里。
- **预览 vs 成品链路**：完整表在 `work\ef27-card-redraw\选项与生效范围.md`；只要 `images/layout/small_fill` 会进容器（v0.3 起另加自动生成的 f09），`HALF_BG/anim_*` 仅预览。

**本轮代码改动**

| 文件 | 改了什么 |
|---|---|
| `work\ef27-card-tool\cardface.py` | `_name_shift(card_type,has_booster)`：有增能 -32、POTM/POTW 无增能 0、POTS/POTD 无增能 -32；`NAME_DX=2`；斜排按 pivot 中心贴图 + 框内垂直居中 |
| `work\ef27-card-redraw\render.py` | `draw_boosters()` 单槽按 `Translation=16` 居中；`name_for_card()` 读 46k 名字表，`card_row()` 兜底 Highlight 名字 |
| `work\ef27-card-redraw\preview.py` | `compose_layers` 原版 f01 过 `_is_dark`；`design_layer()`（小图背景每卡→agent→设计默认）；`m01_orientation()` + `_mirror_bg(bottom=)`；`compare()` 原版保留 f09 但预览开关两边生效；`small_preview()` 没换 `_` 也应用 fill |
| `work\ef27-card-redraw\redraw_ui.py` | 按卡种默认值/记忆关闭；默认小图背景 m01→f01；切卡清空 `anim_layer`；`_tick` 两栏动效（保留 492×366 对比图）；日期三输入框；f09 折叠；槽位顺序 小图→人物→底纹；一键还原；`error.log` |
| `work\ef27-card-redraw\build.py` | `--small-bg m01`（m01→f01 回落）；`installed_all()` / `revert_all()`（清 `~mods\CardFace`） |
| 新文件 | `work\ef27-card-redraw\m01-orientation.json`；`anim-overrides.json` 加 `89133187865943 → 0501_f10_v`；`work\ef27-card-redraw\选项与生效范围.md`；运行期 `error.log` |

**踩坑**

- PIL 的 `Image.width/height` 是**属性**不是方法；`_tick` 里写成 `.width()` 会 `'int' object is not callable`，动效直接退出。
- `compare()` 的“原版”不能强行关 `SKIP_STATIC_BG`：用户要求预览开关**两边同时生效**；只保留“原版不换图/不叠自绘日期”这层差异。
- 小图 fill 只有走 `face.small_canvas` 才生效；旧 `image=None` 分支是直接 resize，选任何背景都不会出现。
- `anim_layer` 切卡不清空时，上一张卡的层名若恰好在新卡候选里，overrides 默认层不会生效；现在 `_on_select` 先清空。
- 一键还原/单个还原前都必须完全退出游戏，否则 `~mods` 文件被映射占用，`unlink` 失败。
- 名字缺失不只 Highlight：`render.card_row` 统一用 payload → 名字表兜底，别再只按卡种打补丁。

冒烟复查（换会话后先跑这两条，确认改动都在）：

```
& .\python\python.exe -B -c "import sys; sys.path.insert(0,r'work\ef27-card-redraw'); sys.path.insert(0,r'work\ef27-card-tool'); import preview; img=preview.compose_layers(preview.fetch_orig(52913191907177),{},card_id=52913191907177,full=True); img.save(r'.tmp\smoke.png'); print(img.size)"

& .\python\python.exe -B -c "import sys; sys.path.insert(0,r'work\ef27-card-redraw'); sys.path.insert(0,r'work\ef27-card-tool'); import preview,render; render.DATE_TEXT=\"11 Jan '15\"; b,a,_=preview.compare(89138556575063,{}); print('date',render.DATE_TEXT,'ok',a.size)"
```

### 8.3 2026-11-29 v0.3 改动清单（换会话前必读）

> GUI 标题已改成 `ef27 卡面重绘 v0.3`；T12/T14/T15 在这一版收掉。

| 文件 | 改了什么 | 注意 |
|---|---|---|
| `cardrender\face.py` | `small_canvas()` 补 `fill_zoom/fill_dx/fill_dy`；新增 `_fill_canvas()`（按 1/z 目标尺寸 cover 再缩回、平移先垫 1:1 底）；`prepare('_')` 透传 fill 布局 | 预览与出包现在同一套小图布局 |
| `cardrender\preview.py` | 新增 `pair_of()`（`compare` 与 GUI 拖动共用）；`date_f09()` + `_strip_baked_date()` + `DATE_BAND` + `_DATE_BASE` 缓存；`person_mask(..., image=, layout=)`；`_hide_own_mods()` 递归 + 正则；`_ensure_cache_version()` + `_CACHE_VERSION='2026-11-29-modhiding'`；`compose_layers` 的日期改由 `date_f09()` 合成、`render.render(..., date=False)`；普卡分支也不再画日期 | 改 `DATE_BAND` 会动所有卡的旧日期擦除范围；`_hide_own_mods` 只认 `CF`/`CF_` + 数字 + `_P` |
| `redraw_ui.py` | 标题 **v0.3**；`_layouts` 按卡记布局 + `_layout_default()`；`_refresh_small/_draw_small`（after 合并、`_small_seq`）；`_big_*`（press/motion/release/wheel/reset/touch/commit）+ `_draw_big/_draw_big_now` + `_big_seq`；`_request(soft=)` 不贴占位图；`_do_build` 写 f09；`before_under` 补 `date=False`；`_tick` 新版/原版遮罩分开 + `_person_alpha_new`；`_start_anim` 兜底读 `self.images/self.layout`；切卡清遮罩；小图失败写 `error.log` + 状态栏 | Tk 不热更新，改完重开；大图拖动只对选了 `_l` 的卡生效（**v0.6.0 起原版 `_l` 也能拖，见 §8.8**） |
| `README.md` | 顶部加 `## v0.3 变更（2026-11-29）` | |
| **`cardrender\preview.py` / `redraw_ui.py` / `build.py`（T19，同日增补）** | `preview.small_bg_b02(card_id)` + `B02_WINDOW=(89,11,229,152)`；`_AGENT_SLOTS` 加 `b02`、`agent_asset` 在旧 `.scanned` 标记下回落单槽导出；GUI 下拉「b02 底纹（原生）」+ `_resolve_fill` 分支；`build.py --small-bg b02` | 默认仍 m01；`b02` 是**设计级**层（`<设计>_<agent>_b02`），没有每卡版本 |

**v0.3 验收口径（复测时照这个对）**

- 小图默认「m01 底纹」出图；A 卡放大后切 B 卡是默认值，切回 A 还是 A 的缩放；「复位布局」只清预览不动 mod；
- 小图背景切「b02 底纹（原生）」：出图 180×180、不透明 100%、`_` 头像仍在；Featured 这种没 m01/f01 的卡也能出底；
- 大图拖动只动右栏「新版」、不闪「加载中」；出包写进容器的 `_l` 位置与预览一致；
- 填日期后：原版栏保持原日期、新版换成新日期、f09 上的贴纸美术还在；只填日期出包时容器里要有 f09；
- 装过包再点「刷新原版层」，「原版」栏必须是真原版（导出时 mod 会被临时改名）。

### 8.4 2026-11-29 参考素材核对（b02 / m01 / 精选层）

素材：`<workspace>\.tmp\cueprobe\ex-bundle\PesConsole\Content\Assets\ui\Data\Thumbnail\Player\Variation2022\`
（cue4parse `-f png`；`0400_0/1/43` 另用 `-p "*Variation2022/0400_<agent>_*"` 导到 `.tmp\feat-export`、`.tmp\feat-agent`）

| 层 | 尺寸 | 不透明 | bbox / 备注 |
|---|---|---|---|
| `..._b02` | 240×340 | 24.2% | `(89,11)-(229,152)`；全不透明像素只占 5.1% → 半透明设计画；各设计/期次 bbox 完全相同 |
| `..._b01` | 240×340 | 100% | 均亮 11~13（暗底） |
| `..._b07` / `_b07_max` | 240×340 | 7.9% | 线稿 |
| `..._b08` | 240×340 | 7.1% | 线稿 |
| `..._f01_<卡>_` | 240×340 | 100% | 每期一张（文件名带代表卡号） |
| `..._f02` | 240×340 | 86% | 静态 f02 也存在 |
| `..._f04` / `_f04_max` | 240×340 | 32.5% / 100% | 设计花纹 |
| `..._f05` | 240×340 | 100% | **纯黑占位**（均亮 0）——真动效在 `_v.usm` |
| `..._f06_<卡>_` | 240×340 | ~15% | `(48,5)-(196,259)` 竖条 |
| `..._f10` | 240×340 | 6.2% | 静态流光底 |
| `..._m01_<卡>_` / `_max` | 180×120 | 100% | **横版**头像背景 |
| `..._m02` | 180×120 | 0% | 空图 |
| `..._m03_<卡>_` | 180×120 | 31% | 每卡横版装饰 |
| `<卡>_` | 180×180 | 45% | 人物小图 |
| `<卡>_l` | 240×340 | 48% | 人物大图 |
| `..._f09_<卡>_` | 240×340 | 0.9% | `(72,220)-(168,234)` 日期 |

**结论**：`b02` 才是列表小图的原生背景（`_` 叠在它上面）；`m01` 是横版（3:2）头像的背景。
精选 `0400` 是「b01 + b02 + b07/b07_max + b08 + f01 + f04 + f10 + m01（+ f06/m03）」的期次级堆叠，
不是「只有人物层」——见 §1.3、T20。

**实现（T19 已做）**：`preview.small_bg_b02(card_id)` = 取 `<设计>_<agent>_b02` → 裁固定窗口
`B02_WINDOW=(89,11,229,152)`（140×141，几乎 100% 不透明）→ `_cover` 到 180×180。
GUI「小图背景」新增 `b02 底纹（原生）`，CLI `--small-bg b02`；**v0.4 起 GUI 默认就是 b02**（CLI 默认仍透明）。

## 8.5 2026-11-29 v0.4 改动清单（b02 默认 + 横版预览）

| 文件 | 改了什么 | 注意 |
|---|---|---|
| `cardrender\preview.py` | 横版段（**官方 3:2**）：`LAND_UNIT=(180,120)`、`LAND=(180,120)`（原生 1:1）、`LAND_BOX=(64,4,176,116)`、`LAND_BG_COLOR`、`_flat()`、`land_window()`、`land_bg()`（m01 → b02 → f01，**压不透明**）、`land_frame()`/`_design_frame()`/`_frame_ok()`（叠 m06，只认半透明）、`land_preview(..., frame=True)`；`main()` 加 `--land` → `land_466.png` | `m01` 实测 alpha 有 254 的像素，不 `_flat` 会露底；`_design_frame` 的 `-p` 必须带尾部 `*`（`*Variation2022/<设计>_m06*`），少一个 `*` 会 0 命中并把 `<设计>_m06` 误记进 `_miss.json`（2026-11-29 踩过，清掉重跑即可） |
| `cardrender\cardface.py` | `decorate_land()` 重写：**修掉未定义的 `row`**（旧实现一调就 NameError，`swapper.py` 的横版预览一直是坏的）；新增 `LAND=(180,120)`、`frame=`、`badge=`；**不套 240×340 卡框蒙版** | 横版框是 `m06`（180×120 设计级），由 `land_preview` 先叠好再进来；把竖版 `epic.png` 拉成 1.5:1 会糊 |
| `redraw_ui.py` | **VERSION 0.4、窗口 1300×780**；`fill_var` 默认 `b02 底纹（原生）`；`_resolve_fill` 的 b02 分支补 m01 → f01 回落；**横版常显**：右栏第三列 `land_box`（标题 + 「保存」+ 画布 + 一行说明），`_land_image/_refresh_land/_draw_land/_save_land`（`_refresh_land(120)` 挂在 `_poll` 末尾），**没有 Toplevel**；`_save_land` 先 `mkdir` | `land_canvas is None` 时 `_refresh_land` 直接 return；Tk 不热更新，改完重开 GUI |
| `work\ef27-card-redraw\README.md` | 顶部加 `## v0.4 变更（2026-11-29）` | |

**v0.4 验收口径（数值，复测照这个对）**

- 小图默认选「b02 底纹（原生）」出图 180×180、不透明 100%、`_` 头像仍在；Featured（没有 m01/f01）也有底；
- 小图背景切「m01 / f01 / 透明 / 深灰 / 自选」行为不变；b02 缺失的卡自动退 m01 → f01（不空底）；
- 横版：180×120（3:2，原生 1:1）、整图 alpha 全 255、方框 `(64,4)-(176,116)` 内有人像、框外与纯背景逐像素 0 差异；
- m06：`0501/0400/0600` 命中并改变 30,953 / 21,104 / 21,339 px；`0300`（纯白）返 None、0 差异；
- 换 `_` / 切卡后横版格跟着换（不用点按钮、不弹窗）；
- `cardrender\preview.py <卡号> --land` 能出 `land_180.png`。

## 8.6 2026-11-29 v0.5 改动清单（横版预览整套）

| 文件 | 改了什么 | 注意 |
|---|---|---|
| `cardrender\preview.py` | `LAND=(270,180)`（= 原生 180×120 的 **1.5× 素材级**）、`land_bg`/`land_window`、`land_frame`(m06)/`_design_frame`/`_frame_ok`、`_flat`、`_blend`（裁剪合成）、`land_preview(..., frame=True, layout=None)`；`--land` → `land_180.png` | `land_frame` 的 `-p` 必须带尾部 `*`；`layout` 先读 `land` 再退 `_` |
| `cardrender\cardface.py` | 抽出 `_tint_mask()`（竖版/横版共用染色）；新增 `land_frame_mask()`/`land_frame_overlay()`（**绿键 (0,255,0) 抠透明**；无增能换 `void_frame`）；`decorate_land()` 用实测常量 `LAND_OVR/POS/BADGE/PLATE/SLOTS`、铺原生底板、`overlay=` 参数；`_mini_plate()`；`_font()` 支持显式 `.otf`（OVR 用 Stencil） | 绿键只在 alpha>0 且 `g>240,r<20,b<20` 时算；`LAND_*` 单位是 180×120 |
| `cardrender\render.py` | `draw_boosters(..., slots, unit, single_dx, icon)` 参数化；`_booster_icon(grade, variant)` 支持 small/tiny；抽出 `frame_row()`/`frame_flat()` 给横版复用 | 默认参数保持竖版行为（240×339 + 104px 图标） |
| `redraw_ui.py` | **VERSION 0.5**、窗口 1460×780；横版常显右栏 + 显示倍率 `1×/1.5×` + 「保存」（缩回 180×120）；`_show_land_loading()` 加载占位；`layout['land']` 独立坐标 + 「联动小图」勾选（默认开）+ `_mirror_layout()`；`_land_unit()` 拖动换算 | 出包只写 `_` 的布局，`land` 仅预览 |
| `frames\` | 新增 `minicard\{frame_epic,frame_highlight,frame_trend,void_frame,player_mask,blank}.png`、`boosters\plate_mini_180.png`、`booster_{small,tiny}_*` | 都从官方导出，`minicard` 是横版专用 |

**v0.5 验收（数值）**：画布 270×180 / 比例 1.5；人像方框 `(96,6)-(264,174)`；底板 `(76,134)-(194,180)`（= (53,92)*1.5 + LANCZOS 边）；
单格图标 20×19 px；OVR bbox `(14,17)-(51,42)` 中心 x 32.5、位置 `(17,47)-(50,59)` 中心 x 33.5、队徽中轴 33；
增能有框时绿键残留 0 / 整框 4,296 px，无增能走 void 框 2,336 px；`136` 灰空槽 0 彩色像素；
保存缩回 180×120；横版拖动 10 显示 px → `land.dx = 10.71`（1:1 跟手）。
## 8.7 2026-11-29 v0.5.1 / v0.5.2 / v0.5.3 改动清单（横版拖动卡顿 + 联动 + 坐标写入）

用户先报「横版的小图移动很卡顿」，修完又报「从横版拖两边同时刷新，从小图拖有延迟」，再问「两边坐标不一样时写入效果」。
三件都已查清并修（GUI 标题 `v0.5.3`）。

| 文件 | 改了什么 | 注意 |
|---|---|---|
| `redraw_ui.py` | **v0.5.4**：`land_link` 仍 `BooleanVar(value=True)`，但 `ttk.Checkbutton` **不再 `pack`**（不删控件，隐藏即可）；双击复位文案去掉「联动 开/关」 | 用户口径：横版坐标不进包，联动关掉只会让横版预览和成品不一致。恢复显示 = 加回一行 `.pack(anchor='w', pady=(4,0))` |
| `redraw_ui.py` | 新增 `_layout_conflict_note()`（v0.5.3）：`layout['land']` 与 `layout['_']` 的 zoom/dx/dy 差 >0.01 时，`_do_build` 的结果里加一行「⚠ 横版坐标…只影响预览，出包写的是小图坐标」 | 横版**没有独立纹理槽位**（游戏就是拿同一张 `_` 塞进 112 方框），所以横版坐标不可能单独进包——不是 bug，但要提示；联动常开后这条基本不会触发，留作保险 |
| `redraw_ui.py` | `_small_motion()`：`linked = self._mirror_layout('_')` 后**补 `if linked: self._refresh_land(16)`**（v0.5.2）；`_land_motion()` 的联动小图 `_refresh_small(30)` → **16** | 以前 `mirror =` 的返回值没人用：坐标抄过去了但横版**没被要求重画**，只有松手（`_small_release`）/滚轮/复位才刷 → 「延迟」；反过来 `_land_motion` 从一开始就是两边都刷，所以只有单向坏 |
| `redraw_ui.py` | `_draw_land()` **删掉 `self._land_drag = None`**（只在 `_on_select` 切卡、`_land_release` 松手清）；`_refresh_land()` 新增 `_land_delay`：**更小的 delay 可以 `after_cancel` 提前**，同等/更慢仍合并；`__init__` 加 `_land_delay = None`；`VERSION` → `0.5.2` | 旧逻辑每按一次只动一帧（第一帧 16 ms 画完就把拖动状态抹了，后面 motion 全 `return`，连松手对齐都不做）；且拖动中若挂着 `_poll` 的 120 ms 刷新，16 ms 请求会被直接吃掉 |
| `cardrender\face.py` | 新增 **`source_image(obj, max_side=PORTRAIT_MAX)`**：路径按 `(路径, mtime_ns, size, max_side)` 缓存**已解码 + RGBA + 预缩**副本（`PORTRAIT_MAX=480`、`FILL_MAX=720`、缓存 24 条满了整体清）；`small_canvas` 的 `_` 和 `_fill_canvas` 的 fill 都改走它 | `Image.open` 无缓存；GUI 的 `self.images['_']` 存的是**对话框给的路径**，以前每帧重新解码：1024² 17.8 ms、2048² 51.6 ms（横版一帧），联动小图再来一遍 |
| `cardrender\preview.py` | `land_preview` 的 `src` 改走 `face.source_image()`；`_blend()` 对非 RGBA 先 `convert('RGBA')`；`land_bg()` 结果按 `(卡号, 尺寸)` 缓存（`_LAND_BG`，8 条），原体抽成 `_land_bg_compute()` | 出包 `prepare('_')` 也走 `source_image`：180×180 成品远小于 480，不掉画质。RGB(JPG) 替换图以前在横版会抛 `ValueError: images do not match` |

**实测（POTW `52913191907177`，PIL 部分，不含 `ImageTk`）**

| 场景 | 修前 | 修后 |
|---|---|---|
| 原版 `_`（180×180）单帧 | 8.5 ms | **5.9 ms** |
| 换 1024² 图（land + 联动小图） | 17.8 + 15.3 = 33 ms | **7.0 + 3.8 = 11 ms** |
| 换 2048² 图 | 51.6 + 50.8 = 102 ms | **6.8 + 4.0 = 10.2 ms**（zoom 3.0） |
| 原版 `_` 输出 vs 旧路径 | — | **逐字节一致**（`_` 只有 180×180，不触发预缩） |

**验证方式**：假 root 跑真实 `_refresh_land/_draw_land`（`.tmp\bench_land6.py`）——120 ms 任务被 16 ms 请求
取消并提前、重复 16 ms 只排一次、`_draw_land` 触发后 `_land_drag` 仍在；`.tmp\bench_land9.py` 用假变量/假事件
跑真实的 `_small_motion`/`_land_motion`，四种组合（联动开/关 × 两边拖）断言调用顺序；渲染侧 `.tmp\bench_land7.py`
做「新路径 vs 旧 `_open` 路径」逐字节对比 + RGB 图 + `compare()` 冒烟；写入侧 `.tmp\bench_land10.py`
（只改 `land` 出包不变、容器 `_` == `layout['_']` 版本）、`.tmp\bench_land12.py`（两边一致/不一致的取景像素差）、
`.tmp\bench_land13.py`（冲突提示的四种边界）。**改完必须重开 GUI**（Tk 不热更新）。

**已知未动**：`land_preview` 如果被直接喂 **PIL.Image**（不是路径）仍每帧重缩（1024² 约 22 ms）——
GUI 只传路径，不受影响；`portrait_canvas`（大图 `_l` 拖动）没接 `source_image`，换大图时大图拖动同理会慢。
另：横版出图有约 2,112 px 的 alpha<255（集中在 `(90)` 档，来自卡框 overlay，**修复前后一样**），
不是这次改动引入的。

## 8.8 2026-11-29 v0.6.0 改动清单（大图不换图也能拖 / 只拖原图可出包）

用户要求：① 大图拖动要像小图那样**不用先替换也能生效**；② **支持只拖动/缩放原图就调整出包**。

| 文件 | 改了什么 | 注意 |
|---|---|---|
| `redraw_ui.py` | `_big_ready()`：`'_l' in self.images` 之外，**只要这张卡有原版 `_l`** 就放行（`preview.fetch_orig(card).get('_l')`）；没有才提示"普卡只有小图 `_`"。新增 `_layout_touched(name)`（zoom/dx/dy 偏离默认 >0.01） | 以前没换图直接拒绝，`_draw_big_now` 也就永远走不到 |
| `redraw_ui.py` | `_do_build()`：`_l` 没换但 `_layout_touched('_l')` → 把**原版 `_l` 路径**塞进 `imgs`，让 `face.prepare('_l', …)` 按当前 layout 重新构图；出包首行加「· 含按原版 `_l` 重排的人物（zoom/dx/dy）」；「还没有换任何层」的拦截也认这个条件 | 合成出的 `_l` 与预览**同一函数**，成品像素 == 预览那一栏 |
| `cardrender\preview.py` | `compose_layers` 的「换过的 `_l`」和「原版 `_l`」两条人物分支**合成一条**，都走 `face.portrait_canvas(..., zoom, dx, dy)`；`layout=None` 仍画未调整原图（「原版」栏 / 动效底座）。`person_mask(image=None)` 改用同一条 `portrait_canvas` | 原版分支以前硬编码 zoom=1/dx=dy=0，所以"拖原图"在预览里根本不动 |
| `redraw_ui.py` | **v0.6.1**：`_do_build()` 同时认 `_layout_touched('_')` —— `_` 未换但拖/缩过时用**原版 `_`** 重排，且
`small_fill=None`（**只写人物，不烘背景**）；非原生背景（f01/m01/深灰/自选）会在出包首行提示「没进包」。两侧都拖 = 4 个资源（`_l`/`_` 各两份镜像） | `prepare('_', …)` 是唯一会把 `small_fill` 烘进 180×180 的地方；`_` 是唯一吃 `small_fill` 的槽位，所以"合成的小图"直接传 `None` 就等价于只写人物 |
| `redraw_ui.py` | **v0.6.2**：`fill_row` / `half_row` / `date_row` / `land_zoom_box` / `anim_row` / `anim_row2` **只建不 `pack`**（和 `land_link_chk` 同一种隐藏法）；`_date_hint` 也只赋值不 pack | 变量、回调、`anim_chk.state()`、`anim_layer_box.configure(values=…)` 在未映射控件上照常工作；恢复 = 加回那一行 `.pack(...)`（代码里 `# 隐藏的渲染/预览选项` 有清单） |
| `redraw_ui.py` | **v0.6.3**：`date_row` 与 `_date_hint` 重新 `pack`；日/年 `tk.Entry` 加 `validate='key', validatecommand=self._digits2_vcmd`（`_only_two_digits`：只允许 0~2 位数字）；`_date_value()` 用 `isdigit()+len<=2` 兜底、年 `zfill(2)`、日不补零 | 非法时**保留上一个合法 `render.DATE_TEXT`** 并在状态栏说明；`_on_date_change` 合法时回显「日期角标：…（写进 f09）」；**只填日期但卡没有 f09 层**时 `_do_build` 给 showinfo 说明（`f09_state` 分 缺失/失败），不再抛「没有要替换的层」 |
| `redraw_ui.py` | **v0.6.4**：新增 `_slot_map()`（`layers.slots` 抛 `UnknownCard` 时返回 `{}`）与 `_refresh_date_controls()`（`_on_select` 调用）；索引缺卡/无 f09 → 日/年 `disabled`、月 `disabled`、提示写明原因、清空输入与 `render.DATE_TEXT`；`_refresh_slots`/`_pick`/`_do_build` 全部改走 `_slot_map()` | 本档 135 张里 **84 张索引缺卡**（`no_index`）；改前选中这类卡 `_refresh_slots` 直接抛异常 |
| `cardrender\face.py` | `portrait_canvas` 的尺寸取整改成**截断 `int()`**（原 `int(round())`） | 这样才能和旧的原版公式**逐像素一致**（实测平均差 0.00、bbox 同为 `(0,10,240,340)`）；否则重构会让所有卡的新版栏动 1 px |

**实测**

- 89129429769559：原版 `_l` + zoom 1.25/dx 40/dy −30 → 整卡像素差 **43.9**；人物 alpha bbox `(0,10,240,340)` → `(7,0,240,319)`。
- 出包 `_l` == `face.prepare('_l', 原图, layout['_l'])`（**逐字节**），尺寸 240×340；镜像那份 `Thumbnail/Player/<卡>_l` 也写了。
- Tk 实机（`.tmp\gui_smoke3.py`）：无替换时 `_big_ready()` 为 True；模拟 10 次拖动后
  `layout['_l'] = {zoom 1.0, dx 60.0, dy 30.0}`、右栏出图；`_do_build()` 出 **2 个资源**的容器，
  只写 `.tmp\build_smoke\`（`auto_install` 关掉、`_out_dir` 改指 scratch），**没碰 `~mods`**。

**待游戏内复核的一点**：`_l` 一直是按「1.02 倍 + 上移 2.5%」（`face.PERSON_SCALE/PERSON_LIFT`）放进 240×340 的，
替换图早就走这条；现在原版也走这条。若游戏自己也做同样变换（=叠加两次），进游戏会看到整体偏上/略大——
那就把 `PERSON_SCALE→1.0`、`PERSON_LIFT→0`（预览与出包同时生效）。**没有游戏内截图前不下结论。**

**未做**：无。小图 `_` 的「只拖原图出包」已在 v0.6.1 接上（只写人物）；若以后要"连背景一起烘"，
把 `_do_build` 里的 `small_fill=None` 换回 `self._small_fill()` 即可，但要先确认游戏里不会把 b02 叠两遍。

## 8.9 2026-11-29 v0.7.0：搜索 / 卡种 / 位置筛选（从加卡器搬）

| 落点 | 内容 |
|---|---|
| `redraw_ui.load_cards()` | 每张卡多 `type`（`render.card_type` 全名）、`tlabel`（`TYPE_SHORT` 短名）、`position`（`parameters[0]` → `render.positions()`）；`CACHE_VER 3→4`（旧 `.tmp\redraw-cards.json` 自动作废） |
| `redraw_ui.TYPE_SHORT / TYPE_ORDER` | 和 `addcard.TYPE_LABEL / TYPE_ORDER` **同一套短名与顺序**（Standard/Legendary/POTW/POTM/POTS/POTD/Featured/Epic/BigTime/Highlight/ShowTime）——不要另造一套 |
| `_refresh_filter_values()` | 两个下拉只列**存档里真有**的值；卡种按 TYPE_ORDER、位置按 `render.positions()` 顺序；启动时调用一次 |
| `_fill_tree(keyword)` | 多关键字 `all(w in hay)`；hay = 名字 / 卡号 / 设计码 / 卡种短名 / 卡种全名（**不含位置**，位置有独立筛选）；卡种、位置、范围、排序、搜索可叠加；计数行附「｜筛选：…」 |
| `_reset_filters()` | 清搜索（回占位符）+ 两个下拉回「全部」+ 重排 |

**验证（本档 135 张 / 官方可见 55 张）**：卡种分布 Epic 57、BigTime 48、Highlight 7、Standard 7、POTW 3、ShowTime 3、
POTD 2、POTS 2、Legendary 2、Featured 2、POTM 2；位置 CMF 17、CF 16、CB 16、AMF 13、RWF 11、DMF 9、LB 9、RB 9、LWF 8、GK 7、LMF 7、SS 7、RMF 6。
筛选 POTW = 3、位置 CF = 7、`messi` = 9、`0501` = 16；筛选后选中首行正常出卡；重置回 55。
注意：**这是纯视图过滤**，不改 `self.cards`、不影响已选卡与出包。

## 8.10 2026-11-29 v0.7.1：按职责拆文件（文件地图）

`work\ef27-card-redraw\` 下：**入口 `redraw_ui.py` 只有 103 行**（组合 + `__init__` + `main()`），
`App` 是 5 个 mixin 的组合，**方法名一个没改**（旧脚本 `import redraw_ui` / `redraw_ui.App` 照旧）。

| 文件 | 内容 | 改东西时找它 |
|---|---|---|
| `redraw_ui.py` | `App(PanelsMixin, SlotsMixin, DragMixin, PreviewMixin, BuildMixin)` + `__init__` + `main()` | 加新 mixin、改启动 |
| `redraw_common.py` | `HERE/ROOT`、`SAVE/CARDS_CACHE`、颜色、`SCOPES`、`TYPE_SHORT/TYPE_ORDER`、`OPT_DEFAULT(S)`、`MONTHS`、`CACHE_VER`、`VERSION`、`_Runner`、`_PLACEHOLDERS`/`_placeholder_font` | 改常量/颜色/版本号 |
| `redraw_cards.py` | `load_cards()`（存档只读拷贝 + 卡种/位置/自制判定 + 磁盘缓存）、`name_table`/`name_for_card`、`_cache_sig` | 改卡表字段（改完记得 `CACHE_VER+1`） |
| `redraw_panels.py` | `_build_ui`（全部控件）、搜索/卡种/位置筛选、`_on_select`、`_slot_map/_refresh_slots`、`_refresh_head`、`_status`/`_log_error` | 改界面布局/筛选/选中流程 |
| `redraw_slots.py` | `_add_slot_row/_build_slot_rows/_toggle_f09`、`_pick/_clear`、日期角标（`_date_value/_on_date_change/_only_two_digits`）、`_layout_default/_reset_layout/_layout_touched` | 改槽位面板、日期、布局默认值 |
| `redraw_drag.py` | 大图 `_big_*`、小图 `_small_*`、横版 `_land_*`、`_refresh_small/_draw_small`、`_refresh_land/_draw_land`、`_show*` | 改拖动手感/画布显示 |
| `redraw_preview.py` | `_request/_poll` 调度、`_show_*_loading`、动效 `_start_anim/_tick/_consume_anim/_stop_anim` | 改预览耗时/加载态/动效 |
| `redraw_build.py` | `_do_build`、`_install`、`_do_revert*`、`_layout_conflict_note`、`_out_dir`，以及弹窗包装 `_info/_error/_warn/_confirm` | 改出包/安装/还原 |
| `redraw_movie.py` | `MovieMixin`：动效影片块（`_build_movie_row` / `_movie_refresh` / `_movie_pick` / `_movie_apply` / `_movie_extract` / `_movie_list` / `_movie_restore` / `_movie_affect_count`），逻辑在 `work\ef27-movie-pack\movielib.py` | 改动效换片（整期共享） |

**约定**（拆的时候定下的，别再破坏）：
1. 模块之间只通过 `self.*` 和 `redraw_common` 常量交互，**不互相 import mixin**；入口按
   `Panels → Slots → Drag → Preview → Build` 顺序继承（MRO 冲突时后者覆盖前者，目前无重名）。
2. 每个模块 header 第一行是 `import redraw_common`——它负责 `sys.path`（`work\ef27-card-redraw` 里的
   `preview.py` 等是**垫片**），别把这一行删掉。
3. 弹窗一律走 `self._info/_error/_warn/_confirm`，回归脚本替换这四个方法就能无窗口跑出包。
4. 拆分前的单文件在 `_refactor-backup\redraw_ui_v0.7.0.py`（106 KB，确认稳定后可删）。

**验证**：`.tmp\refac_smoke.py`（方法集对比「丢: 无」+ 窗口/隐藏项/筛选/拖动/出包/日期一次跑完）、
`.tmp\undef_check.py`（用 `symtable` 查未定义全局，只剩 `__file__` 这个误报）、`.tmp\entry_test.py`（`main()` 造窗返回 0）。

## 8.11 2026-11-29 v0.7.2：出包目标改为「直写 ~mods，失败才落文件夹」

| 落点（`redraw_build.py`） | 行为 |
|---|---|
| `_do_build()` 写盘段 | `dst = builder.mod_dir()`（`~mods\CardFace`）→ `builder.make_container(..., dst)`；成功即装好 |
| `except OSError` | `_clean_partial(dst)` 删同名 `.pak/.utoc/.ucas` 半成品 → 往 `cards\<卡号>\` 重建 → `_write_failed()` 弹窗 |
| `_write_failed(dst, exc)` | 弹窗内容 = 失败原因 + 暂存目录 + **手动放置的完整目标路径**；同时 `os.startfile` 打开暂存目录 |
| `_clean_partial(folder)` | 只删 `builder.short_name(卡号)` 那 3 件，不碰别的包 |
| 删除 | `_install()`（复制进 ~mods 的旧路径）与 `shutil` import |
| UI | 「出包后直接装进 ~mods」勾选框移除（`auto_install` 变量保留但无控件） |

**判定**：`OError`（= `PermissionError` 等）算"写 mod 失败"；`SystemExit`（槽位/模板校验）仍走「出包失败」错误框，不落文件夹。

**验证**（`.tmp\build_target_test.py`，`mod_dir()` 指到 `.tmp\fake_mods`）：
成功 → 3 文件落到 fake_mods、日志 `已写入 …（2 个资源）`、无弹窗；
失败（第一次 `make_container` 抛 `PermissionError`）→ 共调用 2 次、**fake_mods 零残留**、
产物转落 `cards\89129429769559\`、弹窗含手动复制路径。

## 8.12 2026-11-29 工作区整理：根层只留代码，资源全进 `_data\`

用户要求「以后绝不能再把一堆资源文件和文件夹直接放在项目根目录」。`work\ef27-card-redraw\` 已重排：

- **根层只剩**：`redraw_ui.py`、`redraw_{common,cards,panels,slots,drag,preview,build}.py`、`build.py`、`anim.py`、
  `anim_player.py`、6 个兼容垫片（`preview/face/layers/render/usm/anim_preview.py`）、`README.md`、
  `选项与生效范围.md`、两个 `.cmd`、以及 `_data\`。**以后不许再往这一层放图/导出/缓存**。
- **`_data\` 布局**：`cache\{orig,anim,emblems}`（运行缓存）、`exports\`（临时导出）、`shots\`（验收 PNG）、
  `cards\`（出包失败暂存）、`backups\`（存档备份）、`legacy\`（失效副本）、`logs\`（`error.log`/`crash.log`）。
  规则本身写在 `ef27-growth-modding` 的「工作区卫生」。
- **代码落点**（改路径别再写死 `HERE / 'xxx'`）：
  `redraw_common.py` 新增 `DATA = HERE/'_data'`、`CARDS_OUT = DATA/'cards'`、`LOGS = DATA/'logs'`；
  `redraw_build._out_dir()`、`build.py` 的 `--out` 默认值、`redraw_panels._log_error()`、`redraw_ui` 的 crash 钩子全部改走这三个常量。
- **cardrender 三个缓存默认路径**改为 `_data\cache\{orig,anim,emblems}`（`preview.ORIG` / `anim_preview.CACHE` /
  `render.EMBLEMS`）；环境变量 `EF27_CARD_ORIG/ANIM/EMBLEMS` **仍然优先**——发行包（v1.7）用它们指到 `app\cache\`，
  **不受这次改动影响**，`打包.py` 的 `ignore_patterns` 也不用动。
- **顺带清掉的失效副本**（已进 `_data\legacy\`）：根部 `anim-map.csv`、`anim-map-check.csv`、`m01-orientation.json`、
  `design-fallback.json`、`skip-static-bg.json`、`settings.json`、`anim-overrides.json`、`frames\`、`nations\`、
  `_refactor-backup\`、`anim-test\`——真实现都在 `cardrender\`，这些没人读。`__pycache__` 已删（红规矩：一律 `-B`）。
- **验证**：8 个改动文件 `ast.parse` 通过；三个缓存路径 `is_dir()` 且内容已迁移（anim 5,422 文件/550 MB、emblems 645/19 MB）；
  `preview.fetch_orig(52913191907177)` 正常出 `_`/`f01`/`m01`；GUI 真起一次（135 张、3.2 s、
  `_log_error` 落 `_data\logs\error.log`）；根目录除 `_data\` 外**没有任何子目录**。
  注：`_ensure_cache_version()` 在缓存版本号不匹配时会整体清空 `orig-cache`（设计如此），所以搬家后第一次取图
  可能重导（每张 2~4 s，只发生一次）。

## 8.13 2026-11-29 动态背景换影片：ManaTexture 路线失败 → 影片走 `.pak`（**已打通，见 §8.14**）

> **2026-11-29 晚更正：本节两条结论作废**——「改 ManaTexture 全黑」与「`~mods` 影片 pak 覆盖不掉基础包同名影片」。
> 根因是当时 `work\ef27-movie-pack\maker.py` 生成的 pak **根本不合法**（FDI 目录名缺 `/` 结尾且无父链、
> 索引区尾字节一律写 `0x01`），引擎从来就没挂载过它们 —— 所以那些"黑屏/无变化"不是路线问题。
> 修好两处格式后，**`~mods` 覆盖同名官方影片已在游戏内验收成功**，见 **§8.14**。
> 下面保留原始排查过程，**别再当结论引用**。

**当时的结论**：换一张卡/一期的动态背景，改 ManaTexture 走不通（三次实测全黑）；官方与工坊的做法都是
**USM 影片装进 `~mods` 的 `.pak`**。工具与格式在 `work\ef27-movie-pack\`（`moviepak.py` / `pc1000.py` + README）。

### 试过的三种写法（游戏内全部「变黑」，即卡面动画没了）

| # | 写法 | 包存储记录 | 结果 |
|---|---|---|---|
| 1 | 目标包等长替换 `MovieSource`（身份仍是目标卡） | `exports=4 bundles=1 imports=[]` | 黑 |
| 2 | 把 donor 包**原样**放到目标路径（身份是 donor） | `imports=[]` | 黑 |
| 3 | 写法 1 + **补上 import 依赖**（id = `package_id('/Game/Movies/PlayerCard/<donor>')`） | `4 / 1 / 1` | 黑 |

旁证（说明不是“没挂上”）：
- `cue4parse -l` 对目标路径扫到 **2 个同名包**（原版 + 我们的）→ 容器确实被挂载；
- 我们写进容器的包字节与原生容器里取出的**逐字节一致**（SHA1 相同）；
- 原生 `0500_316_f02_v` 的记录就是 `exports=4 / bundles=1 / imports=1`，import id 与上面规则完全一致
  （用 `work\ef27-movie-pack\pc1000.py` 从 pc1000 的包存储表读出来的）。

### 官方/工坊的先例（说明“容器里发 ManaTexture”本身可行）

| 容器 | 内容 | 记录 |
|---|---|---|
| `PCGrowth_StockMini_P.utoc` | **90 个 `<hash>_v` ManaTexture**（路径 `Thumbnail/Player/`） | 全部 `4 / 1 / 1`，import id 指向**官方现成影片**（`0601_0_f02_v`、`0501_289_f02_v`…） |
| `PCWorkshop_Models_P.utoc` | 556 个 `smi_<hash>_v` | 同上 |

**差别在于**：它们是**全新路径**（下面没有同名原版资产），由工坊数据去引用；我们做的是**覆盖已存在的
`Variation2022/<设计>_<期>_fNN_v`**。资产能加载（卡面确实变了），但 Mana 播放器拉不起影片 → 黑。
→ **以后不要再试“覆盖 ManaTexture 换影片”**，直接走 pak。

### 影片 pak 的格式（2026-11-29 已逐字段对完；字段全表见 `work\ef27-movie-pack\README.md`）

```
[记录] × N    每条 = 53 B 头 + payload
   头 = u64 0 | u64 size | u64 size | u32 0 | SHA1(payload)[20] | u32 0 | u8 0
[索引]  FString mount + u32 count + u64 seed
        + u32 1 + (u64 off,u64 size,SHA1[20])   ← PHI
        + u32 1 + (u64 off,u64 size,SHA1[20])   ← FDI
        + u32(12*N) + N×(u32 0xE0000000, u32 数据区偏移, u32 大小)
        补零到 16 对齐
[PHI]   u32 count + N×(u64 FNV-1a64种子哈希, u32 编码条目区偏移) + 目录表，补零 16 对齐
[FDI]   目录表（u32 nDirs | FString 目录 | u32 文件数 | FString 名 + u32 条目偏移），补零 16 对齐
[补齐]  16 B 0 + 1 B 0x01
[footer] 204 B = magic 0x5A6F12E1 | ver 11 | idx_off | idx_size | SHA1(索引存储字节) | 5×32B 压缩法名
```

- 索引/PHI/FDI 都按 16 字节补零（所以能整段 AES-ECB 加密）；解密把 `[索引起点, footer)` 当一个缓冲区解。
- 路径哈希 = FNV-1a64（初值 `0xcbf29ce484222325 + seed`）喂**小写相对路径的 UTF-16LE**。
- `maker.py --verify-rebuild` 对三个样本：数据区与 FDI **逐字节一致**，索引只差两个 SHA1，PHI 只差哈希表**顺序**。

- 三个样本：`EfIntro_P.pak` 1 条（明文索引，mount `../../../`）、
  `PCGrowth_StockMiniMovies_P.pak` 30 条、`PCWorkshop_Movies_P.pak` 150 条（后两个加密）。
- 索引里的名字 = **游戏请求的影片名**：官方 `0501_256_f02_v.usm`、工坊/自制 `<hash>_v.usm`
  （hash 名与 `filenameConvTable` 里 agent≥4000 的映射一致）。
- `game\PesConsole\Content\Movies` 在磁盘上**并不存在**，也不在 `release-startup.txt` 里 —— 影片全在 pak 内。

### 试机结论（2026-11-29）：**索引必须 AES 加密**，否则游戏起不来

1. **写 pak 已通**：`work\ef27-movie-pack\maker.py --build` 能出 1 条记录的影片 pak；三份真实 pak
   「解析→重建→比字节」验证过（data 与 FDI 全同，索引仅差两个 SHA1、PHI 仅差哈希表顺序）。
2. **根因（已定位并修好）**：引擎对 `[索引起点, footer-1)` 是**无条件解密**的（footer 没有"是否加密"标记）。
   写**明文索引** → 引擎把明文当密文解 → mount/条目全乱 → **游戏起不来**（删包即恢复）。
   改成 **AES-256-ECB 加密索引**（`index+PHI+FDI+16 B 补零` 整段，尾部 1 B `0x01`）后 **能进游戏** ✅
   —— footer 的 SHA1 仍算**明文索引**（三份官方包实测验证）。加密后索引头 16 B 与官方包逐字节相同，可作自检。
3. 中间排除掉的假设（别再走）：与官方 `0500_317_f02_v.usm` **重名覆盖**无关（换全新名 `cff00000001_v.usm` 照崩）；
   与**缺同名 `utoc/ucas` 伴生**无关（三件套同 stem 照崩）。`~mods` 里的 `EfIntro_P.pak` 是明文索引，
   能共存但很可能根本没被加载，**不能**当"明文索引可行"的证据。
4. ~~**下一步（唯一 blocker）= 覆盖基础包影片**~~ → **2026-11-29 晚已解决，见 §8.14**：不是优先级问题，
   是我们出的 pak 不合法。`~mods` 里的合法影片 pak 能直接覆盖 `pc7000` 的同名影片（阿扎尔 `0500_316` 已验收）。
   pc7000 的编码条目区是**变长**的（压缩条目带分块信息），所以「改 pc7000」这条路反而更难、且**不再需要**。
5. 查影片名/取原片/导对比一律看 `work\ef27-movie-pack\README.md` 的「影片名怎么定位 / 怎么取官方原片」：
   卡号位域算法（design=bits44-47、period=(cid>>28)&0xFFFF）、`anim-map.csv` 别名（`0500_310_f02→0500_281_f02`）、
   `maker.extract()` 取 stored 条目；压缩条目可用 `_data\cache\anim\src\<层名>\...` 的历史解压缓存。

## 8.14 2026-11-29 晚：影片 pak 打通（两处格式 bug + 游戏内验收）

### 现状速查（2026-11-29 晚）

| 入口 | 怎么用 |
|---|---|
| GUI | 卡面重绘 **v0.8.1** → 右栏「动效影片（整期共享）」：`选 USM…` / `从库里选…` / `出包并安装` / `导出原片…` / `已装包` / `还原动效包` |
| CLI | `cli.py movies [--slot f05]` / `fetch <名>` / `info <期次>` / `apply <期次> <usm>` / `status --scan` / `uninstall --all` |
| 影片库 | 406 支（官方卡面动效 133 / 官方其它 93 / 工坊 180）；弹窗**槽位下拉默认 `f05`**，名字搜索可叠加 |
| 预览 | 选中即在新版一栏播放（`anim_preview.frames_from_file`，缓存按 路径+大小+mtime 分组）；原版仍播卡原来那层 |



**结果**：`~mods` 里放**合法**的影片 pak，能覆盖 `game\pak\pc7000` 里的同名影片 —— 游戏内实测阿扎尔
`0500/316` 的动态背景换成了另一段片子（281 那段的 300 帧）。**不需要改 955 MB 的 pc7000，游戏更新也冲不掉。**

### 两处根因（`work\ef27-movie-pack\maker.py`，已修）

| # | 错在哪 | 症状 | 正解 |
|---|---|---|---|
| 1 | **FDI 目录名不带 `/`、没有父目录链** | 包被挂载，但**一个文件都看不见** | 目录名一律 `.../` 结尾 + 完整父链 `/`、`A/`、`A/B/`、`A/B/C/`（`dir_chain()`），FDI 与 PHI 都照此写 |
| 2 | **索引区尾部那 1 字节是「索引已加密」标志**，它前面 16 个 0 必须是**明文** | 明文包写 `0x01` → 引擎按密文解；加密包把那 16 个 0 也加密 → 解密长度错位。**两种都是索引解出垃圾 = 包等于没挂** | 尾 = `密文(16 对齐) + 16 个明文 0 + 标志(0x01 加密 / 0x00 明文)`；footer SHA1 仍算**明文索引** |

- 完整结构：`[记录 × N][索引][PHI][FDI][16 明文 0][标志字节][204 B footer]`；索引/PHI/FDI 各自补零到 16
  （`EfIntro_P.pak` 这种作者包不补，实测两种都能挂载）。
- **判定"挂没挂上"不用进游戏**：同名文件在 `cue4parse -l` 里会**重复列出**。基线 1 条 → 装了合法包变 2 条；
  `EfIntro_P.pak` 的 `WEPES_CI.usm` 基线 2 条、克隆包挂上后 4 条；`StockMiniMovies` 30 个文件克隆后 1→2 条。
- **"游戏能启动"不能证明包被挂载**（不合法时引擎静默跳过）。§8.13 那六轮试机全是栽在这上面。
- `--verify-rebuild` 现在**不再追求逐字节相同**（我们统一补零、目录链规整），只当结构自检用。

### 出包与验收（可复用）

```powershell
# 1) 出包：mount 与目标基础包一致，payload 换成要播的 USM
& .\python\python.exe -B work\ef27-movie-pack\maker.py --build .tmp\ZZMv316_P.pak `
    "PlayerCard/0500_316_f02_v.usm=<新.usm>" `
    --mount "../../../PesConsole/Content/Movies/" --seed 0x770e347a
# 2) 只把这一个 .pak 放进 ~mods（无 utoc/ucas），一次一个、记好名字
# 3) cue4parse -l '*0500_316_f02_v.usm' → 2 条 = 挂上了
# 4) 进游戏看动效；不对就删这一个文件（秒回滚）
```

- 影片名 = `<设计>_<期次>_<槽>_v.usm`；**先查 `anim-map.csv` 别名**（`0500_310_f02 → 0500_281_f02`），
  写错名字引擎永远不会去找。
- **命令行工具已就绪**（2026-11-29）：`work\ef27-movie-pack\cli.py`（双击 `影片工具.cmd` 看用法）——
  `info` 查这一期播哪段/影响你队里几张卡、`apply` 出包+装 `~mods`、`status --scan` 判挂载、`uninstall --all` 还原。（`movies [--slot f05]` 列影片库、`fetch` 取片）
  逻辑在 `movielib.py`；**GUI 也接了同一份**（卡面重绘 v0.8.0 右栏「动效影片（整期共享）」块，
  选 USM → 出包并安装 → 已装包 / 还原，状态行带影响张数；**选中后新版预览直接播这段片子**）。`r`n- **影片库（2026-11-29）**：`movielib.catalog()` 只扫容器索引列出**全部现成 USM（406 支：pc7000 226 + 工坊 150 + StockMini 30）**，`r`n  `fetch()` 按需取一支（① 基础包/工坊包原始条目直读、**绕开 ~mods** → ② 历史解压缓存 → ③ cue4parse 兜底）。`r`n  CLI `movies` / `fetch`，GUI 用「从库里选…」（弹窗按**槽位下拉**过滤：`全部 / b03 / b08 / f02 / f03 / f05 / f10 / m02 / m06 / 其它`，
  默认 `f05`，常量 `redraw_movie.MOVIE_SLOT_DEFAULT`；另有名字搜索；实测 42/406、f02 33、其它 273）。
  槽位归类 `movielib.slot_of()`（正则取 `<设计>[_<期次>]_<槽>[_lim|_max]_v.usm`，hash 名 → `其它`），CLI 有 `movies --slot`。
  别用 cue4parse 整批导"原片"——会走 ~mods 覆盖（实测 316 拿到 281 的字节）。
- **选片即预览（v0.8.1）**：GUI 里选中/取用/装好之后，**新版一栏直接播这段 USM**（原版仍播卡原来的动效层，正好对照）。
  解码入口 `anim_preview.frames_from_file(path)`（同一条 `usm.decode`，15 fps / 240×340），
  缓存按 **路径+大小+mtime** 分组 `_data\cache\anim\file_<名>_<大小>_<mtime>\`（换片自动换目录、不串帧）；
  `_anim_key` 含影片签名，`_tick` 两栏各用自己的帧（`_anim_raw` / `_anim_raw_before`）。
  回归脚本 `.tmp\movie_preview_smoke.py`：Hazard 0500/316 选 281 → 新版 150 帧 / 原版 401 帧，再换 316 原片 → 新版 401 帧。
- **影片按「设计码 + 期次」共享**：换一段 = 整期（每期 11 张）一起变。
- 分发：生成时用本地 AES key，游戏端自己解，**产出的 pak 可以直接发**。
- 自制内容还没做：要写 USM muxer（`cardrender\usm.py` 是解码端；目标 240×344、MPEG-1/2 塞 `@SFV`）；
  muxer 出来之后，打 pak 这条路已经通了。
- **当前 `~mods\ZZMv316_P.pak` 还装着**（`0500_316` 播的是 281 那段借来的片子）：正式用前换成自己的内容，
  或者删掉这一个文件即可还原。

### 一次性脚本（都在 `work\ef27-movie-pack\_data\`）

| 脚本 | 作用 |
|---|---|
| `probe_mount.py` / `probe_names.py` / `probe_entries.py` | 只读：footer / 索引 / 目录 / 条目区结构 |
| `diff_pak.py` | 只读：两个 pak 的索引区摊开对比（定位「目录链 / 尾字节」靠它） |
| `bisect_test.py` | 从**能用的包**出发逐步加差异（V1 索引补零 / V2 尾字节 / V3 FDI 补零），二分出致命项 |
| `roundtrip_test.py` | 把 `EfIntro` / `StockMiniMovies` 原样重建，验证 `maker.build` 的合法性 |
| `make_preview.py` | 出「改前/改后」对照图（帧表 + 合到卡面上的理想效果），产物在 `_data\compare\` |
| `patch_base_movie.py` | **已停用**：改 pc7000 的「追加+改指」方案。卡在 pc7000 的编码条目区是**变长**的（压缩条目带分块信息，首条 `0xE0801060`，FDI 里是条目区字节偏移而不是 `12×序号`），而且现在**不需要** |

## 8.15 2026-11-29 v0.8.2：存档读取四条修复（体检 + 回归）

对象：`redraw_cards.load_cards()`（卡表）与 `cardrender\render.py` 的 `card_row()`（预览用的 OVR/名字/队徽）。
真档现状（2026-11-29 19:20）：`my-team.sqlite3` 40,071,168 B、**文件头 18/19 字节 = 2 → WAL 模式**、
`gameplayers` **136 行**（文档旧数 135）、`PRIMARY KEY (id, serial)`、`integrity_check=ok`、`acquired_at` 136 行全非零。

| # | 体检发现 | 症状（实测） | 修法 |
|---|---|---|---|
| P1 | 拷副本只覆盖「源还在」的文件、从不清目标；存档缺失时直接打开旧副本 | 把 `SAVE` 指到不存在路径：`load_cards()` **不报错**、返回上次的 136 张旧卡，指纹还写成 `[…my-team.sqlite3, 0, 0]` → 缓存一直命中，永久陈旧 | 函数开头查 `SAVE.is_file()` → `SystemExit('找不到存档：…')`（GUI 在 `main()` 里弹窗）；拷前三件先删后写 |
| P2 | `immutable=1` 让 SQLite **完全不读 WAL** | main+wal+shm 三件全拷，`immutable` 打开 → `no such table`；`mode=ro` → 2 行。**19:14 那次 `pragma journal_mode` 读出 `delete` 是 immutable 的假象**（同一文件大小/mtime 未变，头一直是 2） | `load_cards` 与 `card_row` 两处都改 `mode=ro`（副本目录可写，`-shm` 建得出来） |
| P3 | 同 id 多行时两个读法取不同行（`load_cards` 无 ORDER BY，`card_row` 取 `min(serial)`） | 假档 `(serial=2, OVR 80)` + `(serial=1, OVR 90)` → 列表 80、预览 90 | `load_cards` 的 SELECT 加 `order by serial`，两边统一取最小 serial |
| P4 | `card_row` 每张未缓存卡重拷 40 MB；`except Exception: data={}` 静默吞错 | 一卡一次拷贝；读失败只是「没 OVR/名字/队徽/增能」，看不到原因，还把空行写进 `_cache` 整场不重试 | 新增 `_save_copy()`：按**源三件的 (mtime,size) 签名**复用副本（副本被 `mode=ro` 打开后 SQLite 在旁边生成 0 字节 `-wal/-shm`，签名不认这些边角文件，否则每次误判过期）；失败写 `_data\logs\render-save-error.log`（`EF27_LOG_DIR`）且**不缓存** |

**改的文件**：`redraw_cards.py`、`cardrender\render.py`、`redraw_common.py`（`VERSION 0.8.2` + `EF27_LOG_DIR`）、
`redraw_ui.py`（`main()` 里 `SystemExit` 弹窗）。

**回归数字（复测照这个对，脚本 `.tmp\check_v082b.py` / `.tmp\check_gui_smoke.py`）**
- 真档：136 张 / 重建 0.13 s；副本 40,071,168 B、副本 `-wal` 0 B；
- 残留假 `-wal`（`b'stale-bytes'`）→ 重建后变 0 B（不再被当数据）；
- 存档不存在 → `SystemExit: 找不到存档：…`（改前返回 136 张旧卡）；
- WAL 假库（2 行只在 `-wal`，20,632 B）→ `load_cards` 读到 **2 张**（改前 immutable 读 0）；
- 同 id 两行 → `load_cards` 与 `card_row` **都 90**（改前 80 / 90）；
- `card_row` 两张真卡 0.026 s / 0.007 s，**第二次不重拷**（副本 mtime 不变），空跑 `_save_copy()` 1 ms；
- 读失败：`_data\logs\render-save-error.log` 有记录、该卡**不进** `_cache`，路径改回后立即恢复 OVR 97；
- GUI 冒烟（真 Tk + withdraw）：`VERSION 0.8.2`、136 张、官方可见 56 行、启动 0.19 s。

**仍未做（下次别忘）**：`-journal` 不拷、拷贝撞上写档无重试；没有「重读存档」入口（游戏内加卡要重开 GUI）；
`anim_player.py` 仍直接对真档 `mode=ro&immutable=1` 只读（不拷贝）。

## 8.16 2026-11-29 v0.8.3：动效层名解析修复（ShowTime / Highlight 的 f10、b08）

**问题**：`native-layers.json["anim"]` 列的是 **ManaTexture 层名**，不是影片名。真片子挂在
`filenameConvTable` 的**设计级**键上（`0601_f10 → 0300_f10`、`0601_b08 → 0300_b08`、`0600_b08 → 0300_b08`），
而 `mapped()` 只查 `<设计>_<期次>_<槽>`，于是：

- 下拉里出现 `0601_f10_v` / `0601_b08_v` / `0600_b08_v`，选中时 `usm.fetch_layer()` 报「没导出到 …usm」（实测 3.5~5.3 s 后失败）；
- 该错误原来是 **`SystemExit`**，`work()` 与 `_Runner._loop` 都只 `except Exception` → 线程死、`_anim_pending` 不设、
  界面停在「正在准备动态背景…」，同一层再点还会被 `key == self._anim_key and self._anim_loading` 早退；
- 非索引卡（van Dijk 555 / Sara 524 的 ShowTime）兜底按 `design + '_'` 前缀捞，把同设计**其它期次**的 16 支全列出来。

**改法（4 处）**

| 落点 | 改动 |
|---|---|
| `anim_preview.movie_name()`（新） | 层名 → 真影片名：本身在 320 支里原样返回，否则查 `name_map()` 的 base 键（期次级或设计级 `<设计>_<槽>`）再拼 `_v` |
| `anim_preview.layers_for()` | 索引层名过一遍 `movie_name()` 并按 320 支白名单过滤；兜底只留**设计级**与**本期次**，`_lim` 静态层自动去掉 |
| `usm.fetch_layer()` | `SystemExit` → **`RuntimeError`**（库函数不该杀线程；GUI 现在显示「动态背景失败：…」并自动取消勾选） |
| `redraw_common._Runner._loop()` | 兜 `BaseException` 并写 `_data\logs\error.log`，任务抛 SystemExit 也不再带走队列线程 |

**`mapped()` 保持原样（只查期次级）**——加设计级回退会改掉 18 张卡（POTM `0301_f10_v`、BigTime `0501_f10_v` 等）默认的流光层，
原卡预览就不稳了；设计级换算只在 `movie_name()` 里做。

**ShowTime 现在的解析结果**（本档 3 张）

| 卡 | 背景 | 流光 | 下拉层名 |
|---|---|---|---|
| Koundé 448（索引有） | `0601_355_f02_v`（CSV 448→355） | `0300_f10_v` | `0300_b08_v` / `0300_f10_v` / `0601_m06_v` |
| van Dijk 555（索引缺） | `0601_0_f05_v` | `0300_f10_v` | `0601_0_f02_v` / `0601_0_f05_v` / `0601_m06_v` |
| Sara 524（索引缺） | `0601_0_f05_v` | `0300_f10_v` | 同上 |

（`0601_m06_v` 是真片子，但是 184×120 的横版框，当 240×340 背景播会拉伸——想从下拉里去掉再改一处。）

**回归数字（改前 `.tmp\anim_baseline.json` → 改后 `.tmp\anim_verify.py`，报告 `.tmp\anim_report_utf8.txt`）**

- **bg 变化 0 / ov 变化 0 / 5 张原卡预览像素哈希 0 差异**（136 张存档卡 + 90 组「11 设计码 × 9 期次」合成样本；
  合成样本的 cid 拼法当时写错了，更正见 §8.17）；
- 下拉层名条目变化 **96** 处，全是「别名 → 真影片名」或「去掉他期/静态层」：
  Highlight `0600_b08_v→0300_b08_v`、ShowTime 别名消失、非索引 Epic 不再列 256/266/281… 的 f02、Legendary 去掉 `_lim` 静态层；
- 720 个快照里**每个层名都在 320 支影片内**（改前 ShowTime/Highlight 是 2/3 坏名）；
- `pick` 只有 1 处变化：POTW Spence `0300_100_f10_v → 0300_f10_v`（旧值是别的期次；该卡 bg 非空，默认选层不变）；
- `frames('0601_f10_v')` 现在抛 `RuntimeError`；`_Runner` 抛 SystemExit 后线程仍活、后续任务照跑、error.log 有记录；
- GUI 冒烟：`VERSION 0.8.3`、136 张、官方可见 56 行。

**给用户自查的原卡预览**：`work\ef27-card-redraw\_data\shots\origcheck\`（5 张按卡种 + `st_<卡号>_before/after.png` 三张 ShowTime）。

## 8.17 2026-11-29 v0.8.4：换算表要带更新包（van Dijk 0601/555 → `0601_493_f02`）

**症状**：van Dijk `106801609617192`（ShowTime / 0601 / agent 555）预览默认播 `0601_0_f05_v`（下拉里还有 `0601_0_f02_v`），
游戏里播的是 **`0601_493_f02_v`**；同族的 Sara `106793288192357` 也一样。

**根因**：`anim-map.csv` 只从**基础包** `game\cpk\dt200_console_all.cpk` dump（9,862 行），而游戏读的是**更新包**
`game\ProgramData\KONAMI\eFootball\ST\Download\dt870_console_win.cpk` 里的同名表（**9,899 行**）。更新包多 38 行：

- 37 行 `0601_<期次>_f02 → 0601_493_f02`（期次 497–620，含 **555**、524、551–558、562、570、606、619、620…）
- 1 行 `0500_318_f02 → 0500_316_f02`
- 两边 **0 处值冲突**，基础包独有 1 行 → 合并安全

旧表查不到 555 → 走 `<设计>_0_` 兜底 → 播 period 0 的舞台；「新期次」的卡因此会成片地错。

**改法**：`cardrender\anim-map.csv` = 基础包 ∪ 更新包（更新包覆盖），**9,862 → 9,900 行**；备份 `anim-map.csv.bak-20261129`。
代码不动（`mapped()` 逻辑没改，只是表里终于有这行）。

**回归**

- 存档 136 张里只有 **2 张**变：van Dijk、Sara，bg `0601_0_f05_v` → **`0601_493_f02_v`**；Koundé 448 仍 `0601_355_f02_v`。
- 修正后的合成扫描（10 设计码 × 9 期次，cid 按 nibble 正确拼）：只有 `0601/555` 一组变；抽查 `0500/318 → 0500_316_f02_v`。
- `0601_493_f02_v` 在容器 16 支 0601 影片里，解码 **105 帧 / 240×340**（已缓存）→ GUI 能播。
- GUI 冒烟：`VERSION 0.8.4`、136 张。

**更正 §8.16 的一处口径**：那里写的「90 组『11 设计码 × 9 期次』合成样本」当时把设计码拼错了
（`int('0601', 16) << 40` 实际落到 `0x01`，不是 `0x61`），只覆盖了 `0x00–0x06` 几个字节；**136 张存档卡那组对照仍然有效**。
正确拼法：`(int(d[0:2],16) << 44) | (int(d[2:4],16) << 40) | (agent << 28) | person`。

**操作规则（以后每次游戏更新都要做）**：`Download\` 里的 `dt*.cpk` 会换代，dump 它 → 和基础包合并 → 覆盖 `anim-map.csv`
（命令见 §2.2）。判断「表过期」的快捷信号：预览选的层 ≠ 游戏里播的层，且该卡期次在基础包里查不到。

## 8.18 2026-11-29 v0.8.5：重建索引 + 下拉收窄 + 全卡种审计

**① 索引重建**（`.tmp\idx\*.txt` 已被清掉，`build_index.py` 只吃清单，所以要先用 cue4parse 重新列）：

```
cue4parse -i <game> -k <key> -g GAME_UE4_27 -p '*Variation2022/*' -l   > .tmp\idx\cue-variation.txt   # 42,430 行
cue4parse -i <game> -k <key> -g GAME_UE4_27 -p '*Thumbnail/Player/*' -l > .tmp\idx\cue-thumb.txt      # 69,219 行
python -B work\ef27-card-tool\build_index.py      # 写 work\ef27-card-tool\native-layers.json
```

结果：**38,191 → 39,379 张卡**（+1,188，来自更新包 pc92xx）；`native-layers.json` 2,762,590 → 2,860,247 B，
旧版备份 `cardrender\native-layers.json.bak-20261129`。存档 136 张里**索引缺卡 84 → 0**（80 张自制卡也进了索引），
van Dijk / Sara 的 `_`、`_l` 槽位从「不可换：不在容器索引里」恢复成**可换**。
👉 游戏更新后要和 `anim-map.csv` 一样重列 + 重建。

**② 下拉收窄（`anim_preview.layers_for`）**：改成**并集**——背景层 + 流光层 + 期次/设计级映射 + 索引层名（翻译成影片名）
+ 设计级/本期次兜底，然后去掉 `_m06` / `_m02`（184×120 / 180×120 横版层，当 240×340 播会拉伸）与
「被本期次映射取代的设计默认」（映射目标本身就是默认时保留）。

按卡种抽查（每类一张）：

| 卡种 | bg | 下拉 |
|---|---|---|
| POTD Bellingham | `0303_320_f02_v` | `0303_320_f02_v, 0303_f10_v, 0303_b08_v` |
| POTW Rice | `0300_0_f05_v` | `0300_0_f05_v, 0300_f10_v, 0300_b08_v` |
| POTM Hermes | `0301_0_f05_v` | `0301_0_f05_v, 0301_f10_v, 0301_b08_v, 0301_0_b08_v, 0301_0_f10_v` |
| POTS Lautaro | `None` | `0300_f10_v` |
| Featured Alves | `0400_0_f05_v` | `0400_0_f05_v, 0400_43_f10_v, 0400_43_b08_v` |
| Epic Hazard | `0500_316_f02_v` | `0500_316_f02_v, 0300_f10_v, 0300_b08_v, 0500_0_*` |
| BigTime Messi 291 | `0501_291_f02_v` | `0501_291_f02_v, 0501_f10_v, 0501_b08_v, 0501_0_f05_v` |
| Highlight Rice | `0600_0_f10_v` | `0600_0_f10_v, 0300_f10_v, 0300_b08_v, 0600_0_b08_v` |
| ShowTime van Dijk | **`0601_493_f02_v`** | `0601_493_f02_v, 0300_f10_v, 0300_b08_v, 0601_0_f05_v` |
| Legendary Messi | `0100_0_f05_v` | `0100_0_f05_v, 0100_0_f10_v, 0100_0_f02_v, 0100_0_b08_v, …` |
| Standard Rice | `0000_f02_v` | `0000_f02_v, 0000_f10_v, 0000_b03_v, 0000_b08_v` |

**③ 全卡种审计（136 张官方卡，判据=容器里有没有本卡期次的 f02/f05 影片却没用）**

| 卡种 | 张数 | f02 有期次映射 | 备注 |
|---|---|---|---|
| ShowTime | 3 | 3 | 修复后 |
| Legendary | 2 | 2 | |
| Trending-POTD | 2 | 2 | |
| Epic | 3 | 2 | 0500 有期次映射 |
| Epic-BigTime | 23 | 2 | 0501 只有部分期次有映射 |
| POTW / POTM / POTS / Featured / Highlight / Standard | 3/2/2/2/7/7 | 0 | 这些设计**本来就没有期次 f02**（游戏也只播设计级），不算问题 |

**结论**：有期次映射的设计（0303/0500/0501/0600/0601）里，除已修的 0601 新期次外，**没有再发现「本卡期次影片存在却没用」的卡**
（唯一命中的 Messi 期 256 是背景取了他自己的 f05，`f05 > f02` 的优先级正常）。
表的完整性也核过：全库 25 个 cpk 里只有 `dt200` 和 `dt870` 含 `filenameConvTable`，两份 dt870 的 SHA256 相同 → 合并表就是全表。

**④ 唯一剩下的可疑项（未改，待拍板）**：**8 张卡的背景层是 f10** —— 7 张 Highlight 的 `0600_0_f10_v` + 1 张 BigTime 的
`0501_f10_v`（后者是 `anim-overrides.json` 人工指定）。Highlight 的 0600 在容器里没有 f02/f05，兜底链把 f10 当背景 →
人物后面播一层流光、再叠一层流光。改法是把 `BG_PREFER` 里的 f10/b08 去掉（Highlight 就只剩流光、没有背景动画）。

## 8.19 2026-11-29 v0.8.6：动效语义定案（f02 主体 / f05 辅助 / f10 流光）→ 换片只换 f02

**用户定案**：`f02` 是**主体动效**、`f05` 是**辅助动效**、`f10` 是**卡面流光**。
以后**替换 USM 只给改 f02**，并在界面上标注出来。

**改动**

| 落点 | 改动 |
|---|---|
| `anim_preview.BG_PREFER` | `('f05','f02','f10','b08')` → **`('f02','f05')`**：预览默认看主体 f02，f05 次之；**f10/b08 不再当背景**（它们只走 overlay） |
| `anim_preview.PREFER`（没背景时的兜底选层） | 顺序改成 主体 → 辅助 → 流光（`f02, f05, f10, b08, f04`） |
| `movielib.build_pak()` | **强制 `DEFAULT_SLOT='f02'`**：target 写 `0500/316_f05` 也落成 f02；`resolve()` 保持通用（info/extract 仍可看任意槽） |
| `redraw_movie` | 标题「动效影片（**只换 f02 主体动效** · 整期共享）」；状态行追加「只换 f02 主体动效，f05 辅助 / f10 流光不动」；确认框写明「替换层：<层名>（f02）」；影片库默认槽位 `f05 → **f02**`，并注明「库里的片子只当素材」 |
| `cli.py` | 文档写清「换 USM 只改 f02，写 `_f05` 也会落成 f02」 |

**回归**

- `build_pak('0601/555')` / `('0601/555_f05')` / `(106801609617192)` 三种写法都 → `layer=0601_493_f02`，出包 `CF000555_P.pak`（自检通过）；
- `movielib` 新增 **`affected_by_layer()`**：影响张数改成按**换算后的层名**统计（`0601_493_f02` 被 524/555/543… 共用，
  只看本期次会少算：van Dijk 原来显示 1 张，实际 2 张）；
- 预览默认层变化 **39/136**：33 张 Epic（`0500_0_f05_v → 0500_0_f02_v`，主体优先）、6 张 Highlight（`0600_0_f10_v → None`，f10 不再当背景）；
- 背景层是 f10/b08 的卡从 **8 → 1**（剩下那张是 `anim-overrides.json` 人工指定的 `0501_f10_v`，保留）；
- GUI 冒烟 `VERSION 0.8.6` / 136 张。

**注意**：这次是**预览默认层**变了（不是静态卡面）；玩家仍可在下拉里手动切 f05 等。
