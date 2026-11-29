---
name: market-lens
display_name: 技能搜索引擎
display_name_en: Skill Search Engine
description: 技能搜索引擎。用户说"帮我找个能 X 的技能/有没有能做 X 的 skill/该装哪个技能/哪个最好用/这几款帮我对比一下"时触发：在 WorkBuddy 官方运营市场（技能 7.6 万/专家 4.2 万/专家包 429）与 SkillHub 社区市场（24 万）四大数据源做 BM25 全量检索（IDF 加权 + 同义词扩展跨语言召回）；候选按契合、质量、效果、热度、活跃、权威六个维度打分排序，--radar 可生成玫瑰风向图直观对比；决赛圈候选再做 10 项源码级深检（硬编码密钥、提示注入、字符隐写、危险脚本，critical 熔断），输出对比表与最优推荐；用户确认后直接调用内置工具安装。纯标准库零依赖；SkillHub 与官方专家包免登录即可用，官方市场需用户自备令牌（本技能不读取、不解析、不解密任何客户端凭据文件或进程内存）；检索与深检全程只读，不影响市场数据。触发词：帮我找个技能/有没有能做X的技能/该装什么技能/哪个技能最好/推荐个技能/技能对比/技能评分/技能搜索/skill 选型/帮我装上/找个专家。
description_zh: 说一句需求，在官方市场 7.6 万 + SkillHub 社区 24 万技能里全量检索；候选按契合、质量、效果、热度、活跃、权威六维打分排序，头部再做 10 项源码级安全体检（硬编码密钥、提示注入、危险脚本），输出对比表并给出最优推荐，确认后直接帮你装好。SkillHub 与专家包免登录可用。
description_en: "Say what you need in one sentence, and search all 76k official plus 240k SkillHub community skills, rank them with six-dimension scoring, deep-inspect source code for safety and quality, recommend the best match, and install it once you confirm. SkillHub and the official expert bundle work without any login; the official marketplace needs a token you supply yourself — this skill never reads, parses or decrypts any client credential file or process memory."
examples_zh: ["帮我找个能把 PDF 转成 Markdown 的技能", "有没有能做发票识别报销的 skill？对比一下哪个最好", "我想做小红书图文，该装哪些技能？帮我一并装上"]
examples_en: ["Find me a skill that converts PDF to Markdown", "Any skill for invoice recognition and reimbursement? Compare the top ones", "I want to make Xiaohongshu image posts. Which skills should I install?"]
category: productivity-tools
version: 1.5.0
author: 十七°
---

# market-lens —— 技能搜索引擎

目标：用户只需说出需求，你负责在全市场找出最合适的技能/专家，并给出有依据的对比评估结论。

## 可用数据源（本地全量索引，脚本秒级扫描）

| 源 | 规模 | 特点 |
|---|---|---|
| 官方运营市场·技能 | 约 7.6 万 | 含 use_count/install_count 热度、分类、更新时间 |
| 官方运营市场·专家 | 约 4.2 万 | agent 型专家，含描述、来源权威度 |
| 官方专家包(内置) | 429 | 腾讯官方出品，免登录 COS 源 |
| SkillHub 社区 | 约 24.4 万 | 下载量/stars，社区生态 |

> 数字为 2026-11-28 实测源端 total，市场每日增长。**官方源与 SkillHub 是两个独立数据源**：
> 官方源（技能 7.6 万 / 专家 4.2 万）与 SkillHub（24.4 万）内容不重叠，只建官方索引时
> 社区技能在检索和名称自检里都是盲区——这是"SkillHub 里的技能看不到"的唯一原因。

## 工作流程

