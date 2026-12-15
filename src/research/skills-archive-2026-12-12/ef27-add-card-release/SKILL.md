---
name: ef27-add-card-release
description: ef27offline 加卡器发行包（当前 v1.9.7）：依赖审计、版本适配、打包流程与发行验证；打包源已改到 work\ef27-base（card-render / mod-pack / bin）。
whenToUse: 要重打加卡器发行包、改发行版行为（根目录定位/启动器/依赖/说明）、或排查用户端「打不开 / 找不到养成版目录 / 卡面不显示 / 高精度预览退化成模拟卡面 / 被杀软拦」时。
---

> 技能目录：[`../README.md`](../README.md)。遇到跨领域问题时按目录中的职责边界选择主文档。

# 加卡器发行包（`_dist` 当前 **v1.9.7（2026-12-11 已打包）**；v1.9.6 / v1.9.5 / v1.8 / v1.7 保留；v1.6 / v1.5.1 / v1.5 保留、v1.0.0 已冻结）

> **规矩（2026-11-29 用户要求，每次打包都要做）**：**先问用户「当前养成版版本号」**（如 V2.1），
> 它决定 zip 名 `efb27养成版v<版本>--加卡器v<工具版本>.zip`；打完只核 **大小 / SHA256 / 条目数** 三个数
> （`python -B _dist\_tools\pack_verify.py "<zip>"`，8 行摘要），不要再逐项列清单。

> ⛔ **冻结期规则**：v1.7 的工作副本与 `_dist\ef27-add-card-v1.7\`、`_dist\efb27养成版--加卡器v1.7.zip`
> **一个字都不改**（指纹见指纹表）。要修 bug / 加功能 / 重打包 → **必须新版本号**
> （`addcard.VERSION`、`打包.py` 的 VERSION/OUT/ZIP 同步）；冻结期内"顺手重打一版"也不行。
>
> **v1.9.7 状态（2026-12-11，已打包）**：**只把版本号 +0.0.1**（`addcard.VERSION` / `打包.py` 同步），代码逻辑与 v1.9.6 完全一致（判黑按亮度、`CACHE_VER` p13）；目录重构后 `打包.py` 的源路径已改到 `work\ef27-base\`（card-render / mod-pack / bin）。
> 产物：`_dist\ef27-add-card-v1.9.7\`（257 文件 / 120.6 MB，根目录 5 文件含 2 张截图）+ `_dist\efb27养成版v2.1--加卡器v1.9.7.zip`（**54,196,361 B / SHA256 `50186C8E…` / 347 条目**）。
>
> **v1.9.6 状态（2026-11-29，已打包）**：只改 `preview._is_dark()`——判黑从只看 R 通道改成**按亮度 `L`**
> （修 `89132382660721` 那种纯蓝 f01 被误判成黑层、整卡深色的问题），`CACHE_VER` **p12 → p13**，
> **加卡规则与存档格式与 v1.9.5 完全一致**。
> 产物：`_dist\ef27-add-card-v1.9.6\`，**257 文件 / 126,465,135 B ≈ 120.6 MB**（根目录 5 文件 = 3 原文件 + 2 张运行截图）；
> `_dist\efb27养成版v2.1--加卡器v1.9.6.zip`，**54,196,423 B / SHA256 `C3B9AFED567FAB5F50C4F2A408CCD61C128FE5B3A320C3A80040AFDCEC15EC71` / 346 条目（257 文件 + 89 目录）**。
>
> **v1.9.5 状态（2026-11-29，已发布，保留）**：Epic 静态底优先级 + 名字按 base 借名 + 首开「卡号 ▼」+ 渲染状态挪到预览图下 +
> 自制卡高精度 + 动效跳静态底按槽位 + 设计级 f01/m01 前缀匹配与负缓存自动作废 + 纯黑 f01 直接停（`CACHE_VER` p12）。
> 产物 `_dist\ef27-add-card-v1.9.5\`（257 文件 / 126,464,361 B）+ `efb27养成版v2.1--加卡器v1.9.5.zip`
> （54,004,440 B / `B59B9A1D…7CAE58` / 347 条目）；脚本原始产物 `efb27养成版--加卡器v1.9.5.zip`（345 条目、无截图）**别再分发**。
> ⚠️ 老 zip `_dist\efb27养成版--加卡器v1.9.5.zip`（53,411,589 B / `6A1DC3CF…E944E1` / 345 条目、**无截图**）
> 是打包脚本的原始产物，**仍在磁盘上但别再分发**；正式产物是上面那个 `v2.1--` 前缀的。
>
> **v1.8 状态（2026-11-29，已发布，保留）**：**动效解析路径更新**（`anim-map.csv` 合并更新包 → 9,900 行、
> `native-layers.json` 重建 → 39,379 张、f02 主体 / f05 辅助 / f10 流光的预览默认层），`CACHE_VER` 仍 `p8`；
> `_dist\ef27-add-card-v1.8\`（248 文件 / 119.4 MB）+ `efb27养成版--加卡器v1.8.zip`（52,989,853 B / `40B53EF4…A9C62C` / 337 条目）。

## 版本命名（2026-11-29 用户要求：给带高精度渲染但包内失效的版本改名标注）

> **只改名、内容零改动、没有重打包。** 旧名字已不存在，脚本/文档一律按新名字引用。

| 版本 | 现在叫 | 状态 |
|---|---|---|
| v1.9.7 | `_dist\ef27-add-card-v1.9.7\` + `efb27养成版v2.1--加卡器v1.9.7.zip` | ✅ 当前（2026-12-11 打包；仅版本号 +0.0.1） |
| v1.9.6 | `_dist\ef27-add-card-v1.9.6\` + `efb27养成版v2.1--加卡器v1.9.6.zip` | 📦 保留（2026-11-29 打包；判黑改按亮度，`p13`） |
| v1.9.5 | `_dist\ef27-add-card-v1.9.5\` + `efb27养成版v2.1--加卡器v1.9.5.zip` | 📦 保留（2026-11-29 打包；含 2 张运行截图；预览链五轮修复） |
| v1.8 | `_dist\ef27-add-card-v1.8\` + `efb27养成版--加卡器v1.8.zip` | 📦 保留（2026-11-29 打包；动效解析路径更新，加卡逻辑未动） |
| v1.7 | `_dist\ef27-add-card-v1.7\` + `efb27养成版--加卡器v1.7.zip` | 🔒 已冻结（`EF27_GAME_ROOT` + 优先 `cardrender`），干净机器实测通过 |
| v1.6 | `_dist\ef27-add-card-v1.6-BUG高精度预览失效\` + `efb27养成版--加卡器v1.6-BUG高精度预览失效.zip` | ❌ BUG |
| v1.5.1 | `_dist\ef27-add-card-v1.5.1-BUG高精度预览失效\` + `efb27养成版--加卡器v1.5.1-BUG高精度预览失效.zip` | ❌ BUG |
| v1.5 | `_dist\ef27-add-card-v1.5-BUG高精度预览失效\` + `efb27养成版--加卡器v1.5-BUG高精度预览失效.zip` | ❌ BUG |
| v1.0.0 及更早 | 不变 | 不含高精度渲染，无此问题（v1.0.0 冻结） |

**这些 BUG 版到底坏在哪**（两处，v1.7 都已修）：
1. 包内 `app\cardrender` 的 `ROOT = HERE.parents[2]` 指到包目录 → `cue4parse -i <ROOT>/game` 找不到游戏 →
   退出码 1 → 界面**静默退回低精度**（用户以为有高精度）。
2. `_load_cardface()` / `anim_modules()` 先插 `ROOT/work/ef27-card-redraw/tools|redraw` 再 `import`，
   于是**依赖本机 `work\` 的兼容垫片**；干净机器上直接 `ImportError`（低精度预览、动效全废）。

> 打包纪律：**只在 `_dist\` 的副本上改，不碰 `work\ef27-add-card\` 原工具**。
> 原工具要始终保持可运行，坏了能立刻按本流程重打一版。
>
> **打包前必须先问用户（2026-11-27 用户要求，硬规矩，且每次都要提醒）**：新建/覆盖 `_dist\<版本目录>`、生成或覆盖 `.zip` 之前，
> 先报清「打哪一版 / 基线用哪份副本 / 本次改了什么 / 输出路径与预计大小 / 怎么回滚」，等明确同意再动手。
> **每一次打包都要重新问**——没有常设授权，同一版本改两笔就是两次确认。
> 不许自作主张重打、不许"顺手"打、也不许把打包当成验证手段（验证请用 `_dist\_build\` 临时副本）。
> 见 `ef27-growth-modding` 的「审批纪律」第 5 条。
>
> **红线：凡是调用养成版自带 python 的地方，一律加 `-B`（或设 `PYTHONDONTWRITEBYTECODE=1`）。**
> 顺手 `import PIL` 之类会在 `python\Lib\site-packages\*\__pycache__` 生成新 `.pyc`，
> 养成版的完整性校验会把它当成「文件被改动」并拒绝启动（提示「请使用作者发布的完整玩家版」）。
> 2026-11-25 14:19 就踩过：`诊断.cmd` 的依赖检查没带 `-B`，生成了
> `python\Lib\site-packages\PIL\__pycache__\{__init__,_version}.cpython-312.pyc`（254/2038 B），
> 删掉该目录即可恢复，之后所有调用都补了 `-B`。

## 读法（先看这里）

| 你要做的事 | 看哪节 |
|---|---|
| 重打一版发行包 | `## 打包步骤（可重放）` → `## 验证清单` |
| 改了发行版行为 | `## 7 处代码适配`（只改 `_dist` 副本） |
| 用户说"双击一闪就没" | `## 闪退取证` → `## 风险与限制` |
| 加新依赖 | `## 依赖审计`（先分清养成版自带 / 必须随包） |

