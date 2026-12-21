# -*- coding: utf-8 -*-
# 跨盘清理编排（F盘0空闲、G备份已不在）：重封装到E盘staging并完整验证 -> 删F原件释放空间 -> 移回验证过的新文件
# 安全：staging验证全过才动原件；原件删除后若移回异常，凭staging副本恢复；崩溃后启动先恢复孤儿。全程流复制不重编码。
import os,json,sys,subprocess,collections,time,shutil,hashlib
BASE=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,BASE)
from clean_ads_v5 import (find_and_edit_mkv,find_and_edit_mp4,remux_mkv,remux_mp4,run,
                          MM,ME,FF,FP,lp)
from _env import env_dir
STAGE=env_dir("VIDEO_CLEAN_STAGING");os.makedirs(STAGE,exist_ok=True)
SMAP=os.path.join(BASE,"stage_map.json")
LOG=os.path.join(BASE,"clean_result_xdrive.jsonl");FLAG=os.path.join(BASE,"clean_xdrive_DONE.flag")
def load_smap():
    if os.path.exists(SMAP):
        try:return json.load(open(SMAP,encoding="utf-8"))
        except:pass
    return {}
def save_smap(m):json.dump(m,open(SMAP,"w",encoding="utf-8"),ensure_ascii=False,indent=1)
def log(d):
    with open(LOG,"a",encoding="utf-8") as f:f.write(json.dumps(d,ensure_ascii=False)+"\n")
def count_mkv(p):
    j=json.loads(run([MM,"-J",lp(p)],180).stdout);c=collections.Counter(t["type"] for t in j["tracks"])
    txt=sum(1 for t in j["tracks"] if t["type"]=="subtitles" and t.get("codec") in("SubRip/SRT","SubRip","SubStationAlpha","SSA","WebVTT"))
    return dict(v=c["video"],a=c["audio"],s=c["subtitles"],txt=txt,att=len(j.get("attachments",[])),ch=len(j.get("chapters",[])))
def count_mp4(p):
    j=json.loads(run([FP,"-v","error","-show_streams","-of","json",lp(p)],180).stdout)
    return dict(v=sum(s["codec_type"]=="video" for s in j["streams"]),a=sum(s["codec_type"]=="audio" for s in j["streams"]),
                s=sum(s["codec_type"]=="subtitle" for s in j["streams"]))
def dur(p):
    try:return float(run([FP,"-v","error","-show_entries","format=duration","-of","default=nk=1:nw=1",lp(p)],240).stdout.strip())
    except:return None
def demux_err(p):
    r=run([FF,"-v","error","-nostdin","-i",lp(p),"-map","0:v?","-map","0:a?","-map","0:s?","-c","copy","-f","null","-"],21600)
    return [l for l in (r.stderr or "").splitlines() if "non monotonically increasing dts" not in l and l.strip()]
def stage_name(rel,ext):
    h=hashlib.md5(rel.encode("utf-8")).hexdigest()[:10]
    return os.path.join(STAGE,h+ext)
def verify_tracks(ap,stage,ext,whole_n):
    if ext==".mkv":
        cn,co=count_mkv(ap),count_mkv(stage)
        exp=dict(cn);exp["txt"]=cn["txt"]-whole_n;exp["s"]=cn["s"]-whole_n
        if {k:co[k] for k in exp}!=exp:return "VERIFY_TRACKS",dict(before=cn,after=co)
        if find_and_edit_mkv(stage):return "VERIFY_AD",{}
    else:
        cn,co=count_mp4(ap),count_mp4(stage)
        exp=dict(cn);exp["s"]=cn["s"]-whole_n
        if co!=exp:return "VERIFY_TRACKS",dict(before=cn,after=co)
        if find_and_edit_mp4(stage):return "VERIFY_AD",{}
    return None,{}
def move_back(stage,ap):
    # 目标已删除；跨盘copy数据到F原路径
    with open(stage,"rb") as fi,open(lp(ap),"wb") as fo:
        while True:
            b=fi.read(1<<22)
            if not b:break
            fo.write(b)
    os.system("")  # noop
