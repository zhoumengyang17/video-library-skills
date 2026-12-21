# Web Page Beauty Design Spec (local searchable catalog page)

> Follow this spec when generating or beautifying single-file offline movie catalog pages like `catalog_template.html` / `movies_template.html`.
> Goal: look at first glance like a "private cinema library", not a backend table page; clear information hierarchy, large clickable areas, comfortable in both dark and light themes.
> All visuals pure native CSS + a little native JS — **no external fonts/CDN/images**.

## Contents
1. [Design principles](#1-design-principles)
2. [Theme palettes (copy directly)](#2-theme-palettes-copy-directly)
3. [Theme switching mechanism](#3-theme-switching-mechanism)
4. [Fonts and type scale](#4-fonts-and-type-scale)
5. [Textural decorative elements](#5-textural-decorative-elements)
6. [Component specs](#6-component-specs)
7. [Motion (restrained)](#7-motion-restrained)
8. [Category/studio colors: color is not the only information](#8-categorystudio-colors-color-is-not-the-only-information)
9. [Accessibility and light mode](#9-accessibility-and-light-mode)
10. [Prohibitions](#10-prohibitions)
11. [Pre-delivery visual checklist](#11-pre-delivery-visual-checklist)

## 1. Design principles

- **One accent + one neutral set**: don't flood with rainbows. Dark background + one low-saturation metallic accent (gold/wine red/pine green).
- **Hierarchy by luminance, spacing, weight** — not bold borders or large color blocks. No zebra stripes, no heaps of tinted backgrounds by default.
- **Whole page clickable**: every card/row is clickable as a whole (`cursor:pointer`); buttons are just explicit entries; card hover gives clear feedback.
- **Density balanced with breathing room**: desktop card grid 1fr ≈ 300px, gap 14–18px; list row height 48–56px.
- **Single file, no external dependencies**: system font stack, inline SVG or a few Unicode icons (🎬 ▶), no remote resources.
- **Content before decoration**: decoration (film perforations, glow) must not overpower titles; empty states and load failures need readable messages.

## 2. Theme palettes (copy directly)

All colors via CSS variables, concentrated in `:root` and `[data-theme="..."]` for easy re-skinning. Default `cinema`.

```css
:root{
  --bg:#0F0E0C; --surface:#1A1714; --surface-2:#211D19;
  --border:#2C2722; --border-soft:#242019;
  --text:#EDE5D8; --text-dim:#A29684; --text-faint:#6E6659;
  --accent:#D4A853; --accent-bright:#ECC97F; --accent-dim:#8A7340;
  --accent-rgb:212,168,83; --on-accent:#1A1410;
  --serif:"Noto Serif SC","Source Han Serif SC","Songti SC","STSong","SimSun",serif;
  --sans:"Noto Sans SC","Microsoft YaHei","PingFang SC",system-ui,sans-serif;
}
[data-theme="velvet"]{ /* wine-red velvet */
  --bg:#120C0E; --surface:#1D1416; --surface-2:#24181B; --border:#332226; --border-soft:#2A1B1F;
  --text:#EFDDE0; --text-dim:#A98E92; --text-faint:#6F585C;
  --accent:#C9586A; --accent-bright:#E88A98; --accent-dim:#8A3E4A; --accent-rgb:201,88,106; --on-accent:#1A0E10;
}
[data-theme="pine"]{ /* pine-forest green */
  --bg:#0C1110; --surface:#131B18; --surface-2:#18221F; --border:#25302B; --border-soft:#1E2723;
  --text:#DFE8E2; --text-dim:#93A29A; --text-faint:#5D6B63;
  --accent:#6FB08A; --accent-bright:#92CBA7; --accent-dim:#45755B; --accent-rgb:111,176,138; --on-accent:#0C1410;
}
[data-theme="paper"]{ /* warm paper white (light) */
  --bg:#F4EFE7; --surface:#FFFFFF; --surface-2:#FBF7F0; --border:#E2D9CB; --border-soft:#ECE5D9;
  --text:#2A2620; --text-dim:#6F665A; --text-faint:#9C9388;
  --accent:#A9772B; --accent-bright:#8F6118; --accent-dim:#C9A86A; --accent-rgb:169,119,43; --on-accent:#FFFFFF;
}
```

- Semantics: `--bg` page background; `--surface`/`--surface-2` cards/panels; `--accent` main accent (buttons, numbers, focus); `--on-accent` text on accent buttons; `--accent-rgb` only for translucency like `rgba(var(--accent-rgb),.1)`.
- To change theme, **replace the whole set** of variables — don't tweak single colors; keep accent saturation 40%–70% to avoid glare.
- Faint background glow (using `--accent-rgb`): `radial-gradient(ellipse 90% 400px at 50% -100px, rgba(var(--accent-rgb),.08), transparent)`.

## 3. Theme switching mechanism

- `<html data-theme="cinema">` sets the theme; to avoid first-paint flash, put a **synchronous** script at the very start of `<head>`:

```html
<script>(function(){try{var t=localStorage.getItem('mlc-theme');if(t)document.documentElement.dataset.theme=t;}catch(e){}})();</script>
```

- A switcher in the toolbar (dropdown is safest, doesn't crowd):

```html
<select id="themeSel" title="切换主题">
  <option value="cinema">影院金</option>
  <option value="velvet">酒红丝绒</option>
  <option value="pine">墨绿松林</option>
  <option value="paper">纸质暖白</option>
</select>
```

```js
var sel=document.getElementById('themeSel');
sel.value=document.documentElement.dataset.theme||'cinema';
sel.onchange=function(){document.documentElement.dataset.theme=sel.value;
  try{localStorage.setItem('mlc-theme',sel.value);}catch(e){}};
```

## 4. Fonts and type scale

- **Film titles/big headings in serif (`--serif`)** for a cinema/poster feel; body, labels, buttons in sans (`--sans`).
- Reference scale: H1 40–44px / letter-spacing 6–8px; section headings 22–24px; card title 15–16px; body 13–14px; helper paths 11–12px (monospace `Consolas/monospace`).
- Numbers (size, year, counts) use `font-variant-numeric:tabular-nums` so they align without jitter.
- Long titles clamp to two lines (`-webkit-line-clamp:2`); paths ellipsize on one line (`text-overflow:ellipsis`).

## 5. Textural decorative elements

- **Film perforation strip**: a 12–14px strip at header/footer, perforations drawn with repeating-linear-gradient (the strongest "film library" identity):

```css
.film-strip{height:14px;background:#0B0A09;overflow:hidden}
.film-strip::after{content:'';display:block;height:100%;
  background:repeating-linear-gradient(90deg,transparent 0 16px,rgba(var(--accent-rgb),.25) 16px 22px,transparent 22px 40px)}
```
In light themes either use a dark `#E7E0D2` background or keep the dark strip (film is dark anyway — a nice accent in light themes).

- **Title area**: English eyebrow (letter-spacing 5–6px, `--accent-dim`) + big serif title + fading gold line below: `width:60px;height:2px;background:linear-gradient(90deg,transparent,var(--accent),transparent)`.
- Cards use a **3px top accent bar** (`::before`) + thin border + soft shadow in dark themes — no heavy shadows.
- Dividers fade out (`linear-gradient(90deg,var(--border),transparent)`) — more refined than a hard full line.

## 6. Component specs

- **Stats cards**: dark panel + big serif numbers (`--accent-bright`) + small labels; 2–4 equal-width columns.
- **Movie card**:
  - radius 8px, 1px border, vertical gradient `--surface-2 → --surface`;
  - hover: `translateY(-2px)` + border `--accent` + soft shadow;
  - inside: title (serif) → colored dot + year + studio → top divider → size (accent) + Open/Copy buttons.
- **List row**: 3px left indicator bar, transparent→`--accent` on hover; truncated title, dim monospace path.
- **Filter chips/tabs**: pill-shaped, transparent with outline by default; active solid `--accent` + `--on-accent` text.
- **Buttons**: ghost outline by default, solid on hover; primary action (Open) uses `--accent`; secondary (Copy path) uses neutral outline.
- **Search box**: inline SVG magnifier on the left (no emoji), focus border `--accent-dim` + 3px pale glow.
- **Empty state**: centered, big icon 🎬 (opacity .35) + a line "未找到匹配的影片" — never blank.
- **Toast**: pops at bottom for 1.4s after copy, `--accent` background + `--on-accent` text.

## 7. Motion (restrained)

- Animate only `transform` and `opacity` (no reflow), transitions 0.15–0.25s; card hover, buttons, toast, collapse arrows.
- Heading/section entrance may be very subtle (e.g. fade), but **no auto-carousels, particles, or continuous animation**.
- Disable motion under `@media (prefers-reduced-motion: reduce)`.
- Sections can collapse (click header); arrow rotates 90° for collapsed; not forced expanded by default.

## 8. Category/studio colors: color is not the only information

- Studio palettes (see `classification.md`) are a **distinguishing dimension only** — readability must never depend on color:
  - Studio labels use a **solid color dot + neutral text**, never studio color as text color (light themes make pale grays like A24 unreadable);
  - Section headings use theme text color with a left vertical color bar in the studio color; card top bars/small dots in the studio color.
- Category chips and active tabs always use theme `--accent`; never give each company a highly saturated colored headline.
- That way in any theme (incl. light), the page stays readable even without color information.

## 9. Accessibility and light mode

- Body text ≥ 13px, labels ≥ 11px; button touch targets ≥ 32px tall.
- Text/background contrast: body ≥ 4.5:1, accent on buttons/large numbers ≥ 3:1; light theme `--accent` must be darkened.
- Don't rely on hover for key info (no hover on mobile); click is the primary interaction.
- With the light `paper` theme, check one by one: studio dots, gold numbers, ghost buttons, perforation strip all stay clear on light background.
- For desktop libraries the page may set a `min-width` (about 960–980px), but the card grid adapts with `repeat(auto-fill,minmax(300px,1fr))`.
- Don't use `100vh` (conflicts with local embedding/scaling); let content set height naturally.

## 10. Prohibitions

- No external CDN/fonts/images/JS libraries (must work offline on double-click); no ECharts/Tailwind/Google Fonts.
- No generic purple-blue tech gradients (purple #7c5cff → blue #38bdf8 style) unless the user explicitly asks.
- No large colorful poster placeholders (no local posters, external links violate offline); solid-color cards + texture suffice.
- Don't load JSON via `<script src>` (data must be embedded in one portable file); after injection confirm the JSON contains no `</script>`.
- Modern-syntax risk: the catalog page runs in modern browsers so regular ES6 is fine, but if the page may be embedded in an old WebView, fall back to ES5 (`function`, `var`, string concatenation).
- Never hard-code real paths/titles in templates; variable data comes only from `__DATA__`.

## 11. Pre-delivery visual checklist

- [ ] No leftover `__DATA__` after injection, entry count matches the scan; search/category/studio/sort/Open/Copy path all work.
- [ ] Switch all four themes one by one: header, cards, buttons, chips, stats cards, studio dots, perforation strip, toast all look coherent with no contrast problems.
- [ ] Theme remembered by localStorage after refresh; no white→black flash on first paint (synchronous head script works).
- [ ] Longest title/deepest path truncate correctly; size TB/GB/MB conversion correct; multiple-file marker correct.
- [ ] Empty state and no-search-result show hints; near min-width no overlap, no horizontal scroll.
- [ ] Double-click offline still opens and renders fully (zero remote requests); the single file is portable on its own.
- [ ] Open locally on real library data and eyeball it once (same path as final delivery) before delivering.