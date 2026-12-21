# -*- coding: utf-8 -*-
import os,json,re
import clean_ads_v5 as C
BASE=os.path.dirname(os.path.abspath(__file__))
non=json.load(open(os.path.join(BASE,"nonvideo_files.json"),encoding="utf-8"))
N={x["rel"]:x for x in non}
adsubs=json.load(open(os.path.join(BASE,"ad_external_subs.json"),encoding="utf-8"))
def read_text(ap):
    b=open(ap,"rb").read()
    if b[:2] in(b"\xff\xfe",b"\xfe\xff"):return b.decode("utf-16",errors="ignore"),"utf-16"
    for enc in("utf-8-sig","utf-8","gbk","big5"):
        try:return b.decode(enc),enc
        except:pass
    return b.decode("latin-1"),"latin-1"
def kill_extra(s0):
    s=C.strip(s0)
    if not s:return False
    if re.fullmatch(r"(?:https?://|www\.)\S+",s,flags=re.I):return True
    if re.search(r"影库|影视资源|资源分享|影视分享",s) and C.URL.search(s):return True
    if C.URL.search(s) and not C.KEEPSIGN.search(s):
        rest=C.URL.sub("",s);rest=re.sub(r"[\s\W_0-9a-zA-Z]","",rest)
        if len(rest)<=10:return True
    return False
def edit_srt2(txt):
    blocks=re.split(r"\n\s*\n",txt.replace("\r","").strip());bad=set();tot=0
    for k,b in enumerate(blocks):
        bl=[x for x in b.splitlines() if x!=""]
        ti=1 if len(bl)>=2 and "-->" in bl[1] else 0
        if len(bl)<=ti or "-->" not in bl[ti]:continue
        tot+=1;body=" ".join(bl[ti+1:])
        if C.kill_visible(C.strip(body)) or kill_extra(body):bad.add(k)
    kept=[b for k,b in enumerate(blocks) if k not in bad];res=[];n=0
    for b in kept:
        bl=[x for x in b.splitlines() if x!=""]
        ti=1 if len(bl)>=2 and "-->" in bl[1] else 0
        if len(bl)<=ti or "-->" not in bl[ti]:res.append(b.strip());continue
        n+=1;res.append("\n".join([str(n)]+bl[ti:]))
    return "\n\n".join(res)+"\n",tot,len(bad)
def del_garbage(txt):
    return re.sub(r"\n?\[Aegisub Project Garbage\][\s\S]*?(?=\n\[|\Z)","\n",txt)
def lp(p):return p if p.startswith("\\\\?\\") else "\\\\?\\"+p
results=[]
for a in adsubs:
    rel=a["rel"];x=N[rel];ext=x["ext"]
    if "救难小英雄" in rel:
        results.append({"rel":rel,"status":"SKIP_STYLE_NAME","note":"CMCT仅为ASS样式名,画面无广告,保留原样"});continue
    if ext==".smi":
        results.append({"rel":rel,"status":"SKIP_GRAPHIC","note":"图形字幕(sup),待单独判定"});continue
    txt,enc=read_text(x["ap"])
    if ext in(".ass",".ssa"):
        new,tot,dc,cc=C.edit_ass(txt)
        if "yyets" in txt.lower():
            ng=del_garbage(new)
            if ng!=new:new,cc=ng,cc+1
        dc_cnt=dc+cc
    else:
        new,tot,dc_cnt=edit_srt2(txt);cc=0
    # 复扫
    residual=[]
    for kw in("kimi-movie","黑米影库","www.1ptba.com","yydshd","lggzs","ad0531"):
        if kw in new.lower():residual.append(kw)
    if "更多精彩影视" in new or "更多影视资讯" in new:residual.append("引流语")
    keep=tot-dc_cnt if (ext==".srt" or ext in('.ass','.ssa')) else tot
    pct=dc_cnt/max(tot,1)
    # 写临时文件（同编码）
    tmp=lp(x["ap"]+".adclean.tmp")
    wenc="utf-8-sig" if enc=="utf-8-sig" else enc
    data=new.encode(wenc,errors="replace")
    with open(tmp,"wb") as f:f.write(data)
    # 验证可读+cue保留
    rb=open(tmp,"rb").read();rt=rb.decode(wenc,errors="replace")
    ok_parse=("Dialogue:" in rt or "-->" in rt)
    if residual or pct>0.10 or not ok_parse:
        try:os.remove(tmp)
        except:pass
        results.append({"rel":rel,"status":"REVIEW","residual":residual,"pct":round(pct,3),"parse":ok_parse});continue
    os.replace(tmp,lp(x["ap"]))
    results.append({"rel":rel,"status":"CLEANED","ext":ext,"enc":enc,"total":tot,"removed":dc_cnt,"keep_pct":round(1-pct,4)})
json.dump(results,open(os.path.join(BASE,"external_sub_clean_result.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=1)
for r in results:
    print("%-12s %s"%(r["status"],r["rel"][-78:]))
    if r["status"]=="CLEANED":print("      总%d 删%d 保留%.1f%% 编码%s"%(r["total"],r["removed"],r["keep_pct"]*100,r["enc"]))
    else:print("      ",r.get("note",r.get("residual")))
