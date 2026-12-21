# -*- coding: utf-8 -*-
# 批量清理：192字幕广告 + 雪孩子CNGBA封面 + 泰坦4KSG封面&视频流title
# 安全策略：重封装到同目录临时文件→完整验证(轨数/附件/章节/时长/广告复扫/整文件demux)→通过才os.replace覆盖原文件；失败保留原件
import os,json,subprocess,re,csv,collections,time,hashlib,sys
BASE=os.path.dirname(os.path.abspath(__file__));TMP=os.path.join(BASE,"clean_tmp");os.makedirs(TMP,exist_ok=True)
sys.path.insert(0,BASE)
from clean_ads import find_and_edit_mkv,find_and_edit_mp4,remux_mkv,remux_mp4,is_ad,strip,run,MM,ME,FF,FP
LOG=os.path.join(BASE,"clean_result.jsonl");FLAG=os.path.join(BASE,"clean_DONE.flag")
DOM=re  # is_ad已在clean_ads
def count_mkv(p):
    j=json.loads(run([MM,"-J",p],60).stdout);c=collections.Counter(t["type"] for t in j["tracks"])
    txt=sum(1 for t in j["tracks"] if t["type"]=="subtitles" and t.get("codec") in("SubRip/SRT","SubStationAlpha","WebVTT"))
    return dict(v=c["video"],a=c["audio"],s=c["subtitles"],txt=txt,att=len(j.get("attachments",[])),ch=len(j.get("chapters",[]))),j
def count_mp4(p):
    j=json.loads(run([FP,"-v","error","-show_streams","-of","json",p],60).stdout)
    return dict(v=sum(s["codec_type"]=="video" for s in j["streams"]),a=sum(s["codec_type"]=="audio" for s in j["streams"]),
                s=sum(s["codec_type"]=="subtitle" for s in j["streams"])),j
def dur(p):
    r=run([FP,"-v","error","-show_entries","format=duration","-of","default=nk=1:nw=1",p],120)
    try:return float(r.stdout.strip())
    except:return None
def demux_err(p):
    r=run([FF,"-v","error","-nostdin","-i",p,"-map","0:v?","-map","0:a?","-map","0:s?","-c","copy","-f","null","-"],14400)
    return [l for l in (r.stderr or "").splitlines() if "non monotonically increasing dts" not in l and l.strip()]
def adscan_mkv(p,j):
    hits=0;ev=0
    for t in j["tracks"]:
        if not(t["type"]=="subtitles" and t.get("codec") in("SubRip/SRT","SubStationAlpha","WebVTT")):continue
        sx="ass" if "Alpha" in t.get("codec") else "srt";raw=os.path.join(TMP,"b_%d.%s"%(t["id"],sx))
        run([ME,"tracks",p,"%d:%s"%(t["id"],raw)],3600)
        if not os.path.exists(raw):continue
        txt=open(raw,encoding="utf-8",errors="replace").read();os.remove(raw)
        for ln in txt.splitlines():  # ASS ; 注释行里的推广（画面不可见但属夹带）也要复检
            s=ln.strip()
            if s.startswith(";") and is_ad(strip(s.lstrip(";").strip())):hits+=1
        if sx=="ass":
            cl={}
            for ln in txt.splitlines():
                if ln.startswith("Dialogue:"):
                    c=ln[9:].split(",",9);cl.setdefault(c[1],[]).append(c[9] if len(c)>9 else "")
            for s,ts in cl.items():
                ev+=len(ts)
                if is_ad(" ".join(strip(x) for x in ts)):hits+=1
        else:
            for b in re.split(r'\n\s*\n',txt.replace("\r","").strip()):
                bl=[x for x in b.splitlines() if x];ti=1 if len(bl)>1 and "-->" in bl[1] else 0
                if len(bl)>ti and "-->" in bl[ti]:
                    ev+=1
                    if is_ad(strip(" ".join(bl[ti+1:]))):hits+=1
    return hits,ev
def adscan_mp4(p,j):
    hits=0
    for s in j["streams"]:
        if s["codec_type"]!="subtitle":continue
        raw=os.path.join(TMP,"b_%d.srt"%s["index"])
        run([FF,"-v","error","-nostdin","-i",p,"-map","0:%d"%s["index"],"-c:s","srt","-f","srt","-y",raw],3600)
        if os.path.exists(raw):
            txt=open(raw,encoding="utf-8",errors="replace").read();os.remove(raw)
            for b in re.split(r'\n\s*\n',txt.replace("\r","").strip()):
                bl=[x for x in b.splitlines() if x];ti=1 if len(bl)>1 and "-->" in bl[1] else 0
                if len(bl)>ti and "-->" in bl[ti] and is_ad(strip(" ".join(bl[ti+1:]))):hits+=1
    return hits
