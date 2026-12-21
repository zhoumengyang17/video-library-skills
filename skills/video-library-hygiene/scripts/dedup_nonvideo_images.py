# -*- coding: utf-8 -*-
# 独立图片(jpg/png/jpeg/jfif) md5去重，唯一图复制到工作目录 nonvideo_covers\。只读F。
import os,json,hashlib,shutil,collections
BASE=os.path.dirname(os.path.abspath(__file__))
non=json.load(open(os.path.join(BASE,"nonvideo_files.json"),encoding="utf-8"))
OUT=os.path.join(BASE,"nonvideo_covers");os.makedirs(OUT,exist_ok=True)
IMG={".jpg",".jpeg",".png",".jfif"}
uni={};order=[];extc=collections.Counter()
for x in non:
    if x["ext"] not in IMG:continue
    extc[x["ext"]]+=1
    try:b=open(x["ap"],"rb").read()
    except:continue
    h=hashlib.md5(b).digest().hex()
    if h not in uni:
        uni[h]={"md5":h,"ext":x["ext"],"bytes":len(b),"rels":[]}
        order.append(h)
        shutil.copy(x["ap"],os.path.join(OUT,h+x["ext"]))
    uni[h]["rels"].append(x["rel"])
data=[uni[h] for h in order]
json.dump(data,open(os.path.join(BASE,"nonvideo_images.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=1)
print("total images:",sum(extc.values()),dict(extc))
print("unique images:",len(data))
# 尺寸分布（PIL）
try:
    from PIL import Image
    big=0
    for d in data:
        try:
            im=Image.open(os.path.join(OUT,d["md5"]+d["ext"]));d["w"],d["h"]=im.size
            if max(im.size)>1500:big+=1
        except:pass
    json.dump(data,open(os.path.join(BASE,"nonvideo_images.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=1)
    print("with size:",sum(1 for d in data if 'w' in d)," >1500px:",big)
except Exception as e:print("PIL:",e)
