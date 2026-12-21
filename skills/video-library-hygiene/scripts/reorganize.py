# -*- coding: utf-8 -*-
import os,json,sys
from _env import env_dir
BASE=os.path.dirname(os.path.abspath(__file__))
EXEC=len(sys.argv)>1 and sys.argv[1]=="EXEC"
def lp(p):return p if p.startswith("\\\\?\\") else "\\\\?\\"+p
plan=json.load(open(os.path.join(BASE,"delete_plan.json"),encoding="utf-8"))
CAT=os.path.join(env_dir("VIDEO_LIBRARY_ROOT"),"动画&动漫","猫和老鼠")
MOVIE=os.path.join(CAT,"猫和老鼠大电影 共12部")
def pick(lst,kw,mustend=None):
    r=[x for x in lst if kw in x["rel"] and (mustend is None or x["rel"].lower().endswith(mustend))]
    return r[0] if r else None
moves=[];deletes=[]
def mv(x,dstdir,newname=None):
    if x is None:return
    src=x["ap"];dst=os.path.join(dstdir,newname or os.path.basename(x["rel"]))
    moves.append((src,dst))
# --- 8部升级电影: (关键词, 子目录, 旧文件名, 新文件名) ---
UPG=[("魔法戒指","猫和老鼠：魔法戒指","Tom and Jerry The Magic Ring.mp4","猫和老鼠：魔法戒指.2002.甜饼字幕组.mp4"),
("飞向火星","猫和老鼠：飞向火星","Tom and Jerry Blast Off to Mars.mkv","猫和老鼠：飞向火星.2005.1080p.mkv"),
("福尔摩斯","猫和老鼠与福尔摩斯","Tom and Jerry Meet Sherlock Holmes.mkv","猫和老鼠与福尔摩斯.2010.1080p.mkv"),
("绿野仙踪","猫和老鼠与绿野仙踪","Tom and Jerry & The Wizard of Oz.mkv","猫和老鼠与绿野仙踪.2011.1080p.mkv"),
("罗宾汉","猫和老鼠：罗宾汉与他的机灵鼠","Tom and Jerry Robin Hood and His Merry Mouse.mkv","猫和老鼠：罗宾汉与他的机灵鼠.2012.1080p.mkv"),
("巨人冒险","猫和老鼠的巨人冒险","Tom and Jerry's Giant Adventure.mkv","猫和老鼠的巨人冒险.2013.1080p.mkv"),
("迷失之龙","猫和老鼠：迷失的龙","Tom and Jerry The Lost Dragon.mkv","猫和老鼠：迷失的龙.2014.1080p.mkv"),
("Spy.Quest","猫和老鼠的间谍任务","Tom.and.Jerry.Spy.Quest.2015.DVDRip.XviD.AC3-RARBG.avi","猫和老鼠的间谍任务.2015.1080p.mkv")]
for kw,sub,old,new in UPG:
    mv(pick(plan["UPGRADE_MOVIE"],kw),os.path.join(MOVIE,sub),new)
    op=os.path.join(MOVIE,sub,old)
    if os.path.exists(lp(op)):deletes.append(op)
# --- 4部独有电影 ---
UNIQ=[("回到奥兹","猫和老鼠：回到奥兹","猫和老鼠：回到奥兹.2016.1080p.mkv"),
("查理与巧克力","猫和老鼠：查理与巧克力工厂","猫和老鼠：查理与巧克力工厂.2017.1080p.mkv"),
("圣诞老人","猫和老鼠：圣诞老人的小助手","猫和老鼠：圣诞老人的小助手.mkv")]
for kw,sub,new in UNIQ:
    mv(pick(plan["KEEP_UNIQUE"],kw,(".mkv",".mp4")),os.path.join(MOVIE,sub),new)
