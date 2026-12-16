# EF27-Studio TODO

> 唯一待办清单；状态以代码和验证结果为准。其他文档只链接本页，不另维护待办。

## 文档 / 迁移收尾

- [x] 统一更新现行 `docs\`、`.dsh\skills\`、工具 README 中的旧路径（`work\ef27-*` → `src\tools\*` / `src\shared\base`）
- [x] 四个工具发行打包与正式发版：add-card 1.15、card-redraw 0.12、coach-editor 0.5.1、player-workshop 0.12（产物在 `dist\`）
- [x] SKILLS / AGENT / README / TODO 文档重构落地
- [x] 统一存档备份机制：共享 `save_backup.py` + `save-backup.json`（写前快照，保留最老初始 1 份 + 最新 2 份），接入 add-card / coach-editor / player-workshop
- [ ] `src\research\` 历史探针按需恢复路径（当前仅存档）

## V3 状态待补

- [ ] 卡面重绘本体在 V3 的游戏内挂载复验

## 球员工坊 · 卡面槽位

- [ ] 大图卡框 f04 填错（曾用 `0601_366_f04`，近全透明、游戏内不显示）
- [ ] 横板卡框 m06 填对但游戏内不显示
- [ ] 小图背景 b02、横板背景 m01 未填（f01/f09 也未写）
- [ ] 修完重打 `~mods\CardFace` 并游戏内复验
- [ ] 工坊 conv 改表独立验证（`filenameConvTable.csv` 两行映射）

## 球员工坊 · 批次 2（未完整验收）

- [ ] `Draft.original` / changed-only `edit_payload` 的真实 GUI 保存验证
- [ ] 组件 edit + apply 重放验证
- [ ] 批次 2 整体不得标记完成（批次 1 已完成）
- [ ] **P0**：`EF27_CARD_LAB_SIMULATION=1` 会旁路真实 `game_running()`；未加路径边界前禁止在 live 环境使用

## 球员工坊 · 功能待办（原 README §待办）

- [ ] 卡面设计层 f04/m06 做成 GUI 可选 + 预览（f04 只列纯环；规则见卡面文档）
- [ ] 自制卡预览逻辑问题：`core\shop.py` 的 `compare / land_preview / small_preview` 与 `main.py` 的 `_ART_ALIAS`
- [ ] GUI 草稿流程接入已验证的完整路线（5 层 + f04/m06 + conv 两行 + 影片 pak）
- [ ] 多草稿支持（当前只支持一张）
- [ ] 自绘半透明 f04、自绘 f09 游戏内不显示的原因待查
- [ ] AI 比赛风格写记录位与 payload 都不显示，继续查第三个读取位置
- [ ] 跨 person 的 3D 脸：`facemodel.py` 增加 `--face-from`
- [ ] 头模可视化预览与真正的脸模注入（GUI/CLI 目前只给参数）

## 卡面重绘（原 TODO，合并待确认）

- [ ] 横版逻辑：工坊卡横版到底是 `_` 拉伸还是 112×112 方框，需实机 A/B；同时确认 `_m` 资产写什么
- [ ] 利物浦 / 曼联系列卡面渲染缺元素，按原排查清单补数据或改渲染
- [ ] 自制卡 GUI 出包游戏内验证（CLI 出包已有记录）
- [ ] 清完以上三件后恢复自制卡范围开关并按原验收清单复跑（详见 `docs\archive\card-redraw-待办-2026-12-11.md`）

## 冻结 / 暂不动

- 教练第三增能槽（未定位，先别猜；不要自行改槽位模型）
- movie-pack 影片包（冻结，不迁；工坊动效走 conv 映射已有影片）