def log(d):
    with open(LOG,"a",encoding="utf-8") as f:f.write(json.dumps(d,ensure_ascii=False)+"\n")
def done_set():
    s=set()
    if os.path.exists(LOG):
        for l in open(LOG,encoding="utf-8"):
            try:
                d=json.loads(l)
                if d.get("status")=="OK":s.add(d["rel"])
            except:pass
    return s
def tmp_path(ap):return ap+".adctmp"+os.path.splitext(ap)[1]
def process_sub(rel,ap):
    ext=os.path.splitext(ap)[1].lower()
    found=find_and_edit_mkv(ap) if ext==".mkv" else find_and_edit_mp4(ap)
    if not found or (ext!=".mkv" and len(found)!=1):return dict(rel=rel,kind="sub",status="BAD_TRACKS",n=len(found))
    whole_n=sum(1 for f in found if f.get("tot",0)>0 and f["tot"]==f["dc"]);tmp=tmp_path(ap)
    if os.path.exists(tmp):os.remove(tmp)
    r=remux_mkv(ap,found,tmp) if ext==".mkv" else remux_mp4(ap,found,tmp)
    if not(os.path.exists(tmp) and os.path.getsize(tmp)>0):return dict(rel=rel,kind="sub",status="REMUX_FAIL",err=(r.stderr or "")[-300:])
    # 验证
    try:
        d0=dur(ap);d1=dur(tmp)
        if d0 and d1 and abs(d0-d1)>2:return fail(tmp,dict(rel=rel,kind="sub",status="VERIFY_DUR",d0=d0,d1=d1))
        if ext==".mkv":
            cn,_=count_mkv(ap);co,jo=count_mkv(tmp)
            exp=dict(cn);exp["txt"]=cn["txt"]-whole_n;exp["s"]=cn["s"]-whole_n
            if {k:co[k] for k in exp}!=exp:return fail(tmp,dict(rel=rel,kind="sub",status="VERIFY_TRACKS",before=cn,after=co))
            hits,_=adscan_mkv(tmp,jo)
            if hits!=0:return fail(tmp,dict(rel=rel,kind="sub",status="VERIFY_AD",hits=hits))
        else:
            cn,_=count_mp4(ap);co,jo=count_mp4(tmp)
            exp=dict(cn);exp["s"]=cn["s"]-whole_n
            if co!=exp:return fail(tmp,dict(rel=rel,kind="sub",status="VERIFY_TRACKS",before=cn,after=co))
            if adscan_mp4(tmp,jo)!=0:return fail(tmp,dict(rel=rel,kind="sub",status="VERIFY_AD"))
        errs=demux_err(tmp)
        if errs:return fail(tmp,dict(rel=rel,kind="sub",status="VERIFY_DEMUX",err=errs[:3]))
    except subprocess.TimeoutExpired:
        return fail(tmp,dict(rel,kind="sub",status="VERIFY_TIMEOUT"))
    os.replace(tmp,ap)
    return dict(rel=rel,kind="sub",status="OK",n_tracks=len(found),
                del_events=sum(f["dc"]+f.get("cc",0) for f in found),
                del_comments=sum(f.get("cc",0) for f in found),
                orig_events=sum(f["tot"] for f in found),whole=(whole_n==len(found)),whole_tracks=whole_n)
def fail(tmp,d):
    if os.path.exists(tmp):
        try:os.remove(tmp)
        except:pass
    return d
def md5(p):
    h=hashlib.md5()
    with open(p,"rb") as f:
        for b in iter(lambda:f.read(1<<20),b""):h.update(b)
    return h.hexdigest()
