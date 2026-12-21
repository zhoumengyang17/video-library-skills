# Classification and Studio Tagging Rules

> Rule explanation and tunable vocabulary for `Get-Category` / `Get-Studio` in `scan_catalog.ps1`.
> Library top-level folder names differ — **first adapt `Get-Category` to the target library's actual top-level folder names, then adapt `Get-Studio` to the library's contents**.

## Contents
1. [Grouping rule (one entry = one film folder)](#1-grouping-rule)
2. [Category](#2-category)
3. [Studio vocabulary](#3-studio-vocabulary)
4. [Iron rules against misclassification](#4-iron-rules-against-misclassification)
5. [Year extraction](#5-year-extraction)

## 1. Grouping rule

- One entry = **the folder that directly contains video files**: the common structure is `library\category\film folder\video.mkv`, one folder per film.
- If a video sits loose at the top category level (`library\category\video.mkv`, no per-film folder), that loose file forms its own entry with name = filename.
- sizeGB is the sum of all video file sizes in the group; when files >1 the page marks "多文件" (multiple files), hinting at multiple versions/discs.
- Video extensions: mkv/mp4/avi/mov/wmv/flv/ts/m4v/mpg/mpeg/rmvb/rm/webm/m2ts/iso/vob (adjust as needed).

## 2. Category

Classify into four categories by **top-level folder name** keywords (edit in `Get-Category`):

| Category | Example top-level folder keywords |
|---|---|
| 电影 (Movie) | all other directories not matching below (default) |
| 动漫 (Anime) | 动漫、动画 |
| 电视剧/综艺 (TV/Variety) | TV、剧集、综艺、specific series folders (权力的游戏、甄嬛传、四大名著、动物世界…) |
| 纪录片 (Documentary) | 纪录片、阿波罗 etc. |

## 3. Studio vocabulary

Mapped by **path/title** keywords (`Get-Studio` in the script). Note several studios have been acquired — tag by the distributing parent:

| Studio label | Keywords |
|---|---|
| 华纳兄弟 (Warner Bros.) | 哈利波特、黑客帝国、指环王、霍比特人、洛汗之战、小丑、芭比、环太平洋(2013)、New Line |
| 华纳兄弟(DC) | 蝙蝠侠、超人、海王、沙赞、神奇女侠、正义联盟、猛禽小队 |
| 华特迪士尼 (Walt Disney) | 迪士尼/Disney animation, 皮克斯, 花木兰, 加勒比海盗 |
| 华特迪士尼(漫威) (Marvel) | 钢铁侠、复仇者联盟、复联、雷神、美国队长、银河护卫队、蚁人、奇异博士、黑豹、黑寡妇、永恒族 |
| 华特迪士尼(二十世纪影业) (20th Century) | 阿凡达、死侍、金刚狼 (20th Century Fox, now Disney) |
| 索尼影业 (Sony) | 蜘蛛侠、毒液、精灵旅社、Columbia、Sony Pictures Animation |
| 环球影业 (Universal) | 速度与激情、环太平洋2(Uprising/雷霆再起)、奥本海默、无敌浩克、留校联盟、鬼妈妈(Focus)、小黄人(Illumination) |
| 派拉蒙 (Paramount) | 变形金刚、驯龙高手 (DreamWorks, distributed by Paramount in some periods) |
| 派拉蒙/二十世纪福克斯 | 泰坦尼克号 (co-production) |
| 狮门(Summit) (Lionsgate) | 爱乐之城、暮光之城 |
| A24 | A24 releases (e.g. 利益区域) |
| Amazon MGM | Amazon/MGM (e.g. 美国小说) |
| Netflix | Netflix originals (e.g. 亨利·休格) |
| 华语电影 (Chinese-language) | 封神、流浪地球、哪吒、白蛇、长安三万里、深海、新神榜、大圣归来、大鱼海棠、霸王别姬、金陵十三钗、飞驰人生、战狼、长津湖、南京照相馆 etc. |
| 日本动画 (Japanese anime) | 你的名字、言叶之庭 etc. (non-Disney Japanese anime) |
| 意大利/欧洲 (Italian/European) | 莫妮卡、西西里、情事 etc. European films |
| 其他 (Other) | unmatched films (keep for manual review; don't force a label) |

## 4. Iron rules against misclassification

**Only category=Movie uses the Hollywood studio keywords; for non-movie categories, studio is filled directly with the category name.**

- Real counterexample: the documentary 《动物世界》 has an episode file named "速度与激情"; applying the Universal keyword to all entries would wrongly tag it "环球影业". The script runs `Get-Category` first and sets `studio = category` for non-movies.
- While classifying, also watch for two "misplaced" clues and note them in the report (don't touch anything):
  - Content not matching the folder theme: e.g. 鬼妈妈 (Focus/Universal), 驯龙高手 (DreamWorks/Paramount), 精灵旅社 (Sony), 南京照相馆 (Chinese) placed in the "迪士尼" folder.
  - Duplicates: byte-level duplicates (two copies of one film), multiple versions of one film (REMUX + re-encode), multiple versions coexisting.

## 5. Year extraction

- Regex `(19\d{2}|20[0-3]\d)`: take the first 4-digit number 1900–2039 from the entry name.
- If not found, leave blank — **never fabricate a year**. In practice about 5 in 10 loose/old-film filenames have no year; that's a normal accuracy boundary.

## 6. Data fields

```json
{
  "name": "film folder name or loose file name",
  "path": "absolute path of the folder or file",
  "sizeGB": 56.8,
  "files": 1,
  "category": "电影",
  "studio": "华纳兄弟",
  "year": "2019",
  "top": "top-level category folder name"
}
```

- Full-category template `catalog_template.html` (field `DATA`); movies-only JSON via `-Category '电影'` pairs with `movies_template.html` (field `MOVIES`, cards grouped by studio).