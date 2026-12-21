# -*- coding: utf-8 -*-
# v5 批量清理：145字幕对象(广告/注释广告/免责) + 4封面special(泰坦另清视频流title)
# 安全链：重封装到同目录 .adctmp -> 时长/轨数/附件/章节/v5口径广告复扫/整文件demux 全过 -> os.replace原位替换；失败删tmp保留原件
import os,json,subprocess,collections,time,sys,hashlib
BASE=os.path.dirname(os.path.abspath(__file__));TMP=os.path.join(BASE,"clean_tmp_v5");os.makedirs(TMP,exist_ok=True)
sys.path.insert(0,BASE)
from clean_ads_v5 import (find_and_edit_mkv,find_and_edit_mp4,remux_mkv,remux_mp4,run,
                          MM,ME,FF,FP,lp)
LOG=os.path.join(BASE,"clean_result_v5.jsonl");FLAG=os.path.join(BASE,"clean_v5_DONE.flag")
def count_mkv(p):
    j=json.loads(run([MM,"-J",lp(p)],120).stdout);c=collections.Counter(t["type"] for t in j["tracks"])
    txt=sum(1 for t in j["tracks"] if t["type"]=="subtitles" and t.get("codec") in("SubRip/SRT","SubRip","SubStationAlpha","SSA","WebVTT"))
    return dict(v=c["video"],a=c["audio"],s=c["subtitles"],txt=txt,att=len(j.get("attachments",[])),ch=len(j.get("chapters",[]))),j
def count_mp4(p):
    j=json.loads(run([FP,"-v","error","-show_streams","-of","json",lp(p)],120).stdout)
    return dict(v=sum(s["codec_type"]=="video" for s in j["streams"]),a=sum(s["codec_type"]=="audio" for s in j["streams"]),
                s=sum(s["codec_type"]=="subtitle" for s in j["streams"])),j
def dur(p):
    try:return float(run([FP,"-v","error","-show_entries","format=duration","-of","default=nk=1:nw=1",lp(p)],180).stdout.strip())
    except:return None
def demux_err(p):
    r=run([FF,"-v","error","-nostdin","-i",lp(p),"-map","0:v?","-map","0:a?","-map","0:s?","-c","copy","-f","null","-"],21600)
    return [l for l in (r.stderr or "").splitlines() if "non monotonically increasing dts" not in l and l.strip()]
def fail(tmp,d):
    if os.path.exists(lp(tmp)):
        try:os.remove(lp(tmp))
        except:pass
    return d
def tmp_path(ap):return ap+".adctmp"+os.path.splitext(ap)[1].lower()
def log(d):
    with open(LOG,"a",encoding="utf-8") as f:f.write(json.dumps(d,ensure_ascii=False)+"\n")
def done_set():
    s=set()
    if os.path.exists(LOG):
        for l in open(LOG,encoding="utf-8"):
            try:
                d=json.loads(l)
                if d.get("status") in ("OK","NOTHING"):s.add(d["rel"])
            except:pass
    return s
