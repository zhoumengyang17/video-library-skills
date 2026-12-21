# -*- coding: utf-8 -*-
import os,json
from _env import env_dir
BASE=os.path.dirname(os.path.abspath(__file__))
def lp(p):return p if p.startswith("\\\\?\\") else "\\\\?\\"+p
plan=json.load(open(os.path.join(BASE,"delete_plan.json"),encoding="utf-8"))
M=os.path.join(env_dir("VIDEO_LIBRARY_ROOT"),"动画&动漫","猫和老鼠","猫和老鼠大电影 共12部")
old=[r"猫和老鼠：魔法戒指\Tom and Jerry The Magic Ring.mp4",
r"猫和老鼠：飞向火星\Tom and Jerry Blast Off to Mars.mkv",
r"猫和老鼠与福尔摩斯\Tom and Jerry Meet Sherlock Holmes.mkv",
r"猫和老鼠与绿野仙踪\Tom and Jerry & The Wizard of Oz.mkv",
r"猫和老鼠：罗宾汉与他的机灵鼠\Tom and Jerry Robin Hood and His Merry Mouse.mkv",
r"猫和老鼠的巨人冒险\Tom and Jerry's Giant Adventure.mkv",
r"猫和老鼠：迷失的龙\Tom and Jerry The Lost Dragon.mkv",
r"猫和老鼠的间谍任务\Tom.and.Jerry.Spy.Quest.2015.DVDRip.XviD.AC3-RARBG.avi"]
targets=[os.path.join(M,o) for o in old]
for x in plan["KEEP_SUBS"]:
    if x["rel"].endswith("Tom and Jerry The Movie.avi") or x["rel"].lower().endswith(".qkdownloading"):
        targets.append(x["ap"])
ok=0;freed=0
for p in targets:
    if os.path.exists(lp(p)):
        sz=os.path.getsize(lp(p));os.remove(lp(p));freed+=sz;ok+=1
        print("删:",p.split(os.sep)[-1])
    else:
        print("不存在:",p.split(os.sep)[-1])
print("删除%d个 释放%.2fGB"%(ok,freed/1073741824))
