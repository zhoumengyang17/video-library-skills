---
name: media-library-catalog
license: MIT
description: >-
  Scan a local film/media library (movie, TV, anime and documentary folders on
  disk) and generate a searchable, single-file offline HTML catalog (a media
  library web page) that can be filtered by category/studio and, when an entry
  is clicked, locates and opens the video file directly in Explorer. Use when
  the user asks to "make my video library a searchable / clickable web page,
  catalog or index", "build a page where I can search movies and jump to the
  file", "produce a movie list / library classified by studio", or "make a
  navigation / search page for the media library". Keywords: media library
  catalog, movie list, searchable web page, clickable directory, index page,
  studio classification, media protocol, click to open file, HTML catalog.
compatibility: >-
  Windows PowerShell 7+ for scan_catalog.ps1 and the protocol scripts;
  output is a single offline HTML file.
---

# Media Library Web Page (local searchable catalog)

Turn a disk media library into a **single-file, offline, double-click-to-open** HTML page: search by title/year/studio, filter by category and studio, and click an entry to locate the video file directly in Explorer. Fully local — no network, no uploads.

## Artifacts and tools

- `scripts/scan_catalog.ps1`: scans the media library, groups by "folders directly containing videos", outputs `catalog.json` (with category/studio/year).
- `scripts/register_protocol.ps1`: registers the `media://` custom protocol (HKCU, no admin needed).
- `scripts/media_open.ps1`: protocol handler; browser links open files/folders in Explorer through it.
- `assets/catalog_template.html`: **all-categories** list edition (movie/TV/anime/documentary; search + category + studio + sort + theme switch).
- `assets/movies_template.html`: **movies-only** refined edition (cards grouped by studio, stat cards, film-strip decoration, 4 switchable themes).
- Both templates ship with 4 built-in themes (cinema gold / burgundy velvet / ink-green pine / warm paper white), switchable at the top right and remembered via localStorage.
- Classification and studio keyword rules in [`references/classification.md`](references/classification.md).
- **Page styling / theming / typography rules in [`references/page-design.md`](references/page-design.md)** (must read when changing colors, layout, decoration or adding a theme).

## Standard workflow (five steps)

### 1. Scan and generate JSON

```powershell
# all categories
.\scan_catalog.ps1 -Root 'D:\VideoLibrary' -Out '.\catalog.json'
# movies only (for movies_template)
.\scan_catalog.ps1 -Root 'D:\VideoLibrary' -Out '.\movies.json' -Category '电影'
```

- Output entry fields: name/path/sizeGB/files/category/studio/year/top.
- Classification rules live in the script's `Get-Category`/`Get-Studio`; **if the target library's folder names differ from the sample library, edit these two functions first** (top-level folder names, studio keywords); vocabulary in references/classification.md.

### 2. Generate and style the page (inject JSON + visuals)

**2a. Use the template directly (default)**: replace the `__DATA__` placeholder in the template with the raw JSON to get the final HTML.

```powershell
$tpl = [System.IO.File]::ReadAllText('assets\catalog_template.html', [System.Text.Encoding]::UTF8)
$json = [System.IO.File]::ReadAllText('catalog.json', [System.Text.Encoding]::UTF8)
$html = $tpl.Replace('__DATA__', $json)
[System.IO.File]::WriteAllText('media-library.html', $html, (New-Object System.Text.UTF8Encoding($false)))
```

- All categories: `catalog_template.html`; movies only: `movies.json` + `movies_template.html`.
- Single-file delivery: data is embedded, the user can copy the HTML alone without the JSON; confirm the JSON contains no `</script>`.

**2b. Styling (when the user asks for "nicer / restyle / different colors" or a custom layout)**: read [`references/page-design.md`](references/page-design.md) first and follow it — do not pile on styles ad hoc. Key points:
- All colors live in `:root` / `[data-theme="..."]` CSS variables; switching a theme = replacing a whole variable set, never editing individual colors.
- The 4 themes (cinema gold / burgundy velvet / ink-green pine / paper) and their persisted switch are built in; to add a theme, copy one `[data-theme="x"]{...}` block and add one option to the toolbar dropdown.
- Visual style: warm dark cinema feel, serif titles, film perforations, stat cards, card hover; **avoid generic purple-blue tech style**.
- Studio/category colors are expressed only via color dots/bars; studio names use neutral text (readable on light themes too).
- Pure native HTML/CSS/JS; no external CDN/fonts/images so it works offline via double-click; after changes, inject real data and visually check all 4 themes.

### 3. Register the media:// protocol (so clicks open files)

Browsers block local `file://` links by default, hence a custom protocol:

```powershell
.\register_protocol.ps1 -Handler (Resolve-Path .\media_open.ps1).Path
```

- Handler logic: for a **file** run `explorer /select,"path"` (open the parent folder and select it); for a **folder** run `explorer "path"`.
- Browsers URL-encode; the handler decodes with `[System.Uri]::UnescapeDataString` and turns `/` back into `\`.
- The page has a built-in "copy path" fallback button: if the protocol is not registered, the user can paste the path into the Explorer address bar.

### 4. Self-check and delivery

- After injection check: contains `const DATA = [` / `const MOVIES = [`, no leftover `__DATA__`, entry count matches the scan output.
- Styling self-check: switch through all 4 themes (including the light paper theme); header/cards/buttons/tags/studio dots/perforation bar all harmonious, no contrast issues; full checklist at the end of page-design.md ("pre-delivery visual checklist").
- Deliver the final HTML with the delivery tool; if the protocol was registered on the user's behalf, tell the user to choose "Allow" if the browser prompts when clicking "Open".
- Recommend opening locally once to verify search/filter/click/theme switching (same path as the final deliverable).

### 5. Refresh

- The HTML is a **snapshot at scan time**. After adding/removing in the library, just re-run steps 1 and 2; no need to re-register the protocol (handler path unchanged).

## Key rules

- **Grouping**: one entry per "folder directly containing videos"; loose videos under a top-level category become individual entries.
- **Anti-misclassification**: decide category first — **only movies get studio keyword matching**; otherwise a documentary episode title hitting a studio word is misclassified (once "Animal World: Fast & Furious" was wrongly tagged Universal).
- **Year**: take a 4-digit 19xx/20xx year from the filename; leave empty if absent, never invent.
- **Generate the catalog only; never move or delete any file**; if misplaced or duplicate films are found, mention them in the report and leave the decision to the user.
- Pure native JS/CSS, no external CDN/fonts (works offline); use `DocumentFragment` for one-shot rendering of hundreds to thousands of entries.
- Visual style: warm dark cinema feel (serif titles + film perforations + cards), 4 built-in themes; avoid generic purple-blue tech style; Chinese text uses the system font stack.
- Styling/theming/typography follow [`references/page-design.md`](references/page-design.md); colors only via CSS variables, themes switched as a set.

## Windows / PowerShell notes

- `.ps1` files containing Chinese must be saved as **UTF-8 BOM** (PS 5.1 parses BOM-less scripts as GBK and errors); write files with `[System.IO.File]::WriteAllText($p,$text,(New-Object System.Text.UTF8Encoding($true)))`.
- `ffprobe` and the like are not required by this skill (it scans file names/sizes/paths only, not video content).
- Protocol registration writes only HKCU (current user), no admin needed; uninstall with `reg delete HKCU\Software\Classes\media /f`.