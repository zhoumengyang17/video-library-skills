# Classification Rules, Keyword Library and Real Case Library

Read this before writing classification logic. All rules come from a real audit of 14665 files (mp4 9769 / mkv 4713 / ts 128 / flv 52 / avi 2 / rmvb 1); all cases are actual hits. The file counts in the text are **historical measurements, only to convey the scale of rules — new tasks always trust the freshly read-back numbers**.

> **Single-copy regex convention**: QQ_RE, WECHAT_RE, URL_RE, GARBLED_RE and subtitle strong signatures
> SUBTITLE_AD_PATTERNS are maintained only in `scripts/_toolbox.py`; `classify_findings.py`
> imports them directly. The regexes listed here are illustrative copies — **when they conflict with
> the code, `_toolbox.py` wins**; never write another copy in a script.

## Contents

1. [Scan positions and value fields](#1-scan-positions-and-value-fields)
2. [Judgement principles](#2-judgement-principles)
3. [Keywords and regex library](#3-keywords-and-regex-library)
4. [Class definitions and real cases](#4-class-definitions-and-real-cases)
5. [Misjudgement boundaries (easy to get wrong)](#5-misjudgement-boundaries-easy-to-get-wrong)
6. [Technical field whitelist (not ads)](#6-technical-field-whitelist-not-ads)
7. [Subtitle-track internal text judgement (extension stage)](#7-subtitle-track-internal-text-judgement-extension-stage)

---

## 1. Scan positions and value fields

For each ffprobe record, the following texts participate in matching in order:

| Position | Value |
|---|---|
| `format_tags.*` | all container tag key-values (note key case is not fixed: `ENCODER`/`encoder`/`Muxer`/`movie/encoder`) |
| `streams[].title` | track title (video/audio/subtitle all scanned) |
| `streams[].language` | language tag |
| `streams[].extra_tags` | all custom tags except the technical whitelist; **attachment streams' `filename`/`mimetype` live here, and embedded covers (attached_pic video streams) may also carry `filename`/`mimetype`** |
| `streams[].disposition` | streams with `attached_pic` are embedded covers; register their filename |
| `chapters[].title` | chapter names (hot spot for QQ-number referral) |
| basename of the file path | used only for the "filename class", never in container-layer conclusions |

## 2. Judgement principles

1. **Judge by both "position" and "content"**: `encoder=HandBrake` is technical info; `encoder=www.aliyun.com - Media Transcoding` is a transcoding-service credit (class B); the same kind of URL, an official programme page (olympics.com) is class C.
2. **Classify first, count later**: a hit value belongs to one and only one class; the same file may appear in several hits and classes, counted "deduped by file".
3. **Domain regex wide rather than narrow**: first sweep all URL/domain-looking values for manual (AI) review, then classify — don't start with exact whitelist matching.
4. **Cover filenames are not enough — extract the image**: an ad-looking filename (`年糕QQ1347486579.jpg`) must be extracted; an ordinary filename (cover.jpg) may also be an ad — count all non-font attachments, then batch-extract images from suspicious sources.
5. **Garbled text is also a mark**: `片尾锟斤拷锟斤拷始` is an encoding-damaged "end credits start" chapter mark added by a source platform (B_credit). Now auto-detected by `GARBLED_RE` (锟斤拷, consecutive U+FFFD, high-bit Latin mojibake) — no more misses.
6. **Filenames and container layer strictly separated**: `【公众号：xxx】` in filenames appears thousands of times but does not mean the container layer has a problem; keep two ledgers apart.

## 3. Keywords and regex library

### 3.1 Strong referral signals (hit → class A)

The following are illustrative copies; **the exact expressions are in `_toolbox.py`**:

```python
# QQ number/group: require 5-12 digits to avoid ordinary-number false hits
QQ_RE = re.compile(r"(q群[\s:：]*\d{5,12}|qq(?:群|号)?[\s:：]*\d{5,12})", re.I)
# Hit examples: QQ:924282761, QQ群1077354721-年糕封装, 年糕QQ1347486579.jpg
# WeChat / official account: includes the homophone "公总号" and wx IDs
WECHAT_RE = re.compile(r"(微信|公众号|公总号|wechat|wx[\s:：]*[a-z0-9_-]{4,})", re.I)
# URL: TLD merged from all historical suffixes (com/cn/net/org/io/cc/me/tv/info/xyz/top/club/
# site/shop/store/online/vip/gov/edu/app/link/live); boundaries include Chinese and Chinese punctuation
URL_RE = re.compile(r"(https?://|www\.|[a-z0-9][a-z0-9-]{0,30}\.(?:<TLD list>)"
                    r"(?:[:/\s\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]|$))", re.I)
```

Chinese referral words (scanned in tags/chapters/cover filenames/filenames):

```
公众号、公总号、微信、微博、QQ群、Q群、企鹅、加群、关注、扫码、扫一扫、二维码、
订阅、更多资源、更多影片、更多电影、获取更多、敬请关注、访问、网址、网站、
店铺、淘宝、闲鱼、拼多多、赞助、打赏、资源站、资源网、百度云、百度网盘、
蓝奏、夸克、阿里云盘、迅雷、pan.、网盘、t.me、telegram、discord、whatsapp、
频道、频道号、引流、推广、广告
```

### 3.2 Source/platform/tool signals (hit → class B; URL split in 3.3)

```
字幕组、压制、封装、制作、剪辑、录制组、rip by、encoded.by、packed by、release group、
iqiyi、爱奇艺、bilibili、哔哩、优酷、腾讯视频、芒果、搜狐、乐视、西瓜、抖音、快手、
HDCTV、XCoder、FormatFactory、ShanaEncoder、Media Transcoding、aliyun
```

### 3.3 Filename extraction regexes (separate class)

```python
[
 (r"【更多资源关注公[总众]号[：:]([^】]*)】", "filename_official_account"),
 (r"【公众号[：:]([^】]*)】",                "filename_official_account"),
 (r"【百度云盘下载】",                       "filename_baidu_cloud"),
 (r"\[(www\.[^\]]+)\]",                      "filename_url"),
 (r"【(bbs\.[^】]+)】",                      "filename_url"),
 (r"微博@([^\s。\[\]【】]+)",                 "filename_weibo"),  # underscores allowed; exclude periods/brackets
 (r"\[更多请\s*[：:]([^\]]+)\]",             "filename_referral"),
]
```

### 3.4 Title release-group suffix regex (class B)

```python
suffix_re = re.compile(r"(-[A-Za-z0-9]{2,12})$|(by\.[A-Za-z0-9@.]+)$|^(\[(CR|NF|HMAX|AMZN)\])")
# Hits: ...Atmos-FGT, ...Atmos-SWTYBLZ, ...DTS-X.7.1-TASTED, ...-年糕,
#       Game.of.Thrones.S01E06...by.Wall-E@beAst, [CR] One Piece ...
```

## 4. Class definitions and real cases

`findings.json` has seven fixed keys, mapping to Excel sheets:

| Key | Class |
|---|---|
| `A_promo` | A referral/promo inside the container layer |
| `B_url` | B unrelated URL inside the container layer |
| `B_credit` | B unrelated credit inside the container layer |
| `C_official` | C content-related official info (not ads) |
| `filename` | filename promo marks (not container layer) |
| `disc_image` | .iso disc image (not video, not damaged) |
| `anomaly` | abnormal file |

`_meta` contains `scanned`, `covers_to_check` (strong-signal covers to extract), `covers_survey` (full cover survey).

### Class A: referral/promo inside the container layer (34 files in this audit)

| Tactic | Hit content | Position | Actual files |
|---|---|---|---|
| Embedded cover replaced with a QQ channel QR code | cover filename `年糕QQ1347486579.jpg`; extraction confirmed a Tencent channel image "年糕的频道 A / 频道号 pd53024004 / scan QR to join" | video stream attached_pic | 怪物：丽兹·波顿的故事 E01–E08 (8); Batman trilogy (3) |
| Video-stream title carries a QQ group | `QQ群1077354721-年糕封装` | video stream title | 怪物 E01–E08 (8) |
| Chapter names carry QQ numbers | `QQ:924282761` (21 files), `QQ:24282761` (40 episodes, one digit short — likely typo) | chapter title | 数码宝贝第5部_拯救者 01/02/03/06/09/32–48 |
| Audio track title carries a site domain | `台配国语-yydshd.com`, `日语-yydshd.com` | audio stream title | 海贼王 1004.mkv |

### Class B: unrelated URLs inside the container layer (130 files in this audit)

| Hit value | Field | Count | Note |
|---|---|---|---|
| `http://www.iqiyi.com` | FLV `creator` | 52 | iQIYI platform mark |
| `www.aliyun.com - Media Transcoding` | MP4 `encoder` | 48 | Alibaba Cloud media transcoding service credit |
| `My MP4Box GUI 0.5.5.2 <http://my-mp4box-gui.zymichost.com>` | `encoder` | 28 | muxing tool site |
| `FormatFactory : www.pcfreetime.com` | `encoder` | 1 | FormatFactory site |
| `rick@redcheek.net` / `http://redcheek.net` | RMVB `Email`/`HomeWeb` | 1 (2 entries) | Easy RealMedia tool author email/site |
| `Yet Another Metadata Injector for FLV - Version 1.23` | FLV `metadatacreator` | 52 | tool info (appears with the iqiyi batch; no URL so could be recorded as B credit only) |

### Class B: unrelated credit marks inside the container layer (1256 files deduped historically)

> Note: 1256 is findings deduped **by file**; the Lark read-back showed 1264 rows on that sheet — the difference comes from multiple hits in the same file (one file can occupy several rows). The two do not contradict; new tasks follow the current read-back.

| Hit value | Position | Count |
|---|---|---|
| `copyright=HDCTV` + `comment=HDCTV original works.` | container tags | 720 (Naruto etc.) |
| `BDrip By 晨曦@CXRAW` (also garbled variant `鏅ㄦ洣@CXRAW`) | video stream title | 102 |
| `台配国语（花田剪辑）` / `粤语（花田剪辑）` | audio stream title | 68 / 5 |
| `DBD字幕组制作` | video stream title | 61 |
| `Packed by Bilibili XCoder v2.0.2` | container `description` | 54 |
| `黑暗路基艾尔制作` | video stream title | 52 |
| `Xeon晚生` (video + audio paired) | stream titles | 138 pairs |
| `Muxer=BestWEB` / `Rainbow Island` / `Anti-Piracy` | container `muxer` | 3 / 1 / 1 |
| `年糕封装` | video stream title | 3 (Batman trilogy) |
| `影片将尽，留住精彩` | chapter title (platform end-credit retention line) | 1 (White Snake Afloat) |
| `片尾锟斤拷…` (garbled end mark, **now auto-hit by GARBLED_RE → B_credit**) | chapter title | 2 (Digimon 5 ep 30, 37) |
| title contains `-FGT` (6 Harry Potter/Pirates), `-SWTYBLZ`, `-TASTED`, `by.Wall-E@beAst` (30 Game of Thrones), `[CR]`, `Encoded.by.小鱼@CMCT`, `Encoded.by.墨小鱼@CMCT`, `2012年tkzc制作` | container title | ~50 |

### Class C: content-related official info (not ads; 1 file in this audit)

- Paris Olympics opening ceremony BBC edition: `Show Link=https://olympics.com/en/paris-2024/` (official programme page, content-related); the same file's `Release Group=DARKFLiX`, `Broadcast Name=Paris Olympics` are release metadata and can be noted in remarks.

### Filename class (scale in this audit, not container layer)

| Mark | Files |
|---|---|
| 【更多资源关注公总号：感茨】 | 1808 |
| 【更多资源关注公众号：感茨】 | 73 |
| 【公众号：小谧蜂】 | 32 |
| 微博@落拓江湖一狂人 | 1832 |
| 【百度云盘下载】 | 977 |
| [www.susu09.com] | 103 |
| 【bbs.yanxx.com】 | 52 |
| [更多请：欢喜剧集] | 213 |

### Abnormal files (6 in this audit)

> Note the difference: an un-renamed `.iso` goes to `disc_image` (not damaged, needs mounting) and does not enter the abnormal sheet; only files with changed extensions that ffprobe cannot recognize enter anomaly. Abnormality is judged by suffix chain `suffix_chain`, no longer substring matching, to avoid hits like `...isolation...`.

| File | Symptom | Judgement |
|---|---|---|
| 泰坦尼克号.mkv | size=0 | empty file |
| 环太平洋 ×2, `.iso.mp4`, 89GB/92GB | ffprobe cannot recognize | Blu-ray ISO with changed extension; rename back to `.iso` and mount |
| 猪猪侠 ×3 (incl. `.qsv.flv.mp4`) | cannot recognize | suspected iQIYI QSV proprietary container or damaged |

## 5. Misjudgement boundaries (easy to get wrong)

1. **`@448kbps` is not a contact**: Chinese audio titles often read `国语·杜比环绕声@448kbps`; `@` means bitrate here. Never use a bare `@` as a QQ/email signal.
2. **`pan.` false-hits Japan**: `...Birth.of.Japan...` contains `pan.`; filename cloud-drive regexes need domain context or full words like `pan.baidu`.
3. **WiKi in `Doraemon...DTS-WiKi` is a release group**, not Wikipedia.
4. **Blank titles are not ads**: RMVB often has a string of spaces as title/author — classify as "meaningless field", not promo.
5. **PGS subtitle streams' `SOURCE_ID` (e.g. 001101) is a technical ID**, not a secret code; `encoder=AVC Coding` is a codec mark.
6. **Font attachments (ttf/otf/ttc, incl. mimetype application/x-truetype-font, application/vnd.ms-opentype, font/ttf, font/otf) are normal subtitle dependencies**, not payload; non-font octet-stream should be listed for a look.
7. **Covers cover.jpg/cover_land.jpg/small_cover.jpg/COVER.jpg/cover.png are mostly normal posters**, but extract and check images from suspicious-source directories (filenames carrying promo marks) — never judge from filename alone.
8. **Episode titles in the title field are normal** (e.g. title=`火影忍者 疾风传(2007)`, `Frozen Planet II - Disc 1`); only those with release-group suffixes/source credits go to B.
9. **`影片将尽，留住精彩` is not a plot-description chapter name** — it is a platform-added end-credit retention mark, class B.
10. **FLV's `hasKeyframes/datasize/videosize` etc. are technical metadata**, not classified; only look at credit keys like creator/metadatacreator.

## 6. Technical field whitelist (not ads)

The following keys/values are technical info even if they contain uppercase, digits or version numbers; not classified by default (unless the value contains a URL/contact):

```
encoder (pure tool names: libebml/libmatroska/Lavf/mkvmerge/HandBrake/ShanaEncoder/FormatFactory etc.),
creation_time, major_brand, minor_version, compatible_brands,
BPS, DURATION, NUMBER_OF_FRAMES, NUMBER_OF_BYTES,
_STATISTICS_WRITING_APP, _STATISTICS_WRITING_DATE_UTC, _STATISTICS_TAGS (incl. -eng suffix variants),
HANDLER_NAME (VideoHandler/SoundHandler/video/sound),
SOURCE_ID, ASMRuleBook, Audiences, audioMode, videoMode (RMVB),
hasKeyframes, hasVideo, hasAudio, hasMetadata, canSeekToEnd, datasize, videosize,
audiosize, lasttimestamp, lastkeyframetimestamp, lastkeyframelocation (FLV)
```

Note: custom codenames inside `_STATISTICS_WRITING_APP` like `mkvmerge v70.0.0 ('OurTV Media Platform')` carry a platform name — a ripper's custom technical credit; if the user wants strictness, list it in remarks, but normally not counted as promo (no contact info).

## 7. Subtitle-track internal text judgement (extension stage, see subtitle-audit-and-cleanup.md)

Container-layer scans cannot see subtitle content; `sub_text_audit.py` extracts ASS/SRT text and scans line by line. Two-level judgement:

### 7.1 True ad strong signatures (hit → class A referral, eligible for the cleanup list)

> The single copy of the strong signatures is `_toolbox.SUBTITLE_AD_PATTERNS` and `is_subtitle_ad()`;
> `sub_clean.py` reuses them directly — never write both places.

```text
Long QQ/group numbers (e.g. 195383233, co-occurring with "更多影视信息/封装：老K")
封装[：:\s]*老\s*[kｋ] (covers full-width ｋ too; e.g. "影片封装：老K")
lapum, canal telegram, t.me/<channel> (foreign release-group Telegram referral)
The whole end card sentence "更多影视信息 关注QQ … 个性签名 总链接"
```

### 7.2 Wide-net candidates ≠ ads (must be converged manually / by strong signature)

The wide word list (频道, 资源, 关注, 网址, 二维码, 老 etc.) first pulls candidates; the following **must be kept**:

| Type | Example | Judgement |
|---|---|---|
| Fictional media names in the film | 号角日报 TheDailyBugle.net (Spider-Man) | in-story content, keep |
| Dialogue hitting a generic word | "你能换个频道吗 / Can you change the station?" (Dark Phoenix); "知识和资源" | keep, do not delete |
| Single-character false hits | "老" in "老兄/老师/老朋友"; pan. in "Japan" | never a signal on its own |
| Fansub production credits | 翻译、校对、时间轴、后期、片源、特效、字幕由… | class B credit, kept by default unless the user explicitly asks to strip credits |

### 7.3 Bitmap subtitles (PGS) declared separately

`hdmv_pgs_subtitle` is an image track; text-scan scripts cannot read it. Whether to OCR is evaluated separately; when not done, state PGS track count and file count in the report's "uncovered scope".