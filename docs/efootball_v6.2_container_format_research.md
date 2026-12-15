# eFootball v6.2 容器格式与解析规则变化整理

> 整理日期：2026-12-14  
> 研究范围：优先关注 EvoWeb eFootball 论坛（https://evoweb.uk/forums/efootball.343/）  
> 状态说明：本文区分“已有来源明确支持的结论”和“仍需样本验证的推测”。论坛帖子及工具版本可能继续更新，使用前应重新核对原帖。

## 1. 总览

目前需要把 v6.2 相关变化拆成三个独立层面，避免混为一谈：

1. **CPK 文件索引 / 路径层**：部分 CPK 内部文件名改为路径哈希形式，传统解包器可能仍能读取归档，却无法还原可读路径。
2. **WESYS 包装 / 解密层**：数据库等 `.bin` 文件仍需先识别 WESYS 包装，再解密、解压。v6.2 的密钥兼容性需要按实际版本和样本验证。
3. **数据库记录层**：Player、Team 等数据库的记录结构或字段布局需要新版工具适配。不能因为 WESYS 解密成功，就认定旧数据库解析器仍然正确。

此外，Unreal Engine 资源使用的 PAK / UCAS / UTOC 属于另一套容器体系，不应将 CPK 的路径哈希规则直接套用过去。

## 2. 已知修改与影响

### 2.1 CPK 内部路径哈希化

**已知现象**

v6.2 的部分 CPK 内部文件索引不再直接呈现原始目录和文件名，而是呈现固定长度的十六进制哈希字符串。这样会影响：

- 按原始路径查找文件；
- 依据目录结构批量提取；
- 通过替换同名文件制作 MOD；
- 重新打包时恢复游戏可识别的文件索引。

**路径哈希规则**

现有工具作者资料将规则描述为：

```text
SHA-256(UPPERCASE(original_path))
```

即先将原始路径转为大写，再计算 SHA-256。这里哈希的是路径字符串，而不是文件内容。

示意：

```text
原始路径：
common/etc/pesdb/Player.bin

参与计算的路径：
COMMON/ETC/PESDB/PLAYER.BIN

结果：
SHA-256(上述路径)
```

注意：大小写、路径分隔符、前缀、编码方式都可能影响哈希结果。实际实现应以工具作者代码或已知样本交叉验证，不要自行假设路径规范化细节。

**影响判断**

- CPK 归档结构读取与路径还原是两个不同问题。
- 能列出 CPK 条目，不代表能恢复原始路径。
- 路径映射应独立保存，避免与 CPK Reader 耦合。
- 打包前应验证哈希文件名是否与游戏实际索引规则一致。

### 2.2 WESYS 包装与解密

WESYS 是部分 eFootball 数据文件使用的包装格式。现有研究通常将处理流程描述为：

```text
WESYS 文件
  -> 读取 Header
  -> XOR 流解密
  -> ZLIB 解压
  -> 得到原始 BIN 数据
```

常见的 16 字节 Header 字段布局记录如下，**这是已有格式研究中的常见布局，不应未经样本验证就视为所有 v6.2 文件的绝对规范**：

| 偏移 | 长度 | 常见说明 |
|---|---:|---|
| `0x00` | 1 byte | 标志位，常见 `FF` |
| `0x01` | 1 byte | 参数 / 密钥相关字段；具体含义需结合解密实现确认 |
| `0x02` | 1 byte | 标志位，常见 `83` |
| `0x00–0x02` | 3 bytes | 常见组合为 `FF 22 83` |
| `0x03` | 5 bytes | ASCII `WESYS` |
| `0x08` | 4 bytes | 压缩数据长度，小端序 |
| `0x0C` | 4 bytes | 解压后长度，小端序 |

已有实现资料提及 XOR 密钥流生成涉及 XorShift128；不同游戏版本可能需要更新密钥常量或选择逻辑。

**重要边界**

- “旧版工具无法解密 v6.2”不等于 WESYS 格式整体推倒重来。
- 应分别验证 Header、密钥选择、密钥常量、XOR 流生成、ZLIB 数据边界。
- 解密成功后应校验解压长度、ZLIB 完整性及输出文件特征。
- 不应把零散出现的密钥常量当成完整 v6.2 密钥表。

### 2.3 Player.bin / Team.bin 数据结构

新版 Player Editor 2.3 的发布说明明确表示：已增加 v6.2 数据库支持，且 Player、Team 表结构发生变化。

另有 Player.bin 格式研究记录了一个重要的数据包陷阱：

- 当前主数据库 `dt200` 中的 Player 记录为 **400 bytes**；
- `dt870` 中可能存在同名但较旧的 Player 表，记录为 **392 bytes**，并非当前游戏实际使用的那套记录；
- 对 `dt870` 的旧记录错误地按 400 bytes 步长遍历，会得到错位字段。

