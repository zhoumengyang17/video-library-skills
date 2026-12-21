# -*- coding: utf-8 -*-
import os,json,csv,collections
OUT=os.path.dirname(os.path.abspath(__file__))
rows=list(csv.DictReader(open(os.path.join(OUT,"images_inventory.csv"),encoding="utf-8-sig")))
print("inventory列:",list(rows[0].keys()))
print("inventory行数:",len(rows))
loc=collections.Counter(r.get("loc","?") for r in rows)
print("loc分布:",dict(loc))
# 读取成功/失败
def is_ok(r):
    for k in ("read_ok","ok","status","w","width"):
        if k in r:
            v=r[k]
            if k in("w","width"):
                if v and v not in("0","","None"):return True
            elif v in("1","True","true","ok","OK"):return True
    return False
okc=collections.Counter();fail=collections.Counter()
for r in rows:
    l=r.get("loc","?")
    w=r.get("w") or r.get("width") or ""
    (okc if w not in("","0","None") else fail)[l]+=1
print("有尺寸(读成功):",dict(okc))
print("无尺寸(读失败):",dict(fail))
# 内嵌失败原因
print("\n内嵌失败样例(前15):")
n=0
for r in rows:
    if r.get("loc","").startswith("emb") and (r.get("w") or r.get("width") or "") in("","0","None"):
        print("  ",{k:r[k] for k in list(r.keys())[:8]});n+=1
        if n>=15:break
fl=json.load(open(os.path.join(OUT,"images_flags.json"),encoding="utf-8"))
print("\nflags顶层类型:",type(fl).__name__)
if isinstance(fl,dict):
    for k,v in fl.items():
        print("  key:",k, type(v).__name__, (len(v) if hasattr(v,'__len__') else v))
elif isinstance(fl,list):
    print("  条数:",len(fl));print("  样例:",json.dumps(fl[:2],ensure_ascii=False)[:600])
