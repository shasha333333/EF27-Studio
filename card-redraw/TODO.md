# 卡面重绘 v0.11 · 待办（2026-12-11 用户指定）

> 自制卡范围按钮已按用户要求**灰显**（`redraw_common.CUSTOM_SCOPE_ENABLED = False`）。
> 下面三件清完 → 把它改回 `True`，再按 §「验收」跑一遍即可恢复。

## 1. 横版逻辑仍需完善

现状：`redraw_shop.land_preview()` 直接转官方 `preview.land_preview()`（`m01`/`b02` 底 + 右侧 112×112 方框 +
`m06` 框 + OVR/位置/队徽），`layout['land']` 可拖缩。

要定的点（都要**实机 A/B**，别凭代码猜）：

- 工坊卡横版到底是不是「`_` 拉伸填满」？之前两次判断相反：一次说游戏直接拉伸，一次对照加卡器说不是。
  判定方法：装一张自制卡，横版和竖版并排看人物比例；再对比 `_m`（175×180、37% 透明）在游戏里出现在哪。
- 有结论后二选一：走 112×112 方框（当前）或走 fill 拉满（`preview.land_preview(..., fill=True)` 的代码还在）。
- 顺带确认 `_m` 资产该写什么（当前 = `_` 的方图副本）。

## 2. 红军（利物浦）和曼联系列卡面渲染不完全

现象：这两类系列的卡面在预览里缺元素/不对（用户 2026-12-11 口头报，未给具体卡号）。

排查顺序：

1. 各取 2~3 张代表卡（`code` / `agent` / 期次不同），`preview.fetch_orig` 看实际层：
   有没有 `f01`/`f04`/`m01`、`f01` 是不是纯黑占位、设计层能否回落；
2. 卡框配色：`render.frame_row()` → `cardface.palette4_row()` 是否命中；没命中会退 `_0_0`，
   表现为**框色不对/缺花纹**；
3. 促销配色：`frames/promo-colors.json` 有没有该系列（利物浦红/曼联红）的 `<子类>_<agent>` 条目；
4. 队徽：`render.emblem()` 能不能取到俱乐部徽（本地只有巴萨一枚，其它可能回落国旗或空）。

补数据优先于改代码：先补 `palette4` / `promo-colors` / 队徽资源，再考虑渲染分支。

## 3. 自制卡出包未实测

**2026-12-11 进展**：出包这段通用逻辑放在 `work\ef27-base\libs\facepack.py`（一套 5 层 → 10 个资源，尺寸原样），
已用它给工坊 CLI 造的 `89055610056649`（模板 Kane `89055610058935`）出包并装进 `~mods\CardFace`：
`cue4parse -l` 命中 10 条、导出对比与原卡逐像素一致。**还没进游戏看显示**，GUI 出包也没测。

现状：`redraw_shop.make_container()` 生成 10 个资源（5 层 × 2 目录）写 `~mods\CardFace`，
`derive(images, layout)` 会把拖拽/缩放烘进像素。**GUI 这条还没进游戏验证过**。

验收步骤（GUI 那条）：

1. 造一张已知卡号的卡（`work\ef27-player-workshop\工坊CLI.cmd add ...`，卡号必须在 cpk 主表里）——已有：`89055610056649`；
2. GUI「自制卡」范围（暂时灰显，验证时先打开开关）→ 选图 → 出包；
3. `cue4parse -p "*<卡号>*"` 应命中 10 个资源、`Total assets` +10 —— CLI 这条已过；
4. 重启游戏：竖版大卡 / 小图 / 横版依次看，确认与预览一致（尤其拖拽位置、跨目录两份是否都生效）；
5. 回滚：「卸载本卡修改」，或 `python -B work\ef27-base\libs\facepack.py --card <卡号> --revert`。

## 验收（清完上面三件后）

- `CUSTOM_SCOPE_ENABLED = True`，GUI 里切「自制卡」正常；
- `python -B work\ef27-card-redraw\.tmp\check_pack_anchors.py` 通过；
- 官方卡回归：随机 3 张官方卡预览/出包/还原正常；
- 更新 `redraw_common.VERSION`（0.11 → 0.11.x 或 0.12）与 skill `ef27-card-face` 的 HISTORY。