因此，**不能仅凭文件名 `Player.bin` 判断记录版本，也不能把 400 bytes 步长无条件应用到所有 CPK 来源**。解析时至少要同时记录来源 CPK、表文件大小、记录长度和版本。参考：[Player.bin 格式研究](https://jiahao.uk/blog/efootball-player-bin-study-guide-en/)。

对自研解析器而言，必须把“容器解密”和“数据库记录解析”分开处理。

目前不宜在没有 v5.x/v6.1/v6.2 原始样本及字段对照的情况下，直接断言具体字段偏移或记录长度。需要重点确认：

- 单条记录长度是否变化；
- Header / 表头 / 索引区是否变化；
- 字段偏移是否整体移动；
- 位域宽度、位序或枚举值是否变化；
- 新增字段是否占用原有保留区；
- Player 与 Team 是否分别采用不同版本变化；
- 关联表（例如 PlayerAssignment）是否同步调整。

**建议验证方法**

1. 收集同一球员在相邻版本的原始 Player.bin 记录。
2. 先确认记录边界和记录长度，再做字节级 diff。
3. 使用已知球员 ID、球队 ID、能力值等字段作为锚点。
4. 将字段解析结果与游戏内显示或可信数据库交叉验证。
5. 对未确认字段保留原始字节，不要在编辑器中静默重写。

## 3. 现有解决方案与参考入口

> 以下列出原帖 / 项目入口。下载前请核对作者、版本、发布日期、文件校验值及评论区补丁说明。论坛附件可能需要登录。

### 3.1 CPK 路径恢复与打包

**eFootball CPK Manager — WelsonLiong1**

- EvoWeb 原帖（v1.0.1）：  
  https://evoweb.uk/threads/efootball-cpk-manager-v1-0-1.108158/
- PES-Files 更新介绍：  
  https://pes-files.com/efootball-2027-cpk-manager-update-v1-0-0/

用途 / 已报道能力：

- 浏览和提取 CPK；
- 处理哈希化文件名；
- 通过路径字典、程序字符串及相关引用线索恢复路径；
- 提供 GUI / CLI 工作方式；
- 提供重新打包相关功能。

**需要留意**

- 工具公布的路径恢复率是特定版本、特定 CPK 集合的测试结果，不代表所有文件都能恢复。
- `dt250` 等残留未识别条目应单独记录，不要随意猜路径。
- 重新打包后必须用游戏或独立读取器验证，不能只以“打包成功”作为兼容性证明。

### 3.2 WESYS 解密 / v6.2 密钥

**EvoWeb：6.2.0 Unzip Key**

- 原帖：  
  https://evoweb.uk/threads/6-2-0-unzip-key.108139/

这是跟进 v6.2 解密兼容性的重要讨论入口。应重点检查主楼附件、作者后续回复、密钥更新和其他用户验证反馈。

**eFootball WESYS Unzlib Tool / Player Editor 2.3**

- EvoWeb 原帖：  
  https://evoweb.uk/threads/efootball-2027player-editor-2-3-and-efootball-wesys-unzlib-tool-12-05.105798/

可作为新版 WESYS 解密和数据库编辑兼容性的参考入口。下载时应核对工具是否明确支持当前 v6.2 build。

**WESYS 格式研究 / 实现参考**

- Efootball-Mod-Studio 技术文档：  
  https://github.com/Master-Antonio/Efootball-Mod-Studio/blob/main/docs/UNREAL_ENGINE_EFOOTBALL_ARCHITECTURE.md

文档中涉及 WESYS、解密及资源体系的实现记录。它属于第三方研究资料，具体常量和流程应与当前游戏样本交叉验证。

### 3.3 数据库解析 / 导出

**eFootball Database Decoder（项目页列出 v6.x 支持）**

- GitHub 项目：  
  https://github.com/WelsonLiong/eFootball-Database-Decoder

项目说明列出的能力包括：

- 直接从本机 Steam 安装目录读取 v6.x 数据库 CPK；
- 解密并提取数据库，不要求先用外部 CPK 工具手动解包；
- 合并基础数据库 `dt200` 与实时更新补丁 `dt870+`；
- 导出 CSV、JSON、TXT 和解密后的原始 BIN；
- 可导出带可读原始路径的内部哈希 `.bin` 文件；
- 从 `eFootball.exe` 提取 cipher keys，并在内部文件哈希变化时使用结构检测作为后备方案；
- README 列出 18 张已验证的数据库表。

项目页面给出的 CLI 示例：

```powershell
efootball-db-cli.exe extract-db "E:\SteamLibrary\steamapps\common\eFootball" ".\output_db" --format csv json bin
efootball-db-cli.exe extract-keys "E:\SteamLibrary\steamapps\common\eFootball\eFootball\Binaries\Win64\eFootball.exe"
```

具体表数量、参数和支持版本以仓库当前 README / Release 为准。

**Player Editor 2.3**

- EvoWeb 原帖：  
  https://evoweb.uk/threads/efootball-2027player-editor-2-3-and-efootball-wesys-unzlib-tool-12-05.105798/

用于观察新版 Player / Team 表的兼容处理。编辑器能正常打开数据，不等于它公开了完整字段规范；需要结合源码、导出结果和样本差分。

**Player.bin 旧版格式研究**

- Reading eFootball's Player.bin From Scratch：  
  https://jiahao.uk/en/blog/efootball-player-bin-study-guide/

可作为理解旧版记录结构、位域和字段定位的背景资料。不要把其中的记录长度、偏移和位域定义直接套用到 v6.2。

### 3.4 Unreal Engine 资源容器

eFootball 的 UE 资源容器与 CPK 是不同体系。常见扩展名包括：

```text
.pak
.ucas
.utoc
```

相关工具 / 讨论入口：

- EvoWeb eFootball 分区：  
  https://evoweb.uk/forums/efootball.343/
- Efootball-Mod-Studio：  
  https://github.com/Master-Antonio/Efootball-Mod-Studio

目前没有足够证据证明 v6.2 对 PAK / UCAS / UTOC 实施了与 CPK 相同的路径哈希变更。应单独验证 UE 容器版本、IoStore 结构及工具兼容性。

## 4. 对自研解析器的架构建议

建议拆分为独立模块，避免一个“解包函数”承担所有版本差异：

```text
GameVersionProfile
  ├── CPK Reader
  │     ├── CPK directory/index parser
  │     ├── hashed-path resolver
  │     └── path mapping database
  │
  ├── WESYS Decoder
  │     ├── header parser
  │     ├── key selector
  │     ├── versioned key table
  │     ├── XOR stream decoder
  │     └── zlib decoder
  │
  ├── Database Parser
  │     ├── Player parser
  │     ├── Team parser
  │     └── other table parsers
  │
  └── Repacker / Validator
        ├── WESYS encoder
        ├── CPK writer
        └── round-trip validation
```

### 4.1 版本配置

不要在代码中散落 `if version >= 6.2`。建议建立显式版本配置：

```json
{
  "game_version": "6.2",
  "cpk": {
    "path_mode": "sha256_uppercase",
    "path_resolver": "versioned"
  },
  "wesys": {
    "profile": "6.2",
    "header_size": 16,
    "compression": "zlib",
    "cipher": "xorshift128_xor"
  },
  "database": {
    "player_schema": "6.2",
    "team_schema": "6.2"
  }
}
```

以上是架构示意，不代表已完整确认的官方规范。字段值应在实际验证后确定。

### 4.2 建立样本与回归测试集

建议保存以下样本：

| 样本 | 用途 |
|---|---|
| v6.1 与 v6.2 同名 CPK | 比较索引和路径变化 |
| 已知路径的 CPK 条目 | 验证 SHA-256 规则 |
| v6.2 原始 WESYS 文件 | 验证 Header、密钥和解压 |
| v6.1 / v6.2 Player.bin | 比较记录布局 |
| v6.1 / v6.2 Team.bin | 比较记录布局 |
| 工具解密后的 BIN | 与自研解密结果做字节级比较 |
| 修改后再打包的 CPK | 验证 round-trip |

每个样本建议记录：

- 游戏版本 / build；
- 来源 CPK；
- 原始路径或哈希文件名；
- 文件大小；
- SHA-256 文件校验值；
- 解密工具及版本；
- 解密后长度；
- 解析器版本；
- 验证结论与未确认字段。

### 4.3 安全写入原则

对数据库编辑器尤其重要：

- 未识别字段必须原样保留；
- 不要因为某个字段无法解析就将其置零；
- 写入前校验记录长度、索引边界和引用关系；
- 修改失败时保留原始文件并支持回滚；
- 首先验证“读取 → 不修改 → 写回”能否字节级还原，再验证单字段修改。

## 5. 当前结论分级

| 项目 | 当前判断 | 置信度 / 备注 |
|---|---|---|
| CPK 文件名 / 路径哈希化 | 已有工具作者资料支持 | 较高；需用样本复核路径规范 |
| SHA-256 + 大写路径 | 已有资料描述 | 较高；分隔符、前缀、编码需核验 |
| CPK 路径恢复工具 | 已有专用工具 | 较高；存在未识别条目 |
| WESYS 16 字节 Header | 旧格式研究支持，常见前三字节为 `FF 22 83` | 中高；逐类样本验证 |
| XOR + ZLIB 解码流程 | 既有实现资料支持 | 中高；版本密钥需核验 |
| v6.2 密钥适配 | 有专门论坛讨论 / 工具 | 需逐项验证，不应把零散常量当完整密钥表 |
| Player / Team 结构适配 | 新版编辑器发布信息支持 | 较高；具体字段变化未完整确认 |
| Player 记录长度 | 研究资料指出 dt200 当前记录 400 bytes、dt870 旧表 392 bytes | 中高；按来源 CPK 区分并以样本复核 |
| PAK / UCAS / UTOC 同步变化 | 暂无充分证据 | 未确认，不应推断 |

## 6. 后续研究优先级

### P0：先拿到可重复的正确解密结果

1. 从 EvoWeb `6.2.0 Unzip Key` 主题整理主楼和有效回复。
2. 下载并验证 WESYS 工具，确认其支持的准确游戏 build。
3. 选取一个已知 v6.2 WESYS 文件，比较工具输出与自研输出。
4. 固化 Header、密钥选择、解密长度和 ZLIB 校验测试。

### P0：确定数据库结构差异

1. 获取同一数据表的 v6.1 / v6.2 原始样本。
2. 使用可信工具分别解密。
3. 对比文件头、索引区、记录长度和单条记录。
4. 用已知球员 / 球队数据定位字段。
5. 形成字段变更表，明确“已验证 / 推测 / 未知”。

### P1：完善 CPK 路径映射

1. 记录工具无法恢复的哈希条目。
2. 检查 EXE 字符串、WESYS 引用及已知路径字典的覆盖范围。
3. 建立可持续更新的路径映射库。
4. 验证重新打包后的游戏加载行为。

### P2：确认 UE 容器是否变化

单独比较相邻版本的 PAK / UCAS / UTOC 样本及工具支持情况，不要把 CPK 结论外推。

## 7. 重要链接索引

| 资源 | 地址 |
|---|---|
| EvoWeb eFootball 分区 | https://evoweb.uk/forums/efootball.343/ |
| CPK Manager v1.0.1 | https://evoweb.uk/threads/efootball-cpk-manager-v1-0-1.108158/ |
| CPK Manager 介绍 | https://pes-files.com/efootball-2027-cpk-manager-update-v1-0-0/ |
| v6.2.0 Unzip Key | https://evoweb.uk/threads/6-2-0-unzip-key.108139/ |
| Player Editor 2.3 / WESYS Tool | https://evoweb.uk/threads/efootball-2027player-editor-2-3-and-efootball-wesys-unzlib-tool-12-05.105798/ |
| Database Decoder | https://github.com/WelsonLiong/eFootball-Database-Decoder |
| Efootball-Mod-Studio | https://github.com/Master-Antonio/Efootball-Mod-Studio |
| WESYS / UE 架构研究文档 | https://github.com/Master-Antonio/Efootball-Mod-Studio/blob/main/docs/UNREAL_ENGINE_EFOOTBALL_ARCHITECTURE.md |
| Player.bin 格式研究 | https://jiahao.uk/blog/efootball-player-bin-study-guide-en/ |

---

## 8. 维护记录

建议后续每次更新只追加：

- 新确认的字段 / 偏移；
- 新版密钥或算法差异；
- 工具版本和兼容性；
- 反例与失败样本；
- 已从“推测”升级为“已验证”的结论。

不要覆盖旧版观察结果。v6.1、v6.2 的解析规则应并存，避免后续版本变化破坏旧存档或旧资源支持。


## 9. 本次补充核对的关键更正

- WESYS Header 的常见前三字节应记录为 `FF 22 83`；不要把 `0x01` 字节直接定义成密钥编号，除非具体实现或样本证明这一点。
- Player.bin 不能只按文件名识别。研究资料指出 `dt200` 当前表使用 400-byte 记录，而 `dt870` 中可能残留 392-byte 旧表；来源 CPK 与记录长度必须纳入解析条件。
- Database Decoder 项目页明确列出 v6.x CPK 直读、dt200 + dt870+ 合并、从 EXE 提取 cipher keys、导出原始 BIN / CSV / JSON 等能力。它是当前值得与自研解析器做结果交叉验证的参考实现。
- EvoWeb 分区目录可用于追踪工具主题及更新：https://evoweb.uk/forums/efootball.343/ 。目录当前列出 CPK Manager v1.0.1、6.2.0 Unzip Key、Player Editor 2.3、Database Decoder v2.0.0、UE5 Toolkit v1.1.0 等主题；请以各主题最新回复和附件为准。
