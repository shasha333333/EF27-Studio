# 网关完整性校验绕行实验记录（2026-12-10）

## 结论（已验证到「进大厅」）

**网关的 dt870 完整性校验可以通过同步更新登记哈希绕过**，不需要复刻网关、
不需要改 `pc_ growth_gateway.pyd`、不碰 `release-*`。

- 改包：`game\cpk\dt870` 的 CoachLink 565 关键风格 4→18（`coach_link_edit.py --edit-link 565 --tgt-style 18`），
  包大小 36,816,896 → 36,818,944，SHA256 `a49b2b44…` → `1aae9e48…`。
- 同步到：`Download\dt870`、`releases\d129…\dt870` 三份完全一致。
- 登记哈希改动（两处，均**不在** `release-startup.txt` / `release-manifest.json` 清单里）：
  - `data\gateway\pc-installed.json` → `live_cpk_sha256`
  - `data\studio\pc-native\releases\d129…\manifest.json` → `live_source_sha256` / `live_cpk_sha256` / `live_cpk_bytes`
- 结果：启动无「需要更新」提示，**进入大厅**；`Download\dt870` 保持新哈希，没有被重下。

## 备份 / 回滚

`_data\backups\dt870-hash-test-20261210-205640\`（三份 cpk + 两份 json + version.bin + `rollback.ps1`）。

## 顺带拿到的两个可复用事实

1. **启动器的 8086 占用检查只看 `/health` 的 `app/version` 等字段**：用真实 `/health` 响应回放
   即可让启动器接受外来网关（游戏能启动）。`launch_challenge` 它不校验。
2. **客户端 gate 请求是 AES256 定长密文**（`pes-custom-encrypt: AES256` + gzip），
   空 body 返回 400 `请求长度无效`；`/pc/launch-session` 是明文 JSON `{"proof": ...}`。
   `pc_growth_gateway.pyd` 是 loader 桩（`No module named '_pc_growth_gateway'`），
   说明完整复刻网关需要先逆这套加密，成本高。

## 待验证 / 下一步

- 2026-12-10 21:2x 实测：**CoachBooster 944 的 amount 2→5 在游戏里生效**（cpk 表数据通路打通）；
  **CoachLink 957 的核心风格 4→18 也生效**（游戏内联动变成自由侧翼→偷猎者）。
  判别实验：dt200 改回 2、dt870 留 5，游戏仍显示 +5 → **客户端读 dt870**。
- 联动文案按 id 写死，改表不改文字；判据看触发条件/行为。
- 工具：`work\ef27-coach-link\live_publish.py`（同步三份 cpk + 两处哈希登记）、
  `work\ef27-coach-link\set_link_live.py`（一条命令写联动并发布）。
- 编辑器 `Trians\efb27-player-editor\editor.py`「替换心有灵犀」新增「自定义联动…（写入 cpk）」。
- 官方更新会覆盖 cpk，届时需重做（备份保留）。
