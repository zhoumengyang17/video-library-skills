# -*- coding: utf-8 -*-
import os,json,time
BASE=os.path.dirname(os.path.abspath(__file__))
non=json.load(open(os.path.join(BASE,"nonvideo_files.json"),encoding="utf-8"))
imgs=json.load(open(os.path.join(BASE,"nonvideo_images.json"),encoding="utf-8"))
ADIMG={"7feb1c041bd1d398534c91ae9cd26f99","84a77982320e3104f7ef47d279efaf05"}
adimg_rels={r for d in imgs if d["md5"] in ADIMG for r in d["rels"]}
DOCX="00教你一周时间升到云盘达人3级，免费解锁5T容量.docx"
def L(p):return p if p.startswith("\\\\?\\") else "\\\\?\\"+p
def ex(p):return os.path.exists(L(p))
targets=[]
# 9 纯广告
for x in non:
    if x["rel"] in adimg_rels:targets.append(("广告二维码图",x))
    elif x["rel"].endswith(DOCX):targets.append(("广告推广文档",x))
# 110 备份（删除前再确认原文件存在）
for x in non:
    bn=os.path.basename(x["rel"]).lower()
    if x["ext"] in(".chbak",".covbak",".subbak"):
        orig=x["ap"][:-len(x["ext"])]
        assert ex(orig),"原文件缺失，中止: %s"%x["rel"]
        targets.append(("工具备份"+x["ext"],x))
    elif "adctmp" in bn:
        targets.append(("adctmp残留",x))
print("待删文件数:",len(targets))
from collections import Counter
print(Counter(t for t,_ in targets))
# 写 manifest
manifest=[{"cat":t,"rel":x["rel"],"size":x["size"]} for t,x in targets]
json.dump(manifest,open(os.path.join(BASE,"delete_manifest.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=1)
# 执行永久删除
ok=fail=0;freed=0;fails=[]
for t,x in targets:
    p=L(x["ap"])
    try:
        if ex(p):
            os.remove(p);ok+=1;freed+=x["size"]
        else:
            fail+=1;fails.append((x["rel"],"not found"))
    except Exception as e:
        fail+=1;fails.append((x["rel"],str(e)))
print("删除成功 %d, 失败 %d, 释放 %.2f GB"%(ok,fail,freed/1024**3))
for f in fails[:20]:print("  FAIL:",f)
json.dump({"ok":ok,"fail":fail,"freed_gb":round(freed/1024**3,3),"fails":fails},
          open(os.path.join(BASE,"delete_result.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=1)
