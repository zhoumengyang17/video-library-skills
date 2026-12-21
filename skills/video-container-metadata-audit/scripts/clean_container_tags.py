#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""扩展阶段 · 容器层原位无损清理（mkvpropedit，不重封装、不重编码，仅 MKV）。

适用对象（只动容器元数据，正片流字节不动）:
  1. 删除可疑封面附件（image/* attachment；字体附件保留）；
  2. 删除容器 info 里的 title（压制组/引流署名写在 title 时）。

运行方式:
  A. 无清单 = 只做 DRY RUN：
       python3 clean_container_tags.py <工作目录>
     扫描 probe_results.jsonl，把"含图片附件"的 MKV 写成 cleanup_plan.json，
     不执行删除；非 MKV 文件自动跳过。
  B. 显式清单执行（必须先回答是否备份）:
       python3 clean_container_tags.py <工作目录> <manifest.json> --backup [备份根目录]
       python3 clean_container_tags.py <工作目录> <manifest.json> --no-backup
     未给 --backup/--no-backup 时脚本会先询问；无交互环境则打印提示并退出。
     manifest schema:
       [{"path": r"...", "mode": "image_attachments", "del_title": true},
        {"path": r"...", "mode": "name_keywords",
         "keywords": ["老K", "QQ"], "del_title": true}]

备份说明:
  mkvpropedit 为原位修改。选择 --backup 时，先把原文件复制到备份根目录
  （默认 <源盘>:\_容器清理备份，保留相对目录结构；备份已存在拒绝覆盖），
  复制前检查磁盘可用空间是否足够（copy2 是真实复制、需要等量空间）；
  --no-backup 则不备份直接修改（风险自负）。

每文件清理后用 ffprobe 指纹（主视频数 / 音轨数 / 字幕数 / 时长）对账；
断点续跑：cleanup_log.jsonl 中 ok 的文件跳过。
"""
import json
import os
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _toolbox import tools, run, json_cmd, long_path  # noqa: E402

TOOL = tools(["ffprobe", "mkvmerge", "mkvpropedit"])
FFP, MM, MP = TOOL["ffprobe"], TOOL["mkvmerge"], TOOL["mkvpropedit"]


def is_mkv(path):
    return os.path.splitext(path)[1].lower() == ".mkv"


def fingerprint(path):
    d = json_cmd([FFP, "-v", "quiet", "-print_format", "json",
                  "-show_format", "-show_streams", long_path(path)], timeout=300)
    main_v = audio = sub = 0
    for s in d["streams"]:
        ct = s.get("codec_type")
        disp = s.get("disposition") or {}
        if ct == "video" and not disp.get("attached_pic"):
            main_v += 1
        elif ct == "audio":
            audio += 1
        elif ct == "subtitle":
            sub += 1
    return {"main_v": main_v, "audio": audio, "sub": sub,
            "duration": float(d["format"].get("duration", 0) or 0)}


def identify(path):
    return json_cmd([MM, "-J", long_path(path)])


def choose_attachments(j, mode, keywords):
    atts = j.get("attachments", [])
    chosen = []
    for a in atts:
        mime = str(a.get("content_type", ""))
        name = str(a.get("file_name", ""))
        if mode == "image_attachments":
            if mime.startswith("image/"):
                chosen.append(a["id"])
        elif mode == "name_keywords":
            if any(k.lower() in name.lower() for k in keywords or []):
                chosen.append(a["id"])
    return chosen, atts


def backup_one(path, backup_dir):
    """空间检查后复制原文件到备份根目录；已存在则拒绝覆盖。"""
    drive = os.path.splitdrive(path)[0] + os.sep
    root = backup_dir or os.path.join(drive, "_容器清理备份")
    bak = os.path.join(root, os.path.relpath(path, drive))
    if os.path.exists(bak):
        raise RuntimeError("备份已存在，跳过防覆盖: %s" % bak)
    need = os.path.getsize(long_path(path))
    free = shutil.disk_usage(drive).free
    if free < need:
        raise RuntimeError(
            "备份空间不足：需要 %.2f GB，当前可用 %.2f GB"
            % (need / 1e9, free / 1e9))
    os.makedirs(os.path.dirname(bak), exist_ok=True)
    shutil.copy2(long_path(path), bak)
    return bak


def parse_args(argv):
    rest = list(argv)
    workdir = "."
    if rest and not rest[0].startswith("--") and os.path.isdir(rest[0]):
        workdir = rest.pop(0)
    manifest_arg, backup_dir, do_backup = None, None, None
    i = 0
    while i < len(rest):
        a = rest[i]
        if a == "--backup":
            do_backup = True
            if i + 1 < len(rest) and not rest[i + 1].startswith("--"):
                backup_dir = rest[i + 1]
                i += 1
        elif a == "--no-backup":
            do_backup = False
        elif not a.startswith("--"):
            manifest_arg = a
        i += 1
    return workdir, manifest_arg, do_backup, backup_dir


def ask_backup(workdir, manifest_arg):
    try:
        input("是否在修改前备份原文件？(y/n): ")
        return True, None
    except (EOFError, OSError):
        print("请先确认是否备份后再执行（当前未做任何修改）：")
        print("  备份: python3 clean_container_tags.py %s %s --backup [备份根目录]"
              % (workdir, manifest_arg))
        print("  不备份: python3 clean_container_tags.py %s %s --no-backup"
              % (workdir, manifest_arg))
        sys.exit(2)


def dry_run(workdir):
    probe = os.path.join(workdir, "probe_results.jsonl")
    plan = []
    skipped_non_mkv = 0
    for line in open(probe, encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        r = json.loads(line)
        if "error" in r:
            continue
        path = r["path"]
        if not is_mkv(path):
            skipped_non_mkv += 1
            continue
        try:
            j = identify(path)
        except Exception:
            continue
        imgs = [a for a in j.get("attachments", [])
                if str(a.get("content_type", "")).startswith("image/")]
        if not imgs:
            continue
        plan.append({"path": path, "mode": "image_attachments",
                     "del_title": bool(j.get("container", {})
                                      .get("properties", {}).get("title")),
                     "image_attachments": [{"id": a["id"], "name": a.get("file_name")}
                                           for a in imgs]})
    out = os.path.join(workdir, "cleanup_plan.json")
    json.dump(plan, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("DRY RUN：候选 MKV %d 个（跳过非 MKV %d 个），计划写入 %s"
          % (len(plan), skipped_non_mkv, out))
    print("请人工确认（抽图实锤广告封面后再改 mode/del_title），然后带 --backup/--no-backup 执行。")


def main():
    workdir, manifest_arg, do_backup, backup_dir = parse_args(sys.argv[1:])
    log_file = os.path.join(workdir, "cleanup_log.jsonl")

    if not manifest_arg:
        dry_run(workdir)
        return

    if do_backup is None:
        do_backup, backup_dir = ask_backup(workdir, manifest_arg)

    plan = json.load(open(manifest_arg, encoding="utf-8"))
    done = set()
    if os.path.exists(log_file):
        for line in open(log_file, encoding="utf-8"):
            line = line.strip()
            if line:
                rec = json.loads(line)
                if rec.get("ok"):
                    done.add(rec["path"])

    logf = open(log_file, "a", encoding="utf-8")
    t0 = time.time()
    n_ok = n_skip = n_fail = 0
    for idx, e in enumerate(plan, 1):
        path = e["path"]
        mode = e.get("mode", "image_attachments")
        if path in done:
            n_skip += 1
            print("[%d/%d] SKIP %s" % (idx, len(plan), os.path.basename(path)[:60]))
            continue
        if not is_mkv(path):
            n_fail += 1
            logf.write(json.dumps({"path": path, "ok": False,
                                   "error": "mkvpropedit 仅支持 MKV"},
                                  ensure_ascii=False) + "\n")
            print("[%d/%d] 跳过非 MKV: %s" % (idx, len(plan), os.path.basename(path)))
            continue
        bak_path = None
        try:
            before = fingerprint(path)
            j = identify(path)
            target_ids, all_atts = choose_attachments(j, mode, e.get("keywords"))
            cur_title = j.get("container", {}).get("properties", {}).get("title")
            need_title = bool(e.get("del_title") and cur_title)

            if do_backup:
                bak_path = backup_one(path, backup_dir)

            cmd = [MP, long_path(path)]
            for i in target_ids:
                cmd += ["--delete-attachment", str(i)]
            if need_title:
                cmd += ["--edit", "info", "--delete", "title"]

            changed = bool(target_ids or need_title)
            rc, out, err = 0, "", ""
            if changed:
                rc, out, err = run(cmd, timeout=1800)
                if rc != 0:
                    raise RuntimeError("mkvpropedit 失败: %s" % err[-300:])

            j2 = identify(path)
            atts2 = j2.get("attachments", [])
            title2 = j2.get("container", {}).get("properties", {}).get("title")
            after = fingerprint(path)

            if mode == "image_attachments":
                att_ok = not any(str(a.get("content_type", "")).startswith("image/")
                                 for a in atts2)
            elif mode == "name_keywords":
                att_ok = not any(
                    any(k.lower() in str(a.get("file_name", "")).lower()
                        for k in e.get("keywords") or []) for a in atts2)
            else:
                att_ok = True
            title_ok = (title2 in (None, "")) if e.get("del_title") else True
            fp_ok = (after["main_v"] == before["main_v"] and
                     after["audio"] == before["audio"] and
                     after["sub"] == before["sub"] and
                     abs(after["duration"] - before["duration"]) < 0.05)
            ok = att_ok and title_ok and fp_ok

            n_ok += 1 if ok else 0
            n_fail += 0 if ok else 1
            rec = {"path": path, "mode": mode, "deleted_attach_ids": target_ids,
                   "title_removed": need_title, "rc": rc, "ok": ok,
                   "backup": bak_path,
                   "att_ok": att_ok, "title_ok": title_ok, "fp_ok": fp_ok,
                   "before": before, "after": after,
                   "remain_attachments": len(atts2),
                   "elapsed": round(time.time() - t0, 1)}
            logf.write(json.dumps(rec, ensure_ascii=False) + "\n")
            logf.flush()
            print("[%d/%d] %s %s | att_ok=%s title_ok=%s 流/时长ok=%s backup=%s"
                  % (idx, len(plan), "OK " if ok else "FAIL",
                     os.path.basename(path)[:55], att_ok, title_ok, fp_ok,
                     bak_path or "无"))
        except Exception as ex:
            n_fail += 1
            logf.write(json.dumps({"path": path, "mode": mode, "ok": False,
                                   "backup": bak_path,
                                   "error": str(ex)}, ensure_ascii=False) + "\n")
            logf.flush()
            print("[%d/%d] ERROR %s: %s"
                  % (idx, len(plan), os.path.basename(path)[:55], ex))

    logf.close()
    print("\n完成：成功 %d，跳过 %d，失败 %d，用时 %.1f 分钟"
          % (n_ok, n_skip, n_fail, (time.time() - t0) / 60))


if __name__ == "__main__":
    main()
