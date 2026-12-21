---
name: collection-reconciliation
license: MIT
description: >-
  Read-only diff reconciliation of two film library / source lists: normalize
  titles and collapse multiple versions of the same film, then find the missing
  movies that "the other side has and the local library doesn't", or conversely
  list what is local-only or covered by both. Use when the user needs to compare
  a cloud-drive share (Quark etc.) collection against the local disk to find
  gaps, cross-check library differences between drives, check a list against the
  library, take stock before filling gaps, or verify duplicate collections /
  claimed title counts. Keywords: collection reconciliation, diff, inventory,
  missing, find the difference, diff, reconcile, Quark cloud drive, cloud share,
  collection, read-only, local library comparison, gap filling, empty folder,
  duplicate collection.
compatibility: >-
  Python 3.10+ (standard library only); cloud-drive share collection uses a
  read-only browser session.
---

# Collection Reconciliation

Reduce the actual files of two sources into logical film sets, then compute set differences.
Core principle: **trust actual files only, collapse multiple versions of the same film, read-only throughout — never download**.

## Workflow

1. **Collect two lists** (unified JSON: `name`, optional `hint/size/title/path`).
   How to read each source: see [`references/source-adapters.md`](references/source-adapters.md).
   - Local disk: `scripts/enumerate_local.py`;
   - Cloud share: read-only folder-by-folder collection in the browser (no login, no saving to your own drive);
   - Existing JSON/CSV: field mapping.
2. **Normalization and collapsing**: filename → logical key `title|year`, collapsing multiple versions/copies of the same film.
   Rules, review flags and aliases in [`references/title-normalization.md`](references/title-normalization.md).
3. **Reconcile**: `scripts/reconcile.py` outputs missing / local-only / covered / needs-review.
4. **Manual review**: confirm entries flagged with review marks (no_year/empty_title/short_title) one by one; never treat low-confidence results as conclusions directly.

## Script usage

```
# local disk inventory
python scripts/enumerate_local.py G: --out g_inventory.json

# reconcile (baseline=local library, candidate=external collection)
python scripts/reconcile.py \
  --baseline g_inventory.json --candidate quark.json \
  --aliases aliases.json \
  --report-out report.json --text-out reconciliation-report.txt
```

The scripts use the standard library only; `titlekit.py` provides title normalization, `reconcile.py` does collapsing and set difference.

## Key rules

- **Trust actual files only**: a claimed "50 titles", an empty folder (0 entries) or a duplicate collection never counts; lists must come from actual enumeration; empty folders produce no entries, duplicate copies collapse.
- **Multiple versions of the same film collapse to 1**: strip quality/edition/technical/language suffixes (Dolby Vision, standard edition, copy, REMUX, 4K, bilingual etc.), but keep qualities/copies/size in the report for judgement.
- **Missing entries carry specs**: annotate the quality tier (REMUX/4K/1080p/HD) and size to support gap-filling decisions (e.g. the same title may exist only as a 2.4G re-encode rather than a 4K REMUX).
- **Files without a title**: use the parent folder as hint, or write an explicit `title` in the list; explicit title wins, year is filled in from the filename.

## Safety boundaries

- Read-only throughout: no download, no saving, no login, no deleting, no renaming of any source file;
- Outputs are reports only (JSON + txt); every write lands in the working directory;
- Anything uncertain goes to manual review — no silent merging, no automatic renaming.