### 第 0 步：可选，构建本地全量索引（一次性，几分钟）
脚本命令均在本技能根目录执行（`{SKILL_DIR}` 即本 SKILL.md 所在目录，运行时按实际安装位置解析）：
```bash
python "{SKILL_DIR}/scripts/pull_snapshot.py"                # 官方两源+专家包（约 2-3 分钟）
python "{SKILL_DIR}/scripts/pull_snapshot.py" skillhub       # 再加 SkillHub 下载量 Top 5 万（约 5 分钟）
python "{SKILL_DIR}/scripts/pull_snapshot.py" skillhub-all   # SkillHub 全量 24 万（约 15-20 分钟）
python "{SKILL_DIR}/scripts/pull_snapshot.py" all            # 官方三源 + skillhub（Top 5 万）
```
- **默认命令不含 SkillHub**：只跑默认那条，社区市场 24 万条就是盲区，检索与名称自检都会漏。
  需要覆盖社区市场就显式加 `skillhub`（Top 5 万，覆盖实际在用的绝大多数技能）或 `skillhub-all`（长尾全量）
- SkillHub 有 **QPS 限流**（超了返回 `code=429`），脚本用 4 并发 + 指数退避 + 失败页两轮补偿；不要自己调高并发
- 认证：SkillHub 与官方专家包**免登录**；官方市场（技能/专家两源）需用户自备令牌——环境变量 `WORKBUDDY_BEARER_TOKEN`，或把 cookie 存到 `~/.market-lens-cookie.txt`（详见下文「官方市场的凭据怎么来」）
- 未建快照时直接用 `--live` 实时搜索也能完成整个流程，只是搜索范围限于关键词命中而非全量扫描

### 第 1 步：解析需求
从用户需求中提取：核心功能词（中文）+ 对应英文词 + 领域词。例："我要处理发票报销" → 查询词 "发票 报销 invoice"。
- 同义扩展：转换/转 = convert；水印 = watermark；爬取/抓取 = crawl/scrape
- 一次检索不够时，用 2~3 组不同关键词分别跑

### 第 2 步：离线全量检索（默认首选；未建快照则用 --live）
```bash
python "{SKILL_DIR}/scripts/market_search.py" "查询词" --top 8
```
- `--json` 输出结构化结果；`--sources official_skills,skillhub` 可指定源
- **无本地索引时自动降级**：`data/` 为空（新装或换电脑）会自检并自动转实时 API 检索，stderr 提示一行"[i] 未检测到本地索引…"，不用你手动加 `--live`
- 返回四源 Top-N 及**六维分数（综合分 = 契合 0.35 + 质量 0.20 + 效果 0.10 + 热度 0.15 + 活跃 0.10 + 权威 0.10）**；质量分在检索层是"交付认真度"代理（描述充实度/命名/分类/版本），**功能是否真实实现以决赛圈源码深检为准**
- `--radar out.svg` 生成 top 候选六维玫瑰风向图（各源 top3 合并最多 6 个候选叠加，纯 SVG 零依赖），供对比参考
- 检索内核为 **BM25 排序**（IDF 加权 + 长度归一化，方法论参考 rank_bm25/bm25s，独立实现零依赖）：高权字段 title×0.5 / name×0.2 / desc×0.3，各字段按最大值归一后合成契合分——高频泛词（工具/文档）不再淹没特征词
- **同义词查询扩展**：内置中英同义表（~40 组），命中即附加英文/同义表达参与检索（权重 0.45），跨语言改写召回显著提升；扩展只增召回，BM25 的 IDF 会自动压低泛词

### 第 3 步：按需实时补搜
以下情况加 `--live`（实时调 API，数据更新到当天）：
- 离线结果契合度普遍偏低（< 0.3）
- 需求涉及最近几天刚出现的新事物
- 用户明确要最新数据
```bash
python ".../market_search.py" "查询词" --top 8 --live
```
- **关键词匹配特性**：官方 API 的 keyword 是**连续子串匹配**，多词长查询会漏（"Excel 数据清洗去重"→0，"数据清洗"→100）。live 前把查询拆成 1~2 个核心短词分别跑
- live 偶发网络抖动失败属正常（Clash 代理），重跑一次即可；失败不影响离线结果
- live 认证：SkillHub 与专家包免登录直接可用；官方市场需用户自备令牌，两条通道——① 环境变量 `WORKBUDDY_BEARER_TOKEN`；② cookie 文件（`~/.market-lens-cookie.txt`，或 `config.json` 的 auth.cookie_file / 环境变量 `MARKET_LENS_COOKIE_FILE` 指定的路径；文件内可粘 `cookie: ...` 整行或 F12 → Copy as cURL 整段）。cookie 约 7 天过期，401 时按同样方法重新粘一次即可
  - **失败会给出诊断**：官方源令牌缺失或失效时，报错文案会说明具体原因与两条可操作解决路径，不会静默返回空结果；此时官方源跳过，SkillHub 与专家包照常返回
  - **新装/换电脑没有 `data/` 索引属正常**：检索会自动转 `--live` 实时 API；`--inspect` 会自动按 skill_id 实时反查 `download_url`，无需先建索引也能跑通完整流程（建索引只是让检索范围从"关键词命中"扩到"全量扫描"）

