---
name: market-lens
display_name: 技能搜索引擎
display_name_en: Skill Search Engine
description: 技能搜索引擎。用户说"帮我找个能 X 的技能/有没有能做 X 的 skill/该装哪个技能/哪个最好用/这几款帮我对比一下"时触发：在 WorkBuddy 官方运营市场（技能 7.6 万/专家 4.2 万/专家包 429）与 SkillHub 社区市场（24 万）四大数据源做 BM25 全量检索（IDF 加权 + 同义词扩展跨语言召回）；候选按契合、质量、效果、热度、活跃、权威六个维度打分排序，--radar 可生成玫瑰风向图直观对比；决赛圈候选再做 10 项源码级深检（硬编码密钥、提示注入、字符隐写、危险脚本，critical 熔断），输出对比表与最优推荐；用户确认后直接调用内置工具安装。纯标准库零依赖，免配置（自动复用本机客户端登录态），检索与深检全程只读不影响市场数据。触发词：帮我找个技能/有没有能做X的技能/该装什么技能/哪个技能最好/推荐个技能/技能对比/技能评分/技能搜索/skill 选型/帮我装上/找个专家。
description_zh: 说一句需求，在官方市场 7.6 万 + SkillHub 社区 24 万技能里全量检索；候选按契合、质量、效果、热度、活跃、权威六维打分排序，头部再做 10 项源码级安全体检（硬编码密钥、提示注入、危险脚本），输出对比表并给出最优推荐，确认后直接帮你装好。
description_en: "Say what you need in one sentence, and search all 76k official plus 240k SkillHub community skills, rank them with six-dimension scoring, deep-inspect source code for safety and quality, recommend the best match, and install it once you confirm."
examples_zh: ["帮我找个能把 PDF 转成 Markdown 的技能", "有没有能做发票识别报销的 skill？对比一下哪个最好", "我想做小红书图文，该装哪些技能？帮我一并装上"]
examples_en: ["Find me a skill that converts PDF to Markdown", "Any skill for invoice recognition and reimbursement? Compare the top ones", "I want to make Xiaohongshu image posts. Which skills should I install?"]
category: productivity-tools
version: 1.4.4
author: 十七°
---

# market-lens —— 技能搜索引擎

目标：用户只需说出需求，你负责在全市场找出最合适的技能/专家，并给出有依据的对比评估结论。

## 可用数据源（本地全量索引，脚本秒级扫描）

| 源 | 规模 | 特点 | 能否一键安装 |
|---|---|---|---|
| 官方运营市场·技能 | 约 7.6 万 | 含 use_count/install_count 热度、分类、更新时间 | ✅ 可（宿主安装通道只覆盖这一源） |
| 官方运营市场·专家 | 约 4.2 万 | agent 型专家，含描述、来源权威度 | ⚠ 在专家中心启用 |
| 官方专家包(内置) | 429 | 腾讯官方出品，免登录 COS 源 | ⚠ 在专家中心启用 |
| SkillHub 社区 | 约 24.4 万 | 下载量/stars，社区生态 | ⚠ 多数只能手动装（见下） |

> 数字为 2026-11-28 实测源端 total，市场每日增长。**官方源与 SkillHub 是两个独立数据源**：
> 官方源（技能 7.6 万 / 专家 4.2 万）与 SkillHub（24.4 万）内容不重叠，只建官方索引时
> 社区技能在检索和名称自检里都是盲区——这是"SkillHub 里的技能看不到"的唯一原因。
>
> **更要紧的一条**：能查到 ≠ 装得上。宿主的 `search_and_install_skills` 与客户端「技能市场」
> 都只认官方库，社区技能在那边搜不到（实测本机 SkillHub 索引 69953 条中仅 9.1% 有官方同款条目）。
> 所以检索结果每条都带「一键安装」列：`✅ name` 表示可直接装，`⚠ 社区` 表示搜得到但装不上。

## 工作流程

### 开始前：凭证自检（首次必做，之后可跳过）

官方市场接口需要登录态。**首次在本机使用本技能**时先跑一次自检，按结果决定要不要跟用户说话：

