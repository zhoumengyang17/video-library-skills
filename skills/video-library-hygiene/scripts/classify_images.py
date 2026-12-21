# -*- coding: utf-8 -*-
import os,json,re,collections
BASE=os.path.dirname(os.path.abspath(__file__))
data=json.load(open(os.path.join(BASE,"nonvideo_images.json"),encoding="utf-8"))
def classify(d):
    rel=d["rels"][0];low=rel.lower();fn=os.path.basename(low);w=d.get("w");h=d.get("h")
    r=(w/h) if (w and h) else None
    def near(v,t,lo,hi):return v is not None and lo<=v<=hi
    # 路径命名优先
    if ".actors" in low or fn.startswith(("actor","actress")) or (r and near(r,0,0.55,0.85) and w and w<400):return "actor"
    if "clearlogo" in fn or fn=="logo.png" or fn.startswith("logo") or (r and r>2.2):return "logo"
    if "clearart" in fn or "clearart" in low:return "clearart"
    if "landscape" in fn or "landscape" in low:return "landscape"
    if "banner" in fn or "banner" in low or (r and 3.5<r<8):return "banner"
    if "disc" in fn or fn.startswith("disc"):return "disc"
    if "fanart" in fn or "backdrop" in fn or "fanart" in low or "backdrop" in low or (r and near(r,0,1.55,2.0)):return "fanart"
    if "poster" in fn or "poster" in low or "season" in low or (r and near(r,0,0.6,0.78)):return "poster"
    if "thumb" in fn:return "thumb"
    if r and near(r,0,0.85,1.2):return "square?"
    return "UNKNOWN"
cc=collections.Counter();unk=[]
for d in data:
    k=classify(d);d["kind"]=k;cc[k]+=1
    if k=="UNKNOWN":unk.append(d)
json.dump(data,open(os.path.join(BASE,"nonvideo_images.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=1)
print("kind counts:",dict(cc.most_common()))
print("="*80,"UNKNOWN:",len(unk))
for d in unk:
    print("   %sx%s  %8.1fKB  %s"%(d.get("w"),d.get("h"),d["bytes"]/1024,d["rels"][0][:85]))
