# -*- coding: utf-8 -*-
import os,csv,json,subprocess,time
BASE=os.path.dirname(os.path.abspath(__file__))
PREF="\\\\?\\"
from _env import tool as _tool
FP=_tool("ffprobe")
CSV=os.path.join(BASE,"all_videos_v5.csv")
OUT=os.path.join(BASE,"probe_all_v5.jsonl")
def run_probe(ap):
    attempts=[(PREF+ap,None),(ap,None),(os.path.basename(ap),PREF+os.path.dirname(ap))]
    last=""
    for farg,cwd in attempts:
        try:
            p=subprocess.run([FP,"-v","error","-print_format","json","-show_format","-show_streams",farg],
                             cwd=cwd,capture_output=True,timeout=90)
            out=p.stdout.decode("utf-8","ignore");err=p.stderr.decode("utf-8","ignore").strip()
            if out.strip().startswith("{"):return out,err,p.returncode
            last=err or ("rc=%d nojson"%p.returncode)
        except subprocess.TimeoutExpired:last="TIMEOUT"
        except Exception as e:last=repr(e)
    return None,last,-1
def main():
    rows=list(csv.DictReader(open(CSV,encoding="utf-8-sig")))
    done=set()
    if os.path.exists(OUT):
        for l in open(OUT,encoding="utf-8"):
            try:done.add(json.loads(l)["ap"])
            except:pass
    fout=open(OUT,"a",encoding="utf-8");n=0;t0=time.time()
    for r in rows:
        ap=r["abspath"]
        if ap in done:continue
        rel=r["relpath"];ext=r["ext"];disk=int(r["size_bytes"])
        rec={"ap":ap,"rel":rel,"disk_size":disk,"ext":ext}
        if disk==0:
            rec.update(status="ZERO_SIZE",nv=0,na=0,ns=0,ncover=0,dur=0,fmt="",vc="",wh="",size=0,err="0字节")
        else:
            out,err,rc=run_probe(ap)
            if out is None:
                rec.update(status="OPEN_FAIL",nv=0,na=0,ns=0,ncover=0,dur=0,fmt="",vc="",wh="",size=disk,err=err[:300])
            else:
                try:j=json.loads(out)
                except:j={}
                st=j.get("streams",[])
                vs=[s for s in st if s.get("codec_type")=="video"]
                au=[s for s in st if s.get("codec_type")=="audio"]
                su=[s for s in st if s.get("codec_type")=="subtitle"]
                cov=[s for s in vs if s.get("disposition",{}).get("attached_pic")==1]
                fmt=j.get("format",{});dur=float(fmt.get("duration") or 0)
                vc=vs[0].get("codec_name","") if vs else ""
                wh=("%sx%s"%(vs[0].get("width"),vs[0].get("height"))) if vs else ""
                if not vs:s2="NO_VIDEO"
                elif dur<=0:s2="NO_DURATION"
                elif rc!=0 or err:s2="PROBE_ERR"
                else:s2="OK"
                rec.update(status=s2,nv=len(vs),na=len(au),ns=len(su),ncover=len(cov),
                           dur=round(dur,2),fmt=fmt.get("format_name",""),vc=vc,wh=wh,
                           size=int(float(fmt.get("size") or disk)),err=err[:300])
        fout.write(json.dumps(rec,ensure_ascii=False)+"\n");fout.flush();n+=1
        if n%100==0:
            el=time.time()-t0
            print("已probe %d/%d  本批%d  %.0f个/分"%(len(done)+n,len(rows),n,n/(el/60) if el else 0),flush=True)
    fout.close();print("PROBE_V5_DONE 本批写入",n,"累计",len(done)+n,"/",len(rows))
if __name__=="__main__":main()