## 这一版是从哪打的（版本指纹）

| 项 | 值 |
|---|---|
| 源版本（当前） | 加卡器 **v1.9.7**（2026-12-11 打包；**只改版本号**，逻辑同 v1.9.6，源指纹见下一行） |
| **v1.9.6 源指纹** | `addcard.py` 107,524 B / `64EE100E8851C5F1E17E589943881D1A3FC086F0F1CCBE672988411594591156`；<br>`addcard_ui.py` 76,105 B / `E40348C952E8347A9A12BCFB9A07E27659847C0577B51F7827C684D7BBCFD7E5`；<br>`打包.py` 12,522 B / `789D770F0BB4FE1BD45B66A0E99922131E6E86C1D534797FBD0EA7E8922CE6DC`；<br>`cardrender\preview.py` 79,691 B / `3858AA991CC7C12A0267605AB3D7528E880468160A9E38DF9CB0C2489CDB1054` |
| **v1.9.7 发行包（2026-12-11 打，当前）** | `_dist\ef27-add-card-v1.9.7\`，**257 文件 / 120.6 MB**（根目录 5 文件 = 3 原文件 + 2 张截图）；<br>`_dist\efb27养成版v2.1--加卡器v1.9.7.zip`，**54,196,361 B / SHA256 `50186C8E…`**，**347 条目**，pycache/runtime 全 0 |
| **v1.9.6 发行包（2026-11-29 打，上一版）** | `_dist\ef27-add-card-v1.9.6\`，**257 文件 / 126,465,135 B ≈ 120.6 MB**（根目录 5 文件 = 3 原文件 + 2 张截图）；<br>`_dist\efb27养成版v2.1--加卡器v1.9.6.zip`，**54,196,423 B / SHA256 `C3B9AFED567FAB5F50C4F2A408CCD61C128FE5B3A320C3A80040AFDCEC15EC71`**，**346 条目（257 文件 + 89 目录）**，单顶层目录 `ef27-add-card-v1.9.6\`，pycache/runtime 全 0；<br>包内 `app\addcard.py` 111,721 B / `061D7D7E096256DAD7B3DBF11C074CB22D95DB4C6133C46BAF56ED8F8108F6D2`，`app\addcard_ui.py` 与源一致 |
| 源版本（上一版） | 加卡器 **v1.9.5**（2026-11-29 发布；预览链五轮修复，**加卡规则与存档格式未动**） |
| **v1.9.5 源指纹** | `addcard.py` 107,524 B / `4949EA908475CD7DCDE64527E9563B64FAFED4ECC1FE796D0CBED1593A06798E`；<br>`addcard_ui.py` 76,105 B / `E40348C952E8347A9A12BCFB9A07E27659847C0577B51F7827C684D7BBCFD7E5`；<br>`打包.py` 12,522 B / `BB4B54F53DFB30245C0030EECD573ADD431CEF47367402D5FB18476D23B215EA`；<br>`使用说明模板.txt` 10,570 B / `9A948F902820BA4700224BDAB3218A380EAD262BEC50F9EF187F2EE559E2AC4F`；<br>`cardrender\preview.py` 79,391 B / `C3F314DE85CB9E719F85ADFA9C32030719A695F7F7E0CD690139587171A8E8AA`；<br>`cardrender\black-f01.json` 516 B / `019554971E953368A140283D8D077E5E62B1A9FE484909125D0440D6D061A0BE`；<br>`cardrender\epic-anim-still.json` 414 B / `C0F297E162FA9AFC9A4DE5124D460E914E4F5C9271BF14B4E3AB671D7619C19F` |
| **v1.9.5 发行包（2026-11-29 打，当前）** | `_dist\ef27-add-card-v1.9.5\`，**257 文件 / 126,464,361 B ≈ 120.6 MB**（根目录 5 文件 = 3 个原文件 + **2 张用户截图** `运行截图1.png` / `运行截图2.png`；`app\` 不变）；<br>`_dist\efb27养成版v2.1--加卡器v1.9.5.zip`，**54,004,440 B / SHA256 `B59B9A1DA3D8ECFCC81447EA95044BCB783CFB46C318BF965B4B098D5B7CAE58`**，**347 条目（257 文件 + 90 目录项）**，单顶层目录 `ef27-add-card-v1.9.5\`；<br>包内 `app\addcard.py` 111,721 B / `89374F8B624CFB8F528EC9CB64E12137AA3CEAB9B247D73F354BCE911A2196CC`，`app\addcard_ui.py` 76,105 B / `E40348C9…D7E5`（与源一致）。<br>⚠️ 同目录还有打包脚本原始产物 `efb27养成版--加卡器v1.9.5.zip`（53,411,589 B / 345 条目 / 无截图），**不要分发它** |
| 源版本 | 加卡器 **v1.8**（2026-11-29 发布；动效解析路径更新，**加卡规则与存档格式未动**） |
| **v1.8 源指纹** | `addcard.py` 99,226 B / `26B963C47DE48A0B68A0BF311140A2D0E500010971C6930A7C43B8A5470868E7`；<br>`addcard_ui.py` 74,782 B / `238977161BC3FCE14161304916BDBAFE7695DA5D53B99736A8C2D6AC259773F8`；<br>`打包.py` 12,501 B / `EEFF0A02104205212F05FCF313871AAB692048901A1395FA507D6A8E8171ECA5`；<br>`使用说明模板.txt` 9,025 B / `6A927CAEAA2ED5A4733A1A3F9D02FC17682E997F413314A5C69656DDC3601308`；<br>`cardrender\anim_preview.py` 18,803 B / `AC63AF08F0CA2D5296C5074B221C6FBF10B3E65F9149C2EAA5B8B7938A72AB21`；<br>`cardrender\anim-map.csv` 468,976 B / `E31C15CBDB0A8BF6D45DE05B9D63FB9E281A6EDC208047470DBF862CD69162ED`；<br>`cardrender\native-layers.json` 2,860,247 B / `290D6CE028081AA7E4018A0640484AC665AC1B754A38920DB1A52665672D0FCE` |
| **v1.8 发行包（2026-11-29 打，保留）** | `_dist\ef27-add-card-v1.8\`，**248 文件 / 125,170,005 B**（根目录 3 文件 + `app\`）；<br>`_dist\efb27养成版--加卡器v1.8.zip`，**52,989,853 B / SHA256 `40B53EF4DAF413FDD4347377A87B791B55BA223764F9FE41AB37F9A06FA9C62C`**，**337 条目（248 文件 + 89 目录项）**，单顶层目录 `ef27-add-card-v1.8\`；<br>包内 `app\addcard.py` 103,230 B / `54D22C13B63B655B056421DD59518295EC2B75C5BEA19816823527C76A439641`，`app\addcard_ui.py` 74,782 B / `23897716…73F8`（与源一致） |
| 源版本 | 加卡器 **v1.7**（2026-11-29 发布；预览正确性 + 性能，**加卡规则与存档格式未动**） |
| **v1.7 源指纹** | `addcard.py` 98,134 B / `5188CB50565DBB2EEE1A7206C956C9E1E0A23F153462B03BA07AC9D7B986D88C`；<br>`addcard_ui.py` 74,782 B / `238977161BC3FCE14161304916BDBAFE7695DA5D53B99736A8C2D6AC259773F8`；<br>`打包.py` 12,501 B / `6074F75AB78A9046AEF66DB3E98FAE33A9A551E37B4DC0E31B155F6307D256D0`；<br>`使用说明模板.txt` 8,136 B / `BE853BC6EFCBF820EB9A2AF643D61AD3CCAECB6D6257BB32ED061ADF82CC35DE`；<br>`cardrender\preview.py` 48,281 B / `ED1A72BD2069B7DD7E0A100CF5B2D4875B6B2EF948FCC8411D91DFFFD1F92759`；<br>`cardrender\render.py` 33,074 B / `0B8E0FEF8716B5C6A46911CAFA0D0DD2268D3A1232919B7FAF81D9B2C508C9E1`；<br>`cardrender\cardface.py` 24,360 B / `36C009C8F678DBD4AD41835107436CBA62F31A990BED2EC74CB29D9E79727D5B`；<br>`potm-agent-colors.json` 7,169 B / `60CCB5787DC84F514D377C75555BCAD64A1C8193516700236C5CE81B675B5CF7`；<br>`frames\boosters\booster-grades.json` 4,075 B / `B2CC06E483F8A200A7F07D30CD053D0613E0F63C9E8F552B6C88D5D88AD3CD90` |
| **v1.7 发行包（2026-11-29 打，当前，已冻结）** | `_dist\ef27-add-card-v1.7\`，**打包时 213 个文件 / 121,688,775 B**（根目录 3 文件 + `app\`）；<br>`_dist\efb27养成版--加卡器v1.7.zip`，**52,568,227 B / SHA256 `C1B66C5748DC0870B378BA3F97E19EC0722E4D767859B4AAC7FBF8DBF0FE5AF1`**，**281 条目（213 文件 + 68 目录）**，单顶层目录 `ef27-add-card-v1.7\`；<br>包内 `app\addcard.py` 102,128 B / `72A9D8E0DB9B79D19F77DE618E6702F6F94923EE0646C5DDB01A12E1677FAA97`，`app\addcard_ui.py` 74,782 B / `23897716…73F8`（与源一致）。<br>⚠️ **目录后来被真实使用过**（2026-11-29 04:14 起 `app\settings.json` / `app\logs\` / `app\cache\` / `app\art-cache\` 是运行时产物，目录 426 文件 / 140 MB）→ **它不是干净打包源**；要重打先从 zip 解压或复制一份再清 |
| v1.6 源版本 | 加卡器 **v1.6**（静态底修复 + 6 层找存档/弹窗 + 两条性能修复；界面与加卡/存档逻辑未动） |
| v1.6 源文件 | `work\ef27-add-card\addcard.py`，93,502 B / SHA256 `A4A9427361924433F6CF1E51761D4B366EECA27853C6F5530407965051714261`；<br>`打包.py` 12,075 B / `35062B64B7B43A3D9CA52C7BC261E7F8CDED77FACB1CD156F28C7B5408132CB7`；<br>`使用说明模板.txt` 7,206 B / `A3DF5C7F4F0FE4843E657C312EB98373742E90DB53638F1E26302D9EBB0628D9`；<br>`work\ef27-base\card-render\cardrender\preview.py` 39,861 B / `AF29599358A168FF10F917DFCD51B8CB7C8B4376ECA77CEA3840550BCF97F93D` |
| **v1.6 发行包（2026-11-28 打，历史）** | `_dist\ef27-add-card-v1.6-BUG高精度预览失效\`，**209 个文件 / 115.7 MB**（根目录 3 文件 + `app\`）；`_dist\efb27养成版--加卡器v1.6-BUG高精度预览失效.zip`，初版记录 **52,534,219 B / SHA256 `C8896E59222BE4586A73A70638D48E6BF78EB01539989A909D7C739E280611A3`**，**277 条目**；<br>⚠️ **2026-11-29 复核**：磁盘上这份实际是 **52,534,356 B / `2CAC37C9437AEDDD72838DAFEC12F60517046CF1E980FB95B2F2BE6CE5555F05`**，说明它后来被重打过（不是初版）。引用"当前 v1.6 zip 哈希"前先 `python -c` 现算，别抄记录。包内 `app\addcard.py` 97,140 B / `7DAAFC0AB39FBA82718D53C0AF16ED4397597D7520B82E9383D68DF85369F6BD` |
| v1.5.1 源文件 | `work\ef27-add-card\addcard.py`，88,708 B / SHA256 `ED65A02E84CCBE9008CD056FD199BD4C610CB19CB1D3271949093562B263B929`；<br>`addcard_ui.py`，73,760 B / SHA256 `958B850169B3460325C62C6541EE3C1B091DD03D5C066EFB99DCB249BE1CB0B3`；<br>`打包.py` 11,170 B / `0839945D41489BD2A4E62417F8C6681D4E8E5EE06044CF0D1C65EBF345BDA17A`；`使用说明模板.txt` 6,332 B / `B958567D66BDBF255663B0C992C18FD196F43B03FEB924A84FAB22B2DF50D754` |
| **v1.5.1 发行包（2026-11-28 20:05 打，历史）** | `_dist\ef27-add-card-v1.5.1-BUG高精度预览失效\`，**225 个文件 / 116.3 MB**，根目录只有 `打开加卡器.cmd`(435 B) / `诊断.cmd`(2,845 B) / `使用说明.txt`(6,332 B) + `app\`；`_dist\efb27养成版--加卡器v1.5.1-BUG高精度预览失效.zip`，**54,165,992 B / SHA256 `F9B7B90FF5B0C37E71B14659AAE092B838A602DBB411FFDF9CC9105EF78F8AC2`**，单顶层目录 `ef27-add-card-v1.5.1-BUG高精度预览失效\`、**301 条目 / 225 个文件**；包内 `app\addcard.py` 92,598 B / SHA256 `C96EE8FF7E9593A879601A188945870003A4150CE47C182EE31BB05F4678C1C0`，`app\addcard_ui.py` 73,760 B / SHA256 `958B85…B0B3`（与源一致） |
| 上一版：v1.5（2026-11-28 19:47，**布局被 v1.5.1 取代**，保留作对照，别再改） | `_dist\ef27-add-card-v1.5-BUG高精度预览失效\` + `efb27养成版--加卡器v1.5-BUG高精度预览失效.zip`（54,240,689 B / `A8F1D17D…8DFA26D`，280 条目），**没有 `app\` 层**，其余同 v1.5.1 |
| v1.5 源文件 | `work\ef27-add-card\addcard.py`，88,129 B / SHA256 `28702FE2E693E23D98B3EA1066B9713933547298C712D0ABF90BBFED40CF7A13`；<br>`addcard_ui.py`，73,760 B / SHA256 `958B850169B3460325C62C6541EE3C1B091DD03D5C066EFB99DCB249BE1CB0B3`（与包内一致） |
| **v1.5 发行包（2026-11-28 打；布局已被 v1.5.1 取代，细节留档）** | `_dist\ef27-add-card-v1.5-BUG高精度预览失效\`，**225 个文件 / 116.3 MB**；`_dist\efb27养成版--加卡器v1.5-BUG高精度预览失效.zip`，**54,240,689 B / SHA256 `A8F1D17DD09CA074BECAD54769A5778DF6F93D59F22A771D51917CB8B8DFA26D`**，单顶层目录 `ef27-add-card-v1.5-BUG高精度预览失效\`，280 条目；包内 `addcard.py` 91,645 B / SHA256 `A9226D8216A1A504CA832C6BD61D7EA863D5C2221D88A2FFB16F86160965553F`，`addcard_ui.py` 73,760 B / SHA256 `958B850169B3460325C62C6541EE3C1B091DD03D5C066EFB99DCB249BE1CB0B3`。**放法变了：解压到 `<游戏目录>\work\` 下，无 `app\` 层** |
| 源文件 | `work\ef27-add-card\addcard.py`，71,484 B，SHA256 `018D4523FB9B7E71E01824B7D9F83B352D0E376BA74D2A8B101A112E31D797D0`；<br>`work\ef27-add-card\addcard_ui.py`，63,907 B，SHA256 `16A0CBBABDA5C175605140FFCBCA15EF08CD34A9C3232E10485722617DB7FE88`（v1.0.0 时代的源文件指纹，留作历史对照） |
| **v1.0.0 发行包（2026-11-27 打，已冻结）** | `_dist\ef27-add-card-v1.0.0\`，**16 个文件 / 22,893,949 B**；`_dist\efb27养成版--加卡器v1.0.0.zip`，**17,572,598 B / SHA256 `2BBC7AA4BF75C4062B7A45309500306A55BB236EF81847A7005B9770FACDECE9`**，单顶层目录 `ef27-add-card-v1.0.0\`；包内 `app\addcard.py` 77,068 B / SHA256 `39CDA06F27FB5900D9909BFF7D7B3ED2F4DA6FA14F57DEFE0ABE55A8FC8F10DB`，`app\addcard_ui.py` 64,539 B / SHA256 `17B68EE348406454517439719AE351C11F3AD8FD00483C3C3AB19A2CE44F9E72`。**冻结，不要再动** |
| 历史：v0.7.2（2026-11-26 22:52） | `_dist\efb27养成版--加卡器v0.7.2.zip`，17,563,007 B，15 个文件；包内 `app\addcard.py` 120,680 B / `23E71304…A9DE346`。**拆分前的单文件版**（`gui()` 还在 `addcard.py` 里、没有 `addcard_ui.py`） |
| 历史：v0.7.1 | `efb27养成版--加卡器v0.7.1.zip`，17,562,177 B，15 个文件；源文件 114,621 B / `D15E8868…B086`，包内 120,106 B / `2B497300…8D0E`。已被 v0.7.2 取代 |
| 历史：v0.7 | `efb27养成版--加卡器v0.7.zip`（00:02，17,561,463 B）—— 自制卡也能改俱乐部、按钮在右列，已被 v0.7.1 取代 |

> **v1.0.0 与 v0.7.2 的结构差异**：多一个 `app\addcard_ui.py`（界面层，打包必须带），没有 `app\ui.py`；
> 主程序拆成「数据/存档在 `addcard.py`、界面在 `addcard_ui.py`」，`addcard.py` 的 `__main__` 不带参数时
> `from addcard_ui import gui`。7 处适配按新源码**重打了一遍**（不是从 v0.7.2 复制：
> 新增 `apply_root()` 里清 `_club_league`；`ask_game_root()` 由 `addcard_ui.gui()` 调用，
> 并在 UI 里设 `core._app_root` 与 `root.report_callback_exception`；`_cue_run` 全链路走 `real_out`）。
> v1.0.0 与 v0.7.2 的加卡规则/存档格式完全一致，只换了界面。

> **状态：已冻结**（2026-11-27 用户要求「暂时冻结」，并标注 **已适配养成版 V2.1** ——
> `growth-update.json` 的 `version=V2.1`、Steam `6.1.0.0`）。冻结后**不要再动**上面那个目录和 zip；
> 真要修就发 **v1.0.1**，并重新记录指纹。两个已知小尾巴（保留原样，别顺手"修"）：
> 1. `_dist\ef27-add-card-v1.0.0\` **被真实使用过**（`app\settings.json`、`app\logs\app.log`、`app\art-cache\` 是运行时产物，
>    14:20 与 17:48 各跑过一次），**它不是干净打包源**；重打请从 `_dist\_build\ef27-add-card-v1.0.0\` 复制。
> 2. zip 里的 `使用说明.txt`（4,657 B）比目录里那份（4,658 B）**少一个「`「`」**——14:06 压完包之后才补的错字。

**怎么确认是同一个基线**：`work\ef27-add-card\addcard.py` 的 SHA256 对得上 → 同一个 v1.0.0 源；
包内 `addcard.py` / `addcard_ui.py` 与源文件的差异应当只有下面 7 处适配，多出来的就是有人顺手改过。
（v1.0.0 起是**两个文件**，改适配时两处都要看：`addcard.py` 管 1、3、4、5、6 和 `ask_game_root`/崩溃钩子；
`addcard_ui.py` 管 2 的调用点和 `report_callback_exception`。）

> **v1.7 已把下面这些"工作副本超前"的东西全部打进包**（2026-11-29）：B 方案批量扫描（`_batch_scan()`）、
> C 方案合并导出 + 插队（`fetch_bundle` / `_cancel_bundle` / `_ticket` 守卫）、POTW/POTM 期次配色表、
> Highlight/ShowTime 青紫渐变、增能图标原生配色 + 空槽 136 灰、Trending 名字新判据、设计码数值排序。
> `_dist\ef27-add-card-v1.6-BUG高精度预览失效\` 里的 preview.py 是 39,861 B / `AF295993…`（**不含 B/C**），别再拿 v1.6 包当渲染行为基线。
> v1.7 的 `CACHE_VER = "p8"`（标题 `v1.7 · p8`）；指纹见上表。

## 打包要点（2026-11-29；v1.9.7 同流程，只改版本号）

1. **两条命令**（省 token，用户 2026-11-29 要求）：
   ```
   python -B work\ef27-add-card\打包.py
   python -B _dist\_tools\pack_verify.py "_dist\efb27养成版v2.1--加卡器v1.9.7.zip"
   ```
   `打包.py` 出目录 + **默认名 zip**（`efb27养成版--加卡器v1.9.6.zip`，无截图）；
   再把 `_dist\ef27-add-card-v1.9.5\` 的 `运行截图1.png`/`运行截图2.png` 拷进新目录根，
   用 Python `zipfile` 重压成正式名 `efb27养成版v<养成版版本>--加卡器v1.9.6.zip`，删掉默认名那个。
2. **养成版版本号由用户给**（本次 V2.1）——zip 名与「适配版本」都靠它。
3. **验证实测**：`pack_verify.py` → `RESULT = OK`；大小 54,196,423 B / SHA256 `C3B9AFED…15EC71` / 346 条目 /
   顶层 1 个 / 根目录 5 文件 / pyc 0 / runtime 0；包内 `--version` = 1.9.6、`CACHE_VER` p13；
   目录 257 文件与 zip 一致；`使用说明.txt` 首行 `v1.9.6`、含【v1.9.6 变化】。
4. **回滚**：删掉 `_dist\ef27-add-card-v1.9.6\` 与 `efb27养成版v2.1--加卡器v1.9.6.zip` 即回到 v1.9.5。

## 历史记录

这里保留了 v1.9.5 及更早发行版的打包记录。详见 [HISTORY.md](HISTORY.md)。

## 包结构

> **v1.5.1（当前布局）**：根目录只留三个文件，其余全在 `app\`：
>
> ```
> ef27-add-card-v1.5.1-BUG高精度预览失效\
>   打开加卡器.cmd        启动器（UTF-8）：start 本目录 app\addcard.py，python 在 ..\..\python
>   诊断.cmd              诊断启动（GBK）：跑 app\addcard.py，日志写 app\logs\
>   使用说明.txt
>   app\addcard.py / addcard_ui.py / workshop_art.py / *.json / card-index.dat
>   app\cue4parse.exe     官方卡面导出（可删，删了预览退化成模拟卡面）
>   app\cardrender\       渲染库（9 py + frames + nations + native-layers + anim-map + overrides + presets）
>   app\ffmpeg\           34 个文件（Shotcut 共享构建最小集，动态背景解码）
> ```
>
> 跑起来后 `app\` 里还会长 `cache\`、`art-cache\`、`logs\`、`backups\`、`settings.json` —— **根目录永远干净**。
> `ROOT` 由 `_find_game_root(HERE)` 往上找 `data\gateway\my-team.sqlite3`（包内已打补丁），`app\` 多一层不影响；
> 仍然**必须解压到 `<游戏目录>\work\` 下**，否则启动时提示「找不到存档」并打印推断的根目录。
>
> **历史：v1.5 布局（无 `app\` 层，已被 v1.5.1 取代）**：
>
> ```
> ef27-add-card-v1.5-BUG高精度预览失效\
>   打开加卡器.cmd        直接跑本目录的 addcard.py（python 在 ..\..\python）
>   使用说明.txt / 诊断.cmd
>   addcard.py / addcard_ui.py / *.json / card-index.dat / workshop_art.py / cue4parse.exe
>   cardrender\           渲染库（9 py + frames + native-layers + anim-map + overrides + presets）
>   ffmpeg\               34 个文件（Shotcut 共享构建最小集，动态背景解码）
> ```
>
> **必须解压到 `<游戏目录>\work\` 下**：`addcard.ROOT = HERE.parents[1]`，靠「工具在 work 下」解析游戏根目录；
> 放别处启动会弹「找不到存档」。启动时 `_setup_render_env()` 会把 `EF27_CUE_TOOL/EF27_CARD_ORIG/EMBLEMS/ANIM/ART_CACHE/FFMPEG`
> 指到本目录，`_cue_key()` 走 `EF27_ADD_CARD_KEY → CUE_KEY → 主手册`；`preview/render/usm` 的 key 都支持 `EF27_CARD_KEY`。

```
ef27-add-card-v1.0.0\
  打开加卡器.cmd          启动器：找 Python、找养成版根目录（GBK + CRLF）
  诊断.cmd                诊断启动：控制台方式跑、打印依赖/存档、报错落 launcher.log、结束 pause
  使用说明.txt            给最终用户看的（放法/用法/安全提示/回滚）
  app\addcard.py          主程序（明文）；2026-11-27 起只含数据/存档/导出/CLI
  app\addcard_ui.py       **界面层（Tkinter/ttk，深色版）**；打包必须带，否则 `from addcard_ui import gui` 失败
  app\ui.py               ❌ 不要带：拆分后未改过的旧界面，已无引用
  app\cardface.py         卡框合成（来自 work\ef27-card-redraw\tools）
  app\workshop_art.py     自制卡立绘直读工坊容器（可选，发行包里没有容器快照会自然退到 cue4parse）
  app\cue4parse.exe       官方卡面导出 + 自制卡人像兜底，22.6 MB，第三方，可删
  app\frames\             color.json / epic.png / trend.png / highlight.png（来自 Trians 删卡器 V1.5）
  app\card-index.dat      隐藏名单（哈希）
  app\club-edits.json     **运行时生成**：改过俱乐部的卡（外部记录；打包时不要带）
  app\card-type-codes.json / showtime-designs.json / club-zh-extra.json
  app\logs\crash.log      运行时崩溃日志（闪退取证，自动生成）
