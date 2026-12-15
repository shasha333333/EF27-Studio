# add-card 变更记录

## 1.12

- 纳入 Studio 统一 Release 流程（release.json、staging、ZIP 解压校验、manifest、git tag）。
- 打包脚本不再读取旧 dist 里的诊断脚本或运行截图；包内诊断脚本只来自仓库源码。
- 打包脚本的源码字符串替换改为严格校验：未命中或命中多处即失败。
- 其余业务行为不变。
