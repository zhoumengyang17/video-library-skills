# Title Normalization and Logical Merging Rules

The foundation of reconciliation accuracy. The goal is to reduce every filename to a stable logical key `title|year`, so multiple versions/copies of the same film collapse into one entry before set difference.

## 1. Processing order (scripts/titlekit.py)

1. NFKC normalization, strip container extension;
2. regex-extract a 4-digit year (1900–2099) and remove it from the title;
3. **delete Chinese technical words first as whole substrings** (Chinese has no space tokenization, e.g. "杜比视界/标准版/副本");
4. replace separators `. _ - / : 【】()` etc. with spaces, lowercase, keep only CJK and Latin alphanumerics;
5. split on spaces into tokens, strip technical words (resolution/codec/source/audio/release group etc.);
6. merge via the alias table; output `(canonical_title, year, review_reasons)`.

## 2. "Same film, multiple versions" that must collapse

Multiple files under the same `title|year` count as 1 logical film; common suffixes to strip:

- Quality/version: `杜比视界`, `标准版`, `终极版`, `副本`, `未分级`, `加长版`, `导演剪辑版`, `剧场版`, `公映版`;
- Technical: `4K/2160p/1080p/REMUX/HDR/DoVi/x265/TrueHD/Atmos/WEB-DL` etc.;
- Language/subtitles: `国英双语/内封/中英双字/国语/粤语` etc.

After collapsing, the report keeps `qualities`, `copies`, `size_gb` to judge version differences, without affecting the "is it present" count.

## 3. Review flags (never silently swallowed)

| Flag | Trigger | Handling |
|---|---|---|
| `no_year` | no source yields a year | manual confirmation, or add `title` in the inventory |
| `empty_title` | title empty after stripping technical words (typical untitled file) | use parent-folder `hint` or manual `title` |
| `short_title` | normalized title ≤2 chars | easy to merge wrongly; manual confirmation |

## 4. Alias table (aliases.json)

- Structure: `{ "alias": "canonical" }`; matching removes spaces and does loose (equality/containment) comparison;
- Used to merge abbreviations, obfuscated names, series short names (e.g. "美队4"→"美国队长4");
- Aliases are **substring matches** — short words over-match, so names must be specific enough and hits must be reviewed in the report.

## 5. Key discipline

- For untitled files (e.g. `2025_HD中英双字V2.mp4`) don't rely on the filename alone: use the parent folder at inventory time, or write the `title` field manually — `reconcile.py` prefers explicit title and fills the year from the filename.
- Prefer conservative technical-word stripping; anything uncertain goes to review for a human — never auto-rename, never delete files.