```

## 依赖审计（打新包前必须重核一遍）

> **卡面渲染（v1.1 起）**：高精度预览走共享库 `work\ef27-base\card-render\cardrender`（**唯一实现**，
> 旧 `work\ef27-card-redraw\*.py` / `work\ef27-card-redraw\tools\cardface.py` 是别名垫片），打包清单在同目录 `manifest.json`——
> 整个 `cardrender\` 目录（9 个 py + `frames` + `native-layers.json` + `anim-map.csv` + `anim-overrides.json`
> + `native-card-presets.json`，约 5.9 MB）复制到 **`<工具>\cardrender\`**（v1.5 布局；v1.0.0 的
> `app\render\cardrender\` 已废弃）；运行时目录 `cache\orig-cache/emblems/anim-cache` 留空自建；
> 动效还要 `ffmpeg`（本版随包 `ffmpeg\`）。
> `preview/render/usm` 的 key 都支持 `EF27_CARD_KEY`；`CUE`/`ORIG` 的路径由 `addcard._setup_render_env()` 用环境变量指到包内。
>
> **v1.5 的适配思路变了**：不再用 `apply_root()` + 选目录对话框，改成「**必须解压到 `<游戏目录>\work\`**」，
> `ROOT = HERE.parents[1]` 天然成立；`addcard.py` 只加 5 处：`CUE_KEY`、`_cue_key()` 的 env/CUE_KEY 顺序、
> `CUE_TOOL` 指向包内、`_setup_render_env()`、启动时「找不到存档」提示。下面 1~7 条是 **v1.0.0（app\ 布局）** 的做法，留作历史。

| 依赖 | 来源 | 判定 |
|---|---|---|
| Python 运行时 | `<根目录>\python\pythonw.exe`（3.12.14，自带 Pillow / numpy / tkinter 8.6） | **养成版自带**，直接引用，包里不带 Python（省 107 MB） |
| AES key（容器解密） | 原来从 `.dsh\skills\ef27-growth-modding\SKILL.md` 正则读，只有开发机有 | **必须内置**成 `CUE_KEY` 常量 |
| `cue4parse.exe` | `work\ef27-base\bin\cue4parse\`（22.6 MB，2026-10-20） | **不是**养成版自带 → 随包 |
| `cardface.py` + 卡框素材 + 渲染库 | `work\ef27-base\card-render\cardrender\cardface.py`、`...\cardrender\frames\`（卡框已并进 frames） | **不是**养成版自带 → 整个 `cardrender\` 随包（v1.5 起） |
| 字体 | `C:\Windows\Fonts\msyhbd.ttc` / `arialbd.ttf` | 系统自带，不用管 |
| 存档与数据 | `<根目录>\data\gateway\my-team.sqlite3`、`data\gateway\growth-card-previews.json`、`studio\...`、`runtime\...\reference\...` | 用户自己的养成版，**绝不进包** |

判定方法：`grep -n "ROOT /" addcard.py` 看还有没有指向工程树（`work\`、`Trians\`、`.dsh\`）的路径。

## 7 处代码适配（只改 `_dist` 副本）

1. **路径延后绑定**：`ROOT = HERE.parent.parent` 改成 `ROOT = None` + `looks_like_root()` / `find_root()` / `apply_root()` / `save_root_hint()`；
   `DB/PREVIEWS/PRESETS/CATALOG/PROGRESSION/TEAM_NAMES/MATCH_TEAMS/TEAM_ZH` 先置 `None`，由 `apply_root()` 绑定并清缓存；
   模块末尾 `_initial_root = find_root(); if _initial_root: apply_root(_initial_root)`。
   查找顺序：`EF27_ADD_CARD_ROOT` → `app\root-path.txt` → 从 `app\` 向上 6 层找 `data\gateway\my-team.sqlite3`。
2. **GUI 首次选目录**：`ask_game_root(root)`（`filedialog.askdirectory` + 校验 + `save_root_hint`），
   `gui()` 里 `if ROOT is None or not Path(str(DB)).is_file():` 先走它，用户取消就报错退出。
3. **CLI 守卫**：`if len(sys.argv) > 1 and ROOT is None: sys.exit(...)`。
   **注意别写成无条件判断**——那样双击 GUI 也会被这句挡掉直接退出（这一版踩过）。
4. **内置 AES key**：`CUE_KEY = "4552...1295"`；`_cue_key()` 顺序 = 环境变量 `EF27_ADD_CARD_KEY` → `CUE_KEY` → 主手册（开发用）。
5. **cue4parse 位置 + ASCII 工作目录**：`CUE_TOOL = HERE`（包内 exe），新加 `_cue_workdir()`：
   优先 `%ProgramData%\ef27-add-card\cue`，其次 `%TEMP%\ef27-add-card-cue`，都必须是纯 ASCII；
   非 ASCII 的 `-o` 目标改落到这个工作目录（`real_out`），子进程 `cwd` 也用它。
6. **卡框模块随包**：`_load_cardface()` 改成从 `HERE` 导入；`cardface.py` 的 `_CANDIDATE_RES` 把 `HERE/frames` 放第一位。
7. **崩溃取证（诊断版）**：模块顶部装 `sys.excepthook = _excepthook`，`_crash_log()` 把
   时间 / python 版本 / HERE / ROOT / cwd / argv / traceback 追加写 `app\logs\crash.log`；
   GUI 里再设 `root.report_callback_exception = _excepthook`（Tk 回调异常也走同一条）。
   弹框只在写盘之后做：有 `_app_root` 就用它，没有就临时建一个 withdraw 的 root。
   **注意 docstring/字符串里的 `logs\crash.log` 会触发 SyntaxWarning（`\c` 无效转义）**，写 `logs/crash.log` 或双反斜杠。

## 启动器（打开加卡器.cmd）

- **必须 GBK(936) + CRLF**。踩过的两个坑：
  - UTF-8 + `chcp 65001`：cmd 换码页后按旧字节偏移继续解析，整行被切碎，报 `'ythonw.exe"' is not recognized`；
  - LF-only 结尾：括号块同样解析错乱。
  转换示例：`[IO.File]::WriteAllText($p, $t -replace "`n","`r`n", [Text.Encoding]::GetEncoding(936))`。
- 找 Python 顺序：`app\root-path.txt` → 向上 3 层找 `python\pythonw.exe` → PowerShell 文件夹选择框（写 `root-path.txt`）→ 报错提示「解压到养成版根目录」。
- 启动：`start "" "<pythonw>" -B "%APP%"`；`PYTHONDONTWRITEBYTECODE=1`。

## 闪退取证（用户反馈「打开 cmd 一闪就没」）

`start` + `pythonw` 的组合天生吞报错：窗口一闪是**必然现象**，不代表具体原因。包里给了两条取证路径：

1. **`诊断.cmd`**（用户双击即可，不用教命令）：
   - 打印包目录、`root-path.txt`、找到的 `python.exe`、`-V`、`tkinter/PIL/sqlite3` 三项导入检查、存档是否存在；
   - 然后**前台**跑 `"%PY%" -B "%APP%" 2>"app\logs\launcher.log"`（不用 `start`，窗口不会自己关），
     结束后 `type` 出 launcher.log 和 crash.log，最后 `pause`。
   - 副作用：加卡器运行期间那个黑框会一直开着 —— 说明里已注明「正常，用完加卡器再关」。
2. **崩溃钩子**：任何未捕获异常（含 Tk 回调）都会写 `app\logs\crash.log` 并弹框指路，用户只需回传这个文件。

远程排查顺序：让用户跑 `诊断.cmd` → 截图 + 两个日志 → 先看依赖检查（缺 tkinter/Pillow 就是残缺养成版）
→ 再看 `--list` 是否正常（能列出来说明根目录没问题）→ 最后看 traceback。

## 打包步骤（可重放）

1. 记录源版本：`addcard.py` 大小/mtime/SHA256（写进本 skill 的指纹表）。
2. 建 `_dist\ef27-add-card-v<版本>\app\`，复制：`addcard.py`、**`addcard_ui.py`**、`workshop_art.py`、`card-index.dat`、三个 `.json`、`cardface.py`、`frames\`、`cue4parse.exe`（**不带旧 `ui.py`**）。
   **最快的做法**：先把上一版整个目录复制成新版本目录，再替换 `app\addcard.py` 与 `app\card-type-codes.json` —— 这样 7 处适配天然保留，不用重打。
3. 打上面 7 处适配（逐条改，改完 `ast.parse` 过一遍）。
4. 写 `打开加卡器.cmd` 和 `诊断.cmd`（**都 GBK+CRLF**）和 `使用说明.txt`（UTF-8）。
5. 自检：包内 `python -B app\addcard.py --list`（20 行）、`--hidden`（当前 0）。
6. 双击启动器 → 截图确认状态栏 `球员 X 位 · 仓库 Y 位 · 自制池 a/b`、按钮列完整。
7. 复制整包到 `%TEMP%` 再跑一次 → 应弹「选择养成版根目录」。
8. 崩溃钩子自检：临时脚本 `import addcard; raise RuntimeError("x")` → 应生成 `app\logs\crash.log`（含 ROOT/argv/traceback）。
9. `诊断.cmd` 自检：后台起 `cmd /c "诊断.cmd < nul > out.txt 2>&1"`，确认依赖检查三项 OK、能启动、不卡死。
10. 自制卡立绘自检：`export_workshop_art(<有立绘的卡号>)` 能出图；没有容器时 `export_custom_art` 走 cue4parse 兜底。
11. 清理测试产物：`app\settings.json`、`app\root-path.txt`、`app\logs\`、`app\backups\`、`app\art-cache\`、`app\__pycache__`。
    **注意**：如果这份目录被真实使用过，`backups\` 里可能是真存档备份，清之前先确认，别一把删。
    做法：复制到 `_dist\_build\ef27-add-card-v<版本>\` 再清，绝不在用过的那份上删。
12. `Compress-Archive -Path '_dist\_build\ef27-add-card-v<版本>' -DestinationPath ...zip`，列出 zip 条目核对
    （v1.0.0 是 16 个文件、单个顶层目录），再解压跑一次 `--hidden` 确认包完整。

## 验证清单

> v1.0.0 实测（2026-11-27，沙箱内用养成版自带 python 3.12.14 + `-B`，存档用副本 `.tmp\dbcopy2`）：
> `ast.parse`（4 个模块）✓、`--hidden` = 0 ✓、`--list` 20 行 ✓、`--edits` 0 条 ✓、`--dry` payload 147 能力/147 基准 ✓、
> 放 `%TEMP%`（养成版目录外）运行 → 退出码 1 并提示选目录 ✓、崩溃钩子写出 `app\logs\crash.log`（含 ROOT/argv/traceback）✓、
> **GUI 实跑 14 秒**：15,447 行加载 / 15,333 行插入 / 无 crash.log ✓、zip 16 条目单顶层目录 ✓、解压后 `--hidden`/`--list` ✓。
> **未实测**：崩溃弹框（自检直接调 `_crash_log`，避免弹窗卡进程）、`诊断.cmd`、自制卡立绘、`--add-club` 写盘（未动真档）。

- [ ] 包内 `--list` 前 20 行正常（说明根目录自动探测成功）
- [ ] 包内 `--hidden` 为 0（名单已在 2026-11-27 全部放出）
- [ ] 双击启动器能起窗口，列表 15,447 行（原版 15,367 + 自制 80）
- [ ] 养成版目录外运行 → 弹目录选择框（标题「选择养成版根目录…」）
- [ ] 崩溃钩子：故意抛异常 → `app\logs\crash.log` 有内容、有弹框
- [ ] `诊断.cmd` 能打印依赖检查三项 OK 并启动加卡器
- [ ] 自制卡预览能出人像（有立绘的卡）；没有立绘时退回模拟卡面且不报错
- [ ] 包内 `--edits` 能读到（首次为空）且 `club-edits.json` 不在包里
- [ ] 改俱乐部自检：副本上 `--add-club "FC Barcelona" <卡号>` → 记录写进 `app\club-edits.json`、`--revert-edit` 能连卡删掉
- [ ] zip 条目数正确（v1.0.0 为 16 个），只有一层 `ef27-add-card-v1.0.0\`
- [ ] 原工具 `work\ef27-add-card\addcard.py` 的 SHA256 未变

## 风险与限制

- `cue4parse.exe` 是最大的告警来源（第三方 UE 资源导出器，可能被 Defender 判 HackTool）；`使用说明.txt` 已写「加信任，或直接删掉，加卡不受影响」。
- 没有代码签名 → 用户手动双击 exe 会吃 SmartScreen；从网盘下载的 zip 需右键属性「解除锁定」。
- cue4parse 吃不了中文路径（工作目录已兜底成 ASCII，失败会退回模拟卡面，不影响加卡）。
- 工具要解压到**可写目录**（备份写 `app\backups\`），放 Program Files 下备份会失败并中止写存档。
- **只在本机验证过**：干净机器、Defender 实扫、中文安装路径、缺 `python\` 的残缺环境都未测。

## 不要做

- 不要在 `work\ef27-add-card\` 里就地打包或改动原工具。
- **不要用养成版自带 python 裸跑任何 `import`**（包括 `python -c "import PIL"` 这种检查）：必须 `-B`，
  否则在 `python\Lib\site-packages\*\__pycache__` 留 `.pyc`，完整性校验直接判「被改动」。删掉该 `__pycache__` 可恢复。
- 不要把用户的 `my-team.sqlite3`、`backups\`、`settings.json`、`logs\` 打进包。
- 不要在未确认清单前删 `_dist` 里的 `backups\`（可能是真备份）。
- 改了 `app\addcard.py` 后记得同步指纹表里那两行（首发版 / 诊断版的大小与 SHA256），否则下次对不上基线。
