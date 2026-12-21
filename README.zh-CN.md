# 视频库整理技能集 · Video Library Skills

[![CI](https://github.com/zhoumengyang17/video-library-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/zhoumengyang17/video-library-skills/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Docs](https://img.shields.io/badge/docs-GitHub%20Pages-2ea44f.svg)](https://zhoumengyang17.github.io/video-library-skills/)

[English](README.md) | 简体中文 | [项目主页](https://zhoumengyang17.github.io/video-library-skills/)

面向**本地影视 / 视频库**整理的 7 个 [Agent Skills](https://agentskills.io/specification)：从全库体检、容器元数据审计、字幕整理、命名规范化，到规格报告、离线影视资料库网页与片库差异对账。

每个技能都是一个独立目录：`SKILL.md`（YAML frontmatter + 主流程）+ `references/`（按需加载的细则）+ `scripts/`（可直接运行的脚本）。可被 Claude Code、Claude.ai 以及任何兼容 Agent Skills 开放规范的客户端渐进式加载，全程本地运行、离线可用。

![七个技能总览：video-library-hygiene、video-container-metadata-audit、subtitle-library-hygiene、video-naming-normalization、video-spec-report、media-library-catalog 与 collection-reconciliation](docs/assets/skills-overview.png)

## 技能一览

| 技能 | 作用 | 典型触发 |
| --- | --- | --- |
| [`video-library-hygiene`](skills/video-library-hygiene/SKILL.md) | **总纲**：全库枚举 → 探测 → 三阶段复查 → 广告清理 → 非视频查验 → 冗余整理 → 多版本对比合并 → 命名规范 → 检索目录 / 台账交付 | 「整理我的影视库」「查查片库里夹带了什么」「这个视频怎么不能播」 |
| [`video-container-metadata-audit`](skills/video-container-metadata-audit/SKILL.md) | **封装层元数据审计**：ffprobe 全量扫描容器标签、轨道标题、章节、附件、内嵌封面，输出可筛选的全量源数据总表（xlsx）；可选字幕轨文本广告审计与无损清理 | 「列出所有视频的元数据」「视频里有没有推广/压制组署名」 |
| [`subtitle-library-hygiene`](skills/subtitle-library-hygiene/SKILL.md) | **外挂字幕**：枚举与体检（编码、语言、条数、时间轴、归属），规范命名成与正片同名 + 语言变体 | 「整理字幕」「字幕和视频不同步 / 对不上」 |
| [`video-naming-normalization`](skills/video-naming-normalization/SKILL.md) | **命名规范化**：剥离分辨率/码深/编码/发布组等技术段，统一成 `中文名.English.Name.年份`，先 dry-run 后执行、可回滚 | 「文件名太乱」「批量改名」「文件夹改名」 |
| [`video-spec-report`](skills/video-spec-report/SKILL.md) | **规格报告**：用 `mkvmerge -J` 探测编码、分辨率、码率、HDR、音轨、字幕、章节，生成结构化 txt | 「生成规格报告」「这个视频什么参数」 |
| [`media-library-catalog`](skills/media-library-catalog/SKILL.md) | **影视资料库网页**：扫描媒体库生成单文件离线 HTML 检索目录，可搜索、按类别/制片公司筛选，点击直接在资源管理器定位并打开影片 | 「把片库做成可搜索的网页」「电影清单按公司分类」 |
| [`collection-reconciliation`](skills/collection-reconciliation/SKILL.md) | **片库差异对账**：两个片库/分享清单标准化片名、折叠同片多版本后做集合差集，只读不下载 | 「网盘合集和本地盘差哪些」「补片前盘点」 |

## 安装

### Claude Code（插件市场，推荐）

```text
/plugin marketplace add zhoumengyang17/video-library-skills
/plugin install video-library-skills@video-library-skills
```

### 下载技能包（无需 git）

打开 [Releases 页面](https://github.com/zhoumengyang17/video-library-skills/releases/latest) 下载即用压缩包：

- `video-library-skills-all.zip` — 全部 7 个技能（压缩包顶层直接是 7 个技能文件夹，解压到 skills 目录即可使用）
- 单个技能包：`video-library-hygiene.zip`、`video-container-metadata-audit.zip`、`subtitle-library-hygiene.zip`、`video-naming-normalization.zip`、`video-spec-report.zip`、`media-library-catalog.zip`、`collection-reconciliation.zip`
- 说明文档：`README.zh-CN.md`、`README.md`、`LICENSE`
- `SHA256SUMS.txt` — 压缩包 SHA-256 校验值

```bash
# 全部技能（解压到用户级技能目录）
unzip video-library-skills-all.zip -d ~/.claude/skills/
# 或 ~/.agents/skills/
```

Windows PowerShell：

```powershell
Expand-Archive .\video-library-skills-all.zip -DestinationPath "$env:USERPROFILE\.claude\skills"
```

### 手动安装（任何兼容 Agent Skills 的客户端）

```bash
git clone https://github.com/zhoumengyang17/video-library-skills.git

# 个人技能（对所有项目生效）
mkdir -p ~/.claude/skills && cp -r video-library-skills/skills/* ~/.claude/skills/

# 或只装进某个项目
mkdir -p .claude/skills && cp -r video-library-skills/skills/* .claude/skills/
```

Windows PowerShell：

```powershell
git clone https://github.com/zhoumengyang17/video-library-skills.git
New-Item -ItemType Directory -Force "$env:USERPROFILE\.claude\skills" | Out-Null
Copy-Item -Recurse -Force video-library-skills\skills\* "$env:USERPROFILE\.claude\skills\"
```

安装后请保持目录名与 `SKILL.md` frontmatter 的 `name` 一致（如 `~/.claude/skills/video-library-hygiene/SKILL.md`）。

## 推荐组合

| 场景 | 建议顺序 |
| --- | --- |
| 第一次接触一个陌生片库 | `video-library-hygiene`（体检 + 分类）→ `video-container-metadata-audit`（元数据总表） |
| 清理夹带广告 | `video-library-hygiene` 或 `video-container-metadata-audit`（流复制无损清理，不重编码） |
| 改名与字幕 | `video-naming-normalization` → `subtitle-library-hygiene` |
| 整理交付 | `video-spec-report`（规格）→ `media-library-catalog`（网页目录） |
| 补片 / 核对合集 | `collection-reconciliation`（只读对账，先找缺失再动手） |

## 环境与依赖

- **Python 3.10+**：绝大多数脚本只使用标准库。
  - `video-container-metadata-audit`：`pip install -r skills/video-container-metadata-audit/requirements.txt`（`openpyxl`，仅生成 xlsx 时需要）
  - `video-library-hygiene`：部分脚本按需使用 `openpyxl`、`Pillow`、`numpy`（见各脚本头部说明）
- **ffmpeg / ffprobe**：已安装并在 `PATH` 中可用（封装层分析、抽帧、抽封面）。
- **MKVToolNix**：`mkvmerge`、`mkvextract`、`mkvpropedit`（Windows 默认装在 `C:\Program Files\MKVToolNix`；`skills/video-library-hygiene/scripts/_env.py` 与元数据审计工具箱也会自动探测 WinGet Links/Packages 及常见 Unix 路径）。
- **PowerShell**：仅 `media-library-catalog` 的扫描/协议注册脚本与 `video-library-hygiene/scripts/ps/` 下的脚本需要（Windows）。

### 可移植路径与环境变量

当前脚本不写死任何片库路径或单机工具路径。运行前用环境变量指向自己的目录，必要时覆盖工具路径：

| 环境变量 | 是否必需 | 含义 |
| --- | --- | --- |
| `VIDEO_LIBRARY_ROOT` | 是（片库流程） | 待处理视频库的根目录 |
| `VIDEO_LIBRARY_BACKUP_ROOT` | 可选 | 只读备份根目录，用于交叉核对文件是否存在 |
| `VIDEO_CLEAN_STAGING` | 跨盘重封装时需要 | 另一块盘上的暂存目录（如 `D:\VS_clean_staging`） |
| `FFMPEG_PATH` / `FFPROBE_PATH` | 可选 | 手动指定 ffmpeg / ffprobe 可执行文件 |
| `MKVMERGE_PATH` / `MKVEXTRACT_PATH` / `MKVPROPEDIT_PATH` | 可选 | 手动指定 MKVToolNix 可执行文件 |

```powershell
$env:VIDEO_LIBRARY_ROOT = 'D:\VideoLibrary'
$env:VIDEO_LIBRARY_BACKUP_ROOT = 'D:\VideoLibrary_Backup'
python .\skills\video-library-hygiene\scripts\enumerate_v5.py
```

```bash
export VIDEO_LIBRARY_ROOT=/media/library
python skills/video-library-hygiene/scripts/enumerate_v5.py
```

`scan_catalog.ps1` 需显式传入 `-Root`，例如 `.\scan_catalog.ps1 -Root 'D:\VideoLibrary' -Out '.\catalog.json'`。

## 仓库结构

```text
.
├── .claude-plugin/
│   └── marketplace.json          # Claude Code 插件市场清单
├── .github/                      # CI 工作流、Issue 表单与 PR 模板
├── CONTRIBUTING.md               # 贡献指南
├── CODE_OF_CONDUCT.md            # 贡献者公约
├── SECURITY.md                   # 安全问题报告流程
├── LICENSE                       # MIT
├── README.md                     # English
├── README.zh-CN.md               # 简体中文（本文件）
├── docs/
│   ├── index.html                # 项目主页（GitHub Pages）
│   └── assets/skills-overview.png
├── examples/                     # 合成数据示例（无隐私、可直接运行）
├── tests/                        # 仓库级 unittest 检查
└── skills/
    ├── video-library-hygiene/
    │   ├── SKILL.md
    │   ├── references/
    │   └── scripts/              # 含 _env.py 与 ps/ 下的 PowerShell 脚本
    ├── video-container-metadata-audit/
    │   ├── SKILL.md
    │   ├── requirements.txt
    │   ├── references/
    │   ├── scripts/
    │   └── tests/                # unittest 冒烟测试
    ├── subtitle-library-hygiene/
    ├── video-naming-normalization/
    ├── video-spec-report/
    ├── media-library-catalog/
    │   ├── SKILL.md
    │   ├── assets/               # 离线 HTML 模板
    │   ├── references/
    │   └── scripts/
    └── collection-reconciliation/
```

## 设计约定

- **只读优先、先 dry-run 后执行**：改名、清理类脚本默认只预览，确认后才 `-Apply` 落盘。
- **正片无损**：去广告用流复制重封装（`-c copy` / `mkvmerge`），不重编码。
- **可追溯**：每条判断都落到「文件 × 位置 × 原文」，交付前回读断言；无法确认的留给人工复核。
- **渐进式披露**：`SKILL.md` 只写主流程（均少于 500 行），细节放进 `references/`，可执行代码放进 `scripts/`，用到才加载。

## 测试

```bash
python -m unittest discover -s skills/video-container-metadata-audit/tests -v
python -m unittest discover -s tests -v
```

CI 会在 Linux 与 Windows 上运行两套测试，并额外执行 Python 语法检查与个人路径泄露扫描。缺少 ffmpeg / MKVToolNix 时，依赖外部工具的冒烟测试会自动跳过。可运行的合成数据示例见 [`examples/README.md`](examples/README.md)。

## 参与贡献与安全

欢迎提交改进、Bug 报告和新的审计模式——请先阅读 [CONTRIBUTING.md](CONTRIBUTING.md)，遵守 [行为准则](CODE_OF_CONDUCT.md)，并通过 [Issue 表单](https://github.com/zhoumengyang17/video-library-skills/issues/new/choose) 反馈。安全或隐私问题请按 [SECURITY.md](SECURITY.md) 私下报告。项目概览见 [项目主页](https://zhoumengyang17.github.io/video-library-skills/)。

## 许可

[MIT](LICENSE) © 2026 zhoumengyang17。

文档与脚本示例中出现的第三方账号、域名、压制/字幕组名称等来自真实审计案例，仅用于展示识别模式，与作者无关，不代表任何推荐或背书。