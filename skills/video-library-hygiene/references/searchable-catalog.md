# Searchable Catalog Ledger and Categorization (HTML + custom protocol)

> The Stage 7 xlsx ledger is for "auditing"; for daily use the user also wants a local catalog page that is **searchable, filterable and jumps straight to the video file on click**. Method: scan the whole library → generate JSON → embed into a single-file HTML (offline, double-click to open); register a `media://` custom protocol so links in the browser can bring up Explorer at the file.

## Contents
1. [Scan grouping and data structure](#1-scan-grouping-and-data-structure)
2. [Category and studio classification](#2-category-and-studio-classification)
3. [media:// custom protocol (click-through)](#3-media-custom-protocol-click-through)
4. [HTML page notes](#4-html-page-notes)
5. [Refresh and delivery](#5-refresh-and-delivery)
6. [Real case](#6-real-case)

## 1. Scan grouping and data structure

- Walk video extensions and group by "**the folder directly containing video files**", one entry per group:
  - Most films are "one folder = one film"; the folder name is the title.
  - If videos are loose under a top-level category folder (no dedicated subfolder), each loose file becomes its own entry.
- Fields per record:

```json
{
  "name": "folder name (or loose file name)",
  "path": "F:\\Video Series\\...\\film folder (or concrete file)",
  "sizeGB": 56.8,
  "files": 3,
  "category": "电影",
  "studio": "华纳兄弟",
  "year": "2019"
}
```

- sizeGB sums all video file sizes in the group (GB); `files` is the number of video files (when >1 the page flags it, hinting multi-version/multi-disc).
- Year extraction: regex `(19\d{2}|20[0-3]\d)` from the name; leave empty if absent (no invention).
- Reference script `scripts/ps/scan_catalog.ps1` outputs `catalog.json`.

## 2. Category and studio classification

- **Category**: movie / TV & variety / anime / documentary, decided by top-level directory keywords (e.g. directories containing "动漫/动画/TV/剧集/纪录片/综艺" map to the corresponding class).
- **Studio**: mapped by path/title keywords; reference vocabulary (observed in this library):

| Studio | Keywords |
|---|---|
| Warner Bros. / New Line | Harry Potter, The Matrix, The Lord of the Rings, The Hobbit, Batman (Nolan), Barbie, Pacific Rim (2013), Joker |
| Warner (DC) | Superman, Aquaman, Shazam, Wonder Woman, Justice League, Birds of Prey |
| Walt Disney | Disney animation, Pixar; Marvel (Iron Man/Avengers/Thor/Captain America/Guardians/Ant-Man/Doctor Strange/Black Panther/Black Widow/Eternals) |
| 20th Century Studios (now Disney) | Avatar, Deadpool, Wolverine |
| Sony Columbia/SPA | Spider-Man, Venom, Hotel Transylvania |
| Universal / Focus / Illumination | Fast & Furious, Pacific Rim: Uprising, Oppenheimer, The Incredible Hulk, The Holdovers, Coraline (Focus), Minions |
| Paramount / DreamWorks | Transformers, How to Train Your Dragon; Titanic = Paramount/20th Century Fox co-production |
| Lionsgate / Summit | La La Land, Twilight |
| Others | A24 (The Zone of Interest), Netflix, Amazon MGM, Chinese-language, Japanese anime, European |

- **Anti-misclassification iron rule**: **do not apply Hollywood studio rules to non-movie categories**. Counter-example: a documentary series "Animal World" had an episode named "Fast & Furious" and was misclassified as Universal. Method: judge category first; run studio mapping only when category=movie; for TV/documentary/anime fill studio with the category name.
- Classification also surfaces two kinds of "misplaced" hints (report only, never move):
  - Content does not match the folder's theme (e.g. Coraline=Universal placed in the Disney folder; How to Train Your Dragon=DreamWorks/Paramount, Hotel Transylvania=Sony, 南京照相馆=Chinese-language, all misplaced in the Disney folder).
  - Duplicates: byte-level duplicates (two copies of Barbie), multiple versions of one film (Nolan Batman REMUX + re-encode, multiple Fast & Furious versions, two Titanic sets).

## 3. media:// custom protocol (click-through)

Browsers block local `file://` links by default (neither Chrome nor Edge opens them). Register a custom protocol handled by a local PowerShell script to achieve "click → Explorer locates the file". **Only the current user's registry is needed — no administrator**.

**Registration (HKCU)**, via `reg add` or PowerShell:

```
HKCU\Software\Classes\media
  (default) = "URL:Media"
  "URL Protocol" = ""
  \shell\open\command
    (default) = powershell.exe -WindowStyle Hidden -ExecutionPolicy Bypass -File "C:\...\media_open.ps1" "%1"
```

**Protocol handler `media_open.ps1`**:
- The `%1` argument is `media://F:/Video%20Series/...` (browsers URL-encode: spaces become %20, Chinese as UTF-8).
- Decode: `[System.Uri]::UnescapeDataString($url)`; strip the `media://` prefix; turn `/` back into `\`.
- **File**: `explorer /select,"full path"` (open the parent folder and select the file).
- **Folder**: `explorer "full path"` (open directly).
- The page also gives each entry a "copy path" fallback button (pasting into the Explorer address bar also locates it).

## 4. HTML page notes

- **Single file**: embed `catalog.json` directly as a JS constant (`<script>const DATA = {...}</script>`), no external files/network/CDN, double-click to open; make sure the JSON contains no `</script>`.
- Pure native JS/CSS, no framework; for ~772 entries render in one pass with `document.createDocumentFragment` to avoid per-row reflow.
- Required interactions: live search (title/year/studio/path), category chips, studio dropdown, sort (name/size/year), click row or button to open, copy path + toast feedback, empty state.
- The movie edition can use **collapsible cards grouped by studio**, one dedicated color per studio, cards showing year, size and a studio color bar.
- Visual style: warm dark cinema colors (warm charcoal + cinema gold), avoiding generic purple-blue tech style; system font stack (Chinese serif `Noto Serif SC/STSong/SimSun`, body Microsoft YaHei), no web fonts.

## 5. Refresh and delivery

- The HTML is a **snapshot at one point in time**; after adding/removing in the library, re-run `scan_catalog.ps1` and re-inject the new JSON into the HTML (replace the `__DATA__` placeholder).
- Deliver the HTML with the file-delivery tool; also deliver `media_open.ps1` and explain how to register the protocol (or register it on the user's behalf during organizing).

## 6. Real case

- Full library 14,238 video files / 16.78 TB; scanning merged them into 772 index entries (movies 223, anime 336, TV/variety 150, documentaries 63), totaling 17.37 TB.
- All-category edition: standalone search page 261 KB; movie refined edition: 223 films / 7.01 TB, studio-grouped card page 80 KB, 121 films got a year; both single-file offline HTML.
- After registering the `media://` protocol (HKCU), clicking a card makes Explorer locate the corresponding video file.
- Artifacts: `scan_catalog.ps1`, `media_open.ps1`, `catalog.json`, `index.html` (all categories), `movies.html` (movie edition).