# 实测校验记录（2026-11-05，Windows 11 + Python 3.13）

以下均为真实执行的测试结果，未做实测的项目不在此列。

## 1.5.0 认证改造后的回归（2026-11-29）

1.4.0 因包内 `scripts/wb_auth.py`（进程内存扫描 + 系统凭据解密 + AES 复刻）被市场安全审核判「涉及获取解密」驳回。1.5.0 整体移除该模块，本次针对改造后的认证行为重新实测：

| 测试 | 方法 | 结果 |
|---|---|---|
| 官方接口匿名叫法 | 不带 authorization / cookie 直接 POST 技能列表 | **HTTP 401** `invalid_token` —— 证实无匿名入口，必须用户自备令牌 |
| 无凭据时的降级 | 解压发布包到空目录（无 data/、无私用模块）跑 `--live --sources official_skills` | ✅ 明确提示"未提供官方市场凭据，官方源跳过"，给出两条自备做法，进程不崩 |
| SkillHub 免登录 | 同一空目录跑 `--live --sources skillhub` | ✅ 正常返回 Top N（文档转Markdown / 会议纪要 / 专利解析） |
| 本机零配置（适配器） | 本机 `scripts/custom_auth.py` → 本机私有模块 | ✅ 官方实时接口正常返回（发票类 Top 2） |
| 打包自检 | `--check-package` | ✅ 通过；凭据获取类代码特征 0 命中 |
| 包内容审计 | 解压后全文扫进程内存/凭据解密/登录态文件/JWT 模式 | ✅ 0 命中；本机路径 0 命中 |
| 发布包构成 | 白名单逐个列出 | 7 文件 64,721 字节，首层直接 SKILL.md；**不含** `wb_auth.py` / `custom_auth.py` / `cache` / `data` / `__pycache__` |
| 离线检索回归 | `"发票报销" --top 3` | ✅ 官方技能 75,809 条扫描、专家 26,156 条扫描，Top 3 与 1.4.0 一致 |
| 脚本编译 | `py_compile` | ✅ market_search.py / pull_snapshot.py 通过 |

> 下表 1.4.0 及更早的记录中，凡涉及"登录态 Bearer 解密""wb_auth.py 移植""三脚本编译"的条目均已随模块移除而失效，仅作历史留存。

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
| canyexuanfan/agent-checkin-automation（同作者自有，★1） | MIT | MIT ✓ | 同作者项目非第三方引用；早期版本曾移植其登录态解密段，1.5.0 起该模块已整体移除 |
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

## 已知边界（未实测/不支持）

- 未在 macOS/Linux 实测；1.5.0 起认证只走环境变量与用户自建 cookie 文件，无平台专属代码，跨平台应可用（SkillHub 与专家包本身免登录）
- 静态分析不能替代运行时沙箱；动态行为不在检测范围
- 深检缓存依赖磁盘空间（每包约几十 KB~几 MB）
