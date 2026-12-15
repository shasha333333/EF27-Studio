# dsh skills 导航（2026-12-12 重构后，8 个）

> **规则与历史分离**：`SKILL.md` 只放「现在该怎么做」，过时内容/一次性实验/逐版记录全部在同目录 `HISTORY.md`。
> 重构前的完整旧版备份：`work\ef27-lab\skills-archive-2026-12-12\`（含已合并掉的 6 个 skill 全文）。
> 通用纪律（成本、审批、红线、cpk 校验）统一在 `ef27-growth-modding`；工作区结构见 `work\项目依赖关系.md`。
> **环境纪律（2026-12-15）**：统一只用 V3 环境（`E:\PlayniteLibrary\common\Efb27Offine`）；V2.1 旧环境默认不访问，特别需要时先向用户申请（细则见 `ef27-growth-modding`）。

## 任务入口

| 任务 | 主 skill | 范围 |
|---|---|---|
| 全局约定 / 改包 / 不知道读哪篇 | [ef27-growth-modding](ef27-growth-modding/SKILL.md) | 结构、成本与审批、卫生、网关 cpk 校验、红线、导航 |
| 加卡 / 修升级 / 打加卡器发行包 | [ef27-add-card](ef27-add-card/SKILL.md) | 存档四表、serial 语义、CLI/GUI、坑、打包与版本 |
| 造一张游戏里原本没有的卡 | [ef27-card-lab](ef27-card-lab/SKILL.md) | dt870 两表 + 三份同步 + 存档三行、组件重放、证据在 HISTORY |
| 卡面（换层/预览/动效/自制卡/工具链） | [ef27-card-face](ef27-card-face/SKILL.md) | 卡种判定、层优先级、完全渲染、USM、自制卡 5 层、工具链 |
| 官方卡换头像/卡面（A/B 路线） | [ef27-official-card-route](ef27-official-card-route/SKILL.md) | ~mods 主线、原生 pc1000 备选、回滚 |
| 卡池入池 / 建池 | [ef27-card-pool](ef27-card-pool/SKILL.md) | `serial=0` 候选、三表、事务与验证 |
| 教练联动 / 增能 / 战术 | [ef27-coach-link-editing](ef27-coach-link-editing/SKILL.md) | 教练修改器 v0.5.1、三种改法、改 cpk 与哈希同步、编码要点 |
| 容器格式 / 只读导出 | [ef27-container-format](ef27-container-format/SKILL.md) | IoStore v2、Konami CPK、AES、~mods 约束、cue4parse |

## 职责边界

- **卡种/层/渲染事实**只在 `ef27-card-face` 维护，其它篇引用不重复。
- **存档实例语义（serial）**在 `ef27-add-card`；**造卡的 cpk 主表路线**在 `ef27-card-lab`。
- **容器字节格式**在 `ef27-container-format`；**怎么改、改完怎么发**看对应工具篇。
- 历史问题（某版本为什么那样、某假设为什么被证伪）先查对应 `HISTORY.md`，别写回 SKILL。
