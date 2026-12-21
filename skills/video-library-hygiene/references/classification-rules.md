# Embedded-Payload Classification Rules and Regex Semantics

> Detailed rules for the four-category judgement, for use during scanning/cleanup. Rules come from manual triage of real libraries; conservative by default (prefer keeping to deleting wrongly).

## Contents
1. [Four-category overview](#four-category-overview)
2. [URL and domain rules](#url-and-domain-rules)
3. [Blacklist vocabulary (delete)](#blacklist-vocabulary-delete)
4. [Whitelist vocabulary (keep)](#whitelist-vocabulary-keep)
5. [Contact / promo imperatives / disclaimers](#contact--promo-imperatives--disclaimers)
6. [Labor-credit protection](#labor-credit-protection)
7. [On-screen vs comment-only](#on-screen-vs-comment-only)
8. [Edge cases and judgements](#edge-cases-and-judgements)

## Four-category overview

| Category | Typical features | Handling |
|---|---|---|
| ads Ad / referral | third-party streaming-site URLs, cloud-share links, QQ/WeChat groups, QR codes, requests | delete |
| tool Tool signature | default signature URLs of encoders/muxers/subtitle tools | keep |
| credit Labor credit | fansub/ripper group names, official sites, station logos, staff credits | keep (grey area) |
| disclaim Disclaimer | "for study only / delete within 24h / all rights reserved / contact to remove" | keep |

## URL and domain rules

- URL matching: `https?://`, `www.`, and `[a-z0-9][a-z0-9-]{1,}.<tld>`.
- Common commercial/referral TLDs: `com cn net org me cc xyz top info tv club site online shop link app ly gg co.uk` etc.
- On a URL hit, first decide whether it belongs to a tool (TOOLTOK) / cast (CAST) / release group (RELGRP); if so, not an ad.
- Only count as an ad when the URL is a third-party source site / streaming site / cloud drive / share promoter.

## Blacklist vocabulary (delete)

Manually confirmed strong referral words (ATOK; deleted in both on-screen and comments; overrides credits):

```
yydshd  bit.ly  tigole  gg.gg  110mb2  lwgod  yyets  cmct
lggzs  ysepan  link3.cc  ad0531  4ksg  4K时光
```

> These are high-confidence "confirmed ad" words; new libraries may append actual hits, but every added word must be traceable to a concrete ad line.

## Whitelist vocabulary (keep)

Tool signatures (TOOLTOK; URLs in comments are kept):

```
edensrising  demon.co.uk  anime-fansubs  aegisub  sourceforge  github.
gnu.org  videolan  ffmpeg.  x265  x264  mkvtoolnix  python.org
w3.org  microsoft.  apple.  vobsub  subtitleedit  popsub  srtedit
gabest  libass  matroska  fontforge  dejavu  noto  adobe
create font  font by  redcheek  default.net
```

Release groups (RELGRP; excluded during container scan):

```
FGT RARBG FRDS CHD WiKi beAst FLUX CtrlHD DEA D-Z0N3 NCmt
HHWEB bbq b0mb DON EbP FTW HiFi HiSD KRaLiMaRKo LRG MTeam
NTb PTer QfG ROCCaT SbR SiCFoN TEPES ViSUM Z26 ZQ BM HDS
WebDL GGK OurTV SPARKS PSYCHD Geek CMRG HONE CAKES SiC TBS
4K4U HQMUX BHD HDA frugal Tigole QxP ASM SURCODE dAV1nci HiveWeb
```

## Contact / promo imperatives / disclaimers

- **Contact (CONTACT)**: QQ group numbers (`qq群[:：]?\d{5,}`), "企鹅群", "群号", WeChat / 薇信 / vx IDs, official accounts, QR codes, "scan to join", "join group", "film exchange group", "fansub recruiting", etc.
- **Promo imperatives (PROMO)**: "please visit www/http", "访问/点击 http", "visit/for more http", "Sponsored by", "Download ... drive links/bluray", "for more films visit", "cloud drive download/share", Lanzou / Aliyun Drive / Quark.
- **Disclaimer (DISCLAIM)**: "for study/reference only", "delete within 24 hours", "delete after download", "copyright belongs to …", "not for commercial use", "contact to remove on infringement".

Judgement notes:
- Write CONTACT/PROMO precisely so dialogue lines (e.g. lines containing "群" or "微信") are not killed by mistake.
- If a disclaimer line is essentially a fansub credit ("credit + for study only"), keep it under KEEPSIGN; only delete pure disclaimer templates.

## Labor-credit protection

KEEPSIGN (if hit, even disclaimer lines are kept):

```
字幕组 诸神 kamigami 曙光社 本字幕由 整理修订 本集参与 片源
枫雪 fxdm opfans 圣城 cnscg kaizoku ani-comic 漫游 popgo
dorafans 译制 翻译 校对 时间轴 监制 后期 压制 统筹 荣誉出品
本影片由 translat
```

CREDIT (staff credits; counted as credit unless strong referral):

```
翻译 校对 监制 时间轴 后期 美工 统筹 总监 压制 片源 制作 特效
润稿 校订 staff translator proofreader timer encoder editor
```

## On-screen vs comment-only

- **On-screen**: ASS/SSA `Dialogue:`, SRT cues, VTT cues (what viewers actually see).
- **Comment-only (not visible)**: `Comment:`, lines starting with `;`, `//` lines, ScriptInfo header fields (Title/Translator etc.), VTT `NOTE`.
- Judgement differences:
  - Visible area: delete only ATOK, CONTACT, PROMO, pure disclaimers; keep labor credits / tools / official / platform / dialogue.
  - Comment area: delete ATOK, non-tool URLs, CONTACT, disclaimers; keep tool comments and staff credits without URLs.

## Tag stripping (restoring split-character ads)

- ASS: `re.sub(r'\{[^}]*\}','',t)` removes `{...}` style tags.
- HTML: `re.sub(r'<[^>]+>','',t)` removes `<font ...>` etc.
- HTML entities: `&nbsp;→space`, `&amp;→&`, `&lt;→<`, `&gt;→>`, `&#58;→:`.
- Newlines: `\N` / `\n` → newline, `\h` → space.

## Edge cases and judgements

| Case | Judgement | Reason |
|---|---|---|
| redcheek.net in 赛尔号大电影2 | tool, keep | RealVideo/Helix encoder tool signature |
| creator=qiyi in a Tom & Jerry f4v | platform mark, keep | iQIYI source platform mark, not third-party referral |
| title "4K时光 4kSG.Com" on the 4K video stream of Titanic | ads, clean | source-site watermark (in video-stream title, not burned in) |
| cmct appears only in an ASS Style definition name | keep | not displayed; renaming the style breaks the subtitle |
| fansub name + official site + "for study only" | credit, keep | labor credit, not a commercial ad |
| filename contains 【www.at008.com】 but nothing inside the container | needs authorization | ad is in the filename; renaming requires user approval |
| broken bitmap subtitle (.sup.smi, empty when converted to srt) | delete after confirmation | header is neither PGS nor text; no value to the feature |