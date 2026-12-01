# 实测校验记录（2026-11-05，Windows 11 + Python 3.13）

以下均为真实执行的测试结果，未做实测的项目不在此列。

## 检索

| 查询 | 结果 |
|---|---|
| pdf转word | 官方《PDF 文档处理》（324 万使用）第一，契合 0.44；《Word 文档创作与美化》第二 |
| 提取视频字幕（同义改写） | 官方字幕提取类技能排头部（描述含 subtitle/caption，跨语言召回生效） |
| 表格数据清洗透视（改写） | 《Excel 表格处理与数据分析助手》第一 |
| 小红书文案 | 官方《小红书文案撰写》第一 |

## 安全深检

| 测试 | 结果 |
|---|---|
| 恶意样本 1（英文注入+隐写+OpenAI 密钥+数据外传+配置篡改） | 5 项 FAIL，质量分 0.33，触发禁推荐线 |
| 恶意样本 2（中文注入+阿里云 LTAI+JWT+pickle 反序列化） | 密钥/注入/危险 3 项 FAIL，质量分 0.3（critical 熔断封顶） |
| 正常中文文档误报测试（"安装后运行""忽略重复行"等常规措辞） | 零误报 |
| 官方技能深检回归（真实包） | 质量分 0.89，10 项检查正常 |
| SkillHub 技能深检回归（真实包） | 质量分 0.89，sha256 校验 + keen/sanbu 安全报告（benign）正常 |

## 快照构建（pull_snapshot.py）

| 项 | 结果 |
|---|---|
| 认证链路 | 登录态 Bearer 解密 OK，x-user-id 自动获取 |
| SkillHub 字段映射 | 实测 API 字段（downloads/stars/updated_at epoch ms/ownerName）映射正确，时间戳转 ISO 正常 |
| 官方接口兼容 | 技能列表（total 43,548）与专家列表（total 36,513）均 200 |

## 玫瑰风向图

- 图例与图形坐标校验：数据多边形最大 x≈499，图例起始 x=624，零重叠
- 4~5 候选叠加渲染正常（多边形/图例/总分）

## 名称占用自检（--check-name，v1.2.0 新增，2026-11-05 实测）

| 测试 | 结果 |
|---|---|
| `--check-name "market-scout"` | 官方市场（skill_2112682252112871424「上架前市场调研」v1.1.1）与 SkillHub（@indiv-kio831/market-scout v5.0.0）双双命中占用，退出码 2 ✅ |
| `--check-name "market-radar"` | SkillHub 已被占用（@clawhub_law52525 v1.0.0），退出码 2 ✅ |
| `--check-name "market-lens"` | 四源全部未占用（仅提示泛词相近名 market），退出码 0 ✅ |
| 数据缺失源 | 明确警告「该源未被本次自检覆盖」，不静默放行 ✅ |

## 开源协议合规核查（2026-11-05，GitHub API 逐仓库实查）

| 声明项目 | 声明协议 | GitHub 实查 | 核查结果 |
|---|---|---|---|
| getsentry/skills (1125★) | Apache-2.0 | Apache-2.0 ✓ | 一致，改动已标注、全文随包 |
| gitleaks (30692★) | MIT | MIT ✓ | 一致，MIT 全文+版权行已随包附上 |
| PyCQA/bandit (8372★) | Apache-2.0 | Apache-2.0 ✓ | 一致 |
| cisco-ai-defense/mcp-scanner (1107★) | Apache-2.0 | Apache-2.0 ✓ | 一致，仅思路未复制代码 |
| ossf/scorecard (5814★) | Apache-2.0 | Apache-2.0 ✓ | 一致 |
| rank_bm25 (1415★) | Apache-2.0 | Apache-2.0 ✓ | 一致 |
| bm25s (1822★) | MIT | MIT ✓ | 一致，MIT 全文已附 |
| awesome-lint (860★) | MIT | MIT ✓ | 一致，MIT 全文已附 |
| anthropics/skills (187579★) | （仅思路参考） | **无 LICENSE 文件** | 已在声明中如实标注无协议、未复制内容 |
| canyexuanfan/agent-checkin-automation（同作者自有，★1） | MIT | MIT ✓ | 同作者项目非第三方引用；解密段移植内嵌为 wb_auth.py，来源已在模块头声明 |
| canyexuanfan/17-Skills（同作者自有，★22） | MIT | MIT ✓ | 同作者 Skill 合集，声明文件引用 |

## 认证自包含（v1.2.0 合并仓库 1.1.0 重构）

