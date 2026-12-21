# -*- coding: utf-8 -*-
import os,json,subprocess,collections
BASE=os.path.dirname(os.path.abspath(__file__))
from _env import tool as _tool
FP=_tool("ffprobe")
def lp(p):return p if p.startswith("\\\\?\\") else "\\\\?\\"+p
def res(ap):
    try:
        r=subprocess.run([FP,"-v","error","-select_streams","v:0","-show_entries","stream=height","-of","csv=p=0",lp(ap)],capture_output=True,text=True,timeout=60)
        return int(r.stdout.strip())
    except:return 0
non_path=os.path.join(BASE,"nonvideo_files.json")
if not os.path.isfile(non_path):
    raise SystemExit("缺少 %s；请先运行 enumerate_nonvideo.py（需设置 VIDEO_LIBRARY_ROOT）"%non_path)
non=json.load(open(non_path,encoding="utf-8"))
for x in non:x["name"]=os.path.basename(x["rel"])
VID={".mkv",".mp4",".avi",".rmvb",".rm",".flv",".flv1",".rm1",".f4v",".mov",".ts",".m4v",".wmv"}
PREFIX="经典动画《猫和老鼠》大合集"
def p1(x):
    p=x["rel"].split(os.sep);return p[1] if len(p)>2 and p[0].startswith(PREFIX) else None
def mkey(n):
    s=n.lower()
    if "2021" in s:return "★2021真人版"
    if "willy" in s or "chocolate" in s or "巧克力" in s or "wonka" in s:return "★查理巧克力工厂"
    if "santa" in s or "圣诞" in s:return "★圣诞老人"
    if "back to oz" in s or "回到奥兹" in s:return "★回到奥兹"
    for k,names in [("大电影1992",["themovie","大电影(1992","大电影1992"]),("福尔摩斯",["sherlock","福尔摩斯"]),
      ("绿野仙踪",["wizard","绿野仙踪"]),("巨人冒险",["giant","巨人"]),("间谍任务",["spy","间谍","搜寻间谍"]),
      ("别碰胡须",["whisker","胡须"]),("罗宾汉",["robin","罗宾汉"]),("胡桃夹子",["nutcracker","胡桃"]),
      ("迷失之龙",["lost dragon","迷失"]),("飙风天王",["fast and","飙风"]),("飞向火星",["blast","火星"]),
      ("魔法戒指",["magic ring","魔法戒指"])]:
        if any(w in s for w in names):return k
    return None
FORMAL_H={"大电影1992":400,"福尔摩斯":720,"绿野仙踪":720,"巨人冒险":720,"间谍任务":400,"别碰胡须":720,
"罗宾汉":720,"胡桃夹子":720,"迷失之龙":720,"飙风天王":720,"飞向火星":720,"魔法戒指":480}
buckets=collections.defaultdict(list)
movgroups=collections.defaultdict(list)
for x in non:
    sd=p1(x)
    if not sd:continue
    ext=x["ext"].lower();sz=int(x["size"]);nm=x["name"]
    if sd.startswith("1940") or sd.startswith("M.猫和老鼠大电影"):
        if ext in VID:
            k=mkey(nm)
            if k:movgroups[k].append(x);continue
        if ext in VID and "猫和老鼠（" in nm:buckets["DELETE_DUP"].append(x);continue
        # 电影目录的字幕/其它：保留（极小）
        buckets["KEEP_SUBS"].append(x);continue
    if sd.startswith("🎬"):buckets["ASK_4K60"].append(x);continue
    if sd.startswith("X.小小猫"):buckets["KEEP_UNIQUE"].append(x);continue
    if sd.startswith("东北"):buckets["KEEP_UNIQUE"].append(x);continue
    if sd.startswith("X.新猫"):buckets["ASK_NEWCAT"].append(x);continue
    if ext in VID:buckets["DELETE_DUP"].append(x)
    else:buckets["KEEP_SUBS"].append(x)
# 电影逐组判定
for k,files in movgroups.items():
    files=[x for x in files if x["ext"].lower() in VID]
    files.sort(key=lambda z:-int(z["size"]))
    scored=[]
    for x in files:
        h=res(x["ap"]);scored.append((h,x))
    if k.startswith("★"):
        scored.sort(key=lambda t:-t[0])
        buckets["KEEP_UNIQUE"].append(scored[0][1])
        for h,x in scored[1:]:buckets["DELETE_DUP"].append(x)
    else:
        fh=FORMAL_H.get(k,720)
        better=[(h,x) for h,x in scored if h>fh]
        if better:
            better.sort(key=lambda t:-t[0])
            buckets["UPGRADE_MOVIE"].append(better[0][1])
            for h,x in scored:
                if x["ap"]!=better[0][1]["ap"]:buckets["DELETE_DUP"].append(x)
        else:
            for h,x in scored:buckets["DELETE_DUP"].append(x)
out={}
for b in ["DELETE_DUP","UPGRADE_MOVIE","KEEP_UNIQUE","KEEP_SUBS","ASK_4K60","ASK_NEWCAT"]:
    items=buckets[b]
    gb=sum(int(x["size"]) for x in items)/1073741824
    out[b]=[{"ap":x["ap"],"rel":x["rel"],"size":x["size"]} for x in items]
    print("%-16s %4d个 %7.1fGB"%(b,len(items),gb))
json.dump(out,open(os.path.join(BASE,"delete_plan.json"),"w",encoding="utf-8"),ensure_ascii=False)
print("\nUPGRADE电影:")
for x in out["UPGRADE_MOVIE"]:print("   ",x["rel"].split(os.sep)[-1][:70])
print("KEEP独有:")
for x in out["KEEP_UNIQUE"]:print("   ",x["rel"].split(os.sep)[-1][:70])
