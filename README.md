# Video Library Skills

[![CI](https://github.com/zhoumengyang17/video-library-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/zhoumengyang17/video-library-skills/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Docs](https://img.shields.io/badge/docs-GitHub%20Pages-2ea44f.svg)](https://zhoumengyang17.github.io/video-library-skills/)

**English** | [简体中文](README.zh-CN.md) | [Project homepage](https://zhoumengyang17.github.io/video-library-skills/)

A collection of 7 [Agent Skills](https://agentskills.io/specification) for organizing **local film / video libraries**: from library-wide health checks, container metadata audits, subtitle cleanup and filename normalization to spec reports, an offline searchable HTML catalog and read-only collection reconciliation.

Each skill is a self-contained directory: `SKILL.md` (YAML frontmatter + workflow) + `references/` (details loaded on demand) + `scripts/` (runnable tools). They follow the open Agent Skills specification and work with Claude Code, Claude.ai and any compatible client — everything runs locally and offline.

![Seven skills at a glance: video-library-hygiene, video-container-metadata-audit, subtitle-library-hygiene, video-naming-normalization, video-spec-report, media-library-catalog and collection-reconciliation](docs/assets/skills-overview.png)

## Skills at a glance

| Skill | What it does | Typical triggers |
| --- | --- | --- |
| [`video-library-hygiene`](skills/video-library-hygiene/SKILL.md) | **Umbrella workflow**: enumerate → probe → three-stage review → ad cleanup → non-video inspection → dedup/reorganize → version comparison & muxing → naming → catalog / ledger delivery | "clean up my video library", "what's hidden in my media files", "why won't this video play" |
| [`video-container-metadata-audit`](skills/video-container-metadata-audit/SKILL.md) | **Container-layer audit**: ffprobe scan of container tags, track titles, chapters, attachments and embedded covers; full sortable source-data workbook (xlsx); optional subtitle-track ad audit and lossless cleanup | "list metadata of all videos", "any promo / release-group signatures inside" |
| [`subtitle-library-hygiene`](skills/subtitle-library-hygiene/SKILL.md) | **External subtitles**: scan & health-check (encoding, language, cue count, timing, ownership), rename to match the video with language variants | "organize subtitles", "subtitle doesn't match the video" |
| [`video-naming-normalization`](skills/video-naming-normalization/SKILL.md) | **Naming**: strip resolution / bit depth / codec / release-group tokens, normalize to `Chinese.Title.English.Name.Year`; dry-run first, rollback-friendly | "filenames are a mess", "batch rename", "rename folders" |
| [`video-spec-report`](skills/video-spec-report/SKILL.md) | **Spec report**: probe codec, resolution, bitrate, HDR, audio tracks, subtitles, chapters via `mkvmerge -J` and render a structured txt report | "generate a spec sheet", "what are this video's parameters" |
| [`media-library-catalog`](skills/media-library-catalog/SKILL.md) | **Library catalog page**: scan a media library into a single-file offline HTML catalog — searchable, filterable by category / studio, click to reveal the file in Explorer | "turn my library into a searchable page", "group movies by studio" |
| [`collection-reconciliation`](skills/collection-reconciliation/SKILL.md) | **Collection diff**: normalize titles, collapse multiple versions of the same film, then compute set differences between two collections / share lists — read-only, no downloads | "what's missing vs. this cloud share", "reconcile before filling gaps" |

## Install

### Claude Code (plugin marketplace, recommended)

```text
/plugin marketplace add zhoumengyang17/video-library-skills
/plugin install video-library-skills@video-library-skills
```

### Download packaged skills (no git required)

Open the [Releases page](https://github.com/zhoumengyang17/video-library-skills/releases/latest) and download the ready-to-use packages:

- `video-library-skills-all.zip` — all 7 skills (the archive top level holds the 7 skill folders directly; unzip into your skills directory)
- Single-skill packages: `video-library-hygiene.zip`, `video-container-metadata-audit.zip`, `subtitle-library-hygiene.zip`, `video-naming-normalization.zip`, `video-spec-report.zip`, `media-library-catalog.zip`, `collection-reconciliation.zip`
- Documentation: `README.zh-CN.md`, `README.md`, `LICENSE`
- `SHA256SUMS.txt` — SHA-256 checksums for the zip packages

```bash
# all skills (unzip into the user-level skills directory)
unzip video-library-skills-all.zip -d ~/.claude/skills/
# or ~/.agents/skills/
```

Windows PowerShell:

```powershell
Expand-Archive .\video-library-skills-all.zip -DestinationPath "$env:USERPROFILE\.claude\skills"
```

### Manual install (any Agent Skills–compatible client)

```bash
git clone https://github.com/zhoumengyang17/video-library-skills.git

# personal skills (available in all projects)
mkdir -p ~/.claude/skills && cp -r video-library-skills/skills/* ~/.claude/skills/

# or project-level skills only
mkdir -p .claude/skills && cp -r video-library-skills/skills/* .claude/skills/
```

Windows PowerShell:

```powershell
git clone https://github.com/zhoumengyang17/video-library-skills.git
New-Item -ItemType Directory -Force "$env:USERPROFILE\.claude\skills" | Out-Null
Copy-Item -Recurse -Force video-library-skills\skills\* "$env:USERPROFILE\.claude\skills\"
```

Keep the folder name identical to the `name` field in `SKILL.md` (e.g. `~/.claude/skills/video-library-hygiene/SKILL.md`).

## Suggested combinations

| Scenario | Recommended order |
| --- | --- |
| First contact with an unknown library | `video-library-hygiene` (health check + classification) → `video-container-metadata-audit` (metadata workbook) |
| Removing embedded ads | `video-library-hygiene` or `video-container-metadata-audit` (lossless stream-copy cleanup, no re-encoding) |
| Renaming & subtitles | `video-naming-normalization` → `subtitle-library-hygiene` |
| Deliverables | `video-spec-report` (specs) → `media-library-catalog` (HTML catalog) |
| Gap filling / checking a share | `collection-reconciliation` (read-only diff first) |

## Requirements

- **Python 3.10+**: most scripts use the standard library only.
  - `video-container-metadata-audit`: `pip install -r skills/video-container-metadata-audit/requirements.txt` (`openpyxl`, needed only for the xlsx report)
  - `video-library-hygiene`: some scripts optionally use `openpyxl`, `Pillow`, `numpy` (see each script's header)
- **ffmpeg / ffprobe**: installed and available on `PATH` (container analysis, frame and cover extraction).
- **MKVToolNix**: `mkvmerge`, `mkvextract`, `mkvpropedit` (on Windows usually in `C:\Program Files\MKVToolNix`; the Python helpers in `skills/video-library-hygiene/scripts/_env.py` and the metadata-audit toolbox also probe WinGet links/packages and common Unix locations automatically).
- **PowerShell**: only for `media-library-catalog` scan / protocol scripts and `video-library-hygiene/scripts/ps/` (Windows).

### Portable paths & environment variables

No library or per-machine tool path is hardcoded in the current scripts. Before running scripts that operate on a media library, point them at your own folders and optional tool overrides:

| Variable | Required | Meaning |
| --- | --- | --- |
| `VIDEO_LIBRARY_ROOT` | yes (library workflows) | Root directory of the video library being analyzed |
| `VIDEO_LIBRARY_BACKUP_ROOT` | optional | Read-only backup copy used for existence cross-checks |
| `VIDEO_CLEAN_STAGING` | for cross-drive remux | Staging directory on another drive (e.g. `D:\VS_clean_staging`) |
| `FFMPEG_PATH` / `FFPROBE_PATH` | optional | Override the auto-detected ffmpeg / ffprobe executable |
| `MKVMERGE_PATH` / `MKVEXTRACT_PATH` / `MKVPROPEDIT_PATH` | optional | Override auto-detected MKVToolNix executables |

```powershell
$env:VIDEO_LIBRARY_ROOT = 'D:\VideoLibrary'
$env:VIDEO_LIBRARY_BACKUP_ROOT = 'D:\VideoLibrary_Backup'
python .\skills\video-library-hygiene\scripts\enumerate_v5.py
```

```bash
export VIDEO_LIBRARY_ROOT=/media/library
python skills/video-library-hygiene/scripts/enumerate_v5.py
```

For `scan_catalog.ps1`, pass `-Root` explicitly, e.g. `.\scan_catalog.ps1 -Root 'D:\VideoLibrary' -Out '.\catalog.json'`.

## Repository layout

```text
.
├── .claude-plugin/
│   └── marketplace.json          # Claude Code plugin marketplace manifest
├── .github/                      # CI workflow, issue forms and PR template
├── CONTRIBUTING.md               # Contribution guide
├── CODE_OF_CONDUCT.md            # Contributor Covenant
├── SECURITY.md                   # Vulnerability reporting policy
├── LICENSE                       # MIT
├── README.md                     # English (this file)
├── README.zh-CN.md               # 简体中文
├── docs/
│   ├── index.html                # Project landing page (GitHub Pages)
│   └── assets/skills-overview.png
├── examples/                     # Synthetic, privacy-safe runnable examples
├── tests/                        # Repository-level unittest checks
└── skills/
    ├── video-library-hygiene/
    │   ├── SKILL.md
    │   ├── references/
    │   └── scripts/              # includes _env.py and PowerShell scripts under ps/
    ├── video-container-metadata-audit/
    │   ├── SKILL.md
    │   ├── requirements.txt
    │   ├── references/
    │   ├── scripts/
    │   └── tests/                # unittest smoke tests
    ├── subtitle-library-hygiene/
    ├── video-naming-normalization/
    ├── video-spec-report/
    ├── media-library-catalog/
    │   ├── SKILL.md
    │   ├── assets/               # offline HTML templates
    │   ├── references/
    │   └── scripts/
    └── collection-reconciliation/
```

## Design conventions

- **Read-only first, dry-run before apply**: rename and cleanup scripts preview by default; nothing is written until you pass `-Apply`.
- **Lossless main feature**: ad removal uses stream-copy remuxing (`-c copy` / `mkvmerge`), never re-encoding.
- **Traceable**: every finding is tied to "file × location × original text" with read-back assertions; uncertain items are left for human review.
- **Progressive disclosure**: `SKILL.md` keeps only the main workflow (all under 500 lines); details live in `references/`, runnable code in `scripts/`, loaded only when needed.

## Tests

```bash
python -m unittest discover -s skills/video-container-metadata-audit/tests -v
python -m unittest discover -s tests -v
```

The CI workflow runs both suites on Linux and Windows, plus Python syntax checks and a scan for leaked personal paths. External-tool smoke tests skip cleanly when ffmpeg / MKVToolNix are unavailable. A synthetic, runnable example lives in [`examples/README.md`](examples/README.md).

## Contributing & security

Contributions, bug reports and new audit patterns are welcome — please read [CONTRIBUTING.md](CONTRIBUTING.md), follow the [Code of Conduct](CODE_OF_CONDUCT.md), and use the [issue forms](https://github.com/zhoumengyang17/video-library-skills/issues/new/choose). Report security or privacy problems privately as described in [SECURITY.md](SECURITY.md). See the [project homepage](https://zhoumengyang17.github.io/video-library-skills/) for an overview.

## License

[MIT](LICENSE) © 2026 zhoumengyang17.

Third-party account names, domains and release/subtitle-group names appearing in the documentation and script examples come from real audit cases and are kept only to illustrate detection patterns. They are unrelated to the author and do not imply any endorsement.