# -*- coding: utf-8 -*-
"""文件名广告尾巴改名: weibo 1832(去'.微博@落拓江湖一狂人') + hali 60(去' 在线观看-哈哩哈哩') = 1892。
默认dry; --apply执行os.rename。冲突/重名/缺尾串不覆盖并报告。落rename_clean_result.jsonl。"""
import os,json,sys
from collections import Counter,defaultdict
OUT=os.path.dirname(os.path.abspath(__file__));APPLY="--apply" in sys.argv
F=json.load(open(os.path.join(OUT,"findings.json"),encoding="utf-8"));fa=F["filename_ad"]
W=".微博@落拓江湖一狂人.mp4";H=" 在线观看-哈哩哈哩.mp4"
items=[]
for p in fa["weibo_paths"]:items.append((p,W,".mp4","weibo"))
for p in fa["hali_paths"]:items.append((p,H,".mp4","hali"))
# 计算new
plan=[]
for old,tail,rep,grp in items:
    b=os.path.basename(old);d=os.path.dirname(old)
    if not b.endswith(tail):
        plan.append({"old":old,"new":None,"grp":grp,"status":"NO_TAIL"});continue
    nb=b[:-len(tail)]+rep;new=os.path.join(d,nb)
    if new==old:plan.append({"old":old,"new":new,"grp":grp,"status":"SAME"});continue
    plan.append({"old":old,"new":new,"grp":grp,"status":"PENDING"})
# 目标重名(多个old映射同new)
tgt=defaultdict(list)
for r in plan:
    if r["status"]=="PENDING":tgt[r["new"]].append(r["old"])
dup={t:olds for t,olds in tgt.items() if len(set(olds))>1}
oldset={r["old"] for r in plan}
for r in plan:
    if r["status"]!="PENDING":continue
    if r["new"] in dup:r["status"]="DUP_TARGET";continue
    if os.path.exists(r["new"]) and r["new"] not in oldset:r["status"]="TARGET_EXISTS";continue
    if not os.path.exists(r["old"]):r["status"]="OLD_MISSING";continue
# apply
for r in plan:
    if r["status"]!="PENDING":continue
    if APPLY:
        try:os.rename(r["old"],r["new"]);r["status"]="RENAMED"
        except Exception as ex:r["status"]="FAIL:%s"%ex
    else:r["status"]="WOULD_RENAME"
with open(os.path.join(OUT,"rename_clean_result.jsonl"),"w",encoding="utf-8") as fh:
    for r in plan:fh.write(json.dumps(r,ensure_ascii=False)+"\n")
c=Counter(r["status"] for r in plan)
print("计划总数=%d (weibo=%d hali=%d)"%(len(plan),len(fa["weibo_paths"]),len(fa["hali_paths"])))
print("状态:",dict(c))
for st in ("NO_TAIL","SAME","DUP_TARGET","TARGET_EXISTS","OLD_MISSING"):
    bad=[r for r in plan if r["status"]==st]
    for r in bad[:10]:print("  %s"%st,r["old"],"->",r["new"])
    if len(bad)>10:print("   ...共%d"%len(bad))
print("\n样例:")
for r in plan[:2]+[x for x in plan if x["grp"]=="hali"][:2]:
    print("  ",os.path.basename(r["old"]),"=>",os.path.basename(r["new"]) if r["new"] else None)
print("\n模式:","APPLY已改名" if APPLY else "DRY-RUN(未改名)")
