# ef27-card-pool 历史记录

> 旧版 SKILL.md 与合并进来的内容都归档在这里；SKILL.md 只留当前规则。


---

## 归档：ef27-card-pool 旧 SKILL.md（重构前全文）（2026-12-12 重构时从 SKILL.md 移入）

---
name: ef27-card-pool
description: ef27offline 卡池数据：入池、新建池、相关表结构与事务验证。
whenToUse: 要往招募池里加卡、新建/改卡池（人数/价格/放回/权重）、查某张卡在不在池里，或排查「入池后游戏里看不到/加进去的卡不认」时。
---

> 技能目录：[`../README.md`](../README.md)。遇到跨领域问题时按目录中的职责边界选择主文档。

# 卡池（入池 / 建池）

> 来源：别人给的《自制卡和卡池.md》（2026-11-25，据其自述已在作者发行版上验证）。
> **原文副本**：`.dsh\skills\ef27-card-pool\自制卡和卡池-原文.md`（9,734 B，SHA256 `F87FACE216EBA178663AFE8E2CD498662C11D2379652E0EC87C677A66D30C431`，2026-11-25 收录；
> 腾讯文档原路径在 `D:\Arthur\Documents\Tencent Files\...\FileRecv\`，容易被清理，所以留在 skill 目录里，改前先看原文）。
> 本机核对过：`growth_pools` / `growth_members` / `growth_state` 字段、8 个池、11,425 条成员、`excluded_catalog_ids` 6 条，与文档一致。
> **真正跑过入池脚本的是对方，不是本机**，第一次用请先 `preview`。

## 1. 先分清两条路

| 目的 | 需要什么 |
|---|---|
| 把**已有卡**放进已有池 / 新池 | 完整卡号 + 原版池里的候选 payload + 目标池 ID → 改 SQLite（本文做法） |
| 做**全新卡号 / 换一套卡面资源** | 原卡与同期素材 + 和当前版本匹配的 CPK/IoStore 编译流程 + 作者登记方式（`data/gateway/pc-installed.json` 的 `release` 指向的目录、`manifest.json`、`players.json`）。**单靠发行包里的 SQLite 造不出新卡号**（见 `ef27-official-card-route`） |

## 2. 核心语义：`serial=0` 只属于「池候选」

- **完整卡号**标识一张具体版本的卡；同球员不同版本卡号不同。
- `growth_members.payload`（池候选）里 `gameplayer_id.serial` **必须是 0**，这是候选格式的一部分（原版脚本会校验，非 0 直接拒绝）。
- `gameplayers`（已持有实例）里 `gameplayer_id` **必须等于** `{"id": 卡号, "serial": 该行的 serial}` —— 本机实测原生 68/68 一致。
  反过来（把候选 payload 原样当实例写进去、serial 留 0）就会出现「卡能显示但升不了级」，网关日志：
  `pc_growth_training.py:96 level` → `pc_growth_store.GrowthError: 该球员尚未签下`。
  加卡器 v0.5.1 已按这条修好，详见 `ef27-add-card` 的「坑」。

## 3. 数据源

| 路径 | 用途 |
|---|---|
| `release-manifest.json` | 发行清单。**游戏/启动器的完整性校验依据**（比对新增/改动的文件） |
| `game/cpk/dt200_console_all.cpk` | PC 基础数据（球员/模板） |
| `game/cpk/dt870_console_win.cpk` | PC 实时更新数据（含 `PlayerDeleteList.bin` 删除表） |
| `data/gateway/growth-catalogue.json` | 卡池目录来源；**原版同步/更新可能重建库里的名单** |
| `data/gateway/my-team.sqlite3` | 本机进度库（入池就改它） |
| `python/python.exe` | 跑脚本用，只用标准库 |

CPK 成员名（要核对卡号时用）：`common/etc/pesdb/Player.bin`（卡号/能力/位置/技能）、`PlayerVariationDetail.bin`（版本信息）、`PlayerDeleteList.bin`（排除）、`playercard/filenameConvTable.csv`（卡面资源名）。

## 4. 三张表

| 表 | 字段 | 说明 |
|---|---|---|
| `growth_pools` | `id, agent_id, name, activity, enabled` | `agent_id` 唯一；`activity=0` = 普通金币池；`enabled=1` 启用 |
| `growth_members` | `pool, card, payload` | `pool` = 池 id；`card` = 完整卡号；`payload` = **候选** JSON（`serial=0`） |
| `growth_state` | `key, value` | `pool-settings:<池ID>` 存抽数/价格/放回/权重等规则 |
| `managed_cards` | `card_id, payload, …` | 候选目录，可核对卡号/卡型/载荷 |
| `excluded_catalog_ids` | `card_id, reason` | 原版排除名单（被排除的卡不要入池） |
| `gameplayers` / `growth_consumed` | `(id, serial)` / `(pool, card, acquired_at)` | 已持有实例 / 抽取记录。入池只改候选，不动这两张 |

`pool-settings` 的真实记录比最小示例多字段，实测有：
`banner`、`banner_file_c_name/d_name`、`cover`、`description`、`draw_counts`、`draw_prices`、`pack_uuid`、`pc_default_level`、`replacement`、`weights`、`shared-resource-groups` 等。
`draw_counts` 的每个数量对应 `draw_prices` 的一个键（如 `[1,10]` ↔ `{"1":0,"10":0}`），`replacement` = 是否放回，`weights` 按卡号给权重。

## 5. 入池：从原版源池复制一张卡（先 preview）

在养成版根目录开 PowerShell，**先退出游戏和网关**。下面的脚本默认只预检；确认输出后把 `$Mode` 改成 `apply`：
写入前会 `backup` 出一份 `my-team.before-<时间戳>.sqlite3`，再单事务插入并做 `integrity_check`。

```powershell
$SourcePool = '原版源池ID'      # 例如 attack / midfield / defence / pack-xxxx
$TargetPool = '目标池ID'
$CardId     = '完整十进制卡号'
$Mode       = 'preview'         # 确认后改 apply
@'
from contextlib import closing
from datetime import datetime
import json, sqlite3, sys
from pathlib import Path

