# -*- coding: utf-8 -*-
import os,csv,time,json
from collections import Counter
from _env import env_dir, long_path
BASE=os.path.dirname(os.path.abspath(__file__))
ROOT=env_dir("VIDEO_LIBRARY_ROOT");PREF="\\\\?\\";TOP=long_path(ROOT)
VID={'.mp4','.m4v','.mkv','.ts','.m2ts','.mts','.flv','.avi','.rmvb','.rm','.mov',
     '.wmv','.mpg','.mpeg','.vob','.webm','.3gp','.f4v','.iso','.bin'}
DISC={'.iso','.bin'}
DL={'.!ut','.!qb','.part','.tmp','.crdownload','.xltd','.downloading','.bc!','.bts',
    '.td','.dltmp','.partial','.filepart','.aria2','.jc','.!bc','.bt.td','.td.cfg','.qbt'}
def clean(p):return p[len(PREF):] if p.startswith(PREF) else p
rows=[];dl=[];t0=time.time()
for root,dirs,files in os.walk(TOP):
    for f in files:
        low=f.lower();full=os.path.join(root,f)
        try:sz=os.path.getsize(full)
        except:sz=-1
        try:mt=os.path.getmtime(full)
        except:mt=0
        ap=clean(full);rel=ap[len(ROOT)+1:];ext=os.path.splitext(low)[1]
        is_dl=ext in DL
        if not is_dl:
            stem=os.path.splitext(f)[0]
            if os.path.splitext(stem.lower())[1] in DL:is_dl=True
        if is_dl:
            target=rel
            for d in DL:
                if low.endswith(d):target=rel[:-len(d)];break
            dl.append({"rel":rel,"target":target,"size":sz,"mtime":mt,"ext":ext,
                       "looks_video":os.path.splitext(target.lower())[1] in VID})
            continue
        if ext in VID:
            rows.append((ap,rel,f,sz,mt,ext,1 if ext in DISC else 0))
rows.sort(key=lambda r:r[1].lower());dl.sort(key=lambda x:x["rel"].lower())
with open(os.path.join(BASE,"all_videos_v5.csv"),"w",encoding="utf-8-sig",newline="") as fh:
    w=csv.writer(fh);w.writerow(["abspath","relpath","name","size_bytes","mtime","ext","is_disc"])
    for r in rows:w.writerow(r)
json.dump(dl,open(os.path.join(BASE,"downloading_v5.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=1)
print("正式视频总数:",len(rows),"耗时%.1fs"%(time.time()-t0))
print("扩展名分布:",dict(sorted(Counter(r[5].lower() for r in rows).items(),key=lambda x:-x[1])))
print("总大小: %.2f TiB"%(sum(r[3] for r in rows if r[3]>0)/1024**4))
print("\n=== 临时/未完成文件:",len(dl),"===")
for d in dl:print("  DL",round(d["size"]/1048576,1),"MB ext=",d["ext"],"->",d["target"][:90])
# 可选：与更早的 v4 / deleted_cant 基线对比（文件不存在时跳过）
v4_path=os.path.join(BASE,"all_videos_v4.csv")
del_path=os.path.join(BASE,"deleted_cant.jsonl")
if os.path.isfile(v4_path) and os.path.isfile(del_path):
    v4={}
    with open(v4_path,encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):v4[r["abspath"]]=int(r["size_bytes"])
    deleted={json.loads(l)["ap"] for l in open(del_path,encoding="utf-8")}
    base={p:s for p,s in v4.items() if p not in deleted}
    newmap={r[0]:r[3] for r in rows}
    added=[p for p in newmap if p not in base]
    removed=[p for p in base if p not in newmap]
    changed=[p for p in newmap if p in base and base[p]!=newmap[p]]
    print("\n=== 相对删后基线(%d) ==="%len(base))
    print("新增正式视频:",len(added))
    for p in sorted(added):print("   +",round(newmap[p]/1048576,1),"MB",p.replace(ROOT+"\\",""))
    print("消失:",len(removed))
    for p in sorted(removed):print("   -",p.replace(ROOT+"\\",""))
    print("大小变化:",len(changed))
    for p in sorted(changed):print("   ~",p.replace(ROOT+"\\",""),base[p],"->",newmap[p])
else:
    print("\n=== 未找到 all_videos_v4.csv 或 deleted_cant.jsonl，跳过相对基线对比 ===")