def process_sub(rel,ap):
    ext=os.path.splitext(ap)[1].lower();tmp=tmp_path(ap)
    found=find_and_edit_mkv(ap) if ext==".mkv" else find_and_edit_mp4(ap)
    if not found:return dict(rel=rel,kind="sub",status="NOTHING")
    if ext!=".mkv":
        whole=all(f.get("tot",0)>0 and f["tot"]==f["dc"] for f in found)
        if not whole:return dict(rel=rel,kind="sub",status="BAD_TRACKS",n=len(found),note="mp4非整条广告需mov_text重灌,暂停")
    whole_n=sum(1 for f in found if f.get("tot",0)>0 and f["tot"]==f["dc"])
    if os.path.exists(lp(tmp)):os.remove(lp(tmp))
    r=remux_mkv(ap,found,tmp) if ext==".mkv" else remux_mp4(ap,found,tmp)
    if r is None:return dict(rel=rel,kind="sub",status="BAD_TRACKS",note="remux_mp4返回None")
    if not(os.path.exists(lp(tmp)) and os.path.getsize(lp(tmp))>0):return dict(rel=rel,kind="sub",status="REMUX_FAIL",err=(r.stderr or "")[-300:])
    try:
        d0,d1=dur(ap),dur(tmp)
        if d0 and d1 and abs(d0-d1)>2:return fail(tmp,dict(rel=rel,kind="sub",status="VERIFY_DUR",d0=d0,d1=d1))
        if ext==".mkv":
            cn,_=count_mkv(ap);co,_=count_mkv(tmp)
            exp=dict(cn);exp["txt"]=cn["txt"]-whole_n;exp["s"]=cn["s"]-whole_n
            if {k:co[k] for k in exp}!=exp:return fail(tmp,dict(rel=rel,kind="sub",status="VERIFY_TRACKS",before=cn,after=co,whole=whole_n))
            left=find_and_edit_mkv(tmp)   # v5口径复扫：仍能检出可删内容即未清干净
            if left:return fail(tmp,dict(rel=rel,kind="sub",status="VERIFY_AD",left=sum(f["dc"]+f["cc"] for f in left)))
        else:
            cn,_=count_mp4(ap);co,_=count_mp4(tmp)
            exp=dict(cn);exp["s"]=cn["s"]-whole_n
            if co!=exp:return fail(tmp,dict(rel=rel,kind="sub",status="VERIFY_TRACKS",before=cn,after=co))
            if find_and_edit_mp4(tmp):return fail(tmp,dict(rel=rel,kind="sub",status="VERIFY_AD"))
        errs=demux_err(tmp)
        if errs:return fail(tmp,dict(rel=rel,kind="sub",status="VERIFY_DEMUX",err=errs[:3]))
    except subprocess.TimeoutExpired:
        return fail(tmp,dict(rel=rel,kind="sub",status="VERIFY_TIMEOUT"))
    os.replace(lp(tmp),lp(ap))
    return dict(rel=rel,kind="sub",status="OK",ext=ext,n_tracks=len(found),
                del_vis=sum(f["dc"] for f in found),del_com=sum(f.get("cc",0) for f in found),
                orig_vis=sum(f["tot"] for f in found),whole_tracks=whole_n)
def md5(p):
    h=hashlib.md5()
    with open(lp(p),"rb") as f:
        for b in iter(lambda:f.read(1<<20),b""):h.update(b)
    return h.hexdigest()
def process_special(sp):
    rel,ap,target=sp["rel"],sp["ap"],sp["md5"];clr=bool(sp.get("clear_title"));tmp=tmp_path(ap)
    j=json.loads(run([MM,"-J",lp(ap)],120).stdout);aid=None
    for a in j.get("attachments",[]):
        if a.get("content_type","").startswith("image"):
            raw=os.path.join(TMP,"sp_%d"%a["id"]);run([ME,"attachments",lp(ap),"%d:%s"%(a["id"],raw)],900)
            if os.path.exists(raw):
                m=md5(raw);os.remove(raw)
                if m==target:aid=a["id"]
    if aid is None:return dict(rel=rel,kind="special",status="COVER_NOT_FOUND",target=target)
    vid=next(t["id"] for t in j["tracks"] if t["type"]=="video")
    if os.path.exists(lp(tmp)):os.remove(lp(tmp))
    cmd=[MM,"-o",lp(tmp),"--attachments","!%d"%aid]
    if clr:cmd+=["--track-name","%d:"%vid]
    cmd+=[lp(ap)]
    r=run(cmd,21600)
    if not(os.path.exists(lp(tmp)) and os.path.getsize(lp(tmp))>0):return dict(rel=rel,kind="special",status="REMUX_FAIL",err=(r.stderr or "")[-300:])
    try:
        cn,_=count_mkv(ap);co,jo=count_mkv(tmp)
        if co["v"]!=cn["v"] or co["a"]!=cn["a"] or co["s"]!=cn["s"] or co["ch"]!=cn["ch"] or co["att"]!=cn["att"]-1:
            return fail(tmp,dict(rel=rel,kind="special",status="VERIFY_TRACKS",before=cn,after=co))
        for a in jo.get("attachments",[]):
            if a.get("content_type","").startswith("image"):
                raw=os.path.join(TMP,"sp2_%d"%a["id"]);run([ME,"attachments",lp(tmp),"%d:%s"%(a["id"],raw)],900)
                if os.path.exists(raw):
                    m=md5(raw);os.remove(raw)
                    if m==target:return fail(tmp,dict(rel=rel,kind="special",status="VERIFY_COVER_STILL"))
        if clr:
            fj=json.loads(run([FP,"-v","error","-show_streams","-of","json",lp(tmp)],180).stdout)
            vt=next(s for s in fj["streams"] if s["codec_type"]=="video")
            if vt.get("tags",{}).get("title","").strip():return fail(tmp,dict(rel=rel,kind="special",status="VERIFY_TITLE",title=vt["tags"]["title"]))
        d0,d1=dur(ap),dur(tmp)
        if d0 and d1 and abs(d0-d1)>2:return fail(tmp,dict(rel=rel,kind="special",status="VERIFY_DUR",d0=d0,d1=d1))
        errs=demux_err(tmp)
        if errs:return fail(tmp,dict(rel=rel,kind="special",status="VERIFY_DEMUX",err=errs[:3]))
    except subprocess.TimeoutExpired:
        return fail(tmp,dict(rel=rel,kind="special",status="VERIFY_TIMEOUT"))
    os.replace(lp(tmp),lp(ap))
    return dict(rel=rel,kind="special",status="OK",drop_attachment=aid,clear_title=clr,name=sp.get("name"))
