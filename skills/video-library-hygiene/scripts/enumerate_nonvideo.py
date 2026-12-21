# -*- coding: utf-8 -*-
# 枚举视频库根目录（VIDEO_LIBRARY_ROOT）下所有"非视频文件"：os.walk全量 - all_videos_v5.csv的视频集合 = 非视频。只读。
import os,json,csv,collections
from _env import env_dir, long_path
BASE=os.path.dirname(os.path.abspath(__file__))
ROOT=env_dir("VIDEO_LIBRARY_ROOT")
# 权威视频集合
vid=set()
csv_path=os.path.join(BASE,"all_videos_v5.csv")
if not os.path.isfile(csv_path):
    raise SystemExit("缺少 %s；请先运行 enumerate_v5.py 生成视频清单"%csv_path)
with open(csv_path,encoding="utf-8-sig",newline="") as f:
    for r in csv.DictReader(f):
        vid.add(os.path.normpath(r["abspath"]))
non=[];total_files=0
for dp,dns,fns in os.walk(long_path(ROOT)):
    for fn in fns:
        ap=os.path.join(dp,fn)
        real=ap[4:] if ap.startswith("\\\\?\\") else ap
        total_files+=1
        if os.path.normpath(real) in vid:continue
        rel=os.path.relpath(real,ROOT)
        ext=os.path.splitext(fn)[1].lower()
        try:sz=os.path.getsize(ap)
        except:sz=-1
        non.append(dict(ap=real,rel=rel,ext=ext,size=sz))
json.dump(non,open(os.path.join(BASE,"nonvideo_files.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=1)
c=collections.Counter(x["ext"] for x in non)
sz=collections.Counter()
for x in non:sz[x["ext"]]+=max(x["size"],0)
print("total files on disk:",total_files," video set:",len(vid))
print("non-video files:",len(non)," total MB: %.1f"%(sum(max(x['size'],0) for x in non)/1024**2))
print("--- by ext (count / MB) ---")
for e,n in c.most_common():
    print("  %-8s %5d  %9.1f MB"%(e or "(none)",n,sz[e]/1024**2))