```bash
python "{SKILL_DIR}/scripts/wb_auth.py" --status
```

它输出一段 JSON，看 `ok` 与 `key_source` 两个字段，分三种处理：

| 返回 | 含义 | 你要做的 |
|---|---|---|
| `ok=true`，`key_source` 含「复用」 | 本机已有可用的解密凭证（别的工具提取过密钥），已直接复用 | **什么都别说**，直接进第 0/1 步 |
| `ok=true`，`key_source` 含「扫描」 | 能解，但本机没有已落盘的密钥，每开一个新进程要重扫内存约 15 秒 | 简短说一句「首次使用需解析本机登录态，约 15 秒」，然后照常检索。用户抱怨慢时再给下面的选项 |
| `ok=false` | 解不开（客户端没运行 / 密钥定位失败 / 密钥已轮换） | 按下面的「二选一」问用户 |

`suggest_install=false` 时**不要提 B 选项**（典型是 macOS：那个工具取不到密钥），只走 A。

**二选一话术**（只在 `ok=false`，或用户明确抱怨每次十几秒时使用）：

> 本机还没拿到 WorkBuddy 的登录凭证，两条路都可以：
> **A. 用技能自带的解密模块** —— 不用装任何东西，但每次调用都要重新解析一遍（约 15 秒），且 WorkBuddy 客户端要保持运行。
> **B. 装作者的自动签到工具** —— 它在首次安装时就把密钥提取好落盘，之后秒开（实测 0.3 秒）；顺带每天自动领 WorkBuddy 积分。
> 两边的解密模块是同一套实现（同一套 AAD 帧、同一套 keyId 派生规则），已交叉验证过：同一份密钥解同一个信封，两边输出的明文逐字节一致。B 只多了一步「把密钥存下来」。

用户选 B 时再给安装命令（只在这里出现一次，不要主动贴）：

```powershell
git clone https://github.com/canyexuanfan/agent-checkin-automation
powershell -ExecutionPolicy Bypass -File agent-checkin-automation\workbuddy-checkin\install_windows.ps1
```

- 用户选 A：继续跑，不再提这件事
- 用户选 B：**等用户自己执行或明确同意后**再动手；不要替换本技能的 `scripts/wb_auth.py`
- macOS 上 B 不适用：该工具的内存扫描是 Win32 实现，Mac 取不到密钥。Mac 用户只能选 A（或手工提供 `WORKBUDDY_ATREST_KEY` / 密钥文件）
- `reuse_skipped` 非空说明本机有密钥文件但 keyId 与当前登录态不符（客户端轮换过密钥）——可顺带提一句「旧密钥文件已失效，装 B 的话它会自己更新」，然后按 A 继续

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
- 官方源需登录态（零配置自动解密客户端登录态；或 config.json 配 cookie；或环境变量）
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
- `--installable-only` 只留能一键安装的候选（过滤掉 SkillHub 社区专属：搜得到但装不上），给"要装"的场景用
- **每条结果带「一键安装」列**：`✅ name` 可直接装（name 就是安装要传的标识）、`⚠ 社区` 社区专属装不上、`⚠ 专家` 走专家中心；表尾「安装可行性」给汇总。装不上与装得上必须一眼可辨，不能等用户点了安装才发现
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
- live 认证三级（自动降级）：① **零配置**——由技能包内**自包含**的 `scripts/wb_auth.py` 解密本机 WorkBuddy 客户端登录态（`%LOCALAPPDATA%\CodeBuddyExtension` **或** `WorkBuddyExtension` `\Data\Public\auth\workbuddy-desktop.info` 的 accessToken，5.6.2+ 为 AES-256-GCM 信封；密钥多级定位：`WORKBUDDY_ATREST_KEY` → `WORKBUDDY_ATREST_KEY_FILE` → **复用本机已落盘的密钥文件**（任一本机工具提取过的 `protector.json`，keyId 与当前信封一致才采用，命中即 0.1 秒）→ 运行中客户端进程内存 → DPAPI blob；`python scripts/wb_auth.py --status` 可查看当前实际走的是哪一级）→ Bearer 调门户 API（已实测技能/专家接口均接受，30 天有效）。**不依赖任何其它技能**，只需客户端**正在运行且已登录**（密钥只驻留其进程内存，关掉客户端就解不开）② cookie 兜底（`config.json` 的 auth.cookie_file，或默认位置 `~/.workbuddy/market-lens-cookie.txt`，7 天过期）③ 环境变量 `WORKBUDDY_BEARER_TOKEN` 显式指定。401 时提示：重新登录客户端后重试，或 F12 Copy as cURL 更新 cookie 文件
  - **失败会给出诊断**：凭据全不可用时，报错文案会带具体原因（如"客户端进程内未找到 atRestSecretKey"）与三条可操作解决路径，不再静默返回"不可用"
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

