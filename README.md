# 17-Skills · 十七° Skill 合集

[![CI](https://github.com/canyexuanfan/17-Skills/actions/workflows/ci.yml/badge.svg)](https://github.com/canyexuanfan/17-Skills/actions/workflows/ci.yml)

**十七° Agent（s17）官方 Skill 合集。** 每个目录是一个可独立安装的 Agent Skill——把对应文件夹放进你的 Agent 的 skills 目录即可使用。后续会持续收录新的 Skill。

**Official skills collection for the s17 terminal agent.** Each folder is a standalone installable Agent skill — drop it into your agent's skills directory and go. More skills coming.

## 收录的 Skill

| Skill | 一句话 | 许可 |
|-------|--------|------|
| [gzh-to-ima](skills/gzh-to-ima/) | 微信公众号文章抓取并导入 IMA 知识库：官方接口关闭后不再支持全量抓取，新版改走**合集 + 搜狗等免登录通道尽量多抓**（覆盖率如实标注），登录态导入 IMA 功能不变 | MIT |
| [breakout-cli-login](skills/breakout-cli-login/) | 破局官网 CLI 的 Linux 一键安装与微信扫码登录 | AGPL-3.0 |
| [image-copyright-watermark](skills/image-copyright-watermark/) | 隐形版权水印：盲水印 + EXIF/tEXt 署名双保险，盗图可提取溯源取证，纯本地运行 | MIT |
| [image-to-prompt](skills/image-to-prompt/) | 图片高保真反推：把图片反推为可直接复用的文生图提示词，锁定版面、文字、连续色场与细节 | MIT |
| [xweb](skills/xweb/) | X（x.com）命令行客户端：访客态零账号读公开数据，填自己 cookie 解锁全站读能力；预编译签名模块随包分发 | Apache-2.0 |
| [remove-visible-watermark](skills/remove-visible-watermark/) | 图片去可见水印（纯传统算法）：文字描边掩膜、纹理修复、结构引导融合、WorkBuddy 角标模板反算，不用生成式 AI、全程本地离线 | MIT |
| [wechat-sticker-pack](skills/wechat-sticker-pack/) | 微信表情包整理打包：图片/视频素材转微信表情开放平台规范格式（静态 PNG/动态 GIF + 横幅/封面/图标），自带规范校验器 | MIT |
| [private-image-compress](skills/private-image-compress/) | 隐私图片压缩：图片全程不离开本机（127.0.0.1 本地网页工具），不经过 AI 对话与外部服务器，零上传零记录，按平台限额自动寻优 | MIT |
| [market-lens](skills/market-lens/) | 技能搜索引擎：说一句需求，在官方市场 7.6 万 + SkillHub 社区 24 万技能里全量检索，六维评分（契合/质量/效果/热度/活跃/权威）+ 玫瑰风向图，源码级深检（提示注入/硬编码密钥/危险调用，critical 熔断），发布前名称占用自检 --check-name，检索→评估→安装闭环。SkillHub 与专家包免登录即用，官方市场需自备令牌（不读取任何客户端凭据） | Apache-2.0 |

## 安装

**一键安装（推荐）**——交互选择 Skill 并复制进你的 Agent 技能目录：

```powershell
# Windows PowerShell
./install.ps1
```

```bash
# Linux / macOS / Git Bash
./install.sh
```

也支持非交互：`./install.ps1 -Skill xweb -Target "\\path\\to\\agent\\skills"`、
`./install.sh xweb --target ~/.claude/skills`、`all` 安装全部。

**手动安装**：把 `skills/<名字>/` 整个目录复制进 Agent 的 skills 根目录即可，例如：

```text
<你的 agent skills 目录>/
└── gzh-to-ima/           ← 整目录复制
    ├── wechat-to-ima/
    ├── ima-skill/
    └── SKILL.md
```

各 Skill 的详细配置（凭证、依赖、频控等）见对应目录内的 README 与 SKILL.md。

## 许可 · License

- 合集骨架（根 README / CI / .gitignore）：[MIT](LICENSE)
- 各 Skill 保留原始许可：gzh-to-ima 为 [MIT](skills/gzh-to-ima/LICENSE)，breakout-cli-login 为 [AGPL-3.0](skills/breakout-cli-login/LICENSE)，image-copyright-watermark、image-to-prompt、remove-visible-watermark、wechat-sticker-pack 与 private-image-compress 为 [MIT](skills/image-copyright-watermark/LICENSE)，xweb 与 market-lens 为 [Apache-2.0](skills/xweb/LICENSE)
- 收录历史：gzh-to-ima 与 breakout-cli-login 由同名原仓库 subtree 迁入（提交历史完整保留），原仓库已归档并指向本仓库；image-copyright-watermark、image-to-prompt、xweb、remove-visible-watermark、wechat-sticker-pack、private-image-compress、market-lens 为本仓库首发