### 第 4 步：语义复评（必须做，不能只看分数）
对每源 Top 3~5 逐条读描述，进行 AI 判断：
- **剔除**：关键词擦边（名字沾边但功能不符）、明显劣质（描述空洞、纯营销）、与需求场景错位
- **升权**：描述与需求细节精确对应、覆盖需求全流程、有明确输出物定义

### 第 5 步：源码级深检（最终推荐前对头部候选执行）
检索分数只基于元数据（名称/描述/热度），**不等于看过代码**。对最终对比表中前 2~3 名，逐个运行源码深检：
```bash
# 官方市场技能（下载真实技能包 zip，解包分析 SKILL.md/脚本/目录结构/密钥泄露）
python ".../market_search.py" --inspect skill_2095395851789164544
# SkillHub 技能（免登录 API 直读源码：文件清单+逐文件内容+sha256+平台安全报告 keen/sanbu）
python ".../market_search.py" --inspect tencent-adm/tencent-docs
```
深检产出（10 项检查，官方 zip 与 SkillHub 源码直读两通道同一套口径）：SKILL.md 完整性、脚本工程化（真实代码行数）、references 目录、**无硬编码密钥**（22 类精确规则：AWS/GitHub/OpenAI/Anthropic/Slack/私钥 + 中国云（阿里 LTAI）/JWT/GitLab/Stripe/Telegram/SendGrid/HuggingFace 等）、**无提示注入**（22 条模式：英文指令覆盖/越狱/角色重置/系统提示窃取 + **中文变体**（忽略指令/中文越狱/角色重置/提示词窃取）+ **工具投毒**（跨工具劫持/延迟隐藏指令））、**无字符混淆隐写**（零宽字符/RTL 覆盖/Unicode Tag 隐写——对中文技能尤其重要）、**无危险脚本行为**（外传/凭证访问/危险执行/Agent 配置篡改 + bandit 式 Python 危险调用（pickle 反序列化/yaml.load 无 SafeLoader/TLS 校验禁用），22 条模式）、TODO/FIXME 完成度、**描述一致性（货不对板检查**：包内多语言描述 vs 市场描述重叠度，<30% 警告）、**元数据完备性**（frontmatter 必备 name+description，license/keywords/author/version 为加成，思路参考 awesome-lint 与 anthropics/skills 结构规范）→ 源码质量分（10 项通过率，**critical 熔断**：密钥/注入/危险行为任一 critical 级命中即封顶 0.3，参考 OSSF Scorecard 方法论）。安全规则派生/参考 Sentry skill-scanner、gitleaks、PyCQA/bandit（协议与声明见 THIRDPARTY-NOTICES.md）。SkillHub 渠道额外输出平台侧安全报告（keen=科恩实验室 tix.qq.com / sanbu=云鼎实验室，benign=无风险）与 sha256 完整性校验。外部 URL 检查自动过滤可信域名白名单（github/pypi/npmjs 等）。
支持**批量**（一次扫描索引+并发下载缓存，不再每个 id 重扫）：
```bash
python ".../market_search.py" --inspect skill_a,skill_b,skill_c
```
zip 缓存在技能根目录 `cache/`（相对 SKILL_DIR 解析），二次深检秒出；数据新鲜度自查：`python ".../market_search.py" --stats`（快照超 7 天会警告）。
**无本地索引也能深检**：skill_id 不在快照中时，会自动调实时接口按 id 反查 `download_url` 再下载分析（新装/换电脑时不会卡在"skill_id 不在本地快照中"）。zip 内文件名若因打包端编码产生 cp437 乱码，会自动按 UTF-8/GBK 还原，避免 SKILL.md 识别与安全检查失效。
**读透源码再评价**：深检报告给的是结构化信号，你必须基于其中的文件清单和 SKILL.md 长度判断「这个技能真的能做用户要的事吗」，不能只把分数搬进对比表。

