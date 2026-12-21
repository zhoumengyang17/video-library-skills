# -*- coding: utf-8 -*-
import os,re
from PIL import Image
from collections import Counter
BASE=os.path.dirname(os.path.abspath(__file__))
FD=os.path.join(BASE,"match_frames")
def dhash(p,size=9):
    img=Image.open(p).convert("L").resize((size,size-1),Image.LANCZOS)
    px=list(img.getdata());h=0
    for r in range(size-1):
        for c in range(size-1):
            h=(h<<1)|(1 if px[r*size+c]>px[r*size+c+1] else 0)
    return h
def ham(a,b):return bin(a^b).count("1")
# 正常片段: e{ep}_{i}.jpg
ep_hash={}
for ep in range(1,64):
    hs=[]
    for i in range(3):
        p=os.path.join(FD,"e%02d_%d.jpg"%(ep,i))
        if os.path.exists(p):hs.append(dhash(p))
    ep_hash[ep]=hs
def best(h):
    bests=[]
    for ep,hs in ep_hash.items():
        for hh in hs:
            bests.append((ham(h,hh),ep))
    bests.sort()
    return bests[0]
for sep in [32,33,61]:
    votes=Counter();detail=[]
    for i in range(3):
        p=os.path.join(FD,"s%02d_%d.jpg"%(sep,i))
        if os.path.exists(p):
            d,ep=best(dhash(p))
            votes[ep]+=1;detail.append((ep,d))
    print("第%d集的第二片段匹配: %s"%(sep,detail))
    print("   投票:",votes.most_common(3))