source, target, card, mode = sys.argv[1:5]
if source == target or not card.isdecimal() or int(card) <= 0:
    raise SystemExit("源池/目标池/卡号不对")
db = Path("data/gateway/my-team.sqlite3").resolve()
uri = db.as_uri() + ("?mode=rw" if mode == "apply" else "?mode=ro")

def candidate(conn):
    if not conn.execute("SELECT 1 FROM growth_pools WHERE id=?", (target,)).fetchone():
        raise SystemExit("目标池不存在")
    if conn.execute("SELECT 1 FROM excluded_catalog_ids WHERE card_id=?", (card,)).fetchone():
        raise SystemExit("该卡已被排除")
    row = conn.execute("SELECT payload FROM growth_members WHERE pool=? AND card=?",
                       (source, card)).fetchone()
    if not row:
        raise SystemExit("源池里没有这个卡号")
    p = json.loads(row[0]); ident = p.get("gameplayer_id") or {}; params = p.get("parameters") or []
    if (ident.get("id") != int(card) or ident.get("serial") != 0
            or len(params) != 147 or any(type(v) is not int for v in params)
            or not isinstance(p.get("level_info"), dict)):
        raise SystemExit("候选 payload 格式不一致")
    if conn.execute("SELECT 1 FROM growth_members WHERE pool=? AND card=?",
                    (target, card)).fetchone():
        raise SystemExit("目标池里已有这张卡")
    return row[0]