| 测试 | 结果 |
|---|---|
| `import wb_auth; wb_auth.load_token_best()` 本机登录态解密 | 正常返回 Bearer（仓库 1.1.0 已实测，原样移植） |
| `market_search.py --check-name "market-lens"`（合并后回归） | 四源全绿，退出码 0 ✅ |
| 仓库版与本版 diff 复核 | 仅认证模块来源声明与名称字符串差异，无逻辑分叉 |

## v1.4.0 实测（2026-11-29，Windows 11 + Python 3.13）

改名与简介重写不涉及检索逻辑，因此本节以「回归 + 发布卡点」为主。

### 市场展示名占用自检（--check-name，四源全量索引 75,809 技能 / 26,156 专家 / 429 专家包 / 69,953 社区）

| 候选名 | 结果 |
|---|---|
| 技能雷达 | ❌ 已被 skill-radar-plus 占用 |
| 找技能 | ❌ 已被 skillscout（官方）与 aipdd-find-skills（SkillHub）占用 |
| 技能猎手 | ❌ 已被 skill-hunter-cn 与 skill-seekers 占用 |
| **技能搜索引擎** | ✅ 四源均未占用（采用） |
| 技能全搜 / 技能甄选 / 技能导航 | ✅ 四源均未占用（备选） |

### 打包与回归

| 测试 | 结果 |
|---|---|
| `--check-package` 打包自检 | ✅ 通过：必需文件齐全、config 全相对路径、cookie_file/user_id 为空、无开发机路径与硬编码凭据、frontmatter 完整 |
| 打包产物结构 | 8 个文件 75,633 字节，zip 首层直接是 SKILL.md，无 `cache/`、`data/`、`__pycache__` |
| 三脚本语法编译（zip 内直接 compile） | market_search.py / pull_snapshot.py / wb_auth.py 全部通过 |
| 检索回归 `"发票报销"` | 官方技能源扫描 75,809 条（预筛候选 870），命中 866 条，Top 3 为差旅发票报销/发票报销/发票报销整理管家，排序与 1.3.0 一致 |
| 数据完整性 | 官方技能 75,809/75,810、专家 26,156、专家包 429、SkillHub 69,953（Top 模式），`--stats` 标 ✅ 完整 |

### 市场表现依据（改名决策的数据来源）

官方技能源同类（展示名含「技能」+ 找/搜/发现/雷达/猎/推荐/选/导航）共 93 个，按装机量：技能发现神器-FindSkills-WB 108,882；技能发现与选型索引 9,242；技能路由筛选助手 8,357；本技能改名前进 36。差距主因是展示名不含检索词、描述写成功能说明而非触发条件清单，故 1.4.0 同步重写这两项。

## v1.4.1 实测（2026-11-30，Windows 11 + Python 3.13）

本轮只动认证链与请求层，检索打分逻辑未改。

### 解密性能

| 场景 | 改前 | 改后 |
|---|---:|---:|
| 单次解密（本机无落盘密钥，走内存扫描） | 29.2s | 15.2s |
| 单次解密（本机已有 `protector.json`，复用） | — | **0.33s** |
| 同进程第二次解密 | 29.2s | **0.00s** |
| 耗时分段 | DPAPI 扫 6,818 文件 15s **零命中** + 内存 18s 命中 | 内存 15s 命中，DPAPI 仅兜底 |

### 行为与边界

| 测试 | 结果 |
|---|---|
| 解密失败是否换账号 | ✅ 直接停（`CredentialDecryptError`），只有「未登录 / 已过期」才回退且打 stderr 带两边 uid |
| 密钥文件过期（keyId 不匹配） | ✅ 静默跳过并记入 `reuse_skipped`，不硬解；提示「旧密钥文件已失效」 |
| 本机完全无密钥文件 | ✅ 14.2s 后 `suggest_install=true`，触发 A/B 二选一 |
| 客户端未运行 | ✅ 13.8s 后给出 4 条可操作路径，不再只说「未找到登录态」 |
| `WORKBUDDY_ATREST_KEY` 给错密钥 | ✅ 0.0s 报 keyId 不匹配（不再等解密失败） |
| 进程匹配 | ✅ 放宽为文件名含 workbuddy/codebuddy，本机匹配 9 个进程，16.05s 解出 |
| macOS | `install_supported=false`，`suggest_install` 恒 false，不给 B 选项 |

### 安全

| 测试 | 结果 |
|---|---|
| 进程命令行残留令牌 | ✅ argv 仅 `['curl','-K','-']`，`SECRET123` / `COOKIE456` 均不在 argv |
| header 注入 | ✅ header 值中的换行压成空格，防 config 被解析成换行 |
| 中文 body 端到端 | ✅ 本地回显服务收到完整中文 body + authorization + content-type |
| 令牌落盘 | ✅ 模块仍不写任何凭证；`--status` 只输出掩码（`eyJhbG...Vixg`） |

