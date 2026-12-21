# -*- coding: utf-8 -*-
# 扫描非视频"文本类"文件（nfo/外挂字幕srt/ass/smi/ssa/subbak/torrent/cue等）的引流广告/联系方式。只读。
import os,json,re
BASE=os.path.dirname(os.path.abspath(__file__))
from clean_ads_v5 import ATOK,CONTACT,PROMO,TOOLTOK,DISCLAIM
non=json.load(open(os.path.join(BASE,"nonvideo_files.json"),encoding="utf-8"))
TEXTS={".nfo",".srt",".ass",".smi",".ssa",".subbak",".torrent",".cue",".txt",".md",".html",".htm",".url",".xml",".m3u",".ini"}
GENURL=re.compile(r"(?i)(?:https?://[^\s<>\"']+|www\.[^\s<>\"']+|[\w-]+\.(?:com|net|org|cc|cn|me|xyz|info|tv|site|club|online|top|link|shop)(?:/[^\s<>\"']*)?)")
def read_text(ap):
    b=open(ap,"rb").read()
    if b[:2] in(b"\xff\xfe",b"\xfe\xff"):return b.decode("utf-16",errors="ignore")
    for enc in("utf-8-sig","utf-8","gbk","big5","latin-1"):
        try:return b.decode(enc)
        except:pass
    return b.decode("utf-8",errors="ignore")
def ctx(s,m,w=42):
    a=max(0,m.start()-w);b=min(len(s),m.end()+w)
    return re.sub(r"\s+"," ",s[a:b]).strip()
def is_tool(s):return any(k in s.lower() for k in TOOLTOK)
out=[]
for x in non:
    if x["ext"] not in TEXTS:continue
    ap=x["ap"]
    try:s=read_text(ap)
    except Exception as e:
        out.append(dict(rel=x["rel"],ext=x["ext"],err=repr(e)[:120]));continue
    hits=[];seen=set()
    def add(k,t):
        if t not in seen:seen.add(t);hits.append(dict(k=k,t=t))
    for k in ATOK:
        for m in re.finditer(re.escape(k),s,re.I):add("atok",ctx(s,m))
    for pat,lab in((CONTACT,"contact"),(PROMO,"promo")):
        for m in pat.finditer(s):add(lab,ctx(s,m))
    for m in GENURL.finditer(s):
        c=ctx(s,m)
        if not is_tool(c):add("url",c)
    tool=[];dis=[]
    for k in TOOLTOK:
        if k in s.lower():tool.append(k)
    for m in DISCLAIM.finditer(s):dis.append(ctx(s,m))
    out.append(dict(rel=x["rel"],ext=x["ext"],nchars=len(s),hits=hits[:25],
                    tool=tool[:5],dis=dis[:3]))
json.dump(out,open(os.path.join(BASE,"nonvideo_text_scan.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=1)
adfiles=[d for d in out if d.get("hits")]
print("text files scanned:",len(out)," with ad/url/contact hits:",len(adfiles),
      " errors:",sum(1 for d in out if d.get('err')))
print("tool-signature files:",sum(1 for d in out if d.get('tool')),
      " disclaimer files:",sum(1 for d in out if d.get('dis')))
print("="*80)
for d in adfiles:
    print("[%s] %s"%(d["ext"],d["rel"][:90]))
    for h in d["hits"]:print("    (%s) %s"%(h["k"],h["t"][:120]))