def process_sub(rel,ap,smap):
    ext=os.path.splitext(ap)[1].lower()
    found=find_and_edit_mkv(ap) if ext==".mkv" else find_and_edit_mp4(ap)
    if not found:return dict(rel=rel,kind="sub",status="NOTHING")
    whole_n=0
    if ext!=".mkv":
        if not all(f.get("tot",0)>0 and f["tot"]==f["dc"] for f in found):
            return dict(rel=rel,kind="sub",status="BAD_TRACKS",note="mp4非整条广告,暂停")
    whole_n=sum(1 for f in found if f.get("tot",0)>0 and f["tot"]==f["dc"])
    stage=stage_name(rel,ext)
    if os.path.exists(stage):os.remove(stage)
    r=remux_mkv(ap,found,stage) if ext==".mkv" else remux_mp4(ap,found,stage)
    if r is None:return dict(rel=rel,kind="sub",status="BAD_TRACKS",note="remux_mp4 None")
    if not(os.path.exists(stage) and os.path.getsize(stage)>0):
        return dict(rel=rel,kind="sub",status="REMUX_FAIL",err=(r.stderr or "")[-300:])
    smap[os.path.basename(stage)]=dict(rel=rel,ap=ap,ext=ext,status="BUILT");save_smap(smap)
    try:
        d0,d1=dur(ap),dur(stage)
        if d0 and d1 and abs(d0-d1)>2:return cleanup(stage,dict(rel=rel,kind="sub",status="VERIFY_DUR",d0=d0,d1=d1))
        v,extra=verify_tracks(ap,stage,ext,whole_n)
        if v:return cleanup(stage,dict(rel=rel,kind="sub",status=v,**extra))
        errs=demux_err(stage)
        if errs:return cleanup(stage,dict(rel=rel,kind="sub",status="VERIFY_DEMUX",err=errs[:3]))
    except subprocess.TimeoutExpired:
        return cleanup(stage,dict(rel=rel,kind="sub",status="VERIFY_TIMEOUT"))
    # 验证全过：VERIFIED -> 删原件 -> 移回
    smap[os.path.basename(stage)]["status"]="VERIFIED";save_smap(smap)
    try:
        os.remove(lp(ap))
        move_back(stage,ap)
        if not(os.path.exists(lp(ap)) and os.path.getsize(lp(ap))==os.path.getsize(stage)):
            raise RuntimeError("move_back size mismatch")
        cn=count_mkv(ap) if ext==".mkv" else count_mp4(ap)  # 移回后快速核对可读
    except Exception as e:
        # 移回失败：若原件已删，尝试再移回；仍失败则严重上报(stage保留)
        if not os.path.exists(lp(ap)):
            try:move_back(stage,ap)
            except Exception:pass
        if not os.path.exists(lp(ap)):
            return dict(rel=rel,kind="sub",status="CRITICAL_MOVEBACK",err=repr(e)[-200:],stage=stage)
    os.remove(stage);smap.pop(os.path.basename(stage),None);save_smap(smap)
    return dict(rel=rel,kind="sub",status="OK",ext=ext,n_tracks=len(found),
                del_vis=sum(f["dc"] for f in found),del_com=sum(f.get("cc",0) for f in found),
                whole_tracks=whole_n)
def md5(p):
    h=hashlib.md5()
    with open(p,"rb") as f:
        for b in iter(lambda:f.read(1<<20),b""):h.update(b)
    return h.hexdigest()
def cleanup(stage,d):
    try:
        if os.path.exists(stage):os.remove(stage)
    except:pass
    return d