### 第 6 步：输出对比结论
必须给出结构化对比，格式：

1. **对比表**（精选 3~5 个真正入围者）：

| 候选 | 来源 | 契合 | 质量 | 效果 | 热度 | 活跃 | 源码质量 | 一句话点评 |
|---|---|---:|---:|---:|---:|---:|---|---|

2. **最终推荐**：明确说"推荐 X"，说明理由（契合点 + 功能质量证据 + 效果/活跃度）
2.5 **玫瑰风向图**（候选间差异值得直观呈现时）：用 `--radar out.svg` 生成的 SVG 让用户比较六维形状差异
3. **备选**：1 个替代方案及适用条件差异
4. **结论诚实度**：若全市场无真正满足需求的选择，直接说"没有现成的，建议自建"，并给出最接近的参考实现

### 第 7 步：安装交付（用户确认后执行，形成闭环）
推荐得到用户认可、用户明确要装（"就装这个"/"帮我装上"）时，直接用宿主内置工具安装，不要让用户自己去市场搜：
1. 调用 `search_and_install_skills`，`{"action": "search", "keywords": ["<技能关键词>"]}` 重新搜索（**必须先搜后装**：name 需逐字复制最近一次搜索结果，不能凭深检时的记忆拼）
2. 在搜索结果中定位推荐的那个技能（按 display_name/描述与推荐结论对上），然后 `{"action": "install", "skill_names": ["<name>"]}`
3. 逐项报告结果：`installed` / `already_installed` / `refused`——不宣称失败项已安装；此工具不升级已装技能
4. 搜索结果里找不到目标（如 SkillHub 技能未收录进该工具）时，兜底引导用户：客户端「技能市场」搜索技能名 → 安装，并给出技能准确名称
5. 安装成功后可跟进一句：需要的话用新技能实际跑一遍验证效果（功能是否达标以实测为准，呼应质量优先原则）
注：安装动作由用户确认触发，走 WorkBuddy 正常安装流程、产生正常安装计数——这与本 skill 检索/深检的"只读"不冲突（推荐环节依旧零写入）。

### 附：发布任何技能前的名称占用自检（必做，踩过坑）

打包上传任何技能前，先用本技能的检索能力检查候选英文名是否已被市场占用（2026-11-05 实测：market-scout 在官方市场与 SkillHub 均已存在同名技能，直接上传被拒「技能名称已被占用」）。上传被拒不仅浪费一次审核，同名还会导致市场混淆：
```bash
python "{SKILL_DIR}/scripts/market_search.py" --check-name "候选英文名"
```
- 四源精确匹配（归一化：大小写/连字符/下划线/空格视为同名）+ 相近名称提示；任一源命中占用则**退出码 2**，可直接用于打包脚本卡点
- 数据缺失的源不再给"✅ 放行"：只要有一个源没被覆盖，结论降级为 ⚠ 并返回**退出码 3**（打包卡点用 2/3 任一非零拦截），先建索引再重查；对刚上架的新名字可加 `--live` 实时复核
- 结论为 ✅ 才允许打包上传；被占用就换名重查，不要带侥幸提交

### 附：发布前打包自检（必做，踩过坑）