def main():
    plan=json.load(open(os.path.join(BASE,"clean_plan_v5.json"),encoding="utf-8"))
    done=done_set()
    subs=sorted(plan["sub"],key=lambda x:x["size"])
    specs=sorted(plan["special"],key=lambda x:os.path.getsize(lp(x["ap"])) if os.path.exists(lp(x["ap"])) else 0)
    total=len(subs)+len(specs);idx=0
    for p in subs:
        rel=p["rel"];idx+=1
        if rel in done:continue
        ap=p["ap"];t0=time.time()
        print("[%d/%d] sub %s %.2fGB"%(idx,total,os.path.basename(ap)[:55],p["size"]/1024**3),flush=True)
        try:res=process_sub(rel,ap)
        except Exception as e:res=dict(rel=rel,kind="sub",status="EXC",err=repr(e)[-200:])
        res["sec"]=round(time.time()-t0,1);log(res);print("   ->",res.get("status"),"vis-",res.get("del_vis"),"com-",res.get("del_com"),res.get("sec"),"s",flush=True)
        if res.get("status") not in("OK","NOTHING"):print("   !! 非OK，保留原件并继续其余文件: ",json.dumps({k:v for k,v in res.items() if k not in('new',)},ensure_ascii=False)[:300],flush=True)
    for sp in specs:
        rel=sp["rel"];idx+=1
        if rel in done:continue
        t0=time.time();print("[%d/%d] special %s"%(idx,total,sp.get("name")),flush=True)
        try:res=process_special(sp)
        except Exception as e:res=dict(rel=rel,kind="special",status="EXC",err=repr(e)[-200:])
        res["sec"]=round(time.time()-t0,1);log(res);print("   ->",res.get("status"),res.get("sec"),"s",flush=True)
    # 汇总判定（按rel去重取最后状态）
    st={}
    for l in open(LOG,encoding="utf-8"):
        try:d=json.loads(l);st[d["rel"]]=d.get("status")
        except:pass
    allrels=list({s["rel"] for s in subs}|{s["rel"] for s in specs})
    GOOD=("OK","NOTHING")
    missing=[r for r in allrels if r not in st]
    bad=[(r,st.get(r)) for r in allrels if st.get(r) not in GOOD]
    nok=sum(1 for r in allrels if st.get(r)=="OK");nnot=sum(1 for r in allrels if st.get(r)=="NOTHING")
    if not missing and not bad:
        open(FLAG,"w",encoding="utf-8").write("done %s OK=%d NOTHING=%d"%(time.strftime("%Y-%m-%d %H:%M:%S"),nok,nnot))
        print("ALL DONE OK=%d NOTHING=%d (total %d)"%(nok,nnot,nok+nnot),flush=True)
    else:
        print("PARTIAL OK=%d NOTHING=%d missing=%d bad=%d，不写DONE"%(nok,nnot,len(missing),len(bad)),flush=True)
        for r,s0 in bad[:20]:print("   BAD",s0,r[:80],flush=True)
        for r in missing[:20]:print("   MISSING",r[:80],flush=True)
if __name__=="__main__":main()