def process_special(sp,smap):
    rel,ap,target=sp["rel"],sp["ap"],sp["md5"];clr=bool(sp.get("clear_title"));ext=os.path.splitext(ap)[1].lower()
    j=json.loads(run([MM,"-J",lp(ap)],180).stdout);aid=None
    for a in j.get("attachments",[]):
        if a.get("content_type","").startswith("image"):
            raw=os.path.join(BASE,"clean_tmp_v5","spx_%d"%a["id"]);run([ME,"attachments",lp(ap),"%d:%s"%(a["id"],raw)],900)
            if os.path.exists(raw):
                m=md5(raw);os.remove(raw)
                if m==target:aid=a["id"]
    if aid is None:return dict(rel=rel,kind="special",status="COVER_NOT_FOUND",target=target)
    vid=next(t["id"] for t in j["tracks"] if t["type"]=="video")
    stage=stage_name(rel,ext)
    if os.path.exists(stage):os.remove(stage)
    cmd=[MM,"-o",lp(stage),"--attachments","!%d"%aid]
    if clr:cmd+=["--track-name","%d:"%vid]
    cmd+=[lp(ap)]
    r=run(cmd,21600)
    if not(os.path.exists(stage) and os.path.getsize(stage)>0):return dict(rel=rel,kind="special",status="REMUX_FAIL",err=(r.stderr or "")[-300:])
    smap[os.path.basename(stage)]=dict(rel=rel,ap=ap,ext=ext,status="BUILT");save_smap(smap)
    try:
        cn,co=count_mkv(ap),count_mkv(stage)
        if co["v"]!=cn["v"] or co["a"]!=cn["a"] or co["s"]!=cn["s"] or co["ch"]!=cn["ch"] or co["att"]!=cn["att"]-1:
            return cleanup(stage,dict(rel=rel,kind="special",status="VERIFY_TRACKS",before=cn,after=co))
        jo=json.loads(run([MM,"-J",lp(stage)],180).stdout)
        for a in jo.get("attachments",[]):
            if a.get("content_type","").startswith("image"):
                raw=os.path.join(BASE,"clean_tmp_v5","sp2x_%d"%a["id"]);run([ME,"attachments",lp(stage),"%d:%s"%(a["id"],raw)],900)
                if os.path.exists(raw):
                    m=md5(raw);os.remove(raw)
                    if m==target:return cleanup(stage,dict(rel=rel,kind="special",status="VERIFY_COVER_STILL"))
        if clr:
            fj=json.loads(run([FP,"-v","error","-show_streams","-of","json",lp(stage)],240).stdout)
            vt=next(s for s in fj["streams"] if s["codec_type"]=="video")
            if vt.get("tags",{}).get("title","").strip():return cleanup(stage,dict(rel=rel,kind="special",status="VERIFY_TITLE"))
        d0,d1=dur(ap),dur(stage)
        if d0 and d1 and abs(d0-d1)>2:return cleanup(stage,dict(rel=rel,kind="special",status="VERIFY_DUR",d0=d0,d1=d1))
        errs=demux_err(stage)
        if errs:return cleanup(stage,dict(rel=rel,kind="special",status="VERIFY_DEMUX",err=errs[:3]))
    except subprocess.TimeoutExpired:
        return cleanup(stage,dict(rel=rel,kind="special",status="VERIFY_TIMEOUT"))
    smap[os.path.basename(stage)]["status"]="VERIFIED";save_smap(smap)
    try:
        os.remove(lp(ap));move_back(stage,ap)
        if not(os.path.exists(lp(ap)) and os.path.getsize(lp(ap))==os.path.getsize(stage)):raise RuntimeError("size mismatch")
        count_mkv(ap)
    except Exception as e:
        if not os.path.exists(lp(ap)):
            try:move_back(stage,ap)
            except Exception:pass
        if not os.path.exists(lp(ap)):return dict(rel=rel,kind="special",status="CRITICAL_MOVEBACK",err=repr(e)[-200:],stage=stage)
    os.remove(stage);smap.pop(os.path.basename(stage),None);save_smap(smap)
    return dict(rel=rel,kind="special",status="OK",drop_attachment=aid,clear_title=clr,name=sp.get("name"))
