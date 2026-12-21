# -*- coding: utf-8 -*-
"""两个片库清单的差异对账（核心脚本，纯标准库）。

用法：
  python reconcile.py --baseline g_inventory.json --candidate quark.json \
      --aliases aliases.json --report-out report.json --text-out 对账报告.txt

口径：
- 先把文件名标准化为逻辑 key (片名|年份)，同片多版本/多副本折叠为 1 条；
- 只信实际文件：空文件夹、重复合集、标称部数都不参与，输入清单必须来自
  实际枚举（见 enumerate_local.py / references/source-adapters.md）；
- 全程只读，不下载、不转存、不登录。
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from titlekit import normalize_title  # noqa: E402


def quality_tag(name, size):
    n = (name or "").lower()
    if "remux" in n:
        tag = "REMUX"
    elif any(k in n for k in ("4k", "2160", "uhd")):
        tag = "4K"
    elif "1080" in n:
        tag = "1080p"
    elif "720" in n:
        tag = "720p"
    else:
        tag = "HD/其他"
    gb = round(size / 1e9, 2) if size else None
    return tag, gb


def best_key(item, aliases):
    """归并出逻辑 key。

    显式 title 是人工标注的权威片名，直接采用；年份从 name/hint/title
    中补全。无显式 title 时，在 name 与 hint+name 之间按复核理由选优。
    """
    explicit = item.get("title")
    name = item.get("name", "")
    hint = item.get("hint", "")

    # 年份：任一来源能解析到即采用
    year = None
    for raw in (explicit, name, hint):
        if raw:
            _, y, _ = normalize_title(raw, aliases)
            if y:
                year = y
                break

    if explicit:
        title, _, reasons = normalize_title(explicit, aliases)
        reasons = [r for r in reasons if r != "no_year"]  # 年份已外部补全
        if not year:
            reasons.append("no_year")
        raw = explicit
    else:
        candidates = [name]
        if hint:
            candidates.append(hint + " " + name)
        best = None
        for raw in candidates:
            t, y, rs = normalize_title(raw, aliases)
            rank = (len(rs), 0 if t else 1)
            if best is None or rank < best[0]:
                best = (rank, t, rs, raw)
        _, title, reasons, raw = best

    key = "%s|%s" % (title, year if year else "????")
    return key, title, year, reasons, raw


def fold(items, aliases):
    folded = {}
    for it in items:
        key, title, year, reasons, raw = best_key(it, aliases)
        q, gb = quality_tag(it.get("name", ""), it.get("size"))
        rec = {"name": it.get("name"), "path": it.get("path"),
               "title": title, "year": year, "quality": q, "size_gb": gb,
               "review": reasons, "raw": raw}
        folded.setdefault(key, []).append(rec)
    return folded


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", required=True, help="本地库清单")
    ap.add_argument("--candidate", required=True, help="外部合集清单")
    ap.add_argument("--aliases", help="别名归并 JSON：{别名: 规范名}")
    ap.add_argument("--report-out", required=True)
    ap.add_argument("--text-out", required=True)
    a = ap.parse_args()

    def load_json(path, label):
        try:
            with open(path, encoding="utf-8-sig") as f:
                return json.load(f)
        except OSError as exc:
            ap.error("%s 无法读取: %s" % (label, exc))
        except json.JSONDecodeError as exc:
            ap.error("%s 不是合法 JSON: %s" % (label, exc))

    aliases = None
    if a.aliases:
        aliases = load_json(a.aliases, "别名文件")
        if not isinstance(aliases, dict):
            ap.error("别名文件必须是 JSON 对象 {别名: 规范名}")

    def load_items(path, label):
        data = load_json(path, label)
        # 兼容直接数组，或 {"items": [...]} 包装；其余结构给出明确错误。
        if isinstance(data, dict) and isinstance(data.get("items"), list):
            data = data["items"]
        if not isinstance(data, list):
            ap.error("%s 必须是影片条目数组，或包含 items 数组的对象" % label)
        for idx, item in enumerate(data, 1):
            if not isinstance(item, dict):
                ap.error("%s 第 %d 条必须是对象（含 name 等字段）" % (label, idx))
        return data

    base_items = load_items(a.baseline, "本地库清单")
    cand_items = load_items(a.candidate, "外部合集清单")

    base = fold(base_items, aliases)
    cand = fold(cand_items, aliases)

    def summarize(group, other):
        out = []
        for key, recs in group.items():
            r = recs[0]
            out.append({
                "key": key, "title": r["title"], "year": r["year"],
                "copies": len(recs),
                "qualities": sorted({x["quality"] for x in recs}),
                "size_gb": [x["size_gb"] for x in recs if x["size_gb"]],
                "review": sorted({x for rec in recs for x in rec["review"]}),
                "examples": [x["name"] for x in recs],
                "present_in_other": key in other,
            })
        return sorted(out, key=lambda d: (d["year"] or 0, d["title"]))

    missing = [d for d in summarize(cand, base) if not d["present_in_other"]]
    local_only = [d for d in summarize(base, cand) if not d["present_in_other"]]
    covered = [d for d in summarize(cand, base) if d["present_in_other"]]
    review = [d for d in missing + local_only if d["review"]]

    report = {
        "baseline_logic_titles": len(base),
        "candidate_logic_titles": len(cand),
        "missing_count": len(missing),
        "local_only_count": len(local_only),
        "covered_count": len(covered),
        "missing": missing,
        "local_only": local_only,
        "covered": covered,
        "need_review": review,
    }
    for out_path in (a.report_out, a.text_out):
        out_dir = os.path.dirname(os.path.abspath(out_path))
        os.makedirs(out_dir, exist_ok=True)
    with open(a.report_out, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)

    lines = []
    lines.append("# 片库差异对账报告")
    lines.append("")
    lines.append("本地逻辑影片 %d 部；外部逻辑影片 %d 部；覆盖 %d 部。"
                 % (len(base), len(cand), len(covered)))
    lines.append("")
    lines.append("## 外部有、本地没有（%d 部）" % len(missing))
    for d in missing:
        flag = "  [需复核:%s]" % ",".join(d["review"]) if d["review"] else ""
        lines.append("- %s（%s）画质=%s 副本=%d 大小GB=%s%s"
                     % (d["title"], d["year"], "/".join(d["qualities"]),
                        d["copies"], d["size_gb"], flag))
    if local_only:
        lines.append("")
        lines.append("## 本地独有（%d 部）" % len(local_only))
        for d in local_only:
            lines.append("- %s（%s）" % (d["title"], d["year"]))
    if review:
        lines.append("")
        lines.append("## 需人工复核（%d 条，标准化置信度低）" % len(review))
        for d in review:
            lines.append("- %s：%s" % (d["key"], ",".join(d["review"])))
    with open(a.text_out, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    print("missing=%d covered=%d local_only=%d review=%d"
          % (len(missing), len(covered), len(local_only), len(review)))
    print("-> %s" % a.text_out)


if __name__ == "__main__":
    sys.exit(main())