def process_special(rel,ap,target_md5,clear_vtitle):
    j=json.loads(run([MM,"-J",ap],60).stdout)
    aid=None
    for a in j.get("attachments",[]):
        if a.get("content_type","").startswith("image"):
            raw=os.path.join(TMP,"sp_%d"%a["id"]);run([ME,"attachments",ap,"%d:%s"%(a["id"],raw)],600)
            if os.path.exists(raw):
                m=md5(raw);os.remove(raw)
                if m==target_md5:aid=a["id"]
    if aid is None:return dict(rel=rel,kind="special",status="COVER_NOT_FOUND")
    vid=next(t["id"] for t in j["tracks"] if t["type"]=="video")
    tmp=tmp_path(ap)
    if os.path.exists(tmp):os.remove(tmp)
    cmd=[MM,"-o",tmp,"--attachments","!%d"%aid]
    if clear_vtitle:cmd+=["--track-name","%d:"%vid]
    cmd+=[ap]
    r=run(cmd,14400)
    if not(os.path.exists(tmp) and os.path.getsize(tmp)>0):return dict(rel=rel,kind="special",status="REMUX_FAIL",err=(r.stderr or "")[-300:])
    try:
        cn,_=count_mkv(ap);co,jo=count_mkv(tmp)
        if co["v"]!=cn["v"] or co["a"]!=cn["a"] or co["s"]!=cn["s"] or co["ch"]!=cn["ch"] or co["att"]!=cn["att"]-1:
            return fail(tmp,dict(rel=rel,kind="special",status="VERIFY_TRACKS",before=cn,after=co))
        # 封面md5应消失
        for a in jo.get("attachments",[]):
            if a.get("content_type","").startswith("image"):
                raw=os.path.join(TMP,"sp2_%d"%a["id"]);run([ME,"attachments",tmp,"%d:%s"%(a["id"],raw)],600)
                if os.path.exists(raw):
                    m=md5(raw);os.remove(raw)
                    if m==target_md5:return fail(tmp,dict(rel=rel,kind="special",status="VERIFY_COVER_STILL"))
        if clear_vtitle:
            fj=json.loads(run([FP,"-v","error","-show_streams","-of","json",tmp],120).stdout)
            vt=next(s for s in fj["streams"] if s["codec_type"]=="video")
            if (vt.get("tags",{}).get("title","").strip()):return fail(tmp,dict(rel=rel,kind="special",status="VERIFY_TITLE",title=vt["tags"]["title"]))
        d0,d1=dur(ap),dur(tmp)
        if d0 and d1 and abs(d0-d1)>2:return fail(tmp,dict(rel=rel,kind="special",status="VERIFY_DUR",d0=d0,d1=d1))
        errs=demux_err(tmp)
        if errs:return fail(tmp,dict(rel=rel,kind="special",status="VERIFY_DEMUX",err=errs[:3]))
    except subprocess.TimeoutExpired:
        return fail(tmp,dict(rel=rel,kind="special",status="VERIFY_TIMEOUT"))
    os.replace(tmp,ap)
    return dict(rel=rel,kind="special",status="OK",drop_attachment=aid,clear_vtitle=clear_vtitle)
def main():
    limit=int(sys.argv[1]) if len(sys.argv)>1 else None
    plan=json.load(open(os.path.join(BASE,"ad_clean_plan.json"),encoding="utf-8"))
    meta={r["relpath"]:r for r in csv.DictReader(open(os.path.join(BASE,"all_videos_v3.csv"),encoding="utf-8-sig"))}
    done=done_set()
    subplan=plan[:limit] if limit else plan
    # 阶段1字幕
    for i,x in enumerate(subplan):
        rel=x["rel"]
        if rel in done:continue
        ap=meta[rel]["abspath"];t0=time.time()
        print("[%d/%d] sub %s"%(i+1,len(subplan),os.path.basename(ap)[:60]),flush=True)
        try:res=process_sub(rel,ap)
        except Exception as e:res=dict(rel=rel,kind="sub",status="EXC",err=str(e)[-200:])
        res["sec"]=round(time.time()-t0,1);log(res);print("   ->",res.get("status"),res.get("del_events",""),res.get("sec"),flush=True)
    if limit:print("LIMIT DONE",limit,flush=True);return
    # 阶段2 special
    cm=json.load(open(os.path.join(BASE,"cover_map.json"),encoding="utf-8"))
    xue_rel=cm["82db33fbaf45aebf3e5d7168fe97aaa2"]["rels"][0]
    tit_rel=next(r for r in meta if "4K.120帧.泰坦" in r)
    specials=[(xue_rel,"82db33fbaf45aebf3e5d7168fe97aaa2",False),(tit_rel,"ba284452120f1b817423cddd85fdfa55",True)]
    for rel,md5v,clrv in specials:
        if rel in done:continue
        ap=meta[rel]["abspath"];t0=time.time()
        print("[special]",os.path.basename(ap)[:60],flush=True)
        try:res=process_special(rel,ap,md5v,clrv)
        except Exception as e:res=dict(rel=rel,kind="special",status="EXC",err=str(e)[-200:])
        res["sec"]=round(time.time()-t0,1);log(res);print("   ->",res.get("status"),res.get("sec"),flush=True)
    open(FLAG,"w").write("done %s"%time.strftime("%Y-%m-%d %H:%M:%S"))
    print("ALL DONE",flush=True)
if __name__=="__main__":main()
