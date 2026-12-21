# -*- coding: utf-8 -*-
"""批量清理22个数码宝贝mkv的章节(整组移除0时间戳章节,流复制)。每集:重封装->校验->完整解码->.bak中转转正。"""
import os,json,subprocess,time
OUT=os.path.dirname(os.path.abspath(__file__))
F=json.load(open(os.path.join(OUT,"findings.json"),encoding="utf-8"))
from _env import tool as _tool
MKVM=_tool("mkvmerge")
FFP=_tool("ffprobe")
FFM=_tool("ffmpeg")
RES=os.path.join(OUT,"chapter_clean2_result.jsonl")
done=set()
if os.path.exists(RES):
    for line in open(RES,encoding="utf-8"):
        try:
            o=json.loads(line)
            if o.get("status")=="OK":done.add(o["path"])
        except:pass
def run(exe,a,t=900):
    try:
        r=subprocess.run([exe]+a,capture_output=True,timeout=t)
        return r.returncode,r.stdout.decode("utf-8","replace"),r.stderr.decode("utf-8","replace")
    except subprocess.TimeoutExpired:return -99,"","TIMEOUT"
def probe(p):
    rc,o,e=run(FFP,["-v","error","-print_format","json","-show_format","-show_streams",p],120)
    try:j=json.loads(o)
    except:return None,None,None
    sig=[(s.get("codec_type"),s.get("codec_name"),s.get("width"),s.get("height"),s.get("channels"),s.get("sample_rate")) for s in j.get("streams",[])]
    return float(j["format"].get("duration",0)),int(j["format"].get("size",0)),sig
def chcount(p):
    rc,o,_=run(MKVM,["-J",p],120)
    try:return sum(e.get("num_entries",0) for e in json.loads(o).get("chapters",[]))
    except:return -1
items=[i["path"] for i in F["chapter_ad"]["items"]]
log=open(RES,"w",encoding="utf-8")
n=0
for src in items:
    base=os.path.basename(src);d=os.path.dirname(src);nn=base[:-4]
    tmp=os.path.join(d,"__clean_tmp__%s.mkv"%nn);bak=src+".chbak"
    rec={"path":src}
    if src in done and not os.path.exists(tmp):
        rec.update(status="SKIP_DONE");log.write(json.dumps(rec,ensure_ascii=False)+"\n");log.flush();n+=1;print("skip",base);continue
    if os.path.exists(tmp):
        try:os.remove(tmp)
        except:pass
    t0=time.time()
    rc,o,e=run(MKVM,["-o",tmp,"--no-chapters",src])
    if rc not in (0,1):
        rec.update(status="MERGE_FAIL",rc=rc,err=e[-400:]);log.write(json.dumps(rec,ensure_ascii=False)+"\n");log.flush();print("MERGE_FAIL",base,e[-200:]);continue
    d1,sz1,sig1=probe(src);d2,sz2,sig2=probe(tmp)
    sig_eq=(sig1==sig2);dur_diff=abs((d1 or 0)-(d2 or 0));ch=chcount(tmp)
    drc,_,de=run(FFM,["-v","error","-nostdin","-i",tmp,"-map","0:v?","-map","0:a?","-c","copy","-f","null","-"],1800)
    ok=(sig_eq and dur_diff<0.5 and ch==0 and drc==0)
    rec.update(merge_rc=rc,dur_in=d1,dur_out=d2,dur_diff=dur_diff,sig_eq=sig_eq,chapters_after=ch,
               decode_rc=drc,decode_err=de.strip()[-300:],secs=round(time.time()-t0,1))
    if ok:
        # .bak中转: 原文件->bak, tmp->正式名
        if os.path.exists(bak):
            try:os.remove(bak)
            except:pass
        os.rename(src,bak);os.rename(tmp,src)
        rec["bak"]=bak;rec["status"]="OK";n+=1;print("OK %d/%d %s (%.0fs, %d章->0)"%(n,len(items),base,time.time()-t0,chcount(bak)))
    else:
        rec["status"]="VERIFY_FAIL"
        try:os.remove(tmp)
        except:pass
        print("VERIFY_FAIL",base,"sig",sig_eq,"dur",dur_diff,"ch",ch,"decode",drc,de[-200:])
    log.write(json.dumps(rec,ensure_ascii=False)+"\n");log.flush()
log.close()
print("章节清理完成 OK=%d/%d"%(n,len(items)))