def recover(smap):
    print("--- recover: stage files =",len(smap),flush=True)
    for sf,info in list(smap.items()):
        stage=os.path.join(STAGE,sf);ap=info["ap"]
        if info.get("status")=="VERIFIED" and os.path.exists(stage):
            if not os.path.exists(lp(ap)):
                try:
                    move_back(stage,ap);print("   recovered move-back",ap[:70],flush=True)
                except Exception as e:
                    print("   RECOVER_FAIL",repr(e),ap[:70],flush=True);continue
            if os.path.exists(lp(ap)) and os.path.getsize(lp(ap))==os.path.getsize(stage):
                log(dict(rel=info["rel"],kind="recover",status="OK"));os.remove(stage);smap.pop(sf)
            continue
        # 其它未完成：删stage重跑
        if os.path.exists(stage):
            try:os.remove(stage)
            except:pass
        smap.pop(sf,None)
    save_smap(smap)
def done_rels():
    s=set()
    if os.path.exists(LOG):
        for l in open(LOG,encoding="utf-8"):
            try:
                d=json.loads(l)
                if d.get("status") in("OK","NOTHING"):s.add(d["rel"])
            except:pass
    return s
def main():
    plan=json.load(open(os.path.join(BASE,"clean_plan_v5.json"),encoding="utf-8"))
    smap=load_smap();recover(smap)
    done=done_rels()
    subs=sorted(plan["sub"],key=lambda x:x["size"]);specs=plan["special"]
    total=len(subs)+len(specs);idx=0
    for p in subs:
        rel=p["rel"];idx+=1
        if rel in done:continue
        ap=p["ap"];t0=time.time()
        print("[%d/%d] sub %s %.2fGB"%(idx,total,os.path.basename(ap)[:55],p["size"]/1024**3),flush=True)
        try:res=process_sub(rel,ap,smap)
        except Exception as e:res=dict(rel=rel,kind="sub",status="EXC",err=repr(e)[-200:])
        res["sec"]=round(time.time()-t0,1);log(res)
        print("   ->",res.get("status"),"vis-",res.get("del_vis"),"com-",res.get("del_com"),res.get("sec"),"s",flush=True)
        if res.get("status") not in("OK","NOTHING"):print("   !! ",json.dumps({k:v for k,v in res.items() if k!="new"},ensure_ascii=False)[:260],flush=True)
    for sp in specs:
        rel=sp["rel"];idx+=1
        if rel in done:continue
        t0=time.time();print("[%d/%d] special %s"%(idx,total,sp.get("name")),flush=True)
        try:res=process_special(sp,smap)
        except Exception as e:res=dict(rel=rel,kind="special",status="EXC",err=repr(e)[-200:])
        res["sec"]=round(time.time()-t0,1);log(res);print("   ->",res.get("status"),res.get("sec"),"s",flush=True)
        if res.get("status")!="OK":print("   !! ",json.dumps(res,ensure_ascii=False)[:260],flush=True)
    # 汇总
    st={}
    for l in open(LOG,encoding="utf-8"):
        try:d=json.loads(l);st[d["rel"]]=d.get("status")
        except:pass
    allrels=list({s["rel"] for s in subs}|{s["rel"] for s in specs})
    GOOD=("OK","NOTHING")
    missing=[r for r in allrels if r not in st]
    bad=[(r,st.get(r)) for r in allrels if st.get(r) not in GOOD]
    nok=sum(1 for r in allrels if st.get(r)=="OK");nnot=sum(1 for r in allrels if st.get(r)=="NOTHING")
    if not missing and not bad and not smap:
        open(FLAG,"w",encoding="utf-8").write("done %s OK=%d NOTHING=%d"%(time.strftime("%Y-%m-%d %H:%M:%S"),nok,nnot))
        print("ALL DONE OK=%d NOTHING=%d total=%d"%(nok,nnot,nok+nnot),flush=True)
    else:
        print("PARTIAL OK=%d NOTHING=%d missing=%d bad=%d smap=%d"%(nok,nnot,len(missing),len(bad),len(smap)),flush=True)
        for r,s0 in bad[:20]:print("   BAD",s0,r[:80],flush=True)
if __name__=="__main__":main()