名称没问题不代表包没问题。源码里只要残留**作者本机的绝对路径、cookie 文件路径、自己的 uid、cache/data 目录**，打出来的包在别人机器上就是"全源失效"或凭据泄露：
```bash
python "{SKILL_DIR}/scripts/market_search.py" --check-package
```
检查项（**有问题退出码 2**，可直接卡在打包脚本里）：
- 必需文件齐全（SKILL.md / config.json / scripts 三个 py）
- `config.json` 各源 `path` 必须是相对 `data/` 路径；`auth.cookie_file`、`auth.user_id` 必须为空（否则会打包作者的本机路径与身份）
- 目录里不得有 `cache/`、`data/`、`__pycache__/` 与 `.zip/.ndjson/.pyc` 等本地产物
- 逐文本文件扫：本机用户目录、盘符 + `workbuddy`/`Users`/`Trae`/`zcode` 形式的开发机路径、硬编码 JWT/令牌
- SKILL.md frontmatter：`name`/`description` 必备，`display_name`/`description_zh/en`/`category` 缺失仅告警（上架信息需后台补填）

**打包正确姿势**：**逐个列出**要打的文件——`SKILL.md`、`config.json`、`README.md`、`LICENSE`、`THIRDPARTY-NOTICES.md`、`scripts/market_search.py`、`scripts/pull_snapshot.py`、图标；**排除** `cache/`、`data/`、`__pycache__/`、`_live*.txt` 等调试产物。**绝不要用 `scripts/*.py` 通配**：那会把本机私用认证模块（`wb_auth.py`、`custom_auth.py`）一起打进包，市场安全审核会判「涉及获取解密」直接驳回（1.4.0 就栽在这里）。`--check-package` 已把该特征固化为检查项。

## 评估维度定义

**质量优先原则：先看能不能达到效果，再看其他。**

- **功能质量（第一裁决，inspect 决赛圈）**：源码深检中的功能组——SKILL.md 完整性（工作流是否写清）/脚本工程化（**真实实现代码 vs 纯 prompt 空壳**，看脚本数与真实行数）/文档参考齐备/内容完成度/描述一致性（说的功能包里真有没有）/元数据完备。推荐结论必须以功能组结果为主要依据
- **交付质量代理（quality，检索层全量可算）**：描述充实度 0.55 + 命名规范 0.15 + 分类明确 0.15 + 版本维护 0.15。是代理不是质量本身——功能是否真实实现只能靠源码深检裁决
- **效果验证（adoption，仅官方技能源可算）**：use_count/install_count 使用转化率——装了的人是否真的在用。⚠ 仅是参考信号：低频专业功能使用天然少，不可单看，与其他维共同加权
- **需求契合（relevance）**：BM25 排序的名称+描述语义匹配，AI 复评后以此与质量共同定夺
- **热度（popularity）**：官方 use_count/install_count；SkillHub downloads/stars。仅作参考证据，**不与质量混同**
- **维护活跃（freshness）**：updated_at 距今，120 天半衰期
- **权威性（authority）**：官方 builtin/official_sync > featured > 普通；SkillHub verified > 普通
- **安全质量（inspect 决赛圈）**：无密钥/无提示注入/无混淆隐写/无危险行为 4 项 + critical 熔断（critical 命中即封顶 0.3）。源码质量分 < 0.6 的候选不能当第一推荐，哪怕检索分最高

检索结果末尾自带「⚡ 跨源速览」：按质量×契合合成排序四源 Top 候选；热度分各源内归一化，不可跨源横比，跨源对比时以此速览榜为起点再做 AI 复评。

## 官方市场的凭据怎么来

SkillHub 社区市场（24 万）与官方专家包（429）**完全免登录**，装上就能用。
只有官方运营市场（技能 7.6 万 / 专家 4.2 万）需要令牌——该接口没有匿名入口（实测无凭据直接返回 401）。

三条路，任选其一：

