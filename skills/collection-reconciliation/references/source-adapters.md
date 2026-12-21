# Source Adapters: How to Collect an Inventory JSON

`reconcile.py` only accepts the unified inventory (a JSON array; elements have `name` and optional `hint/size/title/path`). Sources differ only in "how the inventory is read out"; the reconciliation logic is identical.

## 1. Local drive / folder

Use `scripts/enumerate_local.py`:

```
python enumerate_local.py G: --out g_inventory.json
python enumerate_local.py "G:\somefolder" --out x.json
```

- On Windows it automatically adds the `\\?\` long-path prefix and a trailing backslash to drive roots;
- excludes `$RECYCLE.BIN`, `System Volume Information`;
- each entry carries `hint` (parent folder name) to help merge untitled files.

## 2. Cloud-drive share (Quark / similar SPA cloud drives)

Default to read-only browser automation (browser-use-automation) — **no login, no download, no saving to your drive**. For Quark SPA navigation see experience `quark-spa-share-navigation`; key points:

1. Double-clicking a folder often reports `BU_TARGET_OBSCURED`, but the URL hash changed and navigation succeeded — call `wait_for_load()` then `get_page_text()` again; don't click repeatedly;
2. Editing the hash directly does not re-render; to go back to root, click the breadcrumb `a` tag;
3. After any action call `wait_for_load` first, otherwise `find` may hit 0;
4. Messages like "account banned / saving not supported" don't affect read-only browsing.

Collection steps: enter each folder in turn, read the actual film name/size/quality, and assemble the inventory JSON manually or by script. For untitled or obfuscated entries (e.g. `2025_HD....mp4`, `17@美#- 对 4`), judge by the breadcrumb path and write an explicit `title`.

## 3. Existing inventories (JSON / CSV / export table)

Just map fields to the unified structure: filename→`name`, directory→`hint`, byte size→`size`, confirmed canonical title→`title`.

## 4. Unified inventory fields

| Field | Required | Meaning |
|---|---|---|
| `name` | yes | filename (technical segments are fine; they get stripped) |
| `hint` | no | parent folder name, fallback clue for untitled files |
| `title` | no | manually confirmed canonical title, highest priority |
| `size` | no | byte count, used for quality/size notes |
| `path` | no | original path, only for report traceability |

## 5. Trust actual files only (important)

Nominal claims never count. Real cases encountered:

- A collection claims "50 films" but actually has duplicated organization (two collections each for Venom / Captain America / Deadpool);
- There are **empty folders with 0 items** (Captain America 4 inside "Captain America 4-film collection");
- Same-named collections overlap in content.

The inventory must come from actual per-folder enumeration: empty folders produce no entries, duplicate copies are collapsed before reconciliation.