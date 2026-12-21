# -*- coding: utf-8 -*-
# 阶段3 v5：导出内嵌封面/海报(attached_pic / mkv图片附件)，字节md5去重，供视觉判定
import os,json,re,subprocess,hashlib,csv
BASE=os.path.dirname(os.path.abspath(__file__));PREF="\\\\?\\"
V5=os.path.join(BASE,"all_videos_v5.csv")
from _env import tool as _tool
FFMPEG=_tool("ffmpeg")
SCAN=os.path.join(BASE,"ad_content_scan_v5.jsonl");OUT=os.path.join(BASE,"cover_inventory_v5.jsonl")
IMGDIR=os.path.join(BASE,"covers_v5");os.makedirs(IMGDIR,exist_ok=True)
LOC=re.compile(r'^s(\d+)\(([^)]*)\)\s*(\S*)\s*(.*)$')
IMG_EXT=re.compile(r'\.(jpe?g|png|bmp|gif|webp)$',re.I)
def is_image(tc,mime,fn):
    s=(tc+" "+mime+" "+fn).lower()
    return tc.startswith("video/") or "image/" in s or bool(IMG_EXT.search(fn))
def run(args,t=90):
    try:
        p=subprocess.run(args,capture_output=True,timeout=t);return p.returncode,p.stdout,p.stderr
    except Exception as e:return 99,b"",str(e).encode()
def ext_for(codec,mime,fn):
    s=(codec+" "+mime+" "+fn).lower()
    if "png" in s:return "png"
    if "bmp" in s:return "bmp"
    if "gif" in s:return "gif"
    return "jpg"
def main():
    jobs=[]
    for l in open(SCAN,encoding="utf-8"):
        r=json.loads(l)
        for c in r.get("covers",[]):
            m=LOC.match(c)
            if not m:continue
            gi=int(m.group(1));tc=m.group(2);mime=(m.group(3) or "").strip();fn=(m.group(4) or "").strip()
            if not is_image(tc,mime,fn):continue
            jobs.append((r["ap"],r["rel"],gi,tc,mime,fn))
    sizes={}
    for z in csv.DictReader(open(V5,encoding="utf-8-sig")):
        try:sizes[z["abspath"]]=int(z["size_bytes"])
        except:sizes[z["abspath"]]=0
    jobs.sort(key=lambda j:sizes.get(j[0],0))
    done=set()
    if os.path.exists(OUT):
        for l in open(OUT,encoding="utf-8"):
            try:
                x=json.loads(l);done.add((x["ap"],x["gi"]))
            except:pass
    out=open(OUT,"a",encoding="utf-8");n=0
    for ap,rel,gi,tc,mime,fn in jobs:
        if (ap,gi) in done:continue
        ext=ext_for(tc,mime,fn);data=b""
        if tc.startswith("attachment"):
            rc,o,e=run([FFMPEG,"-v","error","-nostdin","-i",PREF+ap,"-map","0:%d"%gi,"-c","copy","-f","data","-"])
            data=o
        if len(data)<100:
            rc,o,e=run([FFMPEG,"-v","error","-nostdin","-i",PREF+ap,"-map","0:%d"%gi,"-frames:v","1","-c:v","copy","-f","image2pipe","-"])
            data=o
        if len(data)<100:
            rc,o,e=run([FFMPEG,"-v","error","-nostdin","-i",PREF+ap,"-map","0:%d"%gi,"-frames:v","1","-f","image2pipe","-vcodec","png","-"])
            data=o;ext="png"
        md5=hashlib.md5(data).hexdigest() if data else "EMPTY"
        ipath=""
        if data:
            ipath=os.path.join(IMGDIR,"%s.%s"%(md5,ext))
            if not os.path.exists(PREF+ipath):
                open(PREF+ipath,"wb").write(data)
        rec={"ap":ap,"rel":rel,"gi":gi,"tc":tc,"mime":mime,"fn":fn,
             "md5":md5,"bytes":len(data),"img":os.path.basename(ipath) if ipath else ""}
        out.write(json.dumps(rec,ensure_ascii=False)+"\n");out.flush();n+=1
        if n%50==0:print("阶段3 已导出封面 %d/%d"%(n,len(jobs)),flush=True)
    out.close()
    uniq={}
    for l in open(OUT,encoding="utf-8"):
        x=json.loads(l);k=x["md5"]
        u=uniq.setdefault(k,{"img":x["img"],"bytes":x["bytes"],"count":0,"rels":[]})
        u["count"]+=1
        if len(u["rels"])<3:u["rels"].append(x["rel"])
    json.dump(uniq,open(os.path.join(BASE,"unique_covers_v5.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=1)
    print("STAGE3_V5_DONE 封面流 %d，唯一图片 %d 张（%s）"%(n,len(uniq),IMGDIR))
if __name__=="__main__":main()