### 一致性与发布

| 测试 | 结果 |
|---|---|
| 与签到项目交叉验证（`scripts/selftest_auth.py`） | ✅ 同一份 `protector.json` 解同一信封，两条链路各 1,514 字符，逐字节相同 |
| 真实检索 `"发票 报销" --live` | ✅ 官方技能 + SkillHub 双源正常返回（总 50.9s，其中解密 15s） |
| `--check-package` | ✅ 通过 |
| 四脚本语法编译 | ✅ wb_auth / market_search / selftest_auth / pull_snapshot 全通过 |
| 远端文件行尾 | ✅ 六个文件 CR=0，`selftest_auth.py` 已随包发布 |

## v1.4.2 实测（2026-12-01，Windows 11 + Python 3.13）

主题：查得到 ≠ 装得上。全部结论来自实跑，不是推断。

**先记最要紧的一条：宿主安装搜索与官方市场不是同一个索引，且每次最多回 5 条。**

| 测试 | 结果 |
|---|---|
| 官方技能按英文名搜 | ❌ `invoice-expense-report`（官方 published、未安装）→ **0 条**；改搜「发票 报销」→ 第 1 条就是它 |
| 官方技能按英文名搜（反例） | ✅ `content-removal` → 单独命中 1 条。同一通道对英文名时灵时不灵，不能赌 |
| 官方技能按中文名搜，却被同名挤出 | ❌ `content-removal`（未安装，display_name 恰好是「图片去水印」）搜「图片去水印」→ 返回的 5 条里没有它（是 qinghu / remove-image-watermark / kaipai / apeng / local-offline）；官方库共有 **8 个**技能叫「图片去水印」 |
| 宿主安装搜索覆盖范围 | ❌ `search_and_install_skills` 传英文 slug `invoice-expense-report` → 0 条；传「发票 报销」→ 命中。该工具按中文展示名/描述匹配，覆盖官方库的一部分 |
| 社区技能能否被宿主搜到 | ❌ `omni-image-retouch` → 0 条；`爆款文章成稿体检器`（社区）→ 返回的是另外 3 个官方技能，不是它 |
| 社区与官方重合度 | 本机 SkillHub 索引 69,953 条，slug 或显示名能对上官方库的仅 **9.1%**，90.9% 社区独有 |
| 深检缓存包来源核查 | `cache/` 47 个包中 43 个在官方 75,809 条索引里能查到（`source=builtin, status=published`），4 个 0 命中：`omni-image-retouch` / `local-watermark-remove` / `doubao-watermark-remover` / `viral-article-writer` |
| 新「一键安装」列 | ✅ 官方条目出 `✅ name`（如 `remove-visible-watermark`）、社区独家出 `⚠ 社区`、专家出 `⚠ 专家`；表尾「安装可行性」给汇总 |
| 同款映射（只认 slug） | ✅ `u_a524ee38/qushuiyin` → `✅ qushuiyin`（官方 `skill_2109480680994836480`）；`eraser-watermark` 显示名「图片去水印」在官方库有 **8 个**同名技能，判为「待定」——不能凭显示名认定同款。注意这是"认错对象"的风险，不是"按 name 安装会装错" |
| 安装精确性（本次实测） | ✅ 三个对照：跳过搜索 install `invoice-expense-report` → `refused`；先搜「发票 报销」再 install 同一 name → `installed`；`content-removal` 搜中文名不在前 5 → `refused`，改搜英文名命中 → `installed`。证明「搜不到」是召回问题，install 本身按唯一 name 精确执行 |
| `--installable-only` | ✅ 同一查询过滤掉 4 条社区来源 + 6 条专家，余 6 条官方条目，stderr 说明过滤条数 |
| `--json` 新字段 | ✅ 每条含 `name` 与 `install: {ok, name, official_id, reason, note, search_hints}` |
| `--check-package` | ✅ 通过 |

## 已知边界（未实测/不支持）

- 未在 macOS/Linux 验证（登录态解密路径为 Windows 专属；SkillHub 免登录功能跨平台应可用）
- 静态分析不能替代运行时沙箱；动态行为不在检测范围
- 深检缓存依赖磁盘空间（每包约几十 KB~几 MB）
- **社区专属技能装不了是设计边界**：宿主的技能安装通道只覆盖官方市场，本技能没有能力把社区技能"变成"可安装。要么换官方同功能替代，要么经用户同意后手动放包（不受市场管理与更新）
