# add-card 变更记录

## 1.20

- 存档备份改为共享机制：写入前备份 `backups\my-team-<时间>.sqlite3`（含 `-wal`/`-shm`），按统一配置保留最老初始 1 份 + 最新 2 份（此前保留最近 10 份）。

## 1.19

- 发行 ZIP 改用 Studio 统一命名：`养成版{edition_version}--{tool_name}{version}@{author}.zip`。

## 1.18

- 界面新增「加入并一键满级」按钮，位于「加入选中」右侧；加卡后自动调用一键满级。

## 1.17

- 新增一键满级：按 `growth-card-previews.json` 的 `maximum` 写满级等级、经验曲线、能力数组和 `careerplan` 加点记录；`--max-level`（加卡器新增）/ `--max-level all`（存档全部）/ `--max-level 卡号...`（指定卡），GUI「更多」菜单同入口。缺少满级预览数据或基准不一致的卡会自动跳过。

## 1.16

- 动效帧缓存改为 WebP（保留透明通道），并新增动效缓存 768 MB、`art-cache` 64 MB 的大小上限与按时间淘汰；解码后清掉 `anim\src` 原始导出。

## 1.15

- 修复发行包解压在浅层目录时共享渲染库计算 `HERE.parents[4]` 越界（`IndexError(4)`）；开发环境仍定位 Studio checkout，发行包改从游戏根环境变量解析路径。

## 1.14

- 发行包显式绑定已配置的 cue4parse/ffmpeg 到检测到的游戏根目录，避免从发行目录推导开发路径时解析错位。
- 记录内置动效表回退原因和完整静态渲染异常类型，便于诊断发行环境问题。

## 1.13

- 启动时在共享底座 runtime_map 中只读提取游戏 CPK 的 filenameConvTable：dt200 + Download 下 dt*.cpk，后者覆盖前者；按 CPK 大小/mtime/包集合变化自动重建本地缓存。
- 保留本机 CPK 中的定制映射；读取失败时回退到内置 anim-map.csv，并在界面提示“正在使用旧表”。
- 内置回退表已用修复后的 update_anim_map.py 重建，排除 `0601_2030_f02`、`0601_2030_f02_v`。
- 依赖声明加入 native_cpk；打包排除 `*.bak*`。

## 1.12

- 纳入 Studio 统一 Release 流程（release.json、staging、ZIP 解压校验、manifest、git tag）。
- 打包脚本不再读取旧 dist 里的诊断脚本或运行截图；包内诊断脚本只来自仓库源码。
- 打包脚本的源码字符串替换改为严格校验：未命中或命中多处即失败。
- 其余业务行为不变。
