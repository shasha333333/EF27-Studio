# EF27-Studio TODO

> 唯一待办清单；状态以代码与验证结果为准。skill 统一修改时再同步旧路径。

## 迁移后收尾

- [ ] 统一更新 `docs\` 与 `.dsh\skills\` 中的旧路径（`work\ef27-*` → `src\tools\*` / `src\shared\base`）
- [ ] 重新打包并验证三个发行包（加卡器、卡面重绘、教练修改器），产物放 `dist\`
- [x] 球员工坊发行打包脚本与包内校验（已带 `retoc.exe` + `templates_v3`，接入 Studio Release；待发版）
- [ ] `src\research\` 历史探针按需恢复路径（当前仅存档）

## 球员工坊卡面槽位

- [ ] 大图卡框 f04 填错（曾用 `0601_366_f04`，近全透明、游戏内不显示）
- [ ] 横板卡框 m06 填对但游戏内不显示
- [ ] 小图背景 b02、横板背景 m01 未填（f01/f09 也未写）
- [ ] 修完重打 `~mods\CardFace` 并游戏内复验
- [ ] 工坊 conv 改表独立验证（`filenameConvTable.csv` 两行映射）

## 冻结 / 暂不动

- 教练第三增能槽（未定位，先别猜）
- movie-pack 影片包（冻结，不迁；工坊动效走 conv 映射已有影片）
