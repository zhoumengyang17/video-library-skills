# -*- coding: utf-8 -*-
import os,json,csv
BASE=os.path.dirname(os.path.abspath(__file__))
PREFIX="经典动画《猫和老鼠》大合集"
def lp(p):return p if p.startswith("\\\\?\\") else "\\\\?\\"+p
plan=json.load(open(os.path.join(BASE,"delete_plan.json"),encoding="utf-8"))
formal=set(os.path.normpath(r["relpath"]) for r in csv.DictReader(open(os.path.join(BASE,"all_videos_v5.csv"),encoding="utf-8-sig")))
targets=list(plan["ASK_4K60"])+list(plan["ASK_NEWCAT"])
bad=[]
for x in targets:
    rel=os.path.normpath(x["rel"])
    if not rel.split(os.sep)[0].startswith(PREFIX):bad.append(("不在大合集",rel))
    if rel in formal:bad.append(("属正式清单",rel))
print("目标%d个 安全校验问题%d个"%(len(targets),len(bad)))
for b in bad[:10]:print("  !!",b)
if bad:raise SystemExit(1)
gb=sum(int(x["size"]) for x in targets)/1073741824
print("将删除 %.1fGB（4K60+新猫），开始..."%gb)
ok=fail=0;freed=0;fails=[]
for i,x in enumerate(targets):
    try:
        ap=lp(x["ap"])
        if os.path.exists(ap):sz=os.path.getsize(ap);os.remove(ap);freed+=sz;ok+=1
    except Exception as e:
        fail+=1;fails.append((x["rel"],str(e)))
    if (i+1)%50==0:print("  进度%d/%d 已释放%.1fGB"%(i+1,len(targets),freed/1073741824),flush=True)
json.dump({"ok":ok,"fail":fail,"freed_gb":round(freed/1073741824,2),"fails":fails},
          open(os.path.join(BASE,"delete_4k60_result.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=1)
print("删除成功%d 失败%d 释放%.2fGB"%(ok,fail,freed/1073741824))
