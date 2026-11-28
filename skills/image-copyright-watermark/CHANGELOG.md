# 更新记录

## 1.1.2 — 2026-11-29

### 文档修正：「环境备注」去掉开发机绝对路径

原文把某个具体机器上的 venv 绝对路径写进了 SKILL.md，换机器或分发后完全不可用，属于误导。改为通用表述：依赖齐了直接跑，缺了 `pip install -r requirements.txt`。保留两条跨环境通用提示（`PYTHONIOENCODING=utf-8` 防中文乱码、opencv `fallbacked to CV_8U` 警告可忽略）。

### 修复：`robust_check.py --keep-dir` 目录不存在时崩溃

`--keep-dir` 之前直接拼路径写文件，目录不存在就 `FileNotFoundError`（默认路径走 `mkdtemp` 会自动建，所以一直没暴露）。改为先 `os.makedirs(exist_ok=True)`。

### 新增已知坑：产物路径含中文会让水印「写出失败」

实测 cv2 5.x 的 `imwrite` 遇到非 ASCII 路径**静默返回 False、不抛异常**，表现为命令退出码 1 但没有任何报错，产物文件根本不存在。`blind_watermark.embed()` 内部就是 `cv2.imwrite`，所以产物落进中文目录名（如 `.../图片素材/`）就会踩。SKILL.md 已补说明：产物路径尽量用纯 ASCII；命中该现象时先把图写到英文临时目录再 `shutil.move` 回目标位置。

### 仓库说明

`tests/` 下的 `test_ori.png`、`test_ori-watermarked.png`、`attack_half.png`、`attack_q85.jpg` 均由 `tests/run_test.py` 现场生成，属运行产物，不入版本库（已在 `.gitignore` 排除）。

## 1.1.1 — 2026-09-29

### 文档补充：换密码 / 换水印文本的正确做法

新增「换密码 / 换水印文本」小节。要点：必须**用无水印原图重新 embed**，不能在水印图上二次嵌入（频域加性修改会累积画质损失）；密码从不写入图片元数据，所以只能重出图；重出后必须**双向校验**——新凭据应 match，同时旧密码也应跑一次 verify 并得到 no-match，确认旧钥匙真正失效而非新旧共存。

（触发场景：用户要求把某张已交付海报的 password 轮换。实测新密码 match/1.0、旧密码 no-match/0.0、四场景 4/4，文档化后下次直接照做。）

## 1.1.0 — 2026-09-29

### 新增：交付前自检 `scripts/robust_check.py`

之前只有合成测试图（1200×800）的鲁棒性数据，无法回答"这张具体交付图扛不扛得住"。新增一条命令，对任意已加水印的真实图片跑四场景并给出 `passed: n/4`：

| 场景 | 模拟的盗图动作 |
|---|---|
| 无损直读 | 基线，应恒为 100% |
| JPEG q85 重压缩 | 微信/微博/小红书等平台二压 |
| 缩小 50% 再放回原尺寸 | 传图床再下载 |
| PNG -> WebP -> PNG | 格式转换分发 |

嵌入 workflow 同步改为「embed → robust_check 全 4/4 match → 才交付」。中间产物走系统临时目录并自动清理，不污染原图文件夹。

首张真实交付图（可灵 AI 海报，1080×1350，水印 `©十七°`，80 bits）四场景全部 `match / 1.0`。

### 文档补充

SKILL.md 增加「环境备注」：记录本机已就绪的 venv 路径、`PYTHONIOENCODING=utf-8` 的必要性（避免中文水印文本乱码）、以及 opencv `Unsupported depth image ... fallbacked to CV_8U` 属正常回退可忽略。

## 1.0.0 — 2026-09-29

### 首发：一个工具三个动作

- **嵌入（embed）**：DWT-DCT-SVD 频域盲水印 + EXIF（JPEG）/ tEXt chunk（PNG）版权署名，一次操作双保险。产物默认 PNG 无损；用户坚持 JPEG 时自动走 q95 + 4:4:4 高保真。
- **查验（verify）**：双路取证——自动读属性层（Artist/Copyright/水印文本/位长）+ 凭密码提取频域水印，输出 match / weak / no-match / meta-only 四级判定与匹配率，可直接截图存证。
- **清除（remove）**：`from-original`（用无水印原图重出，画质零损失）优先；`destructive`（重采样+轻模糊+剥 EXIF）兜底，须明示画质代价。

### 鲁棒性按实测写，不按官方 README 写

官方宣称的抗裁剪能力实测未复现（裁剪 20% 提取失败），因此对外文档一律不宣传抗裁剪。实测通过的场景：无损拷贝 100%、JPEG q85 重压缩 94.1%（模拟平台二压）、缩小 50% 再放回原尺寸 100%。完整矩阵见 VALIDATION.md 与 `references/technique.md`。

### 工程细节

- blind_watermark 欢迎语会污染 stdout，已用 `bw_notes.close()` 静默，脚本输出保证为一行 JSON。
- 水印位长（wm_bits）不可按字符数估算，embed 时写入图片元数据并输出给用户保存；verify 三级回退（参数 > 图片元数据 > 提示补凭证）。
- 凭证三元组 `wm_text / wm_bits / password` 由用户自行保存，图片本身不携带密码。
