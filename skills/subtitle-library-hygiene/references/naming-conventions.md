# Subtitle Naming Conventions and Conflict Handling

## Contents
1. [Naming goal and rationale](#1-naming-goal-and-rationale)
2. [Standard format and variant vocabulary](#2-standard-format-and-variant-vocabulary)
3. [What gets cleaned](#3-what-gets-cleaned)
4. [Matching subtitles to videos](#4-matching-subtitles-to-videos)
5. [Conflict state machine](#5-conflict-state-machine)
6. [Execution order and safety boundaries](#6-execution-order-and-safety-boundaries)

## 1. Naming goal and rationale

Players auto-load external subtitles by **the subtitle sharing the video's name** (or video name + language tag). So the goal is: each subtitle sits in the same directory as its video, with the same stem plus one language-variant suffix.

## 2. Standard format and variant vocabulary

```
video:    Chinese.Title.English.Name.Year.mkv
subtitle: Chinese.Title.English.Name.Year.<variant>.<subtitle ext>
```

Unified variant vocabulary (fixed in the script — do not mix other spellings like "双语"):

| Detected language | Variant suffix |
|---|---|
| Simplified Chinese | `简中` |
| Traditional Chinese | `繁中` |
| English | `英文` |
| Simplified + English | `简英` |
| Traditional + English | `繁英` |

Example: video `神奇女侠1984.Wonder.Woman.1984.2020.mkv`
- `...2020.简英.ass`, `...2020.繁英.ass`, `...2020.英文.srt`

## 3. What gets cleaned

Non-standard components common in old subtitle names, all removed from the new name:
- **Percent-encoding**: e.g. `%E5%A5%87...` (filenames not decoded on download).
- Full-width brackets/book-title marks, `＆`, repeated spaces, e.g. `〔简体＆英文〕`.
- Release technical segments shared with the video (resolution, codec, release group, `Dual.Lang` etc.).
- Duplicate or wrong suffixes, e.g. `.srt.srt`.
- Stray production-group/email names unrelated to the video.

The language variant itself is **meaningful information and must be kept**; multiple subtitles for the same video are distinguished by variant — duplicate names are not allowed.

## 4. Matching subtitles to videos

Match **within the same directory only**; any of the following means the same film:
- subtitle stem == video stem;
- subtitle stem starts with the video stem (video name + language/source suffix);
- video stem starts with the subtitle stem (subtitle name was truncated).

Never match across directories, to avoid attaching one film's subtitle to a same-named film. Both flat directories (no per-film subfolder) and nested folders follow the "same directory" rule.

## 5. Conflict state machine

After computing the new name for each subtitle, classify by the states below; non-OK entries are never renamed:

| State | Meaning | Handling |
|---|---|---|
| `SAME` | new name equals current name | skip (idempotent) |
| `OK` | safe to rename | execute on Apply |
| `DUP_TARGET` | several subtitles map to the same new name | skip; add a source suffix manually to distinguish |
| `TARGET_EXISTS` | target name already exists and is not in this batch | skip, never overwrite |
| `OLD_MISSING` | source file no longer exists | skip |
| `UNMATCHED` | no video in the same directory (orphan subtitle) | report, don't rename on your own |
| `UNKNOWN_LANG` | language cannot be determined | report, manual confirmation |

Re-running returns `SAME` for normalized subtitles and 0 preview renames — idempotent.

## 6. Execution order and safety boundaries

1. Run `subtitle_scan.py` first to understand health and ownership, then `subtitle_rename.py` for a preview.
2. **Dry-run by default** throughout; add `-Apply` only after confirming every status and target name.
3. Renaming is a same-drive metadata operation, instant; close players/scrapers before running.
4. Safety boundaries:
   - Only rename subtitle files — **never delete any file, never rename videos, never move anything**.
   - Never modify subtitle content (timeline, text); format conversion (dot→comma etc.) needs separate confirmation.
   - Images, nfo, fonts and other non-subtitle files are not touched.
5. After Apply, re-enumerate/scan to confirm new names in place, old names gone, subtitles still healthy.