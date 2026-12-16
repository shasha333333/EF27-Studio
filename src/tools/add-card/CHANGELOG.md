# add-card 变更记录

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