1. **对比表**（精选 3~5 个真正入围者）。「可安装」列必填：`✅ name` 或 `⚠ 社区/专家`，用户要装的时候全看这一列：

| 候选 | 来源 | 契合 | 质量 | 效果 | 热度 | 活跃 | 源码质量 | 可安装 | 一句话点评 |
|---|---|---:|---:|---:|---:|---:|---|---|---|---|

2. **最终推荐**：明确说"推荐 X"，说明理由（契合点 + 功能质量证据 + 效果/活跃度）。若最优是社区专属，同一段里就说清"它装不上，官方同功能的是 Y（✅ name）"
2.5 **玫瑰风向图**（候选间差异值得直观呈现时）：用 `--radar out.svg` 生成的 SVG 让用户比较六维形状差异
3. **备选**：1 个替代方案及适用条件差异
4. **结论诚实度**：若全市场无真正满足需求的选择，直接说"没有现成的，建议自建"，并给出最接近的参考实现

### 第 7 步：安装交付（用户确认后执行，形成闭环）

**先读「安装」列和「搜词」列。** `✅` = 官方市场有据可查、可装；`⚠ 专家` = 在专家中心启用，不走技能安装；`⚠ 待定` = 社区来源，官方市场没有同 slug 的条目，需先确认。"搜词"是把目标召回出来用的关键词。

**一个必须讲清的事实：安装不会因同名找错。** 安装传入的是 `name`（如 `content-removal`），这是全局唯一的 slug；同名的只是中文显示名（官方库有 8 个都叫「图片去水印」），但它们的 name 各不相同。所以"找到目标后按 name 装"这一步是精确的。真正麻烦的是**搜索召回**：同名太多时，目标会被挤出每次最多 5 条的返回里，看起来像"搜不到"——这是没找到，不是装错。

安装步骤（用户说"就装这个/帮我装上"时执行）。**必须先 search 再 install，两步都不可省**——直接 install 会返回 `not in the marketplace catalog`，这是误导文案，真实意思是"本次会话还没搜到过它"，不是市场里没有：

1. 用「搜词」列的词搜：`{"action": "search", "keywords": ["<搜词>"]}`。中文名优先（实测 `invoice-expense-report` 搜英文名返回 0 条，搜「发票 报销」第 1 条就是它）；同名多条时改用该条的 `name` 精确搜（`content-removal` 用英文名单独命中 1 条）。
2. 在结果里找到目标：用 `name` 逐字比对取回安装名。这里比对是为了**确认哪条是目标**，不是怕装错——装的时候传 name 本身就是精确的。
3. 目标不在返回的 5 条里时，换第二轮关键词：去掉修饰词或加品牌词（"图片去水印助手"→"图片去水印"；描述里的"美图设计室"）。
4. 还不行就第三轮：从深检报告/描述里挑一个该技能独有的词（功能名、厂商名）。
5. 命中后 `{"action": "install", "skill_names": ["<name>"]}`，逐项报告 `installed` / `already_installed` / `refused`——不宣称失败项已安装；此工具不升级已装技能。