p2021=pick(plan["KEEP_UNIQUE"],"2021",".mkv")
mv(p2021,os.path.join(MOVIE,"猫和老鼠2021真人版"),"猫和老鼠.2021.4K.HDR.真人版.mkv")
# --- 字幕 ---
SUBSUB=[("The Movie.ass",""),("Fast and the Furry.ass","猫和老鼠：飙风天王"),
("Blast Off to Mars","猫和老鼠：飞向火星"),("Shiver Me Whiskers","猫和老鼠：别碰我的胡须"),
("Nutcracker Tale","猫和老鼠：胡桃夹子的传奇"),("Meet Sherlock Holmes","猫和老鼠与福尔摩斯"),
("Wizard of Oz","猫和老鼠与绿野仙踪"),("Robin Hood","猫和老鼠：罗宾汉与他的机灵鼠"),
("Giant Adventure","猫和老鼠的巨人冒险"),("Lost Dragon","猫和老鼠：迷失的龙"),
("Spy.Quest","猫和老鼠的间谍任务"),("2021","猫和老鼠2021真人版")]
for x in plan["KEEP_SUBS"]:
    rel=x["rel"]
    if not rel.lower().endswith((".ass",".srt",".ssa")):continue
    for kw,sub in SUBSUB:
        if kw in rel:
            mv(x,os.path.join(MOVIE,sub) if sub else MOVIE);break
# --- 小小猫 ---
for x in plan["KEEP_UNIQUE"]:
    if "小小猫" in x["rel"]:
        mv(x,os.path.join(CAT,"小小猫和老鼠（央视版）"))
# --- 方言 ---
for x in plan["KEEP_UNIQUE"]:
    if "方言" in x["rel"]:
        parts=x["rel"].split(os.sep)
        if "东北" in parts[-2]:d=os.path.join(CAT,"方言版","东北方言版63集")
        elif "四川" in parts[-2]:d=os.path.join(CAT,"方言版","四川方言版50集")
        else:
            d=os.path.join(CAT,"方言版")
        mv(x,d)
# --- 删除: 重复1992 avi + 3个qk ---
for x in plan["KEEP_SUBS"]:
    if x["rel"].endswith("Tom and Jerry The Movie.avi"):deletes.append(x["ap"])
    if x["rel"].lower().endswith(".qkdownloading"):deletes.append(x["ap"])
# 汇总
print("移动%d个, 删除%d个"%(len(moves),len(deletes)))
for s,d in moves:
    if not os.path.exists(lp(s)):print("  缺源:",s)
dup=[d for s,d in moves if os.path.exists(lp(d))]
print("目标已存在(冲突)%d个:"%len(dup))
for d in dup[:5]:print("  ",d)
from collections import Counter
cc=Counter(os.path.dirname(d).split(os.sep)[-1] for s,d in moves)
print("移动目标分布:")
for d,n in cc.most_common():print("   %-24s %d"%(d,n))
print("\n删除清单:")
for d in deletes:print("  ",d.split(os.sep)[-1])
if EXEC:
    nm=skip=0;bad=[];sizes={}
    for s,d in moves:
        if not os.path.exists(lp(s)):skip+=1;continue
        try:
            sizes[d]=os.path.getsize(lp(s))
            os.makedirs(os.path.dirname(lp(d)),exist_ok=True)
            os.rename(lp(s),lp(d))
            if os.path.getsize(lp(d))!=sizes[d]:bad.append(("大小不一致",d))
            nm+=1
        except Exception as e:bad.append((d,str(e)))
    # 确认8部新电影到位后才删旧
    new_ok=all(os.path.exists(lp(os.path.join(MOVIE,sub,new))) and os.path.getsize(lp(os.path.join(MOVIE,sub,new)))>0 for kw,sub,old,new in UPG)
    print("移动%d 跳过缺源%d 异常%d；8部新电影到位=%s"%(nm,skip,len(bad),new_ok))
    for b in bad:print("  BAD:",b)
    nd=0
    if not bad and new_ok:
        for d in deletes:
            if os.path.exists(lp(d)):os.remove(lp(d));nd+=1
    else:
        print("移动有问题，暂不删除旧文件")
    json.dump({"moved":nm,"skipped":skip,"deleted":nd,"bad":bad},open(os.path.join(BASE,"reorganize_result.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=1)
    print("执行: 移动%d 删除%d（跳过%d）"%(nm,nd,skip))
else:
    print("\n(dry-run，加EXEC执行)")