1. **环境变量**（最省事）：`WORKBUDDY_BEARER_TOKEN=<你的令牌>`
2. **cookie 文件**：浏览器打开 `www.workbuddy.cn/app` 登录 → F12 → Network → 刷新 → 任一 `/portal/` 请求
   → 右键 Copy as cURL → 整段粘进 `~/.market-lens-cookie.txt`（脚本会自动从 cURL 里抽出 cookie）。
   也可用 `config.json` 的 `auth.cookie_file` 或环境变量 `MARKET_LENS_COOKIE_FILE` 指定别的路径。
   cookie 约 7 天过期，过期后重粘一次
3. **自定义适配器**：在 `scripts/` 下放一个 `custom_auth.py`，实现 `get_token()` 返回令牌。
   该文件不由本技能提供，主包也不包含它

**不配置也能用**：官方源会自动跳过并在结果里说明原因，SkillHub 与专家包照常返回。

## 权限边界

本技能**不读取、不解析、不解密**任何 WorkBuddy 客户端的登录态文件、系统凭据存储或进程内存。
访问官方市场所需的令牌，全部来自用户主动设置的环境变量，或用户自己创建并指示的文件。

- 不访问 `%LOCALAPPDATA%`、`~/Library/Application Support`、`~/.config` 下任何客户端数据目录
- 不做进程内存读取、不做系统凭据解密、不含任何加密算法实现
- 只读两个位置：环境变量，以及用户自己指定的 cookie 文件
- 全程只读市场查询接口，不产生安装计数，不修改市场数据
- `--check-package` 内置「凭据获取类代码特征」扫描（进程内存/凭据解密/登录态文件等），命中即报错，防止误打包

## 注意事项

- 数据快照日 2026-11-28（技能 75.7k / 专家 42k / SkillHub 244k 实测）；市场每日上新，重要决策前用 `--live` 复核头部候选
- **数据完整性要主动核对**：跑完 `pull_snapshot.py` 会打印「本地 N 条 / 源端 M 条」，`--stats` 也会标 ✅完整 / ⚠不完整。
  官方专家源当前有 1 万条硬顶（第 101 页起返回空），本脚本按 reco_rank/use_count/created_at 三种排序轮转合并来突破；
  若 `--stats` 显示不完整，检索与**名称自检**都会漏判，别拿它当全量结论
- **重建索引不会倒退**：拉取按唯一 ID 合并写入而非覆盖，源端收紧上限时旧记录会保留
- **换新电脑/首次安装的前提**：① 想看官方市场两源，需自备令牌或 cookie（不配也能用，只是官方两源跳过，SkillHub 与专家包照常返回）；② Python 可用——`python` 不在 PATH 时改用 `py -3` 或 `python3`；③ 网络可达 `www.workbuddy.cn` 与 `api.skillhub.cn`，若设了失效的 `HTTPS_PROXY` 会自动直连重试一次；④ 用户名含中文不影响使用（请求体走 stdin、下载包走 stdout 由 Python 落盘，规避 curl 的 ANSI 路径解析）
- 本技能不探测任何客户端数据目录：需要令牌时只从环境变量与你指定的 cookie 文件取值（见上文「官方市场的凭据怎么来」）
- **全程只读设计**：检索走查询 API、深检走 CDN 签名直链下载 zip 到本地缓存分析，均不经过任何安装/计数接口，不影响市场上任何技能的 install_count 等数据；只有用户自己在客户端里手动安装才产生真实安装数据
- 专家（expert）解决"怎么想"，技能（skill）解决"怎么做"——需求偏咨询判断推荐专家，偏产出交付推荐技能，可同时推荐
- 连接器暂无全量索引（官方无 REST 接口），涉及连接器需求时告知用户去客户端「连接器」页签查看
- 数据文件缺失时：运行 `python "{SKILL_DIR}/scripts/pull_snapshot.py"` 重建本地索引（认证方式同 live）。**注意默认命令不含 SkillHub**，社区市场缺失时该源整段报「数据文件不存在」，不会静默跳过——看到这条提示就补跑 `pull_snapshot.py skillhub`
- `--live` 的 SkillHub/官方段只取关键词命中的头部若干条，**不是全量扫描**，输出标题里会写明"仅关键词命中前 N 条"；做重名自检或全面选型时必须以本地全量索引为准