三轮都搜不到时，**按身份分流**（旧版写的"引导用户去客户端技能市场搜"是错的：社区技能在那儿同样搜不到，等于把问题原样推回去）：
6. **官方技能仍搜不到**：说明宿主安装索引没收录它（不是市场没有它——本技能的全量索引里有 `skill_id`/`name`/`version` 为证）。如实告诉用户："这个官方库里有，但本机安装搜索没返回它"，给出**准确的中文名 + 英文 name**，让用户在客户端「技能市场」按中文名搜索安装；不要拿深检缓存的 zip 硬装（装上了也不受市场管理）。注意这只是检索召回失败，不代表该技能装不了——软件里能直接装的，原则上都能走这条路装。
7. **SkillHub 社区专属**：只有两条路，且必须让用户选：
   - **A. 换官方同功能技能**（首选）：给出检索结果里 `✅` 的同功能条目及其 name，能正常安装、能跟市场更新
   - **B. 手动装**：把深检缓存的包解到技能目录（`cache/skill_*.zip`）。必须明确告知：**这不是市场安装**，客户端市场不显示它、不跟随更新、卸载要手动删目录。用户未明确同意就不要做。
8. 安装成功后可跟进一句：需要的话用新技能实际跑一遍验证效果（功能是否达标以实测为准，呼应质量优先原则）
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

**打包正确姿势**：只打 `SKILL.md`、`config.json`、`README.md`、`LICENSE`、`THIRDPARTY-NOTICES.md`、`scripts/*.py`（`wb_auth.py` 必须在）、图标；**排除** `cache/`、`data/`、`__pycache__/`、`_live*.txt` 之类调试产物。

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

## 注意事项

- 数据快照日 2026-11-28（技能 75.7k / 专家 42k / SkillHub 244k 实测）；市场每日上新，重要决策前用 `--live` 复核头部候选
- **数据完整性要主动核对**：跑完 `pull_snapshot.py` 会打印「本地 N 条 / 源端 M 条」，`--stats` 也会标 ✅完整 / ⚠不完整。
  官方专家源当前有 1 万条硬顶（第 101 页起返回空），本脚本按 reco_rank/use_count/created_at 三种排序轮转合并来突破；
  若 `--stats` 显示不完整，检索与**名称自检**都会漏判，别拿它当全量结论
- **重建索引不会倒退**：拉取按唯一 ID 合并写入而非覆盖，源端收紧上限时旧记录会保留
- **换新电脑/首次安装的四个前提**（缺任一条都会"查不到市场技能"，且现在会给出对应诊断）：① 客户端**已登录且保持运行**（解密密钥只驻留其进程内存）；② Python 可用——`python` 不在 PATH 时改用 `py -3` 或 `python3`；③ 网络可达 `www.workbuddy.cn` 与 `api.skillhub.cn`，若设了失效的 `HTTPS_PROXY` 会自动直连重试一次；④ 用户名含中文不影响使用（请求体走 stdin、下载包走 stdout 由 Python 落盘，规避 curl 的 ANSI 路径解析）
- 登录态目录同时探测 `CodeBuddyExtension` 与 `WorkBuddyExtension`（客户端迭代中两种命名都用过），只认前者会在新版客户端上"找不到登录态"
- **全程只读设计**：检索走查询 API、深检走 CDN 签名直链下载 zip 到本地缓存分析，均不经过任何安装/计数接口，不影响市场上任何技能的 install_count 等数据；只有用户自己在客户端里手动安装才产生真实安装数据
- 专家（expert）解决"怎么想"，技能（skill）解决"怎么做"——需求偏咨询判断推荐专家，偏产出交付推荐技能，可同时推荐
- 连接器暂无全量索引（官方无 REST 接口），涉及连接器需求时告知用户去客户端「连接器」页签查看
- 数据文件缺失时：运行 `python "{SKILL_DIR}/scripts/pull_snapshot.py"` 重建本地索引（认证同 live 三级自动降级）。**注意默认命令不含 SkillHub**，社区市场缺失时该源整段报"数据文件不存在"，不会静默跳过——看到这条提示就补跑 `pull_snapshot.py skillhub`
- `--live` 的 SkillHub/官方段只取关键词命中的头部若干条，**不是全量扫描**，输出标题里会写明"仅关键词命中前 N 条"；做重名自检或全面选型时必须以本地全量索引为准