with closing(sqlite3.connect(uri, uri=True)) as conn:
    payload = candidate(conn)
    print("计划加入", card, "->", target)
    if mode == "apply":
        backup = db.with_name("my-team.before-%s.sqlite3" % datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
        with closing(sqlite3.connect(backup)) as copy:
            conn.backup(copy)
        with conn:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute("INSERT INTO growth_members(pool,card,payload) VALUES(?,?,?)",
                         (target, card, candidate(conn)))
            if conn.execute("PRAGMA integrity_check").fetchone() != ("ok",):
                raise RuntimeError("完整性检查失败")
        print("已写入；备份", backup.name)
'@ | & .\python\python.exe -B -X utf8 - $SourcePool $TargetPool $CardId $Mode
```

## 6. 新建金币池（三张表一个事务）

先查 `growth_pools` 与 `agents` 排除 `agent_id` 冲突，再起 `:pool_id`。`:payload` 按上面第 5 节的方式从原版源池取（**`serial=0`**）。每张成员卡执行一次第三条。

```sql
INSERT INTO growth_pools(id, agent_id, name, activity, enabled)
VALUES (:pool_id, :agent_id, :pool_name, 0, 1);

INSERT INTO growth_state(key, value)
VALUES ('pool-settings:' || :pool_id,
        '{"draw_counts":[1],"draw_prices":{"1":100},"replacement":false,"weights":{}}');

INSERT INTO growth_members(pool, card, payload)
VALUES (:pool_id, :card_id, :payload);
```

上面是最小 `pool-settings`（单抽 100 金币）。真实池还带 banner/description/pc_default_level 等字段，缺了能不能正常显示**未验证**；要稳妥就照抄一个已有池的 `pool-settings` 再改价格。

## 7. 验证

1. 只读查询：`SELECT card FROM growth_members WHERE pool=?` 确认名单；`SELECT value FROM growth_state WHERE key='pool-settings:<池>'` 确认价格/抽数。
2. 重开游戏，看招募页的**池名、人数、价格**是否对。
3. 抽一次，确认 `growth_consumed` 有记录、卡进了 `gamepayers`（且 `gameplayer_id.serial` = 行 serial）。
4. **原版同步/更新后要复查**：名单可能被 `growth-catalogue.json` 重建。

## 8. 坑

- 改库前必须退出游戏与网关；不要一边游戏跑着一边写。
- 备份别只靠脚本：`backups\` 或 `my-team.before-*.sqlite3` 都要确认文件真的写出来。
- `growth_members` 里同一池同一卡号重复插入会变成两条候选；脚本已挡，手写 SQL 要自己挡。
- 池候选 payload 必须 `serial=0`；**千万别把它当持有实例**（那正是加卡器 v0.5.0 及以前的 bug）。
- 被 `excluded_catalog_ids` 排除的卡不要入池。
- 对外分享：作者要求只发说明类文档，不要连发行包一起转；读者用自己机器上的存档和备份。

## 9. 本机池现状与两类池的差别（2026-12-04 只读核对）

共 **8 个池**（`growth_pools`），成员 11,458 条：

| 类型 | id | name | activity | 成员 |
|---|---|---|---|---|
| 金币池 | `attack` / `midfield` / `defence` | 锋线/中场/后防大卡池 | 0 | 3,509 / 4,178 / 3,731 |
| 卡包池 | `pack-7b463e49-…` | Tournament Special | 1 | 9 |
| 卡包池 | `pack-b723ab43-…` | GOATS | 1 | 19 |
| 卡包池 | `pack-e0a7ea9f-…` / `pack-ff804968-…` / `pack-fad5ca8d-…` | 主题包 ×3 | 1 | 11 / 11 / 30 |

**金币池**（`activity=0`，`agent_id` 260100~260102）就是 §6 那三张表，自建自管，没有别的登记。
**卡包池**（`activity=1`，id 形如 `pack-<uuid>`）**额外挂在三处**，新建前必须一起看：
`growth_state['growth-pack-pools']`（pack→`{agent_id,name,uuid}`）、
`growth_state['pool-settings:pack-<uuid>']`（含 `weights{<卡号>:1}`、`pc_default_level`、`pc_default_stars`、banner/description）、
以及 `growth_state['growth-pack-pools-release']`（`<release 绝对路径>|covers-c-portrait-d-detail-v2`）。
自己造一个 `pack-<新uuid>` 能不能被认**未验证**；`weights` 的键就是卡号，改它等于改"这个包有哪些卡"。

**池不是造卡工具**：成员必须是游戏已认识的完整卡号（候选 payload 从现有池克隆），
池只决定"上不上架、按什么权重抽"。伪造卡号入池 2026-12-03 已实测无效（游戏里仍空白，显示数据在 cpk + 加密 `players.json`）。


> 2026-12-12 重构：原文文件已移到 work\ef27-lab\skills-archive-2026-12-12\ef27-card-pool\自制卡和卡池-原文.md。
