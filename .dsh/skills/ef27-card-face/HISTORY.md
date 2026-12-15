# 卡面工具实测与版本记录

> 版本与验收的历史记录。当前操作规则以 [SKILL.md](SKILL.md) 为准。

## 0. 2026-12-11 · 卡面重绘项目重构（去垫片 + 清死文件）

用户报「项目未同步」，检查后确认根层有合并/改版残留，按用户选的 B 方案（根层去垫片，冻结的 tools 不动）处理：

- **删垫片**：`work\ef27-card-redraw\` 根层 `preview.py` / `layers.py` / `render.py` / `face.py` / `usm.py` / `anim_preview.py` 删除；
  11 个模块共 45 处 `import xxx [as yyy]` 改为 `from cardrender import xxx [as yyy]`；函数内的延迟 import 一起改（如 `redraw_slots` 的 `import face`、`update_paks` 的 `import layers`）。
- **补路径**：`redraw_common` / `build` / `anim_player` / `update_paks` 各加一段 `CARD_RENDER = ROOT/'work'/'ef27-base'/'card-render'` 的 sys.path 插入，
  条件是 `not (HERE/'cardrender').is_dir()`——发行包（app\ 里就摊着 cardrender）不会被开发目录的旧副本顶掉。
- **删死文件**：`ui_layout1.py` / `ui_layout---.py` / `ui_layout_disabled.py`（11-30 改版的三份整文件副本，全项目零引用）、
  `anim.py`（2026-11-27「改 FileManaMovie 换动效」失败路线，零引用）。`build.py` 仍在用（`builder.*` 被 redraw_build/panels/shop 调用），保留。
- **打包**：`打包.py` 的 `TOOL_FILES` 去掉 6 个垫片、`SHIMS` 只剩 `cardface.py/compose_card.py`、`update_paks` 的 patch 锚点随 `import sys` 更新、
  docstring 版本 0.10.4→0.10.9。新增 `.tmp\check_pack_anchors.py`：不打包、只校验 patch 锚点与文件清单（改源码后必跑）。
- **验证**：`ast` 全过；13 个模块 import 冒烟过；`App` 构造冒烟过（137 张卡、cardrender 解析到 `ef27-base`）；打包锚点检查全过；
  **未重新打包**——`_dist\ef27-card-redraw-v0.10.9` 仍是旧结构（含垫片），要发新版得重跑 `打包.py`（发行打包需用户当场同意）。
- **备份**：`work\ef27-card-redraw\_data\legacy\refactor-backup-2026-12-11\`（54 个源文件，改前快照）。

### 第二轮（同日）：合并后只留一套 UI

用户指出「合并之后 UI 应该只有一个」，把各阶段留下的独立入口全删（共 17 个文件，同样有备份）：

- **旧换卡工具 swapper 链**：`打开换卡工具.cmd`、`tools\swapper.py`（37 KB GUI）、`toolpack.py`、`composition.py`、
  `settings.json`、`empty4.png`、`tools\{README,冻结说明,卡面素材规范}.md` —— 工坊卡换卡面已由 GUI「自制卡」5 层模型取代。
- **旧 CLI 出包**：`tools\make_card_face.py`、`batch_card_face.py` 及只给它们用的 `tools\{cardface,compose_card}.py` 垫片
  （`build.py` 的 `compose_card` 已改 `from cardrender import compose_card`）。
- **独立动效播放器**：`打开动态预览.cmd`、`anim_player.py`（11-28 的 PoC，主 GUI 已有动态预览）。
- **实验脚本**：`一键切换.cmd` / `一键切换.ps1`（指向 `work\ef27-lab\client-temp\portrait-swap` 的构建）。
- **保留** `tools\`：`build_index.py`（重建索引，GUI 报错时要求跑它）、`pc1000_portrait/special`、`restore_package`、
  `expand_test`、`set_image`、`quality_probe`、`还原.py`（官方卡原生容器路线，`ef27-official-card-route` 仍引用）。
- **连带的代码/打包改动**：`redraw_common` / `build.py` 去掉 `tools` 的 sys.path；`打包.py` 去掉 `empty4.png` 拷贝、
  `SHIMS` / `fix_shims` 与对应 patch 锚点，随包 tools 只剩 8 个 py。
- **验证**：22 个 py 语法全过；anchors 检查（`.tmp\check_pack_anchors.py`）全过；`App` 构造冒烟过（137 张卡）；
  项目与 skill 内已无悬空引用。仍未重新打包（`_dist\ef27-card-redraw-v0.10.9` 是旧结构）。

### 自制卡预览补齐（2026-12-11）

用户报「自制卡的预览渲染逻辑没有官方卡预览完整」。查下来是两个真问题，都在 `redraw_shop.py`：

1. **缺 `slot_map()`** —— `redraw_slots._slot_map()` 对自制卡调 `redraw_shop.slot_map(cid)`，但这个函数从来没写，
   异常被 `except` 吞掉后回落到 `layers.slots()`（自制卡不在 `native-layers.json` → `UnknownCard`）→ 返回 `{}`，
   于是「自制卡」范围里三行槽位全是**灰的「无索引」、选图/清除按钮全禁用**。补上后返回 f / `_l` / `_` 三行
   （512×512 / 512×736 / 180×180，`template` 与出包一致）。
2. **预览只到「底纹 + 人物」** —— 官方卡走 `preview.compose_layers` → `render.render()`（卡框 + OVR + 位置 + 队徽/国旗
   + 名字 + 星级 + 增能槽），自制卡原来只做 `_canvas_from()` 裸图合成。新增 `redraw_shop.decorate()` 调同一个
   `render.render(..., date=False)`（自制卡没有 f09），`compare()` 默认 `full=True` 两侧都套完整渲染，
   失败退回裸图；缓存键加 `full` 位。

验证：卡 `89059368112105`（Iniesta，code `0x50`/Epic、OVR 91、CMF、5 星、club 108）→ `frame_row=5_0_0`，
`slot_map` 三行 editable=True，GUI worker 0.1 s 出 pair(492×366)/small(180×180)，样张
`_data\shots\custom-preview-2026-12-11.png`；官方卡 `56162334672709` 的 `preview.compare` 回归正常。

#### 与加卡器的十件套组合逻辑对齐（同日）

用户要求「按之前自制卡十件套的组合逻辑全部对上」。之前的逻辑在 **加卡器**
`work\ef27-add-card\addcard.py`：`custom_card_layers()` + `render_custom_high_res()`（2026-11-29 用户方案）。
上一轮我自己写的 `_canvas_from` + `render.render` 绕开了它，所以对不上；现已改成同一条链：

- **判层（与加卡器同一算法）**：取 f → `_l` → `_` 中实际给的那张，算全透明像素占比，
  **>20% = 人物层**（抠图立绘），否则 = **整张卡面**。真实工坊卡实测：`_l` 512×736 不透明、`f` 512×512 不透明、
  `_`/`_b` 180×180 不透明、`_m` 180×180 带 37% 透明 → 竖版大卡是整卡面，不是人物叠底。
- **组合**：人物层 → `orig={'_l': img}`（设计底/渐变按卡种回落，人物按官方 94% 卡高摆 + 可拖）；
  整卡面 → `orig={'f01': img}`（铺满，卡框/OVR/位置/队徽/名字/星级/增能由 `render` 画）。
  两侧都走 `preview.compose_layers(..., full=True, date=False)`，与加卡器 `render_custom_high_res` 同参数
  （唯一差别是 `date=False`——自制卡没有 f09）。
- **补层（`derive`）**：缺的层一律从**原图**推（不再从补过的图二次推，避免重复留边）；
  整卡面用 **cover** 铺满 512×512 / 512×736 / 180×180，人物层用 **contain**。
  以前一律 contain，写出来的 `_l` 上下带透明条（实测 42% 透明），而真实工坊卡的 `_l` 是 0% 透明。
- **拖动生效**：`compare(..., layout=)` 透传 `compose_layers`，大图 dx/dy/scale 现在会改像素（实测有差）。
- **缓存**：键 = `(卡号, 尺寸, full, 图签名, layout)`，拖动/换图都会重算。

验证：face 模式（工坊原画）三件套 `f`/`_l`/`_` 全 0.000 透明；person 模式（512×736 抠图，42% 透明）
`_l` 保持 42%、`f` contain 到 512×512；10 个资源路径齐全；GUI worker 0.2 s 出图；样张
`_data\shots\custom-10pieces-2026-12-11.png`（原版 / 换图 × face、person 两组）。

**仍未定**：`_b`/`_m` 目前都直接复制 `_`（真实工坊卡的 `_m` 带 37% 透明，语义可能是横版遮罩），
以及 `f` 与 `_l` 同时给时只用优先级最高的那张（不做叠加）。

#### 横版：工坊是拿 `_` 非等比拉伸（2026-12-11 用户说明）

用户指出「工坊卡的设计是直接拿小图 `_` 拉伸填进横版，所以 `_` 会有纵向拉伸」。这跟官方横版不是一套：

- 官方：180×120 画布，`_` 只放在右侧 **112×112 方框**里，不变形（`preview.land_preview` / `LAND_BOX`）。
- 工坊：直接把 `_`（180×180 方图）**非等比拉满** 180×120 —— 人物会纵向压扁/拉长，这是游戏的真实观感。

已加 `redraw_shop.land_preview(images, card_id, size=None)`：默认 `preview.LAND` = **270×180**（游戏侧 180×120 的 1.5 倍，
和官方横版格同尺寸），`_` 直接 `resize` 拉满、不裁不保比例。GUI 横版格对自制卡**解禁**
（`redraw_drag._show_land` 原来对自制卡直接 return，`_land_image` 现在按卡种分流）。
`_m` 仍写 `_` 的方图副本（拉伸发生在显示侧，不是资产侧）。

用户补充「游戏里也有（框/文字），逻辑和官方卡一样，直接套用」→ 改为 `preview.land_preview(..., fill=True)`：
`_` 拉满之后，**m06 框 + OVR / 位置 / 队徽 / 国旗文字照官方逻辑继续叠**（自制卡命中 `_shared\0500_m06.png`；
实测与纯拉伸对照灰差合计 57 万，说明框和字都画上了）。样张 `_data\shots\custom-land-2026-12-11.png`
（左 = 套框套字，右 = 纯拉伸对照）。

#### 功能对齐官方卡（2026-12-11 用户报 5 条）

用户要求「官方卡和自制卡功能完全一样，渲染可以有出入；不知道怎么做就对齐官方卡」。按条修：

1. **拖动后自动复位**：拖动中走的是官方 `preview.compose_layers(fetch_orig)`，松手后走自制 `compare`，两条链
   结论不同；整卡面模式又没有人物层，`layout['_l']` 根本无处生效。现在拖动中（`redraw_drag._draw_big_now`）
   与松手后（`redraw_shop.compare`）都从 `orig_map()` 出发生成；整卡面模式用 `_face_layout()` 把
   `layout['_l']` 烘进卡面图（按 240 空间换算像素），预览与出包同源。
2. **拖主体时原版也动**：官方 `preview.compare` 的 before 从不过 layout，自制这边以前把 layout 也传给 before。
   已改成 before 不吃 layout（实测：改 layout 后原版像素差 0、新版 >0）。
3. **横版不能拖缩**：`preview.land_preview(fill=True)` 现在读 `layout['land']`（没有则 `['_']`），
   缩放 + dx/dy 后用 `_blend` 贴（超出裁掉），和官方横版同一套拖动语义。
4. **动态背景没实现**：`_poll` 里 `not is_custom` 的闸撤掉了；自制卡用 `orig_map/over_map` 造动效底座与
   人物遮罩。实测：选中自制卡后层名枚举出 `0500_0_f02_v`、解出 **75 帧**、`_tick` 正常起播。
   「动效影片（整期共享）」块对自制卡也解禁（`redraw_movie` 不再拦）。
5. **自查补的**：小图布局（`layout['_']`，含没换图时对工坊原画的实时拖动）改走官方 `face.small_canvas`；
   出包 `derive(images, layout)` 把 `_l`/`_`（人物）和 `f`/`_l`（整卡面）的拖缩**烘进像素**，
   `make_container(..., layout=)` 由 `_build_custom` 传入，保证「预览看到的位置 = 写进容器的位置」。

**仍未对齐的（渲染差异，非功能）**：日期角标不画（自制卡没有 f09 层）；`_b`/`_m` 仍是 `_` 的副本；
槽位「导出」按钮没在自制卡上复测。

#### 更正（同日，用户实测第二条反馈）

1. **拖动要拖「烘焙前」的原图**：原来 `_face_layout` 是「先 cover 到 512/512×736、再缩放」，
   等于把烘焙后的图又缩一次，观感不对。改为 `_layout_canvas(img, size, lay, fit)`：
   **先按 fit 适配到目标画布，再叠 zoom/dx/dy 取景**（dx/dy 按 240×340 空间换算），
   拖动时看到的就是「原图在窗口里挪」。拖动中（`redraw_drag._draw_big_now`）与松手后（`compare`）
   共用 `preview_after()`，不会再出现两套结果。
2. **大图/横版拉伸**：对照加卡器判定两处都不对，已改回官方口径：
   - 大图：整卡面优先用 **3:4 的 `_l`** 当 `f01`（之前用方形 `f`，铺 3:4 卡面会裁两边、看着像拉伸）；
   - 横版：撤掉 `fill=True` 的「拉满」方案，回到官方 `land_preview`（`m01`/`b02` 底 + 右侧 112×112 方框保比例 +
     `m06` 框 + OVR/位置/队徽）。之前那条「工坊是拿 `_` 拉伸填横版」的理解按实测作废（`_m` 资产仍是 `_` 的副本）。

验证：改布局后原版像素差 **0**、新版 **285 万**；出包 `f`/`_l` 随布局变化；横版 270×180 且随 `layout['land']` 变化；
GUI 冒烟（预览 pair 492×366、拖动帧、小图、横版）全通过。

#### v0.11（2026-12-11）：自制卡暂时灰显 + 三件待办

- 用户验收后决定：**版本号升 0.11**（`redraw_common.VERSION` 与 `打包.py VERSION` 同步；未重新打包，
  `_dist` 里最新仍是 v0.10.9 的旧包）。
- **自制卡范围按钮灰显**：`redraw_common.CUSTOM_SCOPE_ENABLED = False`，`ui_layout` 按它设 `state`，
  `_set_scope('自制卡')` 也会被挡（状态栏提示看 TODO.md）。代码路径全部保留，改回 `True` 即恢复。
- 三件待办落在项目根 **`work\ef27-card-redraw\TODO.md`**：
  ① 横版逻辑仍需完善（112×112 方框 vs `_` 拉满，要实机 A/B；`_m` 该写什么）；
  ② 红军（利物浦）/ 曼联系列卡面渲染不完全（先查 palette4 / promo-colors / 队徽，再考虑改渲染）；
  ③ 自制卡出包未实测（10 资源挂载 + 游戏内竖版/小图/横版一致性 + 回滚）。
- TODO.md 里同时写了清完后的验收清单（开关恢复、锚点检查、官方卡回归、版本号与 HISTORY 更新）。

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


---

## 归档：ef27-card-face 旧 SKILL.md（重构前全文）（2026-12-12 重构时从 SKILL.md 移入）

---
name: ef27-card-face
description: ef27offline 卡面资源与渲染：静态层、动效、布局、预览、出包和排错；含官方卡与自制/工坊卡（5 层 × 2 目录）两套模型，原 card-tool 已并入卡面重绘 tools。
whenToUse: 要给某张或一批卡换整张卡面、判断某卡能换哪几层、在工具里预览真实动态背景或**横版卡（官方 3:2）**、修卡面渲染（位置/字体/配色/队徽/国旗/日期角标/名字朝向/小图背景）、改卡面重绘 GUI v0.10.9（名单/加载态/性能/拖动缩放/复位/横版预览格/自制卡模式）、或排查"换了没生效/缺图卡/预览卡顿/容器名过长/原版栏被 mod 污染/换 _l 后留旧轮廓/精选缺层/横版人像框不对"时。
---

> 技能目录：[`../README.md`](../README.md)。遇到跨领域问题时按目录中的职责边界选择主文档。

# 卡面：层从哪来、动效、完全渲染

> 长操作与批量改动先按 `ef27-growth-modding` 的「审批纪律」。
> 本篇是**分层与命名、动态层、卡面渲染布局、工具链、卡面类验收记录**的唯一出处。
> 卡种判定/选图优先级/槽位分工/分族见 `ef27-card-types-render`；容器原地改与 `~mods` 原理见 `ef27-official-card-route`；只读导出见 `ef27-cue4parse-export`。

## 当前状态（2026-11-30，新会话先读这段）

- **2026-11-30：更新包里的卡换不了（已检测 + 标记 + 置灰）**——`~mods` 压不过
  `ProgramData\KONAMI\eFootball\ST\Download\pc9xxx`（**不在** `release-startup.txt` / `release-manifest.json`
  清单里，但网关启动校验会查 Download 目录内容，加包实测直接校验失败 → 资产层改不了）。
  实测三张同为 `0601`/ShowTime：`106772887089344`（基础包）替换**生效**，
  `106793288192357`（`pc9258`）、`106801609617192`（`pc9270`）**不生效**。
  判定模块 `work\ef27-card-redraw\update_paks.py`：只读 `.utoc` 明文头 chunk id，按槽位路径算包 id 比对，
  启动扫一次（+0.4 s）、按卡号缓存；GUI 里卡名加 `⚠`、顶部加「卡面在更新包 pcXXXX（出包不生效）」，
  **选图/清除/日期/出包全置灰**，`_pick`/`_do_build` 再各拦一道。存档 142 张命中 10 张
  （`pc9270` 7、`pc9267` 2、`pc9258` 1）。

- **2026-11-29：槽位加「导出原图」（`_` / `_l` / `f01`，两版都有）**：只读导出原生 PNG，
  不影响替换/布局/出包；存在判定两道——按 `native-layers.json` 的 `present` 置灰（索引缺卡或本来没这层），
  点击后再用 `fetch_orig()` 核对实际文件；默认落 `_data\exports\<卡号>_<small|portrait|base>.png`。
  实测尺寸：小图 180×180、`_l` 240×340、`f01` 240×340。

- **2026-11-29 拆版（已被 v0.10.x 取代，2026-11-30 复查）**：当时是两个目录并存，现在 `work\` 下只剩
  `work\ef27-card-redraw\` 一个 —— 当前 **v0.10.9**（版本看 `redraw_common.py` 的 `VERSION`，`打包.py` 同值），
  已打包 `_dist\ef27-card-redraw-v0.10.9\` + `efb27养成版v2.1--卡面重绘v0.10.9.zip`；「动效影片」块改由
  `ui-config.json` 的 `movie_block` / `hide_movie_toggle`（右上角勾选框 / Ctrl+M）控制，动效预览不受影响；
  `ef27-card-redraw-static-0.9.0\` **已不在**。以下是当时的拆分记录——
  完整版 `work\ef27-card-redraw\` 在 v0.8.6 时含换片：右栏「动效影片（整期共享）」块；
  `work\ef27-card-redraw-static-0.9.0\` = **静态版 v0.9.0-static**：**只允许替换静态资源**
  （`f01` / `_l` / `_` / `f09`），删掉 `redraw_movie.py`（影片块），`DYNAMIC=False` **只作用于换片**；
  **预览与渲染不打折**——动效播放（`f02`/`f05`/`f10`）、动效层枚举、横版/完全渲染都与完整版一致，
  `anim_player.py` + `打开动态预览.cmd` 也保留。两版共用 `_data`（静态目录里是目录联接）。
  **共用文件要手动同步**：除 `redraw_movie.py` 外两版各一份（`redraw_slots/build/preview/drag/cards/panels/ui`、`build.py`），
  主版本改了不会自动进静态版；两版还共用 `~mods\CardFace\` 出包落点与 `.tmp\redraw-cards.json` 卡表缓存，
  **别同时开两个 GUI 出包**（同名容器互相覆盖）。
- **卡面重绘 GUI v0.8.6（2026-11-29 晚）**：**动效语义定案**——`f02` 主体 / `f05` 辅助 / `f10` 流光；
  换 USM **只换 f02 并在界面标注**（`build_pak` 强制 f02），预览默认也改成先 f02、f10 不再当背景。见 **[§8.19](HISTORY.md)**。
- **卡面重绘 GUI v0.8.5（2026-11-29 晚）**：**重建 `native-layers.json`**（38,191 → **39,379** 张卡，存档 136 张缺卡 84 → **0**，
  van Dijk/Sara 的槽位不再误报「不可换」）+ **下拉收窄**（去掉 `_m06`/`_m02` 横版层与被本期次映射取代的设计默认）
  + 全卡种审计（没有别的卡种中「换算表缺期次」这一枪）。见 **[§8.18](HISTORY.md)**。
- **卡面重绘 GUI v0.8.4（2026-11-29 晚）**：**换算表补更新包**——`anim-map.csv` 原来只 dump 了基础包 `dt200`，
  漏掉更新包 `dt870` 里的 38 行（37 行 `0601_<期次>_f02 → 0601_493_f02`），新期次的 ShowTime 卡（如 van Dijk 555）
  会回落成 period 0 的舞台；现在 **9,862 → 9,900 行**，van Dijk/Sara 都变成游戏里那只 `0601_493_f02_v`。见 **[§8.17](HISTORY.md)**。
- **卡面重绘 GUI v0.8.3（2026-11-29 晚）**：修**动效层名解析**——索引里的 ManaTexture 名（`0601_f10_v` /
  `0601_b08_v` / `0600_b08_v`）以前直接进下拉，选中就读不出（`SystemExit` 还会把预览线程打死）；
  现在按 `filenameConvTable` 的**设计级**键换成真影片名（`→ 0300_f10_v / 0300_b08_v`），非索引卡的兜底也不再列同设计他期。
  **原卡预览零变化**（136 张存档卡 + 90 组合成样本的 bg / ov / 像素全一致）。见 **[§8.16](HISTORY.md)**。
- **卡面重绘 GUI v0.8.2（2026-11-29 晚）**：修**存档读取**（存档缺失不再静默读旧拷贝、WAL 里未 checkpoint 的行读得到、
  同 id 多行取最小 serial、`card_row` 每卡不再重拷 40 MB 且读失败写日志）——见 **[§8.15](HISTORY.md)**。
  v0.8.1 起的右栏「**动效影片（整期共享）**」块 + **选片即进新版预览** ——
  选 USM… / 出包并安装 / 导出原片… / 已装包 / 还原动效包；状态行显示 期次 · 影片名（含别名）· 所在包 · 影响 N 张。
  逻辑抽到 work\\ef27-movie-pack\\movielib.py（与 cli.py 共用），GUI 只管界面/确认/弹窗。
  **单卡换不了**（详见 [卡面历史记录](HISTORY.md)）。

- **影片（动态背景）换片已打通（2026-11-29 晚，游戏内验收）**：`~mods` 里放**合法**的影片 pak 即可覆盖
  `game\pak\pc7000` 里的同名 `*.usm`，**不用改 955 MB 的基础包、游戏更新也冲不掉**。两处格式坑
  （FDI 目录名要 `/` 结尾 + 完整父链；索引区尾 = 密文 + **16 个明文 0** + 标志字节）与可复用命令见 **[§8.14](HISTORY.md)**。
  [§8.13](HISTORY.md) 里「ManaTexture 全黑」「覆盖不掉基础包」两条**作废**（当时出的包都不合法）。
- **卡面重绘 GUI 现为 v0.10.9**（版本在 `redraw_common.py` 的 `VERSION`，标题栏同值，窗口 **1460×780**；
  下面 v0.3~v0.7.2 是演进记录，当前版本状态见本节开头的 2026-11-30 两条）：
  - v0.3：小图+大图拖动缩放（布局按卡记、有「复位布局」）、日期角标写进 f09 成品、
    导出原版时真正隐藏 `~mods`（递归 + 正则，见 §7）、换 `_l` 后新旧遮罩分离（[§8.3](HISTORY.md)）；
  - v0.4：小图背景默认 `b02`（原生，缺 b02 依次退 m01 → f01）；横版预览首次加入（弹窗版，已废）。
  - **v0.5**：横版预览整套重做——常显右栏、**1.5× 素材级渲染（270×180，GUI 仍标注原生 180×120、保存缩回）**、
    `m01` 背景 + 112×112 人像方框 + `m06` + 原生增能底板 `MiniCard_Void_Base_Plate_Booster` +
    `T_MiniCardFrame*`（绿键开口）/`MiniCard_Void_Frame`（无增能）、OVR/位置以队徽中轴 x=33 居中（OVR 字号 0.8×）、
    横版人像独立 `layout['land']` + 「联动小图」开关（默认开），细节见 **§3.12**。
  - **v0.5.1**：横版拖动卡顿修复——`_draw_land` 不再清 `_land_drag`（以前每按一次只动一帧）、
    `_refresh_land` 允许小 delay 取消提前、新增 `face.source_image()` 源图解码缓存（预缩 480），
    `_blend` 兜底 RGB。实测原版 `_` 8.5→5.9 ms/帧、2048² 替换图 102→10.2 ms/帧，见 **[§8.7](HISTORY.md)**。
  - **v0.5.2**：联动拖动改成**双向对称**——`_small_motion()` 以前把坐标抄给横版却不叫它重画（`mirror =`
    返回值没接），所以「从横版拖」两边同时动、「从小图拖」横版要等松手；现在两边都 16 ms 刷新。
  - **v0.5.3**：确认 **`layout['land']` 永远不进包**（`items_for` 按槽位名取 layout，`land` 不是槽位；
    实测容器里的 `_` 与 `layout['_']` 版本逐字节一致、只改 `land` 出包不变），并新增
    `_layout_conflict_note()`：两边不一致时出包结果里多一行提示（容差 0.01）。
  - **v0.5.4**：**联动开关默认开 + 按钮隐藏**（用户定：横版坐标不进包，联动关掉只会让预览和成品不一致）。
    `land_link` 变量恒 True，`ttk.Checkbutton` 只是不 `pack`（`winfo_ismapped()==False`），要恢复加一行 `.pack()`。
  - **v0.6.0**：**大图 `_l` 不用先替换也能拖**（`_big_ready()` 只要求这张卡有原版 `_l`）、
    原版 `_l` 也吃 `layout['_l']`（`compose_layers` 两条人物分支合一，默认 layout 与旧公式**逐像素一致**）、
    **只拖原图就能出包**（`_do_build` 在 `_l` 未换但坐标动过时用原版 `_l` 按 layout 重排写进容器）。
  - **v0.6.1**：**小图 `_` 同样「只拖原图就出包」，且只写人物**——`_` 未换但
    `_layout_touched('_')` 时用原版 `_` 重排、`small_fill=None`（不烘 b02/深灰/自选背景，
    游戏自己叠 b02）；选了非原生背景会在出包首行提示「没进包」。
    细节与实测见 **[§8.8](HISTORY.md)**；1.02 倍/上移 2.5% 的观感需游戏内复核一次。
  - **v0.6.2**：**预览/渲染选项全部隐藏**——小图背景下拉、半张羽化、日期角标输入、
    横版显示倍率、动态背景整套（层/模式/流光）、关静态底，六个 `*_row` 都只建不 `pack`
    （`winfo_ismapped()==False`），变量/回调照旧可读；恢复 = 把对应 `.pack()` 加回来。见 **[§8.8](HISTORY.md)**。
  - **v0.6.3**：**日期角标放回来**（`date_row` + 提示行重新 `pack`），日/年输入框挂
    `validate='key'` **只吃 0~2 位数字**（`_only_two_digits`），`_date_value()` 再兜一次；年 1 位补 0、
    日不补零；非法输入保留上一个合法日期并在状态栏提示。见 **[§8.8](HISTORY.md)**。
  - **v0.6.4**：**索引缺卡 / 没有 f09 时禁用日期角标**——新增 `_slot_map()`（吞 `UnknownCard`，
    本档 135 张里 84 张索引缺卡，以前选中会抛）与 `_refresh_date_controls()`（禁用三个控件 + 提示 + 清空）；
    索引缺卡的槽位行显示「不可换：不在容器索引里」，出包给说明。见 **[§8.8](HISTORY.md)**。
  - **v0.7.0**：选卡区加**搜索 / 卡种 / 位置**（从加卡器搬过来）——卡表 `load_cards` 新增
    `type`/`tlabel`/`position`（`CACHE_VER 3→4`），搜索空格分词全部命中、卡种短名与加卡器同一套、
    位置按 POSITIONS 顺序；纯视图过滤 + 「重置筛选」。见 **[§8.9](HISTORY.md)**。
  - **v0.7.1**：**按职责拆文件**（行为零变化）——`redraw_ui.py` 变成 103 行入口薄壳，
    `App` 由 5 个 mixin 组成（panels / slots / drag / preview / build），另加 `redraw_common.py`（常量）与
    `redraw_cards.py`（卡表）。**改代码先看文件地图**，别再往入口里堆。见 **[§8.10](HISTORY.md)**。
  - **v0.7.2**：**出包直接写 `~mods\CardFace`**，只有写失败（游戏占用/无权限）才
    落 `cards\<卡号>\` 并弹窗提示手动放置；`_clean_partial()` 清半成品；`_install()` 已删。见 **[§8.11](HISTORY.md)**。
- **两条 2026-11-29 更正（重要）**：`m01`（180×120）是**横版卡（3:2）的背景**，不是小图背景；
  列表小图（180×180）的原生背景是 **`b02`（240×340，内容固定右上 `(89,11)-(229,152)`）**——见 **§3.6.1**。
  **横版比例以官方 180×120 的 3:2 为准**；旧的 466×342（1.36:1，量列表 tile 得来）作废。
- **T19 已做**：小图背景「b02 底纹（原生）」（`preview.small_bg_b02()`，GUI 下拉 + `--small-bg b02`），**v0.4 起是默认值**。
- **T20 未做**：精选 `0400` 的 `b01/b02/b07/b08/f10` 静态层还没进渲染（现在只叠 f01+f04）——层表在 §1.3，待办在 §3.11。
- **T21 部分做**：横版已叠 `m01 + _ + m06 + 增能底板 + MiniCardFrame`，OVR/位置/队徽按参考图实测定位；
  仍缺**名字/星级**、`m02` 全不透明那 3 条是否当底板；`m03` 全库不存在——见 §3.12。
- 参考素材与实测数字：**[§8.4](HISTORY.md)**（b02/m01/精选层 全套量测）。

## 0. 一分钟决策

1. 卡面不是一张图，是 **人物层 + 每卡设计层 + 动态层** 的叠加；不同卡种拿到的层不一样；
2. 有每卡设计层的只有 `0300`/`0301`/`0501` 三个设计码（约 1,933 张卡），**只有这些卡能整卡面自制**；
3. 动态层既能**关掉**（4×4 透明），也能在工具里**真实播放**：背景 `f02`/`f05`（人物后面）+ 流光 `f10`（整卡）。

| 你要做的 | 看 |
|---|---|
| 这张卡能换哪几层 / 为什么不能换 | §1、§2 |
| 底图（静态背景）从哪张资源来 | §1.2 |
| 预览动态背景 / USM 怎么解 | §3 |
| 卡面元素坐标、名字朝向、卡框配色、字体、队徽 | §4 |
| 工坊卡怎么做 | §5 |
| 用哪个脚本 / 怎么出包 | §6、§7 |
| 换了没生效、容器名、装包顺序 | §8 |
| 已经验过什么、失败过什么 | §9 |

## 1. 层的来源与命名

### 1.1 层词表（2026-11-26 全量统计，`game\pak` 容器目录索引）

| 层类 | 路径模式 | 数量 | 说明 |
|---|---|---|---|
| 人物小图（顶） | `Thumbnail/Player/<卡>_` | 24,998 | 每卡必有，180×180；**普卡只有这一层**（不在 `Variation2022/` 下） |
| 人物小图（Var） | `Variation2022/<卡>_` | 13,193 | 180×180 |
| 人物大图 | `Variation2022/<卡>_l` | 11,334 | 240×340，**透明底、整卡画布**（不是整张卡面） |
| 每卡底纹 | `<设计>_f01_<卡>_` | 1,933 | 240×340 BGRA8；`0300/0301` 上是**整卡面**（人物已烘入）；**`0501` 常是纯黑占位层** |
| 每卡横版背景 | `<设计>_m01_<卡>_` | 1,878 | PF_BC7，180×120，100% 不透明；**横版卡（官方 3:2）的头像背景**（`0501_m01_…` 是橙色齿轮机械）。**不是小图背景**（2026-11-29 参考素材核对更正，见 §3.6.1） |
| 每卡角标 | `<设计>_f09_<卡>_` | 77 | 240×340 BGRA8（日期/活动） |
| 设计级花纹 | `<设计>_<agent>_f04` | — | 240×340 静态花纹（预设表里有，可与底图叠加） |
| 设计级小图背景 | `<设计>_<agent>_b02` | 71+ | 240×340；**原生「列表小图」背景**。内容固定落在右上 `(89,11)-(229,152)`、约 24% 不透明；`0501_0`/`0501_278`/`0400_0`/`0400_1`/`0400_43` 的 bbox **完全一致**。有 `_lim`/`_max` 变体，甚至有 `b02_v` 动效版 |
| 设计级暗底 | `<设计>_<agent>_b01` | — | 240×340、100% 不透明、均亮 11~13（比 f01 还暗）；和 `b02` 成组出现（小图/整卡底板） |
| 设计级线稿 | `<设计>_<agent>_b07` / `b07_max` / `b08` | — | 240×340、7~8% 不透明，外框细线/描边层（和普卡 `0600_0_b07/b08` 同一类） |
| 设计级静态 f02/f10 | `<设计>_<agent>_f02` / `_f10` | — | 240×340；f02 ~86%、f10 ~6%。**这两个槽也有静态图**，不只是 `_v.usm` 动效（0400 实测） |
| 每卡 f06 | `<设计>_f06_<卡>_` | — | 240×340、~15%，bbox `(48,5)-(196,259)` 的细长竖条（装饰/签名位）；预设表把它和 portrait 一起排除 |
| 横版 m02/m03 | `<设计>_m02` / `<设计>_m03_<卡>_` | — | 180×120；m02 常是 0% 空图，m03 是每卡横版装饰 |
| 设计动态层 | `<设计>[_变体]_<层>_{v,lim}` | 158 | f05 40 / f02 27 / f04 14 / b02 14 / f10 11 / m02 11 / b08 11 / m06 6 / f03 1 |

> **2026-11-29 参考素材核对**（`.tmp\cueprobe\ex-bundle\...\Variation2022\`，cue4parse 导出 + PIL 量取）：
> `b02` 240×340 / 24.2% 不透明 / bbox `(89,11)-(229,152)`（全不透明像素只占 5.1%，是半透明设计画）；
> `m01` 180×120 / 100% 不透明；`b01` 240×340 / 100% 不透明 / 均亮 11~13；`b07`、`b08` 240×340 / 7~8%；
> `f04` 32.5%（`f04_max` 100% 铺满但只有 27% 全不透明）；`f10` 240×340 / 6.2%；`f06` 240×340 / 15% / bbox `(48,5)-(196,259)`；
> `m02` 180×120 / 0%（空图）、`m03` 180×120 / 31%。
> **同一个 `b02` 的 bbox 在所有设计/期次里完全一致**（`0501_0` = `0501_278` = `0400_0` = `0400_1` = `0400_43`）→ 小图背景的版式是固定的，不是每期随机。

### 1.2 底图三级回落（“这张卡拿哪张静态底”）

| 级 | 资源形式 | 实例 |
|---|---|---|
| ① 每卡 | `<设计>_<槽>_<卡号>_` | Messi `0501_m01_89129429769559_`（齿轮，180×120） |
| ② **每 agent** | `<设计>_<agent>_<槽>`（**不带卡号后缀**，最容易漏） | Kepa `0600/1266` 的 `0600_1266_f01` = **Arsenal 红色泡泡底**，`0600_1266_m01` 是同图 180×120 版 |
| ③ 设计默认 | `<设计>_0_<槽>_<例子卡号>_` | `0600_0_f01_…` = 球场看台（普卡固定底）；`0600_0_m01_…` = 红绿斜纹 |

- **大卡面底的真实来源（2026-11-28 定稿）**：
  1. **每卡 `f01`** —— 有且不是纯黑占位（`_is_dark`，meanL<12）就用它；
     **纯黑 f01（1 KB，meanL=0）必须跳过**：直接铺会让整张卡变黑、开动效时看着像「静态背景没了」
     （2026-11-28 两张 BT 梅西 `89129429769559`/`89129698205015` 就是这个坑，f01 meanL=0）；
  2. 没有可用 f01 → **agent 级 `f04`**（`<设计>_<agent>_f04`，如 257/258 期 = 各自设计、40 期 = 齿轮）；
  3. 再 → **设计级 `f04`**（`0500_0_f04`），但**只有 `design-fallback.json` 里允许的设计码才借**：
     文件 `work\ef27-base\card-render\cardrender\design-fallback.json`（**与渲染器同目录**，v1.5 起），默认 `{"0500": true, "0501": false}`——
     BigTime 不借 `0501_0_f04`（那是 agent 0 那一期的图，290 这类期次借了就是别人的设计，静态留深色）；
  4. 再 → **本期 agent 级底图** `f01` → `m01`（`<设计>_<agent>_f01/m01`）——**本期自己的，不受开关约束**
     （2026-11-28 修：以前这一整段被 `_allow_design_fallback()` 挡住，只列了 0500 → POTM/POTS/Featured/Highlight
     只要没有每卡 f01 就退成纯深色；实测 336+ 张缓存卡里 134 张深色，拆开 gate 后剩 108）。
     注：`m01` 本来是**横版头像背景**，拿它当大卡面兜底底图只是"能用"的近似，不是原生（见 §3.6.1）；
  5. 最后 → **借设计级** `<设计>_0_f01/m01` + 叠设计花纹 `_apply_overlay()`，受同一个 `design-fallback.json` 开关；
     都不成立才留深色（290 那类）。
  - **m01 不参与大卡面**（只是列表/横版图）；**动态层不参与静态底**，只在「动态背景」开关里播放。
  - 实现：`compose_layers` 顺序即上面 5 条；`_is_dark()` 判黑占位、`epic_agent_f04()` / `epic_design_bg()` 供 2/3 步、
    `_shared_bg()`（本期 agent f01/m01，**不看 gate**）/ `_design_bg()`（借设计级 + `_apply_overlay()`）、
    `_is_stub_texture()` 判透明桩图（291 的 f04 是 3 KB 全透明）。
    资产查找走 `preview._batch_scan(prefix)`：一次 `-p "*Variation2022/<设计>_<agent>_*"` 拿全 f01/f04/m01，
    同期只扫一次（`.scanned` 标记），冷首次从 ~11 s 降到 ~8 s（2026-11-28，未打包，下版 v1.7 进包）。
  - `anim_bg_still()`（动效解帧当静态底）**已不参与合成**，保留备用。
- **m01 不参与大卡面**（2026-11-28 用户更正）：`m01`（180×120）只是**列表/横版图**。
  ~~「每卡 m01 是半张、旋转 180° 拼成整张」~~ 是我弄错的，**作废**；`_mirror_bg()` / `m01_orientation()` /
  `m01-orientation.json` 已不再被 `compose_layers` 调用（仅保留历史代码）。m01 现在只在 `design_layer()` 里给小图垫底。
- 实现：`preview.agent_asset()` / `shared_asset()` 现导现缓存到 `orig-cache\_shared\`。
- **设计层 `f04` 叠加**：`preview.overlay_asset()` / `_apply_overlay()`——底图走「agent/设计级」而非每卡 `f01` 时，
  会在底图上再叠一层设计花纹（精选的绿色折角块就是它）。每卡 `f01`（整卡面）那条路**不叠**，避免重复。
- **按卡种手填「开动效时关静态背景」**：`work\ef27-base\card-render\cardrender\skip-static-bg.json`（**和渲染器同目录**，
  `preview.SKIP_STATIC_FILE = HERE/'skip-static-bg.json'`）——`types` 里每个卡种写 `true`（关静态底、动效铺满）/
  `false`（保留静态底）。**改完保存即生效**（`preview.skip_static_for()` 按文件 mtime 重载）。
  **`default` 别当总开关**：内置表已含 11 个卡种，没写进 `types` 的卡种沿用内置值，`default` 只对未知卡种生效（2026-11-28 实测）。
  旧位置 `work\ef27-card-redraw\skip-static-bg.json` 自 v1.5 起**不再被读**；2026-11-28 已把两份 json
  （另一份 `design-fallback.json`）放进 `cardrender\`，打包时随整个目录进 `app\cardrender\`。
  暂定值：POTD / Epic / ShowTime = true，其余含 Legendary / Epic-BigTime = false。
  两个工具共用这一份：换卡面工具用它当每卡种默认（勾选框仍可临时覆盖当前卡），加卡器直接 `skip_static_bg_for(type)`。
- `SKIP_STATIC_BG` 的例外：**Legendary 默认保留静态底**（2026-11-28 用户要求），现在写在上面那份 json 里。
- **POTD（`0303`）这类卡没有 240×340 原生底纹**：每卡 `f01`/`f09` 不存在、agent 级 `f01`/`f04` 是**纯黑占位**（1~2 KB、亮度 0），
  `_l` 只是人物抠图（82% 透明）。（注：原先记「唯一真纹理是 agent 级 m01」这条**已随 m01 定位更正而存疑**，
  POTD 的底要用同一套「每卡 f01 → agent f04 → 设计 f04」规则复核，别直接搬 m01。）
  两种用法：cover 铺满（旧默认，等于放大裁切）或**只铺上半张 + 下缘羽化**——GUI 勾「底纹只铺上半张（羽化）」，
  实现 `face.bg_canvas(..., half=True, feather=36)` + `preview.HALF_BG`（**2026-11-28 起 `HALF_BG` 默认 True**，
  GUI 勾选框按该常量初始化，用户要求「以后半张图默认开」）。
  另一个开关 `preview.SKIP_STATIC_BG`：GUI 勾「开动态图时关掉静态背景」（默认勾上），
  只在「动态背景开着」时生效——`compose_layers` 整段跳过底图，留深色非透明画布给 anim 帧铺。
  动态预览的层序（2026-11-28 修）：底座用 `compose_layers(text=False, full=False)`（只有底纹+人物），
  动效帧 `composite_behind()` 叠上去，再用 `render.render()` 把卡框/OVR/名字/星级**重画到最上层**——
  这才是游戏里的顺序（框在动效之上）。成本 `composite_behind` 1.2 ms + `render` 9.8 ms ≈ 11 ms/帧，15 fps 够用。
  人物遮罩必须用 `preview.person_mask()`（和画人物同一变换：1.02 倍 + 上移 2.5%）；直接用 `_l` 原尺寸 alpha
  会让动效从人物边缘漏进来，头肩出现一圈"没贴身"的重影。
  **m01 不再参与大卡面**（2026-11-28 更正，见上）。另外 `native_dispatch.trending_new_asset_threshold = 340` 已用于
  **Trending 名字抬 -32 的判据**（agent≥340 或带增能，2026-11-29，见 §3.2）；「agent<340 = 旧资源层」这条本身仍未验证，可能解释部分设计动效/层缺失。

### 1.3 六种卡级组合（38,191 张）、按设计码

| # | 组合 | 张数 | 典型 |
|---|---|---|---|
| 1 | 只有 `_` | 25,003 | 普卡、少数 Highlight |
| 2 | `_` + `_l` | 11,255 | 其余卡种绝大多数 |
| 3 | `f01` + `m01` + `_` | 1,799 | POTW `0300` |
| 4 | `f01` + `f09` + `m01` + `_l` + `_` | 77 | BigTime/Epic `0501` |
| 5 | `f01` + `_` | 55 | POTM `0301` |
| 6 | `f01` + `m01` + `_l` + `_` | 2 | `0501` 无角标变体 |

| 设计码 | 卡数 | 组合 | 动态层 |
|---|---|---|---|
| 无设计层 | 11,260 | `_`+`_l`（11,255）/ 只有 `_`（5） | 按设计码另说 |
| `0300` | 1,798 | `f01`+`m01`+`_` | b08, f05, f10, m06 |
| `0501` | 79 | `f01`+`f09`+`m01`+`_l`+`_`（77）/ 少角标（2） | b02, b08, f02, f04, f05, f10, m06 |
| `0301` | 56 | `f01`+`_`（55）/ 带 m01（1） | b08, f05, f10, m06 |
| `0100` `0303` `0400` `0500` `0600` `0601` | — | **每卡**只有人物层（`_`/`_l`），但**渲染时会叠加期次级共享层**，不止 f01+f04（`0400` 见下） | 各有动态层（f02/f04/f05/f10/b02/b08/m02/m06） |

- 动态层按**设计码**或**设计码+agent** 共享，不是每卡一张；agent = `(卡号 >> 28) & 0xFFF`。

**精选（`0400` / Featured）的真实组合比这张表里的「标准」复杂得多**（2026-11-29 实测 `0400_0`/`0400_1`/`0400_43` + 存档里 2 张 Featured）：

- 每卡**只有** `_`（180×180）、`_l`（240×340）两层；其余全是**期次级共享**（`0400_<agent>_*`）。
- 一个 Featured 期次的共享层：`b01`（240×340 暗底，100% 不透明）+ `b02`（小图背景，24%）+ `b07`/`b07_max`、`b08`（线稿 7~8%）+ `f01_<代表卡号>_`（本期底图/球场，**文件名里的卡号是代表卡，不是当前这张**）+ `f04`（设计花纹，另有 `f04_max`）+ `f10`（静态流光底 6.2%）+ `m01_<代表卡号>_` / `m01_max`（横版 180×120）+ 可选 `m03`（180×120）/ `f06`（每卡 240×340 竖条）。
- 动效：`f05_v`/`f02_v`/`f10_v`（`0400_*_f05` 的静态图是**纯黑占位**，均亮 0，别拿它当底图）。
- **现在的渲染只吃 f01 + f04 两条**（`shared_asset`/`epic_agent_f04`），所以精选预览会缺 `b01/b02/b07/b08/f10` 这些层——要复刻原生得按上面顺序叠（见 §3.11 T20）。
- 配色分族（Epic+BigTime 同族、Legendary 独立、禁止按原生 class 分族）以 `ef27-card-types-render` §3 为唯一出处。

## 2. 动态层（USM）与预览播放

链路：`<设计>_<agent>_fNN_v.uasset`（**ManaTexture**，~2 KB）→ `/Game/Movies/PlayerCard/<同名>`（**FileManaMovie**，`FilePath` 明文 `PlayerCard/xxx.usm`）
→ 真片在 `pc7000_console_win.pak`（911 MB 传统 pak），magic `CRID`（Sofdec Prime）。

### 2.1 各层语义（逐层解码确认 + 2026-11-29 用户定案）

> **语义（用户 2026-11-29 定，别再改回去）**：**f02 = 主体动效**、**f05 = 辅助动效**、**f10 = 卡面流光**。
> 所以 ① 预览默认看 f02（`BG_PREFER = ('f02','f05')`，f10/b08 不再当背景）；
> ② **换 USM 只换 f02**，f05/f10 不动（`movielib.build_pak()` 强制 `DEFAULT_SLOT='f02'`，详见 [卡面历史记录](HISTORY.md)）。

| 槽 | 作用 | 合成 |
|---|---|---|
| **`f02`** | **主体动效**：线光/星芒、机芯等主背景动画（如 `0601_493_f02_v`、`0500_316_f02_v`、`0501_278_f02_v` 橙色机芯） | 背景，人物后面；**预览默认**、**换片只换它** |
| `f05` | **辅助动效**：`0500_0_f05_v` 绿"EPIC"字+楔形、`0601_0_f05_v` SHOWTIME 舞台、`0501_0_f05_v` 橙色火星 | 背景，人物后面（次选） |
| `f10` | **卡面流光**（预设表 `blend: screen`）；**不当背景**，只走 overlay | 叠加，整卡（人物也加） |
| `b08` | 描边光 | — |
| `m06` | 横版框（184×120） | — |

### 2.2 层解析顺序（哪张卡用哪条影片）

1. `work\ef27-card-redraw\anim-overrides.json` 人工指定（键 `卡号` 或 `"0601/448"`）；
2. **`filenameConvTable.csv`（权威，逐 agent）**——**两份** cpk 里的表，更新包那份**优先**：
   - 基础包 `game\cpk\dt200_console_all.cpk` → `common/etc/playercard/filenameConvTable.csv`（9,862 行）
   - **更新包 `game\ProgramData\KONAMI\eFootball\ST\Download\dt870_console_win.cpk`**（9,899 行；比基础包多 38 行，
     37 行是 `0601_<新期次>_f02 → 0601_493_f02`，含 `0601_555_f02`、`0601_524_f02`…，另有 `0500_318_f02 → 0500_316_f02`）。

   合并规则 = **基础包为底、更新包覆盖**（实测 0 处值冲突、基础包独有 1 行），写进 `cardrender\anim-map.csv`
   （现在 **9,900 行**）。ⓘ **游戏实际读的是更新包那份**：不合并就会出现「PC 端查不到新期次、回落设计默认」——
   2026-11-29 van Dijk `106801609617192`（0601/555）就是这样：旧表回落 `0601_0_f05_v`，游戏里播 `0601_493_f02_v`（详见 [卡面历史记录](HISTORY.md)）。
   两列 `before,after`：`<设计>_<agent>_<槽> → 实际共用资源名`，视频文件 = `<after>_v.usm`。
   例：`0601_448_f02 → 0601_355_f02`（孔德）、`0501_257_f05 → 0501_256_f05`（Messi）、`0500_296_f02 → 0500_281_f02`。
   导出 / 合并（一键，游戏根目录跑；`--dry-run` 只看差异）：
   ```
   & .\python\python.exe -B work\ef27-base\card-render\update_anim_map.py --dry-run
   & .\python\python.exe -B work\ef27-base\card-render\update_anim_map.py
   ```
   脚本内部就是 `cpk.py dump` 两份 + 合并（基础包先、`Download\dt*.cpk` 依次覆盖），改动前自动备份 `anim-map.csv.bak-<日期>`。
   **游戏每次更新后都要按这个再合一次**（Download 目录里 `dt*.cpk` 会换名字/加新表）。
3. `studio\resources\native-card-presets.json`（605 行，`design_code: "<设计> / <agent>"` 直接列 f01/f02/f04/f05/f10 文件名）；
4. 回落 `<设计>_<agent>_X_v` → `<设计>_0_X_v` → `<设计>_X_v`（`_0_` 是默认变体，实测 0500/0601/0501 都靠它兜底）。

- **表里还有「设计级」键**：`<设计>_<槽>`（只有 `b08` / `f10` / `b07` 三类），例如 `0601_f10 → 0300_f10`、
  `0601_b08 → 0300_b08`、`0600_b08 → 0300_b08`。索引 `native-layers.json["anim"]` 里列的是 **ManaTexture 层名**，
  必须靠这一档换算成真影片名才播得出来（2026-11-29 修，详见 [卡面历史记录](HISTORY.md)）；只有期次级键会漏掉 ShowTime/Highlight 的 f10、b08。
- 预设表只覆盖 **605/1530**（`physical_design_count: 1530`、`pixel_deduplicated: true`），所以第 2 步才是主力。
- 卡号位段：`style_bits [40,8]`、`agent_bits [28,12]`、`person_bits [0,28]`
  （`studio\resources\native-card-id-evidence.json`，用 1124 个文件名核对 0 例外）；设计码写法 = 高位字节两个 nibble 各写两位十进制（`0x51` → `0501`）。

### 2.3 USM 在本地解码成帧

- `@SFV` 块内是 **MPEG-1/2 基本流**；块布局 `id(4)+size(4)+24 字节子头+数据`，块数据从 `off+32` 开始。
- `work\ef27-card-redraw\usm.py`：去封装 → `ffmpeg -f mpegvideo` → PNG 帧序列。
  `0501_f10_v.usm` = 289 KB / 240×344 / 150 帧，解成 75 帧（15 fps）只要 **0.19 s**。
- 帧缓存 `anim-cache\<层>\`（15 fps、240×340；一层约 16 MB，可删）。

### 2.4 两段式合成（“背景在人物后面”）

- 背景层：静态卡 + 动效帧，**用 `_l` 的透明通道当遮罩**——只在人物轮廓之外加色，人物本体不被染色
  （`anim_preview.composite_behind()`）。整卡加色会把人物一起染；整卡替换会丢掉原设计。
- 流光层：`f10` 按预设 `blend: screen` 用**滤色**盖整卡。
- 性能：6~9 ms/帧（240×340），15 fps 播放余量很大。
- 工具：`anim_preview.py`（解析/解码/合成，CLI 可出对照图）、`anim_player.py`（独立播放窗，`打开动态预览.cmd`）、`anim.py`（借现成 USM 换动效，§8 失败记录）。

### 2.5 关掉动态层（已验证）

把 ManaTexture 资产换成 **4×4 全透明 Texture2D**（`design_f01` 模板 + 4×4 全 0 图，产物 ~1.2 KB），材质端接受类型替换 → 动态消失、自制 `f01` 露出。
代价：无动态；**共享层**，同设计/同 agent 的卡一起失效。测试用例：佩德里 `0501`（`0501_278_f02_v` + `0501_f10_v`）。

## 3. 完全渲染（预览/成图）

> **渲染定位准则（2026-11-29 用户定：以后涉及渲染一律按这个走）**
>
> 1. **先查官方数据，不靠估**：竖版卡面的坐标 / 尺寸 / 字号 / 朝向 / 可见性，一律取
>    `data\studio\pc-source\pc-card-widgets.json` 的 `metadata.widgets` + `metadata.states`
>    （从 `PlayerCardFrontInfo` 等 UMG 资产解析出的控件树，画布 240×339）。代码落点是
>    `cardface._CARD_WIDGETS` + `decorate_card()`：`box()` 按画布缩放、`_px()` 把 UMG `size` 换算成像素、
>    `pivot`/`Translation`/`align`/`angle` 照抄（见 §3.1、§3.2）。
> 2. **再用真实素材**：卡框蒙版 + 47 行配色表、星级、增能图标、队徽/国旗、字体全部从官方资产导，
>    坑位与尺寸跟着同一套表走；**不自己画仿制图元**（普卡头像外那圈彩色弧线已定不做）。
> 3. **控件表没覆盖的量出来**：手里有原生纹理就先量（日期角标 = 拿 191 张 `f09` 标定成 17px / 中心 (120,228)），
>    横版就直接用官方 180×120 的 3:2（见 §3.12）；作者工具/母版只能用作旁证；**不许凭印象填坐标**。
> 4. **验收给数值**：bbox / 中心 / 像素差 / 不透明率这类可复算的数字（§3.12、[§8.5](HISTORY.md) 就是模板），
>    不靠"看一眼图"下结论——读图本身还要用户单独批准（`ef27-growth-modding` 红线 6）。
> 5. 改动只落 `cardrender\` 里的唯一实现（旧路径是垫片），并同步本 skill 的「当前状态」+ 对应改动清单。

### 3.1 官方控件表（权威坐标，画布 240×339）

来源：`data\studio\pc-source\pc-card-widgets.json` 的 `metadata.widgets`。

| 控件 | x, y, w, h | size | font | align | angle |
|---|---|---|---|---|---|
| `Text_Overall` | 9, -8, 69, 67 | 35 | HeadlineBold | center | 0 |
| `Text_Position` | 9, 43, 69, 37 | 19 | Bold | center | 0 |
| `EmblemClub` | 18, 81, 50, 50 | — | — | — | 0 |
| `EmblemNationality` | 21, 83, 45, 45 | — | — | — | 0 |
| `Img_eFootballLogo` | 194, 293, 36, 36 | — | — | — | 0 |
| `ScaleBox_RarityStar` | 71, 311, 98, 18 | — | — | — | 0 |
| `BoosterSlot_1/2` | 93/122, 293, 24, 24 | — | — | — | 0 |
| `Text_PlayerName_0` | 10, 244, 220, 40 | 20 | Bold | center | 0 |
| `Text_PlayerName_1` | 10, 230, 220, 40 | 20 | Bold | center | 0 |
| `Text_PlayerName_2` | 10, 230, 220, 40 | 20 | Bold | center | 0 |
| **`Text_PlayerName_3`** | 18, 265, 210, 35 | 18 | Bold | left | **-10** |
| **`Text_PlayerName_4`** | 63, 137, 152, 35 | 18 | Bold | left | **90** |
| `Text_PlayerName_5` | 10, 230, 220, 40 | 20 | Bold | center | 0 |

### 3.2 名字朝向（按卡种）

**映射按官方 `native_dispatch.kind_states`**（2026-11-28 用游戏内截图更正：精选是竖排，之前归错成横排）：

| 朝向 | kind state | 卡种 |
|---|---|---|
| 横排 | 0 / 1 / 5 | 普卡(0) / Epic(1) / BigTime(5) / 传奇(1) |
| **竖排 90°** | 4 | Highlight / Highlight-ShowTime / **精选 Featured** |
| **斜排 -10°** | 3 | Trending 全家族（POTW/POTM/POTS/POTD） |

- **斜排方向 = 左下 → 右上**：PIL 用 `rotate(-angle)`（`angle=-10` 即逆时针 10°）；写成 `rotate(angle)` 会变成右下斜（踩过）。
- **竖排名字不按控件表 `x=63`，而是居中到队徽正下方**（`badge_cx ± vt.width/2`）。
- **竖排名字可用高度 = 队徽底部 → 增能框顶（0.80h）**：字号从 `0.095h` 起逐级缩到放得下（下限 7px），
  超长名字（`Kepa Arrizabalaga`）自动变小而不是越界。
- **竖排名字字号比横排小（2026-11-28 用户要求）。**
- **Highlight（0x60）的 payload 里没有 `player_name`**：`render.card_row()` 现在用
  `player_editor_names.json.gz`（先 14 位卡号、再低 28 位）兜底，否则竖排分支拿不到名字、预览就是无名字
  （ShowTime 0x61 的 payload 有名字，不受影响）。
- **Trending 的 -32 判据（2026-11-29 用户改定，当前唯一准）**：**`agent ≥ 340` 或 带增能 → 抬 -32**，
  两者都不满足 → 不抬（`(0,0)`）。`agent = (卡号 >> 28) & 0xFFF`，340 就是
  `native_dispatch.trending_new_asset_threshold`（新资源期次分界）。
  **旧的按子类分的规则作废**：以前是「POTM/POTW 无增能不抬、POTS/POTD 无增能仍抬」，现在 POTS/POTD
  的老期次（agent<340）无增能也**不抬**了；`NO_SHIFT_WHEN_NO_BOOSTER` 常量已删除，别再按卡种列表加例外。
  实现：`cardface._name_shift(card_type, has_booster, agent)` + `_agent_of(card_id)` + `TRENDING_NEW_ASSET_AGENT = 340`；
  卡号从 `decorate_card(..., card_id=)` 或 `card['card_id']` 取（`render.render()` 已把 `card_id` 塞进 info，
  加卡器两处低精度调用也显式传了 `row['card_id']`）。**加卡器高精度缓存版号因此升到 `p6`**（旧 p5 图的名字位置是错的）。
- **名字要绕 210×35 框的中心转**（官方 `pivot=(0.5,0.5)`）：`rot = tmp.rotate(10, expand=True)` 后必须贴到
  `(nx + nw/2 - rot.w/2, ny + nh/2 - rot.h/2)`。直接贴 `(nx, ny)` 会把框往左下挪约 `(-1.5, +18)` px（240 下），
  加上漏掉的 `Translation x=+2`（只在走 `Booster`/`BoosterNone` 时加），就是「名字和图片预留的名字框总差一点、
  起始位置对不上」的根因。修正后：抬的卡起点 `18+2=20`；不抬的卡（无增能且 `agent<340`）仍 `18`。
- **斜排文字在框内垂直居中**（`anchor='lm'`，y = `nh/2`），不是贴框顶：`Text_Date` 用中心 228 对 f09、
  横排名字用 `anchor='mm'` 都证明 UMG 这套按框中心排；贴顶会再高出约 8 px。
- 实现：`cardface._name_state()` 按上表返回 kind state（`{"Standard":0,"Legendary":1,"Trending":3,"Featured":4,"Epic":1,"Highlight":4}`，BigTime 单独 5），
  `cardface.decorate_card()` 按 `_CARD_WIDGETS` 表绘制；`native_dispatch` 里 BigTime 是 state 5（横排），用户已确认**保持横排**。

### 3.3 卡框：真实蒙版 + 真实配色表

- 蒙版：`effect/PlayerCard/Textures/T_PlayerCardFrame{Epic,Trend,Highlight}.png`——与作者 `卡框\epic.png` 等 **SHA1 完全相同**（本来就是真实资源）。
- 配色：`effect/PlayerCard/BluePrints/DT_PlayerCardFrameColor`（47 行），键 `<高nibble>_<子类>_<变体>`：
  `0_0_0` 灰（普卡）/ `1_0_0` 金（传奇）/ `3_0_0` 绿（POTW）/ **`3_1_0` 青（POTM）** /
  **`3_2_0` 橙金（POTS）** / **`3_3_0` 金（POTD）** / `5_0_0` 金（Epic）/ `5_1_0` 金（BigTime）/
  `6_0_0` 紫（Highlight）/ `6_1_0` 紫（ShowTime）。每行**四角颜色完全相同 = 纯色**（框的明暗来自蒙版本身）。
  **例外（2026-11-29 定案）**：渲染时 Highlight / ShowTime 被 `cardface.GRADIENT_OVERRIDE` 改成
  「上青 `3CDCFF` → 下紫 `B432FF`」渐变（`GRADIENT_ROWS` 同时压 `palette4_row` 的行号取色）。
  **溯源更正（2026-11-29 现场重导核对）**：官方表其实本来就是**渐变**——`6_0_0`/`6_1_0` 上青 `3CDCFF`、下紫 `B432FF`；
  本地 `frames\color.json` 是手工压平成「四角同色」的版本（`6_x_0` 写成纯紫 `B432FF`、`0_0_0` 写成纯灰 `979797`），
  所以 `GRADIENT_OVERRIDE` 只是把官方值在代码里还回来。**别再说「color.json 保留纯紫原值」**。
  另有未入库的 `FB_*` 第二色：只有 `5_0_0`（`96DC32`）与 `5_1_0`（`DC4614`）非零，本地表整列丢了（见 §3.3.1）。
- **取行规则（2026-11-28 定案，游戏内观感核对）**：`<高nibble>_<子类nibble>_0`——**中间位是子类、
  最后一位是变体**（默认 0），不是「`_0_<低nibble>`」。旧写法只对 POTW/POTD 碰巧同色，
  POTM 会拿成绿色、POTS 会拿成紫色。缺行依次回落 `<高>_0_<低>`、`<高>_0_0`（`render.py` 已实现）。
- **两个 Trending 卡种的变体是查表定的**（2026-11-29）：
  - POTW（`3_0`）→ `potw_row()` 读 `potw-agent-colors.json`（223 期，全量）；
  - POTM（`3_1`）→ `potm_row()` 读 `potm-agent-colors.json`（**43 期已定、51 期仍待补**，见 §3.3.2）。
  两者都是「表里有就用表，表里没有才回落到 `_0`」，**不要再指望从卡面猜**（POTW 的取色兜底只对新期次）。
  例外的 `4_x` 一整族官方表里都**没有**（精选），用 `frames/kind-colors.json` 的取样色补（截图取样：青 `69BEDB→35AAD2`）。
- 表里缺口：`2_x` 全无、`3_0_8` / `3_3_2` / `5_0_1` / `6_0_1` 缺行（ShowTime 的 `6_0_1` 因此回落 `6_0_0`）。
- **变体位 = 促销版本**（欧冠 / 赛季限定）：同一子类不同期用不同变体，官方表里找得到色但不告诉你哪张卡用哪行。
  **POTW 的绿/紫就是这个**：绿 `00FF00`（`3_0_0`）= 普通周，紫 `5A00FF`（`3_0_2`）= **当周欧冠主题**（用户 2026-11-28 确认）。
  一期 POTW = 一个 agent（每期 11 张卡），所以促销色只能**按 agent 登记**，不是算法。
  池子里的 POTW 期次：`0–46`（2021-22）、`256–290`（2023-24）、`340–399`（2024-25）、`400–481`（2025-26）、
  `506–509`（2026-27，目前 4 期），共 223 期 2,452 张。
  已知样本（2026-11-28 游戏内截图像素取样）：
  - POTM `Marcelo Hermes 53980759695475`（agent 390，截图写「POTM 2025」）= **柠檬绿 `C8FF00` ≈ `3_1_6`**；
  - POTW `Djed Spence 52913191907177`（agent **509**，「POTW 26-27」）= **紫 `5A00FF` ≈ `3_0_2`**。
  两张卡都**打不到官方表的变体位**（`3_1_6` 能命中，但 `3_3_2`／`3_0_2` 的触发条件查不出来），
  而且 Spence 的 `_league_id=116`（意甲）**不是欧冠**，所以「按联赛判断」这条路不成立——**agent 才是促销期的键**。
  落地方案：`work\ef27-card-redraw\_data\pc1000\frames\promo-colors.json`，键 **`<子类nibble>_<agent>`** → `RRGGBB`；
  `cardface.promo_color(style, agent)` 查表 → `frame_overlay(..., flat=RGB)` 整体染一个色；
  `render.render()` 先查促销色、再回落官方行。**没记的卡照旧用变体 0。**
  完整「agent → 变体」映射还没破解（可能是赛季/活动，不是简单编号），目前按卡往里加。
- 蒙版 RGB 里带花纹/高光，叠加时按**明度调制**颜色，否则整圈会填成一块纯色。
- 整表导出：`cue4parse -p '*effect/PlayerCard/Textures/T_PlayerCardFrame*' -f png`、
  `cue4parse -p '*DT_PlayerCardFrameColor*' -f json`；工具用 `work\ef27-card-redraw\_data\pc1000\frames\color.json`。

#### 3.3.1 配色表溯源（2026-11-29 现场重导复核）

- **资产**：`/Game/Assets/effect/PlayerCard/BluePrints/DT_PlayerCardFrameColor`（DataTable，行结构 `ST_PlayerCardFrameColor`），在 `game\pak\pc1000`。
- **导出命令**（约 1 秒，`-f json` 输出带 BOM，读的时候用 `utf-8-sig`）：
  ```
  work\ef27-base\bin\cue4parse\cue4parse.exe -i game -k <key> -g GAME_UE4_27 \
      -p "*DT_PlayerCardFrameColor*" -o <输出目录> -f json -y
  ```
- **原始结构**：`[{"Name":"DT_PlayerCardFrameColor","Rows":{"0_0_0":{"FA_LeftUp_35_<guid>":{"Hex":"CFCFCF",…}, …, "FB_*":…}}}]`
  → 本地压平成 `{行名: {FA_LeftUp, FA_RightUp, FA_LeftBottom, FA_RightBottom}}`：
  `work\ef27-card-redraw\_data\pc1000\frames\color.json` + 同内容副本 `work\ef27-base\card-render\cardrender\frames\color.json`
  （渲染实际读后者，见 `cardface._palette_path()`）。
- **复核结果**：行名 47/47 一致；**43 行四角色值逐字节一致**；3 行本地被手工改过（`0_0_0` 压成纯灰 `979797`、
  `6_0_0`/`6_1_0` 压成纯紫 `B432FF`），官方原值是渐变，见上。
- **结论**：POTM 那 13 行（`3_1_0`…`3_1_12`）与 POTS 的 13 行都是**原样搬运、没手改**，可以直接当游戏真值。
- 未入库的 `FB_*`：只有 `5_0_0`=`96DC32`、`5_1_0`=`DC4614` 非零（第二色/内圈用），本地整列丢弃。
- **覆盖范围（2026-11-29 逐行清点，47 行只覆盖 10/11 个卡种）**：
  `0_0`=1（Standard）、`1_0`=1（Legendary）、`3_0`=12（POTW，**缺变体 8**）、`3_1`=13（POTM，0–12 全）、
  `3_2`=13（POTS，0–12 全）、`3_3`=3（POTD，只有 0/1/3）、`5_0`=1、`5_1`=1、`6_0`=1、`6_1`=1。
  **`4_x`（精选 Featured）一行都没有** → 用 `frames\kind-colors.json` 的截图取样色 `69BEDB→35AAD2`；
  `2_x` 也不存在（没有卡种码 `0x20`）。**变体只在 Trending 族**（3_x），其它卡种一个卡种一行；
  而「哪一期用哪个变体」这层信息**不在表里**，仍要靠期次映射（POTW 已有 `potw-agent-colors.json`）。

#### 3.3.2 POTM 期次配色表（2026-11-29，已接入渲染）

- **问题**：官方表给了 `3_1_0`…`3_1_12` 共 13 行，但代码原来恒定取 `3_1_0`（青 `41FFFF`）→ 所有 POTM 都是青框，
  和当期美术（柠檬/紫/红…）撞色。POTM 池内 **99 期 / 784 张**。
- **落点**：`work\ef27-base\card-render\potm-agent-colors.json`（开发目录）+ `cardrender\potm-agent-colors.json`（随包副本）。
  结构：`{"rows": {"<agent>": "3_1_x"}, "_low": {...}, "_verified": {...}, "_method": "...", "_tiers": {...}}`。
  **当前 43 期已定 / 51 期未定**（94 期有设计级 f01，另 5 期连 f01 都没有）。
- **分档（自动生成，`_method` 里也写了）**：取每期设计级 f01（没有就用代表卡的 f01），在画布外沿环带
  `r∈[0.965,0.995]`（Chebyshev 半径，避开最外 1px 描边）统计：
  - `exact`（**37 期**）：环带里出现与某个 `3_1_x` 行色 `±4` 精确吻合的像素 **≥25 个** → 取命中最多那行；
  - `hue`（**5 期**）：无精确命中，但圆均值色相距最近变体 ≤14°、与次近变体差 ≥15°、圆标准差 ≤25°；
  - `verified`（**1 期**）：`390` = `3_1_6`（游戏内确认的柠檬绿 `C8FF00`，与 `promo-colors.json` 的 `1_390` 一致）；
  - `_low`（**51 期**）：取样不可靠 → **不启用**，仍回落 `3_1_0`。
- **代码**：`render.potm_row(card_id)`（`hi==3 and sub==1` 时调用），表按 mtime 自动重载；
  表文件缺失/该期没命中 → 回落 `3_1_0`（旧包行为不变）。
- **实测渲染**（240×340，左右框沿采样）：`390/401/430 → 3_1_6 柠檬 (58,70,13)`、`348 → 3_1_10 紫 (45,24,67)`、
  `349 → 3_1_11 红 (64,13,18)`、`506/8 → 仍 3_1_0 青 (28,70,70)`（未定期次）。
- **为什么还有 51 期定不了**：环带是多色美术，色相在 36–107° 之间漂；且近亲变体靠色相分不开
  （红 `3_1_8/3_1_9/3_1_11`、绿 `3_1_4/3_1_12`、紫 `3_1_2/3_1_10`）。这些期次只能靠**游戏内截图**或人工指认。
- 加卡器高精度缓存 `CACHE_VER` 因此升到 **`p7`**（POTM 旧缓存全是青框）。

### 3.4 字体

`Platforms/_Windows/Assets/ui/Font/*.ufont` **就是 OTF/TTF 本体**（`eFootballSans-*` magic `OTTO`，Tazugane `00 01 00 00`），改扩展名即可用。
已导出 `work\ef27-card-redraw\_data\pc1000\frames\fonts\eFootballSans-{Regular,Bold,Light}.otf`、`eFootballStencil-Regular.otf`；
OVR 用 Stencil，位置/名字用 Sans-Bold。

### 3.5 队徽 / 国家队国旗

`Assets/ui/Data/Symbol/Emblem/e_<6 位队号>_r.png`（6,688 个，`_r` 真实 / `_f` 幻想）。
`render.py` 按卡数据 `initial_base_team_id` 现导现缓存到 `work\ef27-card-redraw\_data\cache\emblems\`
（2026-11-29 前在根部 `emblems\`；不再只有巴萨一枚）。

**国家队卡（2026-11-28 已接）**：`initial_base_team_id` 为 0 / 取不到俱乐部徽、而 `initial_base_national_team_id`
有值的卡（POTD/BigTime/Highlight 里那批，全存档 8 张；另加 5985 这种无徽 id 的普卡）→ 放**矩形国旗**，
**坑位跟俱乐部徽完全一样**（控件表 `emblem` 18,81,50,50；用户明确：不用圆形、不用 `EmblemNationality` 的 21,83,45,45）。

| 项 | 值 |
|---|---|
| 旗面来源 | `Symbol/Nationality/<_nation_id 三位>_ll`（512×512，**圆形**徽标：内圆旗面 ⌀≈0.864D + 外圈灰环 222） |
| 旗面提取 | `render.flag_rect()`：取整幅内圆宽 × 2/3 高的 3:2 窗口，圆角楔形按「同行向内 3px」横向补平 → 不带灰环、色带比例对 |
| 摆法 | `render.flag_badge(raw, px)`：旗面 3:2 + 约 4.5%px 细白边（`(242,242,242)`），整体宽 = `px`，垂直居中 |
| 判定 | `card_row()` 给 `nt`（`initial_base_national_team_id`）/ `nation`（`_nation_id`）；`render()` 先取俱乐部徽，取不到才回落国旗 |
| 缓存 | `nations\<id>_ll.png`；取不到的 id 进 `render._missing` 不再重试 |

- 游戏内那张**完整旗面**纹理在资源里找不到：`Symbol/Nationality` 只有圆形这一套（214 国 × base/_l/_ll，`-p *Symbol/Nationality/*_ll.uasset` 只有 1 个匹配，无覆盖版本）；`uiNation` 是原生控件（父类 `uiSymbol_C`，`MenuSysImage`），贴图由 C++ 决定。
  所以预览里的矩形旗面是圆形图摊出来的**放大版**（源图本身就是整幅旗的中间方块裁切），比例/配色带位对、左右略放大 —— 与游戏截图实测的 45×30 旗面 + 2px 白边一致，但旗面细节（如西班牙盾徽大小）比游戏里大。
- **`Symbol/EmblemNational/en_<队号>_r` 不是国旗**，是国家队**队徽**（西班牙 = RFEF 盾徽、英格兰 = 三狮），别拿它当卡面国旗。
- `pc-card-widgets.json` 的 `states` 里 `Emblem_Club` / `Emblem_Nationality` 二选一（后者 `visible:false`），但用户要求国旗就用俱乐部徽的坑位。

### 3.6 普卡版式（**按卡号高位字节 0x00 判定**，不是"没有 `_l`"）

> 2026-11-28 修正：旧判据「没有 `_l` 就走普卡版式」会把 POTW(0300)/POTM(0301) 误判成普卡
> （它们的 `f01` 是整卡面、本来就没有 `_l`）。现在 `preview._is_standard_card()` 只认 `(id>>40)&0xFF == 0x00`。

固定球场底（`frames/shared/0600_0_f01*.png`，容器里也叫 `0600_0_f01_<例子卡号>_`，是设计级共享底；
`0000_0_f01` **不存在**）+ **`_` 原样当头像层**（180×180，缩到 0.52W，圆心约 `(0.68W, 0.26H)`；
`_` 自带 alpha，直接 `alpha_composite`，**不要自己画圆、不要加白圈**）+ 左侧队徽 +
中间深色圆角**名字条** + 底部 5 颗星 + 右下 **e 标志**（`UiPlayerCardInfo_eFootballLogo`）。
实现：`preview._standard_canvas()` + `cardface.decorate_standard()`。

**头像圈 + 彩色弧线（2026-11-28 查过，先不做）**：游戏里部分普卡的头像外圈有彩色分段弧线，
但它**不是可导出的位图**——
- `147233`（普卡 Balde 77 LB 4★）容器里只有 `_`；`0000_0_*` 只有 `0000_0_f09_<卡号>_`（日期文字角标，15 张）；
- `0600_0_*` 全部层只有：`b01` 六边形蜂窝底、`b02` 红绿笔刷、`b07`/`b08` 线稿（93% 透明，外框细线 + 底部半圆）、
  `f01` 球场观众、`f04` 红绿笔刷、`f10` 白底彩边、`m01`；
- `0600_*_f04` 全部 810 张拼成联系表逐张看过，没有圆环（`.tmp\issues\f04_sheet.png` 可复查）；
- `Symbol/League/*` 一条都没有，`*Ring*`/`UiPlayerCardInfo_Celebration`（36/72px）也不是它。

结论：圈 + 弧基本可以判定是**材质画的**（蒙版 `b07`/`b08` + 渐变），取不到原图。
要复刻只能「b07/b08 当遮罩 + 画渐变色环」，属于仿制，用户 2026-11-28 决定**先不做**。
六边形底纹 `0600_0_b01` 是唯一对上的一层，将来做普卡底版时优先用它，而不是球场照。

### 3.6.1 列表小图（180×180）的原生背景是 `b02`，不是 `m01`

> 2026-11-29 用参考素材核对（`<workspace>\.tmp\cueprobe\ex-bundle\...\Variation2022\`）：
> `b02` 240×340、内容固定落在右上 `(89,11)-(229,152)`（约 140×141 的方形、24% 不透明）；
> `m01` 180×120、100% 不透明 → 它是**横版卡（官方 3:2）的头像背景**。

- 游戏里的列表小图 = `_`（180×180 人物抠图）叠在 **`b02`（240×340 设计级小图背景）** 上；
  `b02` 的版式在所有设计/期次里都一样（`0501_0`/`0501_278`/`0400_0`/`0400_1`/`0400_43` 的 bbox 完全相同），
  并且还有 `b02_v` 动效版（§1.1「设计动态层」那行里的 b02 14 条）。
- **现在工具（`redraw_ui` 的「小图背景」默认 `m01`）沿用的是作者「吹雪」的填充方式**：
  把 180×120 的 `m01` cover 进 180×180。能出图、也能当 `_` 的底，**但不是游戏原生标准**
  （3:2 对 1:1，cover 会裁掉两侧；且 `m01` 本来是横版卡的背景）。
- 用户 2026-11-29 口径：**可以继续这么用，但要知道它不是原生**；要复刻原生，小图背景应该换成 `b02`。
- **已接（2026-11-29，T19 已做）**：`preview.small_bg_b02(card_id)` 把 b02 的固定窗口
  `B02_WINDOW=(89,11,229,152)` 裁出来铺满 180×180（实测三张卡都是 100% 不透明、正好盖住 `_` 的背景）；
  GUI「小图背景」下拉新增 **`b02 底纹（原生）`**，`build.py --small-bg b02` 也支持。
  默认仍是 `m01`（用户口径：能用），要原生就手动选 b02。顺带：Featured 这种**没有 m01/f01** 的卡，
  b02 是唯一能出小图背景的选项（实测 `70380286909783`：m01/f01 都 None、b02 正常）。

### 3.7 其他渲染事实

- 星级**用游戏原生纹理** `UiPlayerCardInfo_RarityStar_0..5`（`Assets/ui/Data/Widget/.../Tex1080/`，导到
  `work\ef27-card-redraw\frames\stars\`，有 105×24 与 210×48 两档，取大的）：**下标 = 亮起颗数**，
  贴到控件表 `ScaleBox_RarityStar`（71,311,98,18）。`render._star_texture()` / `draw_stars()`；纹理缺失才退回自绘五角星。
- **日期角标**（2026-11-28 查清 + 已能自绘）：
  - 游戏里两套并存：**`Text_Date` 控件**（官方控件表 `x70 y216 h25 / size13 / Bold / center / 1px 描边 rgba(0,0,0,0.3)`，
    `visible` 只在 **`PlayerType_2` = GOAT** 状态为 true）负责运行时文字；其余卡种是把日期**烘进 `f09` 纹理**
    （容器里 191 张：`0000_0_f09_*` 15 张上架日期、`0501_f09_*` 80 张、`0501_<agent>_f09` 若干、`0100_2_f09` 5 张、`0500_3/4` 各 1）。
  - 格式实测（191 张全读）= **`%d %b '%y`**：`25 May '05`、`21 May '08`、`15 Jul '26`。
  - **自绘已对到像素**：`render.draw_date_badge(text)` 用 `eFootballSans-Bold` **17px** + 1px 描边、文字中心 (120,228)，
    bbox 与游戏 f09 完全一致（**79,222 → 161,239，82×17**，"25 May '05"）。控件表里的 `size 13` 不是像素，别直接拿它当字号。
  - GUI：小图区「日期角标」改成**日 / 月 / 年三个输入框**（月是 `Jan–Dec` 下拉，年可输 2 位或 4 位自动取后 2 位），
    用 `calendar.monthrange` 校验真实月天数；非法只提示、不改预览。留空=不画，写进 `render.DATE_TEXT`；
    有值时 `preview.compose_layers()` **让开原版 f09**（否则两张日期叠一起），由 `render.render()` 在画卡框/文字之前贴上去，
    层序跟游戏一致，动效播放时也会跟着每帧重画。
  - **直接替换 f09 图片**的输入框默认折叠（槽位区下方「▸ 角标 f09」按钮展开），避免和自绘日期混用。
  - **对比图只有「新版」改**：`compose_layers(..., date=False)` 是「原版」那一栏用的（不换 f09、不叠自绘），
    `compare()` 里 `before` 固定传 `date=False`——否则左右两边会一起变成新日期（踩过）。
  - **日期不在存档 payload 里**（`acquisition_date` 恒 0），所以只能手填或另找数据源。
- 人物层在游戏里**放大后上移**绘制：`preview.PERSON_SCALE ≈ 1.02`、底部再抬 2.5%。
- **增能槽梯形突起**：卡框蒙版底部中央那块圆角板（240×340 下 y 286~330、x 40~200）**只在卡有增能槽时才画**；
  没有增能槽（如普卡）要用 `cardface.frame_overlay(..., boosters=False)` 把这块抠掉（用户 2026-11-28）。
  判断在 `render.card_row()`：`initial_booster_id_list` 里**有非零项**且不是普卡（见 §3.8）。
- **灰色 = 未装备槽位**（用户 2026-11-28 明确，槽位图标还没画）。
- 队徽/国家队旗/星级位置以控件表为准；文字由游戏运行时画，纹理改不了。

**本轮（2026-11-28）留下的未决项，别再重复查**（**当前清单以 §3.11 总表为准**，这里保留细节）：
1. **精选的联赛名/徽标**：`Symbol/League/*` 一条都没有；精选底图 = `0400_0_f01`（球场）+ 设计层 `f04`（绿色折角块）
   已接上（`preview.overlay_asset()`），但截图左边的「LIGUE 1」字样/徽标未定位，可能是运行时文字或材质。
2. **静态遮罩叠在动态背景上**：用户要求层序是「动效 → 静态设计层 → 人物 → 卡框」；目前是道「动效 → 人物 → 卡框」，
   静态底在动效**下面**。要做需把带透明的设计层（f04/b07/m01）单独抽出来画在动效之上，未实现。
3. **促销变体只能按 agent 查表**（不是算法）：POTM agent 390 = 柠檬绿、POTW agent 509 = 紫（欧冠主题周）。
   `_league_id` 不可靠（Spence 是意甲 116，照样紫）。已登记 `frames/promo-colors.json`（`1_390` / `0_509`）。
   **待办（2026-11-28 用户决定先不做）**：POTW 池内有 **223 期**（`0–46` / `256–290` / `340–399` / `400–481` / `506–509`，
   每期 11 张），目前只登记了 `0_509` 一期；要覆盖得二选一——
   (a) 用户按赛季+周次指认哪些是欧冠周，我批量登记成 `5A00FF`；
   (b) 每期导一张 `f01` 拼 223 格联系表让他肉眼认（**223 张批量导出约 10–15 分钟，属审批范围**）。
4. **普卡名字条**：截图里名字直接压在设计上，我们现在还画半透明圆角条（保证可读），用户尚未定。
5. 球衣/裤子白色的卡，斜排白字（Trending）会看不见，是否加 1px 深色描边未定。

**2026-11-28 用户新增的 6 条待办（都还没做）：**

6. ~~**部分 POTW 没有增能但仍要上移 32**~~ → **2026-11-28 已收敛**：官方有 `PlayerType_3_BoosterNone`
   `(2,-32)`，但游戏内 **POTM/POTW 无增能实测不抬**（用户确认），所以按子类处理：
   有增能一律 -32；POTM/POTW 无增能 0；POTS/POTD 无增能仍 -32。另修了 pivot 没读的
   `(-1.5,+18)` px 偏移和框内垂直居中（贴顶再差 ~8px），见 §3.2。
7. ~~**国家队队徽没显示**~~ → **2026-11-28 已做**：俱乐部徽取不到时回落 `Symbol/Nationality/<_nation_id>_ll` 的矩形旗面（3:2 + 细白边），坑位同俱乐部徽 18,81,50,50（用户要求不用圆形）。细节见 §3.5。
8. **部分动效匹配不准确**：`anim_preview.layers_for()` 的解析顺序（`anim-overrides.json` → `anim-map.csv` →
   预设表 → `<设计>_<agent>_X_v` 回落）在部分卡上拿到的 f02/f05/f10 跟游戏内不一致，需按 agent 复核并补 map。
9. **主 GUI 的「官方卡 / 自制卡」开关**：2026-11-28 做出，**2026-12-11 解锁自制卡**（原为 `state='disabled'`）。
   切换键在排序行右边，激活键用 `Accent.TButton`；计数行写「N 张在当前范围外」。判定 `(卡号 >> 28) & 0xFFF >= 4000`。
   自制卡走 **`redraw_shop.py` 的 5 层模型**：`_`/`_b`/`_m` 180×180、`_l` 512×736、`f` 512×512，
   **两个目录各一套 = 10 个资源**（`Player/` 与 `Player/Variation2022/`，路径 `<卡号>_`、`<卡号>_b`、`<卡号>_l`、`<卡号>f`…）；
   用户只给 1 张图即可，缺的层按 **f → _l → _** 推导。槽位行变成「整卡面 f / 立绘 _l / 小图 _」，
   没有 f09/日期/横版；出包直接写 `~mods\CardFace`。**前提：卡号必须在 cpk 主表里**（`work\ef27-card-lab\` 造的卡满足；
   没进 cpk 的卡号写了也不显示）。预览：原版栏是占位图，新版按给的图叠。
   **别用 `_studio_native_status`** 判自制卡（全存档都是 `added-by-addcard`）。
10. ~~**加载有性能问题**~~ → **2026-11-28 已做**：`load_cards()` 加磁盘缓存 `.tmp\redraw-cards.json`，指纹 = 存档（含 `-wal`）+ `native-layers.json` 的 mtime/size，变了自动重建。实测 0.14 s → **0.007 s**（135 张）。
11. ~~**切卡时预览区不显示加载态**~~ → **2026-11-28 已做**：`_request()` 一开始 `_show_loading()` 贴一张 240×340 占位图（"正在生成预览…" / 刷新时"正在重新导出原版层…"），跟成品同尺寸不跳版，算完由 `_show()` 覆盖。

**2026-11-28 用户口述的 3 条新待办（未做）：**

12. **Epic 卡的静态卡面索引规则没做好**：Epic（设计码 `0500`/`0501`）的静态底走「每卡 f01 → agent 级 f01/m01
    → 设计默认 `_0_` → 渐变 + 设计层 f04」这条回落链，但用户认为**索引/回落规则还没整对**（`native-layers.json`
    + `preview._shared_bg()`/`agent_asset()`/`shared_asset()` 这条链）。**做的时候先拿 2~3 张 Epic 卡逐层对**：
    容器里实际有哪些层（`native-layers.json`）→ `orig-cache\_shared\` 里导出到哪张 → 预览里铺的是哪张；
    注意 §1.2 的「大卡面底来源：每卡 f01（黑跳过）→ agent f04 → 设计 f04（按 design-fallback.json）→ 共享/渐变」和 §7 的「0501 f01 常是纯黑占位层」。
13. **性能优化和加载提示「彷佛消失了」**：代码都在（`_Runner` 三级优先队列、`_show_loading()`/`_show_small_loading()`、
    `orig-cache\_shared\_miss.json` 缺图负缓存），但用户跑 GUI 没看到效果。**最可能是缓存热了**：切已缓存卡只要
    0.09–0.5 s，占位图一闪就被替换，看不出加载态。核查顺序：
    ⓪ **先重开一次 GUI**——改完代码 Tk 进程不会热更新，旧窗口跑的还是改之前的代码；
    ① `.tmp\redraw-cards.json`、`orig-cache\_shared\_miss.json` 是否存在（不在就会被重建）；
    ② 冷启动第一张卡的实际耗时（未导出过的卡仍要约 4 s，两次 cue4parse 探测）；
    ③ 要不要给占位图加**最小显示时长**（如 150 ms）或在状态栏写耗时，让优化"看得见"。
14. **动态背景调整（修改端）**：未来要开发——现在工具只能**预览**动效层（f02/f05/f10），不能改。
    动手前先读 §2 与 §7 的两条坑：「借现成 USM 换动效 = 无效（改 FileManaMovie 的 FilePath 游戏内没变化）」、
    「ManaTexture 里是 `/Game/Movies/PlayerCard/<同名>`，真片在 `pc7000_console_win.pak` 的 `CRID` USM 里」，
    所以真要改得走「重封 USM / 直接替换 pak 内影片」这条路。

**2026-11-28 用户新增的 4 条待办（其中 15/17/18 已在 v0.3 收掉）：**

15. ~~**替换带动态背景的 `_l` 后，新版预览仍留原版人物“抠图”阴影**~~ → **2026-11-29 v0.3 已做**：
    `person_mask(card_id, image=, layout=)` 用替换图 + 同一 `portrait_canvas` 变换生成；`_request` 一次算
    新版/原版两套遮罩，`_tick` 各用各的，切卡清空。实测误用旧遮罩会多"保护"6,953 像素的旧轮廓。
16. **选卡列表加入更多排序选项**：现在只有 入库顺序（早→晚 / 晚→早）/ OVR。可加 OVR 升/降、名字 A-Z、
    卡种、设计码、位置等；先确认 `self.cards`（`.tmp\redraw-cards.json`）里有哪些字段可用。
17. ~~**输入日期角标后，原图 f09 日期角标失效**~~ → **2026-11-29 v0.3 已做**：不再整层跳过 f09，
    改成 `preview.date_f09()`（只擦日期带里的旧日期字、保留角标美术）；原版栏/原版底座一律 `date=False`
    （`before_under` 曾漏传，动效预览左栏会画出新日期）。
18. ~~**日期角标 f09 写入失效**~~ → **2026-11-29 v0.3 已做**：`_do_build()` 把 `date_f09()` 作为 f09 资源
    写进容器（只填日期、不换图也能出包），实测 1 个资源 / 327,554 B；没有 f09 槽位的卡只提示、不报错。

**更新后仍未做的旧项（按旧编号）：** 1 精选联赛名/徽标；2 动效之上叠静态设计层；3 促销色 223 期覆盖；
4 普卡名字条；5 白色球衣斜排字描边；8 动效层匹配复核；12 Epic 静态底索引；13 加载态可见性；
14 动态背景修改端。另：**booster 定义表**（§3.8，id→名称/图标/可选池）、**灰色未装备槽位图标**（§3.7 末）。

### 3.8 增能（`initial_booster_id_list`，2026-11-28 游戏内 A/B）

- 每张卡 payload 里都有这个键，**固定 3 个元素**（全存档 135 张都是 3）。改的时候别写短——2 个元素会破坏结构，要补 `0`。
- **非零个数 = 游戏里的增能格数**（实验卡：赖斯 96 Highlight `105866380552607`）：

  | 写入 | 游戏内 |
  |---|---|
  | `[0,0,0]` | **没有增能栏** |
  | `[136,0,0]` | 1 格，未点亮 |
  | `[136,133,0]` | 2 格，只亮 133（136 不亮） |
  | `[131,132,133]` | **仍是 2 格**（3 个非零也只给 2 格 → 当前版本上限 2），亮 2 个 |

- **点亮由 id 的「可选范围」决定，不是槽位顺序**：`136` 在 Kepa `105860290475507`、VVD `106801609617192` 上都是亮的，
  原样放进赖斯就是灰的；`131/132/133` 在赖斯身上能亮。同一个 id 有效与否跟卡走。
- **可选池不在 payload 里**：`managed_cards` 模板里赖斯那张的 payload 本来就是 `[0,0,0]`，加卡器照抄模板 → 新加的卡默认无增能。
  池子来源未定位（可能按卡种/agent/期次的游戏内表）。
- 存档分布（实验前，135 张）：非零 0/1/2 = **30 / 14 / 91**，没有一张 3；Epic 全 2、Standard 全 0、BigTime/Highlight 混合。
- 改法：`update gameplayers set json=? where id=?`，**只正则替换** `"initial_booster_id_list"\s*:\s*\[[^\]]*\]`，其余字节不动；
  WAL 库写完 `pragma wal_checkpoint(TRUNCATE)`。`data\gateway` 在 DSH workspace-write 下拒写，要 danger-full-access + 先备份
  （可复用 `.tmp\set_boosters.py <卡号> <id,...>`，它会把列表补到原长度）。
- 渲染侧判据已跟着改：`render.card_row()` 原来判「有这个键」（每张卡都有 → 恒真），现在判 `any(list)`，`[0,0,0]` 不再画梯形突起；
  `cardface._name_shift()` 仍与增能关联（有增能才抬，POTM/POTW 无增能保持不抬，见 §3.2）。
- **待办（2026-11-28 用户记录）**：**booster 定义表**没找到——id（131/132/133/136/198…）对应的增能名称、图标、
  以及「哪张卡能用哪些 id」的可选池，payload 和 `managed_cards` 里都没有，可能在游戏 pak 的数据表里。
  定位前只能按已有卡实测哪些 id 能亮。
- **增能槽图标用游戏原生资产画**（2026-11-28；**图标语义 2026-11-29 用户确认**）：`*CmnIconBooster/Tex1080/*` 导出 → `frames\boosters\`
  （`booster_1..5.png` 104×104 + `booster_empty.png` 灰；`raw\` 里是同批原始导出，另有
  `CmnIconBoosterSmall_1`、`CmnIconBoosterEffect_Special`、`CmnIconBoosterMask`、`MiniCard_/UiPlayerCard_Void_Base_Plate_Booster`，
  **暂未使用**）。
  **图标语义（用户口径，优先于旧取色描述）**：`booster_1` **蓝 = 最常见的普通增能**（也是缺省档）；
  `booster_2` 绿 = **POTW 绿卡使用**（对应促销绿周 `3_0_0`）；`booster_3` 橙 = **群体增能**（一般满足特殊条件才触发）；
  `booster_4` 紫 / `booster_5` 黄 = 更高档位；`booster_empty` 灰 = **未点亮**（有槽位但没生效）。
  旧记录里的「1 青 / 4 品红 / 5 金」只是取色描述，语义以上面为准。
  位置取官方控件表 `BoosterSlot_1/2` = (93,293,24,24) / (122,293,24,24)；`render.draw_boosters()` 按非零 id 顺序画，
  **最多 2 格**（当前版本上限）。**只有 1 格时按 `BoosterSlot_1` 的 Translation=16 居中**（x 93→109），不再贴左。
  等级映射 **`frames\boosters\booster-grades.json`（2026-11-29 已生成，418 条 → 图标 1..5）**，
  `render._booster_icon()` / `booster_grades()` 读它；映射来源与证据见 §3.8.2（**不再是猜的**）。
  表里没有的 id 按 1 档（蓝）画（**`136` 例外：空槽 → 灰**，见下一条）；`grade=0` 取 `booster_empty.png`。
- **空增能槽 = `136`（2026-11-29 用户判定）**：`136` 是**占位值**（官方 418 行表里没有它、效果表也是空字符串，
  却是模板池最常见的值 1,629/15,447）。`render.booster_grade_of()` 把它映射成 **grade 0 → 灰色 `booster_empty`**；
  `draw_boosters()` 走这个函数，所以 `[136, 133]` 渲染成「灰空槽 + 橙图标」、`[136,0,0]` 是一格居中灰槽。
  用户同时给出对三元素的猜测：**第一增能槽 / 第二初始增能槽 / 第二覆盖增能槽**（第三位在本档恒 0，暂无视觉影响）。
  **空槽的语义（2026-11-29 用户定）**：空槽**算「有增能」**——卡框梯形突起照画、Trending 名字照抬（agent<340 时靠它），
  所以判据仍是 `any(非零)`，**不要改成 `any(非 136)`**；但空槽是**可自行填装**的能力位（游戏里能装一个增能进去）。
  要"填"就是数据写入：`initial_booster_id_list[i] = <增能id>` 且 `parameters[144+i]`（有 `_careerplan_base_parameters` 时同下标）一起改，
  两个数组必须同步（见 §3.8.1 与 `ef27-add-card` 的 payload 说明）。`CACHE_VER` 因此到 `p8`。
  另注：卡框蒙版的梯形突起和图标是两回事——突起仍由 `cardface.frame_overlay(boosters=...)` 抠，图标用 `CmnIconBooster`。
- **加卡器预览也接上了**：`addcard` 建行时 `"boosters": any(payload["initial_booster_id_list"])`，两处
  `decorate_card(..., boosters=...)` 透传 → 加卡器预览里 Trending 名字上移/梯形突起跟游戏一致。
  （加卡器本身不画增能图标，图标只在 `render.render()` 里。）

#### 3.8.1 booster 定义表（2026-11-29，来自 `Trians\efb27-player-editor`）

> 这就是长期缺的「booster 定义表」的**可用版本**（T10 的一半）：id→**效果**齐了，id→中文名 418/471 齐，
> id→**图标颜色**也已按原生 `category` 位定案（§3.8.2）。

- **表在哪**：`Trians\efb27-player-editor\progression_catalog.json` → `boosters: [[id, label, effects], …]`
  （471 条，id 1–1022，`slot_limits = [1023, 1023]`，同文件还有 `xp_costs` 经验表）。
  游戏自己的 `studio\pc-resources\catalog.json` 里 `"boosters": []` 是空的，修改器因此回落到随包这份；
  它还优先用已安装 catalog 的名字，但只在名字不以 `Windows 增能` 开头时采信（`load_progression_catalog()`）。
- **已抽成随渲染库走的副本（2026-11-29，schema 2）**：`work\ef27-base\card-render\cardrender\frames\boosters\booster-catalog.json`
  （300 KB，和 `booster_*.png` 同目录，打包时随 `cardrender\` 进 `app\cardrender\`）。
  结构：顶层 `stats`（count 471 / named 418 / placeholder_name 51 / empty_label 2 / **conditional 285** /
  label_says_conditional 232 / no_effects 1 / with_native_category 418 / icon_counts {1:133, 2:30, 3:232, 4:8, 5:15}）、
  `category_map`、`id_space`、`slot_limits`、`source_sha256`，
  以及 `boosters: { "<id>": {name, amount, conditional, label_conditional, label, effects[], native_category, native_category_name, icon} }`。
  `amount` = 最大增量（**不是图标档位**）；`icon` = 该画的 `CmnIconBooster_N`（null = 原生表里没有这个 id）；
  `ability_index` = `parameters` 下标（26 个效果名 100% 命中 `studio\pc-resources\catalog.json` 的 `ABILITIES`）。
  **重新生成规则**：label 形如 `<名字> +N（条件生效） · 编号 N`（`Windows 增能 · 编号 N` 无 `+N` → name 留 null）；
  effects 是 `能力 +N, 能力 +N, …`；名字→下标查 `ABILITIES`；`native_category`/`conditional` 查
  `studio\resources\catalog.json` 的 `boosters[]`（418 行，权威）；`icon` 再过 `native-booster-layout.json` 的 `native_to_icon`。
  加卡器/渲染只读这些 json，**别在代码里硬编码 id**。
- **id 结构（有规律，别再乱猜）**：
  - `1–11` = 11 类基础能力 **+1**（攻门/自由球/空中战/传球/带球/技术/防守/对抗/敏捷/体格/守门，各 4 项能力）；
  - `12–55` = 同 11 类 **+2 … +5**（每 11 个一档）；
  - `56–58` 传奇命名（命运肩负者/神之子/球王，+4）；`64–93` 命名技能型 `前锋直觉/绝对封杀/体力无限/门神/传中大师/球场幻想家` 的 +1…+5；
    `134/135/142–144` 球星专属（美洲王者/小王子/跳蚤/神枪手/森巴之王）；
  - `59–63`、`94–103`、`121`、`132–133`、`170–171` 等 = **`全面升级 +N（条件生效）`**，26 项全能力 +N
    → 就是玩家口中的**群体增能**（满足条件才生效）；
  - `141/196/230/231/247/528/568/796/808/926/1022` 这类是 **+6/+7/+8** 高值档，多数名字仍是 `Windows 增能 · 编号 N`；
  - **51 条无中文名**（label = `Windows 增能 · 编号 N`），其中 **`136` 连 effects 都是空字符串**——而它恰恰是
    模板池里最常见的一个（15,447 张模板里 1,629 张带 136），效果大概在别处定义。
- **存档语义（修改器实测）**：`initial_booster_id_list[:2]` 与 `parameters[144]`/`parameters[145]` **必须同步**
  （`BOOSTER_PARAMETERS = (144, 145)`，注释叫「Windows Player.bin booster layout 的前两项」；
  有 `_careerplan_base_parameters` 时**两个数组都写**）。第三元素恒 0（本档 136/136、模板 15,447/15,447 全 0），
  所以「只能 2 格」是数据层面的铁律，不是渲染限制。校验：`id ∈ 表内` 且 `≤ 1023`，填 0 = 清空槽位。
- **一致性实测（2026-11-29，副本存档）**：`gameplayers` 136 行、`managed_cards` 15,447 行，
  `parameters[144]/[145] == initial_booster_id_list[0]/[1]`，**0 处不一致**，也没有表外 id。
  `gameplayers` 里 106/136 有增能（30 张 `[0,0,0]`），最常见的 id 是 `136`(12)、`202`(7)、`30`(5)、`90`(5)。
- **加卡器含义（重要修正）**：模板 `managed_cards.payload` 里 **3,206/15,447 张自带非零增能**
  （`136` 1,629、`96` 116、`104` 106、`101` 96、`133` 89、`170` 87…），加卡器照抄模板 payload →
  **新加的卡会直接继承模板的增能**，不是「默认无增能」（旧记录只说赖斯那张模板是 `[0,0,0]`，以偏概全了）。
  其中除 `136`（未知名字、效果为空）之外，`96/101/133/170` 都是 **`全面升级 +3（条件生效）`** 的群体增能（合计 388 张），
  `104` 是 `攻门 +3`。
- **图标颜色 vs id：已定案（不再是猜的）** → 见 §3.8.2。旧记录里的「+N 档位 = 颜色」假设**作废**，
  `booster-grades.json` 也不是按 +N 写的，是按原生 `category`。
- 修改器里另有**按能力族的过滤表** `BOOSTER_CATEGORY_ABILITIES`：进攻 (14,17,18,19,20,21,22,27,28)、
  防守 (15,24,25,26)、身体 (23,34,35,36,37,38,39,40)、门将 (16,29,30,31,32)，索引就是 `parameters` 下标
  （名字见 `studio\pc-resources\catalog.json` 的 `ABILITIES`）。

#### 3.8.2 图标颜色 = 原生 `category`（2026-11-29 定案，已落地）

**结论：增能图标颜色只看该 booster 的原生 `category`（3 位，bit 296），跟卡种、队伍、+N 增量都无关。**

| 原生 category | 名字 | 图标 | 实测主色（104×104 均值） | 条数 | 玩家说法 / 实例 |
|---|---|---|---|---|---|
| 0 | `CMN` | `booster_1` | 青蓝 (104,174,174) | 133 | 普通增能（最常见）；`1–55` 基础能力 +1…+5、命名技能型 |
| 1 | `LIVEUPDATE` | `booster_2` | 绿 (108,177,108) | 30 | **每周更新卡用**（POTW 绿卡那批）；`104–169` 的 +3 组 |
| 2 | `CATEGORY` | `booster_3` | 橙 (171,147,114) | 232 | **群体增能**（`全面升级 +N` 系列 + 条件型） |
| 3 | `SPECIAL` | `booster_4` | 紫 (171,109,171) | 8 | 传奇/球星专属：命运肩负者、神之子、球王、美洲王者、小王子、跳蚤、神枪手、森巴之王 |
| 4 | `EMPTY` | `booster_empty` | 灰 (122,122,122) | 0 | **未点亮**（本版表里没有这种行） |
| 5 | `EDGE` | `booster_5` | 黄 (178,171,129) | 15 | 顶级单能力：`控球 +6`、`弧线球 +8`、`防守参与 +7`… |

**证据链（三份数据互相咬合）**
1. `studio\pc-resources\native-booster-layout.json`：booster 记录 40 B，`category` bit 296 宽 3；
   `native_categories = [CMN, LIVEUPDATE, CATEGORY, SPECIAL, EMPTY, EDGE]`，
   `native_to_icon = [1,2,3,4,0,5]`（UE 侧另有一层 `native_to_ue = [1..6]`，别拿它当图标号）。
2. `studio\resources\catalog.json` 的 `boosters[]`（418 行）带 `category`，取值恰好只有 `0,1,2,3,5` —— 与原生索引同域；
   分布 133/30/232/8/15。
3. 用户 2026-11-29 口述的语义（1 蓝最常见 / 2 绿 POTW / 3 橙群体 / 4 紫 / 5 黄 / empty 未点亮）**逐条吻合**。

**落地**
- `frames\boosters\booster-grades.json`：418 条 `{id: icon}`，由上面两份 json 生成（不是手填）。
- `render.booster_grades()` 读它；`draw_boosters()` 按 id 取 grade 画（**别再改回一律 1 档**）。
- `_booster_icon(0)` 现在取 `booster_empty.png`（原生 EMPTY 类语义）；缺文件才回落 `booster_1.png`。
- 渲染实测（240×340，槽位 93/122,293 采样）：`96→橙`、`56→紫`、`104→绿`、`250→黄`、`1/202→蓝`、
  `[0,0,0]→不画`；未知 id `136` 按蓝画。
- 加卡器预览也会跟着对：`addcard` 的行本来就有 `booster_ids`，走同一个 `render.draw_boosters()`。

**仍未覆盖**：53 个 id 不在 418 行的原生表里（`136`/`141`/`610`/`702`/`1022`…），仍画蓝色。
其中 `136` 是模板池最常见的一个（1,629/15,447），**要它显示对色只能等游戏补表或实机截图确认**。

**语义补充**：`conditional` 用原生标志时是 **285**（category≠0 全部为 true），比标签文字里的「条件生效」232 多——
以后判「是否条件增能」用原生字段，别再解析 label。

### 3.9 预览调度与「缺图负缓存」（2026-11-28）

- **单线程优先级队列** `redraw_ui._Runner`（PIL/cue4parse 都是 GIL 密集，多线程只会互相抢）：
  `0` = 用户插队（开/切动态背景、立刻解码帧），`1` = 静态预览（切卡/换图），`2` = 低优先（动效层名字枚举）。
  同级 FIFO；`_request()` 用代次 `_jobs` 判废，连点只出最后一张。
- **静态优先**：动效默认不开 → `_request()` 里 `want_anim=False` 时**连「动效底座」都不算**（省一次 `compose_layers`）；
  静态出图后 `_poll()` 才 `_start_anim()`（`_static_cid` 守卫，避免用上一张的底座合成）。用户点了动效但静态没好 → `_anim_want` 排队。
- **动效层名枚举下沉**：`layers_for/background_layer/overlay_layer` 从 `_on_select` 的主线程挪到优先级 2 的后台任务，
  结果经 `_anim_names_pending` 在 `_poll` 回主线程塞下拉——切卡不再等 CSV/索引。
- **线程里不许读 Tk 变量**（`StringVar.get()` 会抛「main thread is not in main loop」，实测把这个错带进了 `_start_anim` 的 worker）：
  `anim_glow` 等一律在主线程先取值再进闭包。
- **缺图负缓存** `orig-cache\_shared\_miss.json`（`preview._miss()/_miss_add()/clear_miss()`）：
  agent/设计级层不存在时把 `<设计>_<agent>_<槽>` 记下来，下次不再花 2 s 跑 cue4parse 去确认它不存在。
  **实测**：`compose_layers` 4.3 s → **11 ms**（warm），`compare` 8.2 s → **120 ms**；切卡 6.7 s → 0.5 s（已缓存卡）。
  换游戏版本/补了资源后要 `preview.clear_miss()`（或删那个 json），否则新资源会被旧的「没有」挡住。
- **动效开关按卡种的规则**（2026-11-28 用户定，`redraw_ui._on_select/_request/_start_anim`）：
  - **普卡 Standard**：没有真正的动效层 → 勾选框 `state(['disabled'])` + 强制 `anim_on=False`，`_start_anim()` 里也有一道拦截；
  - **POTD（`Trending-POTD`）**：开动效时**强制 `SKIP_STATIC_BG=True`**（它的 agent 级 f01/f04 是纯黑占位，会压住动效），不看「关静态底」那个勾；
  - **其余卡种**：切卡**保持**用户的动效开关，静态出图后自动接着播（实测切卡 0.2 s 恢复 75 帧）。
- **小图也有加载态**：`_show_small_loading()`（180×180 占位图），跟主图一起在 `_request()` 里换掉——只换主图时小图会一直挂着上一张。
- **按卡种默认值（2026-11-28 用户：配置记忆先关闭）**：不再读也不再写 `settings.json`（文件留着但被忽略）。
  切到某卡种时套一套默认值（`redraw_ui.py` 顶部 `OPT_DEFAULT` / `OPT_DEFAULTS`）：
  - `Standard` 普卡：动效**默认关**（勾选框置灰）；
  - `Trending-POTD` / `Highlight-ShowTime` / `Epic`：**全开**（含「开动效时关静态背景」）；
  - 其余卡种（含 `Epic-BigTime` / Legendary / POTW/POTM/POTS / Featured / Highlight）：
    除「开动效时关静态背景」外全开，**保留静态底**。

  同一卡种内连续切卡不重置；换到别的卡种再切回来会重新套默认值——这就是「记忆关闭」。
  动效开播仍要等「层名枚举」完成（`_anim_names_cid == current`），否则 `_start_anim()` 会因为
  `anim_layer` 还是空的而误判「这张卡没有动效层」并把勾去掉——`_start_anim()` 遇到没就绪只置 `_anim_want`。
  **坑**：改完 `redraw_ui.py` 必须重开 GUI，Tk 进程不会热更新。

### 3.10 预览配置 vs 成品（2026-11-28 整理）

**完整表在 `work\ef27-card-redraw\选项与生效范围.md`**，这里只记结论：

- **会进包**：槽位图（`f01`/`f09`/`_l`/`_`）、`layout`（`_l`/`_` 的拖拽缩放）、`small_fill`（小图背景，且只有 `_` 入包时）；
  **v0.3 起 `DATE_TEXT` 也会进包**——`_do_build()` 在卡有 f09 槽位时把 `date_f09()` 作为 f09 资源写进去（T15）。
- **仅预览**：`HALF_BG`（底纹只铺上半张）、`anim_on`/`anim_glow`/`anim_mode`/`hide_bg`（动效）。
  开动效时**原版/新版两栏都播**同一个层；原版用原版底座、不叠新图，但**预览开关两边同时生效**
  （`SKIP_STATIC_BG`/`HALF_BG` 同时作用于两栏）。
- **游戏运行时画、进不了包**：名字、卡框、OVR、星级、增能槽图标、国旗。
- 出包入口 `build.make_container()` 只收 `images / layout / small_fill / anim_off / mirror / name`；
  `face.prepare()` 对 `f01`/`f09` 永远 cover，**不看 `HALF_BG`**；要改成品得换对应纹理。
- `settings.json` 已废弃（不读不写）。

### 3.11 待办总表（2026-11-28 晚，唯一准）

> 旧 §3.7 的编号只作历史细节索引；**当前未做项以本表为准**。状态：未做 / 待决策 / 已定位。

| ID | 待办 | 状态 / 下一步 | 详情 |
|---|---|---|---|
| T1 | 精选的联赛名/徽标定位 | 未做；`Symbol/League/*` 为空，疑似运行时文字/材质 | §3.7-1 |
| T2 | 动效之上叠静态设计层（f04/b07/m01） | 未做；当前层序 动效 → 人物 → 卡框 | §3.7-2 |
| T3 | 促销变体色覆盖 223 期 POTW | 待决策；你指认欧冠周，或导 223 张 f01 联系表（10–15 min，需审批） | §3.7-3 |
| T4 | 普卡名字条去留 | 待决策；现在是半透明圆角条 | §3.7-4 |
| T5 | 白色球衣斜排白字描边 | 待决策；是否加 1px 深色描边 | §3.7-5 |
| T6 | 动效层匹配复核 | 未做；目前只给 `89133187865943 → 0501_f10_v` 加了 overrides，通用需按 agent 对 | §3.7-8 |
| T7 | Epic 静态底索引/回落链 | 未做；先拿 2~3 张 0500/0501 逐层对 | §3.7-12 |
| T8 | 加载态“看得见” | 未做；可加最小显示 150 ms 或状态栏耗时 | §3.7-13 |
| T9 | 动态背景修改端 | 未做；重封 USM / 换 pak 内影片 | §3.7-14 |
| T10 | booster 定义表（id→名称/图标/可选池） | **图标颜色已定案**（原生 category → `native_to_icon`，418 条写进 `frames\boosters\booster-grades.json`，见 §3.8.2）；id→效果全表 471 条（418 有名，`booster-catalog.json`）；**仍缺**：53 个未定义 id 的颜色（如 `136`）与「哪张卡能用哪些 id」的可选池 | §3.8 / §3.8.1 / §3.8.2 |
| T11 | 灰色“未装备”槽位图标 | **已做（2026-11-29）**：`136` 当空槽，`render.booster_grade_of()` → grade 0 → `booster_empty.png`；实测 `[136,133]` = 灰 + 橙 | §3.8 |
| T12 | 换 `_l` 后旧人物“抠图”阴影 | **已做（2026-11-29 v0.3）**：`person_mask(card_id, image=, layout=)` 按替换图 + 同一 `portrait_canvas` 变换生成；`_request` 一次算新版/原版两套，`_tick` 各用各的 | §3.7-15 |
| T13 | 选卡更多排序选项 | 未做；先确认 `self.cards` 可用字段 | §3.7-16 |
| T14 | 日期输入后原图 f09 日期失效 | **已做（2026-11-29 v0.3）**：`preview.date_f09()` 只擦 f09 里的旧日期文字、保留角标其余美术；原版栏/原版底座一律 `date=False`（`before_under` 曾漏传，动效预览左栏会画出新日期） | §3.7-17 |
| T15 | 日期 f09 写入成品 | **已做（2026-11-29 v0.3）**：`_do_build()` 在 `DATE_TEXT` 非空且卡有 f09 槽位时把 `date_f09()` 作为 f09 资源写进容器（实测 1 个资源 / 327,554 B）；没有 f09 层的卡给提示 | §3.7-18 |
| T16 | 小图背景不换 `_` 时成品不写 | 待决策；选了背景是否自动生成 `_` 入包 | §3.10 / 选项文档 §6.4 |
| T17 | `trending_new_asset_threshold=340` 旧资源分支 | **部分已用**：340 现在是 Trending 名字抬 -32 的判据之一（§3.2，2026-11-29）；「agent<340 = 旧资源层」这条本身仍未验证（可能解释部分设计动效/层缺失） | §1.2 / §3.2 |
| T18 | POTM 剩余 51 期配色变体 | 未定；自动取样判据不够（近亲红/绿/紫分不开），需要游戏内截图或人工指认。已定的 43 期见 `frames\..\potm-agent-colors.json` 的 `rows`，未定的在 `_low`（带色相提示） | §3.3.2 |
| T19 | 小图背景改用原生 `b02` | **已做（2026-11-29）**：`preview.small_bg_b02()`（b02 → 裁 `B02_WINDOW=(89,11,229,152)` → 180×180）；GUI 下拉「b02 底纹（原生）」、`build.py --small-bg b02`；`_AGENT_SLOTS` 加了 b02（旧 `.scanned` 标记会回落单槽导出）。**v0.4 起 GUI 默认就是 b02**（缺 b02 退 m01 → f01）；`build.py` CLI 默认不动（仍保留透明） | §3.6.1 / §1.1 / §3.12 |
| T20 | 精选 `0400` 的共享层没进渲染 | 未做；现在只叠 f01 + f04，缺 `b01`（暗底）/`b02`（小图背景）/`b07`/`b08`（线稿）/`f10`（静态流光）/`m01`（横版）。要按原生顺序复刻，先拿 1 张 Featured 逐层对（§1.3 有实测层表） | §1.3 |
| T21 | 横版卡仍缺的层/坐标 | **部分做（2026-11-29）**：已按官方 3:2 重做（画布 180×120 原生 1:1、`LAND_BOX` 人像方框、`m06` 框只叠半透明、主界面常显）；**OVR/位置/队徽/增能底板已按用户参考图实测定位**（`LAND_*` 常量，增能复用 §3.8 语义）。**仍缺**：名字/星级、`m02` 全不透明那 3 条要不要当底板、OVR 字宽比参考图那种窄数字宽一点（字高已对上） | §3.12 |

### 3.12 横版列表卡预览（官方 3:2，v0.5 常显主界面、1.5× 素材级）

**结论先行**：横版卡是 **180×120（3:2）**，不是 466×342——那个数是从游戏内列表 tile 量的（1.36:1，含 tile 边距）。
2026-11-29 用户定：**横版一律以官方 3:2 为准**，之前那版 466×342 作废。

**v0.5 期间用户定下的硬性要求（别改回去）**

1. 横版预览**常显在主界面**，不许再做成弹窗/按钮打开。
2. 横版比例**以官方 180×120 的 3:2 为准**；466×342 / 466×311（量列表 tile 得来的）作废。
3. 预览按 **1.5× 素材级重绘（270×180）**，但界面与文档**仍标注「原生 180×120」**，保存缩回 180×120。
4. 左栏三元素：**队徽不动**（16,72/34），**OVR 与位置都对齐到队徽中轴 x=33**，**OVR 字号 ×0.8（46→37）**。
5. 增能：**有非零位才出底板 + 带开口的卡框**；无增能换 `MiniCard_Void_Frame` 且不铺底板；
   图标用**原生 104px**（不是 small/tiny）；`136` = 灰空槽。
6. 横版人像**独立坐标** `layout['land']`，另加「联动小图 `_`」开关，**默认开**；
   **v0.5.4 起按钮已隐藏（联动常开）**——横版坐标本来就不进包，关掉只会让预览和成品不一致。
7. 定位数字必须来自官方数据或实测（见 §3 开头「渲染定位准则」），不许凭印象填。
8. 不许读图/截图/往回复里贴图（`ef27-growth-modding` 红线 6）。

**横版基础事实**

| 项 | 值 | 出处 |
|---|---|---|
| 官方单位 | `preview.LAND_UNIT = (180, 120)` | 所有 `m*` 层都是这个尺寸（m01/m02/m06 实测） |
| 预览画布 | `preview.LAND = (270, 180)` = **原生 180×120 的 1.5 倍**（`LAND_UNIT = (180,120)` 仍是设计基准，渲染时 `sx=w/180` 统一乘 1.5） | 2026-11-29 用户定：**素材级 1.5× 重绘**（字/图标/框都按 1.5 画，不是事后放大），GUI 仍标注「原生 180×120」，保存时缩回 180×120 |
| 人物方框 | `preview.LAND_BOX = (64, 4, 176, 116)`（180×120 坐标）→ 180×120 上就是它本身 `(64,4)-(176,116)`、112×112 | 作者工具 `portrait_kit\compose.py`：官方 `_`（180×180 方图）在小卡里**只显示成右侧 112×112 的方框**，四周各 4px（120 = 112+4+4） |
| 文字/队徽 | 见下面「横版布局（用户参考图实测）」 | **2026-11-29 按用户给的游戏内参考图量取**（不再是估的比例） |

**换会话先看这张表（要改什么 → 改哪）**

| 要改 | 落点 |
|---|---|
| 画布尺寸/比例 | `preview.LAND`（现 270×180 = 1.5×）/ `LAND_UNIT`（180×120 设计基准，所有常量按它写） |
| 人像方框 | `preview.LAND_BOX`（180×120 坐标）→ `land_window()` |
| OVR / 位置 / 队徽 / 槽位 | `cardface.LAND_OVR` / `LAND_POS` / `LAND_BADGE` / `LAND_SLOTS` / `LAND_SINGLE_DX` |
| 横版卡框 / 绿键 / void | `cardface.land_frame_mask()` / `land_frame_overlay()` + `frames\minicard\{frame_*,void_frame}.png` |
| 增能底板 / 图标 | `cardface._mini_plate()`（`frames\boosters\plate_mini_180.png`）/ `render.draw_boosters(icon=)` |
| m06 设计级框 | `preview.land_frame()` / `_design_frame()` / `_frame_ok()` |
| GUI 横版格 | `redraw_ui.py` 的 `_land_*` 一组 + `layout['land']` + 「联动小图」勾选 |

**三个坑**：① `cue4parse -p` 的 wildcard 要带尾部 `*`（`*Variation2022/<设计>_m06*`），少了会 0 命中并被 `_miss.json` 记成"不存在"；
② `MiniCardFrame` 的底板开口是**纯绿 (0,255,0) 色键**，不抠会得到一块纯色板；
③ 人像放大后必须裁在 `LAND_BOX` 内（`_blend()`），否则会盖住文字/卡框。

**横版布局（用户参考图实测，190×126 → 180×120 空间；`cardface.py` 的 `LAND_*` 常量）**

| 元素 | 值（180×120） | 画法 |
|---|---|---|
| OVR | `LAND_OVR = (33, 26, 37)`：**中心 x=33（= 队徽中轴 16+34/2）**、anchor y=26、字号 37（= 46×0.8，2026-11-29 用户要求） | `anchor='mm'` 居中；字体 `eFootballStencil-Regular.otf`（官方 `HeadlineBold` 的映射）+ 1px 黑描边 30% |
| 位置 | `LAND_POS = (33, 52, 17)`：同样以队徽中轴 x=33 对齐，字号 17 | 同上，`eFootballSans-Bold`，`anchor='mm'` |
| 队徽 | `LAND_BADGE = (16, 72, 34)`：左上 (16,72)、边长 34（中轴 x=33，**OVR/位置都对齐到这条线**） | 队徽/国旗贴图缩到 34×34，位置不动 |
| 增能底板 | **原生纹理** `MiniCard_Void_Base_Plate_Booster`（180×120，底板落在 `(53,92)-(127,120)`）→ 打包副本 `frames\boosters\plate_mini_180.png` | **只有 `boosters=True`（非零位存在）才铺**；`LAND_PLATE` 那组圆角矩形常量只在文件缺失时兜底，**不是正式效果** |
| 增能图标 | `LAND_SLOTS = ((70,97),(95,97))`，边长 13；单格右移 `LAND_SINGLE_DX = 12.5` | `render.draw_boosters(..., slots=LAND_SLOTS, unit=cardface.LAND)` **不传 icon** = 原生 **104px** `CmnIconBooster_*` 缩到 13px（用户 2026-11-29：「还是太小了，就用原生的」）。`small`(68)/`tiny`(36) 两套文件已备但**不用** |

实测（270×180 画布 = 1.5×；换算回 180 空间再比）：人像方框 `(96,6)-(264,174)`、底板 `(76,134)-(194,180)`（LANCZOS 边 3px）、单格图标 20×19 px（=13×1.5）、OVR/位置中心 x 49.5（=33×1.5）。**180×120 空间下**：OVR bbox `(14,17)-(51,42)` 中心 x 32.5 / 位置 `(17,47)-(50,59)` 中心 x 33.5 / 队徽中轴 33（±0.5 px 是字形侧距）；OVR 字号 46→37（高度 33→25 px）。参考图换算 vs 渲染：OVR bbox `(19,13)-(66,46)`（参考 `(17,13)-(47,46)`，高度/上缘一致，
宽度差是 eFootballStencil 比参考图那种窄数字宽，字高对得上）；位置 `(18,47)-(51,59)`；队徽 34×34；
底板实测 bbox **`(53,92)-(127,120)`**（= 原生纹理的落位，1,958 px）；单格图标 `(82,98)-(95,110)`、两格 `(70,98)-(108,110)`；
`136` 空槽改变 123 px、**彩色 0 px**（灰 `booster_empty`）——语义与 §3.8 一致。
**增能/无增能两态（2026-11-29）**：有增能 → 绿键残留 0、底板区 677/2072 px 有框（开口透明，`plate_mini` 露出）、整框 4,296 px；
无增能 → 换 `void_frame`，底板区只剩 296/2072 px 细边、整框 2,336 px，且不铺 plate。
图标用**原生 104px** `CmnIconBooster_*`（`frames\boosters\booster_{1..5,empty}.png`），由 13px 槽位缩放显示。
**横版层表（2026-11-29 实测，cue4parse `-p '*Variation2022/*_m0*'` 共 2,757 条）**

| 层 | 尺寸 | 实测 | 处理 |
|---|---|---|---|
| `m01` | 180×120 | 每卡 1,304 + agent/设计级；100% 不透明（alpha 有 254 的像素） | 背景，`_flat()` 压不透明 |
| `_` | 180×180 | 45% 不透明，人物方图 | 贴进 `LAND_BOX` 方框（270 画布下 168×168），受 `layout['land']` 的 zoom/dx/dy 控制并**裁在框内** |
| `m06` | 180×120 | **设计级**；`0100/0400/0500/0501/0600/0601` 半透明 10~14%；**`0300` = 100% 纯白**（当遮罩/上色模板）；`0301/0302` 空图；变体级还有 `0100_0/0100_2_m06_lim/0300_0/0500_3_lim/0600_500` | **只叠半透明的**：`_frame_ok()` = alpha>200 的像素占 **2%~70%**；纯白/空图跳过（用户 2026-11-29 定） |
| `m02` | 180×120 | 8 条，多数空图（`0400_32/33/41` 是全不透明纯色） | 不叠 |
| **横版卡框（有增能）** | 180×120 | `T_MiniCardFrame{Epic,Highlight,Trend}`：alpha>0 覆盖 27.9% / 23.5% / 23.5%；**底板开口是纯绿 `(0,255,0)` 色键**（epic 1,173 px / highlight 686 px，bbox 约 (32,95)-(147,119)） | `land_frame_overlay()` 把色键**抠成透明**再染色（同一套 47 行配色表），画在 `plate_mini` 之上、文字之下 |
| 人像遮罩 | 180×120 | `T_MiniCardPlayerImageMask`，bbox **`(64,4)-(176,116)`** —— 正好印证人像方框 112×112 | 参照用（当前按 `LAND_BOX` cover，不单独抠） |
| **横版卡框（无增能）** | 180×120 | `MiniCard_Void_Frame`：10.8% 不透明、**没有色键也没有底板开口**（`frames\minicard\void_frame.png`） | **无增能时换用它**，且不铺 `plate_mini`——这就是「卡框和底板绑定」 |
| 卡种前景 | — | `T_MiniCardFront01..06` 导出全是 **1×1 空图**（这版数据没填，`ST_MiniCardFrontTexture` 有结构无内容） | 不用 |
| `m03` | — | **全库 0 条**（这版没有 m03） | — |

**实现**

- `preview.land_bg(card_id, size)`：`m01`（每卡 → agent → 设计默认）→ `b02` 窗口 → `f01` → 深色；`_flat()` 压不透明（m01 有 alpha 254 的像素，不压会露底）。
- `preview.land_window(size)`：`LAND_BOX` 按画布等比放大。
- `preview.land_frame(card_id)`：先设计级 `_design_frame('<设计>')`（`-p '*Variation2022/<设计>_m06*'` + `_miss()` 负缓存），不行再变体级 `agent_asset(cid,'m06')`；结果按卡缓存 `_LAND_FRAME`。
- `preview.land_preview(card_id, image=None, size=LAND, bg=None, row=None, text=True, frame=True)`：
  背景 → 人物 → **m06 框** → `cardface.decorate_land()`（内部顺序：增能底板 → **横版彩色卡框 `overlay`** → OVR/位置 → 队徽）
  → 增能图标（`render.draw_boosters(...)`，默认原生 104px 套；`icon=` 可切 small/tiny 但不用）。
- 卡框配色走 `render.frame_row(card_id)` / `render.frame_flat(card_id)`（从 `render.render()` 里提出来的公共函数，竖版/横版同色同促销色）。
- `cardface.decorate_land(art, card_type=None, size=(180,120), card=None, frame=None, badge=None)`：**不套**竖版 240×340 卡框蒙版；旧实现里 `decorate(..., row)` 的 `row` 是未定义全局名（一调就 NameError），已修。
- **GUI 常显**：主窗口 1120→**1460×780**，右栏第三列 `land_box`（标题「横版 原生 180×120（1.5× 渲染）」+ 显示倍率下拉 `1×/1.5×`（默认 1×，最近邻）+「保存」（存回原生 180×120）+ 画布 + 说明）；`_poll` 末尾 `_refresh_land(120)`（after 合并）跟**选卡 / 换 `_`** 自动刷新，**没有弹窗、不用点按钮**。窗口没建好时 `_refresh_land` 直接 return。
- 「保存」→ `cards\<卡号>\land_<卡号>.png`（1.5× 渲染后**缩回 180×120**）；CLI `preview.py <卡号> --land` → `land_180.png`。
- **横版人像独立坐标 + 可选联动**（2026-11-29 用户定）：横版有自己的 `layout['land'] = {zoom, dx, dy}`
  （按卡记忆，和 `_l`/`_` 一样存 `_layouts[卡号]`）；拖动=移人像、滚轮=缩放（0.3~3.0）、双击=复位横版。
  **「联动小图 `_`」勾选框默认开**（**v0.5.4 起按钮隐藏、联动常开**）：开着时改哪边都同步
  （`_mirror_layout()` 把 zoom/dx/dy 抄到另一边），关掉就各管各的。
  注意：**出包只写 `_` 的布局**（`layout['_']`），`layout['land']` 只影响横版预览。
  **2026-11-29 实测（v0.5.3）**：`items_for` 是 `(layout or {}).get(槽位名)`，`land` 不是槽位 → 永远读不到；
  容器里的 `_` 与 `face.prepare('_', …, layout['_'])` **逐字节一致**，只改 `land` 出包**一个字节都不变**；
  两边一致时「横版方框视图 vs 成品」平均像素差 0.3~1.6/255（纯重采样），不一致时 **67/255**；
  小图预览与容器里的 `_` **逐字节一致**（同一个 `face.small_canvas`）。两边不一致时出包结果里有一行 `⚠` 提示。
  换算：画布 270×180 下方框宽 168（=112×1.5），因此 `1 显示像素 = 180/168/显示倍率` 个布局单位
  （`_land_unit()`），拖动才跟手 1:1；人像**必须裁在方框内**（`_blend()` 进 112×112 临时层再贴），
  否则放大/拖动会盖到卡面别处。

**验收（2026-11-29，v0.5 数值；不看图也能对）**

- 画布 **270×180**（= 180×120 的 1.5×）、比例 1.5000、整图 alpha 全 255；GUI 保存**缩回 180×120**；
- 人像方框 `(96,6)-(264,174)`；拖动/缩放后的变化**全部裁在框内**（zoom 1.3、dx 40、zoom2+dx-60 三种都验过）；
- OVR bbox `(14,17)-(51,42)` 中心 x 32.5、位置 `(17,47)-(50,59)` 中心 x 33.5、队徽中轴 33（±0.5 px 是字形侧距）；OVR 高度 25 px（原 33）；
- 底板 bbox `(76,134)-(194,180)`（= (53,92)×1.5，LANCZOS 边 3px）；单格图标 20×19 px；两格 `(105,146)-(162,165)` 一带；
- 增能有框：绿键残留 **0**，整框 4,296 px；无增能：`void_frame` 2,336 px、不铺底板；`136` 空槽彩色 0 px；
- 拖动换算：显示 1 px = `180/168/显示倍率` 个布局单位（1× 时 1.0714，拖 10 px → `land.dx=10.71`）；
- 三张卡 `b02` 作小图背景均 180×180 / 100% 不透明；
- 坑：`preview._MISS_FILE` 里 `<设计>_m06` 的旧负缓存要清掉（曾因 `-p` 少尾部 `*` 误记「不存在」）。

**未定（T21，下次接着做）**：

1. **名字 / 星级没画**（横版 UI 上到底有没有、在哪，需要一张游戏内截图或用户指认）。
2. `m02` 里 `0400_32/33/41` 是全不透明纯色，要不要当底板未定。
3. **竖版是否也换原生底板** `UiPlayerCard_Void_Base_Plate_Booster`（240×340，(59,287)-(181,339)）——现在竖版还是用卡框蒙版的梯形突起，问过用户、**等点头**。
4. `layout['land']` 只影响预览、**不进容器**；要不要让横版坐标也能出包（以谁为准）未定。
## 4. 工坊（自制卡）怎么做的

> **2026-12-11 起 GUI 已支持**：`work\ef27-card-redraw\` 的「自制卡」范围键已解锁，
> 槽位是「整卡面 f / 立绘 _l / 小图 _」，给一张图就自动补全 5 层 × 2 目录（`redraw_shop.py`），
> 出包直接写 `~mods\CardFace`。下面这段是它的底层事实（层名/尺寸/两目录）。

1. 整卡面自己烘进 `_l`/`_`/`_b`/`_m`/`f`；
2. 静态设计用一个 **4×4 全透明 Texture2D** `pcw_design_empty_v1` 当设计层，游戏就不叠自己的框/底纹；
3. 动态设计整套自己发：90 个 `<hash>_v`（ManaTexture）+ 影片在 `PCWorkshop_Movies_P.pak`。

## 5. 工具链

> **2026-11-28 起，`preview.py` / `render.py` / `face.py` / `layers.py` / `anim_preview.py` / `usm.py` / `compose_card.py` / `cardface.py`
> 的实现都在 `work\ef27-base\card-render\cardrender\`（同目录还有 `frames\`、`native-layers.json`、`anim-map.csv`、
> `anim-overrides.json`、`native-card-presets.json`、`manifest.json`）。旧路径 `work\ef27-card-redraw\*.py`、
> `work\ef27-card-redraw\tools\{cardface,compose_card}.py` 只是别名垫片（`sys.modules` 替换，属性写入仍生效）。
> 下表已改成新路径；`build.py`、`redraw_ui.py`、`anim.py`、`make_card_face.py` 等「工具脚本」仍在原目录。
> 加卡器发行包也按 `manifest.json` 把这个目录整个带上（`app\render\cardrender`）。**下面 §8 的历史变更表里出现的旧路径，
> 都按这个对应关系理解。**

| 工具 | 作用 |
|---|---|
| `work\ef27-base\mod-pack\` | 通用 `~mods` 打包库（模板克隆 + IoStore 写入）。`pack.py 配置.json`、`--verify` 读容器、`--scan-templates` |
| `work\ef27-card-redraw\tools\build_index.py` | 从容器目录索引生成 `native-layers.json`（38,191 卡的层清单，2.7 MB） |
| `work\ef27-card-redraw\tools\make_card_face.py` | **单卡整卡面**：`<卡号> --bg 底纹.png [--portrait 人物.png] [--extra 透明] [--anim off]` → 包 + 240×340 预览 |
| `work\ef27-card-redraw\tools\batch_card_face.py` | **批量**：`--last 11` 或 `--cards 卡号,...`，每卡按层组合替换，出对照图 |
| `work\ef27-base\card-render\cardrender\compose_card.py` / `cardface.py` | 分层合成 / 卡框与文字绘制（`_CARD_WIDGETS` 控件表在这里） |
| `work\ef27-base\card-render\cardrender\layers.py` | 卡号 → 层可用性（present/editable/reason） |
| `work\ef27-card-redraw\build.py` | 校验槽位 → 出 `~mods` 容器；`--check` / `--revert` |
| `work\ef27-base\card-render\cardrender\preview.py` | 原版层导出、`compare()` 完全渲染、**底图回落链**（f01 → agent f04 → 设计 f04，见 §1.2）、**横版卡**（`land_preview`/`land_bg`/`land_window`/`land_frame`/`LAND_UNIT`/`LAND_BOX`，官方 3:2，§3.12；CLI `--land`） |
| `work\ef27-base\card-render\cardrender\render.py` | 完全渲染：控件表布局、卡框配色、字体、队徽、**国家队矩形国旗**（`flag`/`flag_rect`/`flag_badge`）、普卡版式、星级、增能图标 |
| `work\ef27-base\card-render\cardrender\usm.py` | **USM → 帧**（去封装 + ffmpeg；兼容 ffmpeg 7+ 的 `-fps_mode`，见坑） |
| `work\ef27-base\card-render\cardrender\anim_preview.py` | 动效层解析（`anim-map.csv`）、解码缓存、两段式合成 |
| `work\ef27-card-redraw\anim_player.py` | 独立动态预览窗（`打开动态预览.cmd`），可切层/混合/开关流光 |
| `work\ef27-card-redraw\redraw_ui.py` | 主 GUI（`打开卡面重绘.cmd`，标题取 **v0.10.9**，版本号在 `redraw_common.py` 的 `VERSION`；入口是 103 行薄壳，`App` 由 6 个 mixin + `redraw_common/cards` 组成，见 §8.10）：选卡 → 换槽位图 → 完全渲染预览（含动态背景）→ 出包。小图背景可选 `透明 / f01 / m01 / b02（原生） / 深灰 / 自选`，**v0.4 起默认 `b02`（原生）、b02 缺失依次退 m01 → f01**（`preview.design_layer`：每卡 → agent → 设计默认，cover 进 180×180；没换 `_` 也会把背景垫进小图预览）。选卡列表可按**入库顺序**（`gameplayers.serial` 升/降，2026-11-28 用户要求默认升序）或 OVR 排序；payload 缺 `player_name` 的卡用 `player_editor_names.json.gz`（46,465 条，先 14 位卡号再低 28 位）兜底显示名字。**v0.3**：小图/大图拖动缩放（布局按卡记 + 「复位布局」）、日期角标写进 f09、导出原版时真正隐藏 `~mods`（含子目录）。**v0.4**：横版卡（官方 3:2，原生 180×120 1:1）**常显在主界面右栏第三列**（叠 m06 框，跟选卡/换 `_` 自动刷新，可存 PNG，见 §3.12）；窗口 **1460×780** |
| `work\ef27-card-redraw\redraw_shop.py` | **自制卡（工坊卡）卡面**（2026-12-11）：5 层 × 2 目录 = 10 资源、一张图自动补全；读工坊容器快照取原画（35 ms/卡，缓存）；GUI「自制卡」范围走它（§3.7 第 9 条） |
| `work\ef27-card-redraw\anim.py` | 借现成 USM 换动效（**2026-11-27 试过游戏内不生效**，见坑） |

**卡面渲染已解耦（2026-11-28）**：**唯一实现**在 `work\ef27-base\card-render\cardrender\`
（`preview.py` / `render.py` / `face.py` / `compose_card.py` / `layers.py` / `anim_preview.py` / `usm.py` / `cardface.py`
+ `frames\` + `native-layers.json` + **`anim-map.csv`（9,862 行层名换算表）/ `anim-overrides.json` / `native-card-presets.json`（571 条预设）**），
同目录 `manifest.json` 是打包清单。cue4parse 位置可用 `EF27_CUE_TOOL` 覆盖（打包后指向 `app\`）。
旧的 `work\ef27-card-redraw\{preview,render,face,layers,anim_preview,usm}.py` 和
`work\ef27-card-redraw\tools\{cardface,compose_card}.py` **只剩别名垫片**（`sys.modules[__name__]` 替换，属性写入照样生效），
老脚本 `import preview` 不用改。**以后改渲染逻辑只改 `cardrender\` 里的那份**。
加卡器与换卡面工具都从这里取：`import cardrender as cr`（`cr.static_card/anim_frames/skip_static_for/…`）。

**给加卡器的三个可选参数（2026-11-28 加，向后兼容，别删）**：
`render.render(..., row=None)` 外部注入展示信息（不传才查 `gameplayers`——加卡器预览的卡还没入队）；
`preview.compose_layers(..., row=None)` 透传给 `render`；`preview.fetch_orig(..., hide_mods=True)`
（`False` 时不动 `~mods` 的 `CF_*` 改名，游戏开着时用）。加卡器的「高精度模拟」
（`addcard.render_high_res()`）就靠这三个参数复用本工具，没有复制代码。
**动态背景**同理直接 import `anim_preview`：`background_layer()`（没有背景层退回 `overlay_layer()` 的 f10）→
`frames(layer)` → 底座 `compose_layers(text=False, full=False)` + `composite_behind(base, frame, person_mask)`
→ 每帧 `render.render()`；15 fps，75 帧首合成 1.7~3.6 s。`usm.py` 需要 `ffmpeg`（PATH 或 `EF27_FFMPEG`）。

模板（`work\ef27-base\mod-pack\templates\`）：`design_f01`(BGRA8 240×340)、`card_l`(BC7 240×340)、`portrait_small`(DXT5 180×180)、
`portrait_large`(BC7 240×340)、`skill2160/1080`、`coach`。空纹理同理用 `design_f01` + 4×4 全 0 图。

配置：`anim-overrides.json`（动效层例外，如 `89133187865943 → 0501_f10_v`）、
`m01-orientation.json`（**已废弃**，m01 半张规则作废后不再被调用）、`design-fallback.json`（哪些设计码允许借 `<设计>_0_f04`）、`skip-static-bg.json`（按卡种开/关静态底）、`frames\boosters\booster-grades.json`（**已生成**：418 条 id→图标档位，由原生 category 生成，见 §3.8.2）、
`frames\boosters\booster-catalog.json`（**数据，非配置**：471 条增能定义，见 §3.8.1）、
`frames\promo-colors.json`、`frames\kind-colors.json`；`settings.json` 已废弃；运行期 `error.log` 记预览异常。

## 6. 标准流程

**换一张卡**：① 算设计码/agent → 查 `native-layers.json` 看实际层 → ② 出素材（底纹 240×340、人物透明底、角标可选）
→ ③ `make_card_face.py`/`batch_card_face.py`/主 GUI 出包（`<名字>_P`）→ ④ 退游戏后复制 `.pak/.utoc/.ucas` 到 `~mods\` → ⑤ 重启验收；回滚 = 删 3 个文件（共享层一起恢复）。
GUI 的「一键还原」= `build.installed_all()/revert_all()`，删 `~mods\CardFace` 下**所有** `.pak/.utoc/.ucas`；游戏必须完全退出，不碰暂存 `cards\`。

**只想看效果**：主 GUI 或 `打开动态预览.cmd`；`anim_preview.py <卡号> --mode '背景（人物遮罩）' --out 目录` 可批量出对照图。

## 7. 坑与边界

- **只有 1,933 张卡（`0300`/`0301`/`0501`）能整卡面自制**；其余卡只有人物层，框/底纹来自共享设计/材质。
- **有卡无图**：少数新卡（`89139361874801` 亨利、`89138019852950` Baggott）在容器里 0 条卡面资源，补整套层也不生效 → 纹理层无解，只能走数据层。
- **容器名不能超过 18 字符**（2026-11-28 同卡 A/B）：`CF<后6位>_P`(10)✅、`CF<14位卡号>_P`(18)✅、`CF_<14位卡号>_P`(19)❌；
  19 在 `0100` 与 `0501` 两种卡上都失败 → 与卡种/层无关。只影响 `container_id`（`CityHash64('/PCWorkshop/'+名字)`）。
  例外：`~mods` 里 `PCWorkshop_Models_P`(19)、`PCePatch_KitsBadges_P`(22)、`EfTheme_ChampionsLeague_P`(24) 能加载（未解释、暂不深究）。
  默认命名 `CF<卡号后 6 位>_P`，`--name` 一律 ≤18。
- **装包必须完全退出游戏**：`~mods` 只在启动时扫描；运行中拷进去不生效且文件被占用删不掉（连装三次“没反应”就是没重启）。
- **`~mods` 支持子目录**：`~mods\CardFace\` 里的容器照样加载；容器名长度限制照样适用。
- **导出「原版」前必须藏好自己装的包（2026-11-29 v0.3 修的两个坑）**：`_hide_own_mods()` 要把
  `CF*_P` 临时改名成 `.disabled`，否则 cue4parse 会把 mod 当原版导出来。旧代码 `glob('CF_*')`，
  但真名是 `CF<6位>_P`（**CF 后面没有下划线**）→ 一个都匹配不上，等于从没隐藏过；而且只扫
  `~mods` 根目录，实际包在 `~mods\CardFace\`。现在递归 + 正则 `^CF_?\d+_P\.(pak|utoc|ucas)$`
  （兼容老 `CF_xxx_P`，不误伤作者包）。**症状**：装过包后「原版」栏显示的是 mod 图
  （日期角标就是这么"被改掉"的）。`orig-cache` 加了版本标记 `_cache_version`
  （`2026-11-29-modhiding`），旧缓存一次性作废重导（每卡首次 2~4 s）。
- **容器名/资源路径别手改**：`_` 小图只有 `Variation2022/<卡号>_` 一条（`0501` 卡没有 `Thumbnail/Player/` 版本）；
  普卡的小图反而**只有** `Thumbnail/Player/<卡号>_`（`fetch_orig` 已两处都抓）。
- ~~**m01 的镜像规则只对「每卡 m01」成立**~~ → **作废**（2026-11-28 用户更正）：m01 不进大卡面，整条镜像逻辑已从 `compose_layers` 移除。
- **m01 ≠ 小图背景（2026-11-29 更正）**：`m01`（180×120、100% 不透明）是**横版卡（官方 3:2）的头像背景**；
  列表小图（180×180）的原生背景是 **`b02`（240×340，内容固定右上 `(89,11)-(229,152)`）**。
  工具里「小图背景」默认 m01 是作者吹雪的做法（能用、非原生），详见 §3.6.1；要改原生走 T19。
- **斜排方向**：`rotate(-angle)` 才是左下→右上。
- **借现成 USM 换动效 = 无效**（2026-11-27）：把 FileManaMovie 里的明文 `PlayerCard/<层>.usm` 改成另一个等长文件名，包结构和字符串都验过，游戏内动效没变。
  下次要么确认 ManaTexture 的 import 解析，要么改走 `.pak` 直接替换 usm。
  → ~~**2026-11-29 三种 ManaTexture 写法全部黑屏，import 解析这条也断了，只剩 `.pak`（[§8.13](HISTORY.md)）**~~：
  那批测试用的 pak **不合法**（详见 [卡面历史记录](HISTORY.md)），所以「黑屏」不能归因到 ManaTexture 路线；不过**也不需要再试** ——
  合法的 `.pak` 直接覆盖 `*.usm` 已于 2026-11-29 晚打通（[§8.14](HISTORY.md)）。
- **cue4parse 两个坑**：① `-o` 相对路径相对它自己的 cwd，一定传绝对路径；② 并行导出时 `.uasset` 与 `.usm` 同 stem 会互相占用报 IOException。
- **不要手工 `Move-Item` 成品容器**：`~mods` 里被映射的文件移动会失败且可能丢文件（丢过两个包）。要挪就「复制 → 校验 → 再删源」。
- 测试包统一 `ZZ`/`CF`/`BatchFace` 前缀，验收完就删。
- **2026-11-28 迁移到 `cardrender\` 的坑**（下次搬目录必看）：
  ① 只搬了 py，漏了**数据文件** `anim-map.csv`（9,862 行层名换算表）和 `anim-overrides.json` →
     动效层全部落到兜底规则、每张卡“动效都错了”；补文件后立刻恢复。
     同时 `anim_preview.all_layers()`、`usm.fetch_layer()` 原来 `import anim`，包里没有 `anim.py` →
     已在共享库里改成自带的 `list_movies()` / `_export_files()`（用 `EF27_CUE_TOOL` + `EF27_CARD_KEY`），**别再 import anim**。
  ② 拷贝脚本把 `face.py` 覆盖成了别名垫片、原文件又没备份 → 只能按调用点重写
     `bg_canvas/portrait_canvas/small_canvas/prepare`。搬家前先 `Copy-Item` 备份，再改原文件。
- **打包/嵌进别的工具时 `ROOT` 会指错（2026-11-29 实测坑）**：`cardrender\` 的 6 个模块都是
  `ROOT = Path(os.environ.get('EF27_GAME_ROOT') or HERE.parents[2])`。放在仓库里 `parents[2]` 正好是仓库根；
  一旦被复制进发行包的 `app\cardrender\`，往上 2 层变成**包目录**，`cue4parse -i <ROOT>/game` 就指向不存在的目录
  → 退出码 1 → 调用方**静默退回低精度**（v1.6 加卡器包就是这样，用户以为有高精度预览）。
  嵌入方必须在 **import cardrender 之前** 设 `EF27_GAME_ROOT=<游戏根>`（加卡器的 `_setup_render_env()` 就干这个）。
  `CUE_TOOL` / `ORIG` / `EMBLEMS` / `ANIM` / `ART_CACHE` 同样走环境变量覆盖。
  **老式顶层 import 的坑（2026-11-29 加卡器 v1.7 二次打包踩到）**：`cardrender/__init__.py` 会把
  `preview/render/cardface/anim_preview/usm/...` 注册成**顶层模块名**，所以 `import cardface` 能拿到库里的那份；
  但**必须先 `import cardrender`**。如果嵌入方先 `sys.path.insert(0, 别的目录)` 再 `import cardface`，
  Python 会先命中那个目录里的**兼容垫片**（`work\ef27-card-redraw\tools\cardface.py` 之类），垫片又把实现指回开发目录 →
  发行包静默用回 `work\`。正确写法：`redraw_modules()`（或 `import cardrender`）→ `from cardrender import cardface`。
- **ffmpeg 与 USM 的版本坑**：ffmpeg 7+ 删了 `-vsync`（改 `-fps_mode passthrough`），
  `usm.decode()` 现在先 `-vsync 0`、失败自动重试 `-fps_mode`；开发机老 ffmpeg 与包内 ffmpeg 9 都实测能解 105 帧/0.3 s。
  最小可分发集合 = Shotcut 的共享构建 34 个文件（87.5 MB，zip 约 31.6 MB），清单见 `work\ef27-base\card-render\ffmpeg-files.txt`；
  Shutter Encoder 那套要 120 MB，别用。

## 历史记录

这里保留了 v0.3–v0.8.6 的详细实测、验收与版本改动记录。详见 [HISTORY.md](HISTORY.md)。

## 9. 相关

| 任务 | skill |
|---|---|
| 卡种判定 / 选图优先级 / 槽位分工 / 分族 | `ef27-card-types-render` |
| 原生容器原地改（A 路线）/ `~mods` 原理（B 路线） | `ef27-official-card-route` |
| 加卡器（把卡加进存档） | `ef27-add-card` |
| 容器格式/块表/AES | `ef27-container-format` |


---

## 归档：ef27-card-types-render SKILL.md（2026-12-12 重构时从 SKILL.md 移入）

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


---

## 归档：ef27-card-art-tool SKILL.md（2026-12-12 重构时从 SKILL.md 移入）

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

## 2026-12-12 · 工坊卡动效走 PlayerCard + filenameConvTable（A/B 实机确认）

- 工坊卡（agent≥4000）影片在 `~mods\PCWorkshop_Movies_P.pak`，挂载 `Movies/PlayerCard/`，条目名是哈希
  `c<12hex>_v.usm`；映射来自 cpk 的 `common/etc/playercard/filenameConvTable.csv`。
- 自编 agent（0501+4003）加两行表项后实机播放 4085 那期 BT 动效；不加（4004）不动。
- 静态：`<设计>_<agent>_f04` 直接命名可生效（0501+4001 有齿轮框）；自绘半透明 f04 / 自绘 f09 未显示，待查。

## 2026-12-13：卡框规则与 f04 两种形态（实机 A/B 定稿）

- 卡 89041651530050（0500/4026/162114，全字段测试卡）实验：
  - 只给 5 层（`_`/`_b`/`_m`/`_l`/`f`）→ 大图、横版**都没有卡框**；
  - 补 `Variation2022/0500_4026_f04`（240×340）+ `0500_4026_m06`（180×120）→ **两个框同时出现**。
  结论：卡框 = 按 `<设计>_<agent>_<f04|m06>` 字面命名的两个资源，游戏不借设计级、也不是 UI 画的。
- f04 分「带中心花纹」与「纯环」：`0500_0_f04` 中心 1/3 不透明 27.9%（就是用户说的“半空纹”），
  `0501_0_f04` 60.9%（BT 齿轮）；纯环候选 `0500_316/318_f04`（中心 0%、98.5% 透明）等。
  判据：PIL 读 alpha，中心 1/3 区域 alpha>200 占比必须为 0。
- 更正 §2「0500_0_f04 中心 alpha=0」——实测不是 0；更正 §6 哈希格式（`c` + 11 位 hex = 12 字符）。
- 图片资源选择（f04/m06）后续放 GUI：下拉只列纯环 + 实时预览；CLI 只保证给定文件正确写入。
