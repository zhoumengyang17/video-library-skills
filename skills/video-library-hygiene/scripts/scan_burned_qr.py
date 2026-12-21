# -*- coding: utf-8 -*-
# 全库画面烧录二维码检测：片头/片尾抽帧 -> opencv QRCodeDetector
# 只读视频盘，结果写工作目录；断点续跑；顺序读F
import json,os,sys,subprocess,csv,time
BASE=os.path.dirname(os.path.abspath(__file__))
from _env import tool as _tool
FF=_tool('ffmpeg');FP=_tool('ffprobe')
OUT=os.path.join(BASE,'burned_qr_scan.jsonl')
HITDIR=os.path.join(BASE,'qr_hits');os.makedirs(HITDIR,exist_ok=True)
MPEG_S=b'\xff\xd8';MPEG_E=b'\xff\xd9'

def lp(p):return p if p.startswith('\\\\?\\') else '\\\\?\\'+p

def duration(ap):
    try:
        p=subprocess.run([FP,'-v','error','-show_entries','format=duration','-of','default=nw=1:nk=1',lp(ap)],
                         capture_output=True,text=True,timeout=120)
        return float(p.stdout.strip())
    except Exception:return 0.0

def grab_frames(ap,ss,dur):
    # 从ss开始抽dur秒，每3秒一帧，mjpeg输出到管道；communicate+超时避免管道死锁
    cmd=[FF,'-v','error','-ss',str(ss),'-i',lp(ap),'-t',str(dur),'-vf','fps=1/3',
         '-s','1280x720','-f','image2pipe','-c:v','mjpeg','-q:v','4','-']
    pr=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    try:
        out,_=pr.communicate(timeout=240)
    except subprocess.TimeoutExpired:
        pr.kill()
        out,_=pr.communicate()
    frames=[];buf=b'';i=0
    while True:
        s=out.find(MPEG_S,i)
        if s<0:break
        e=out.find(MPEG_E,s+2)
        if e<0:break
        frames.append(out[s:e+2]);i=e+2
    return frames

def main():
    limit=int(sys.argv[1]) if len(sys.argv)>1 else 0
    import cv2
    qr=cv2.QRCodeDetector()
    det=cv2.QRCodeDetectorAruco() if hasattr(cv2,'QRCodeDetectorAruco') else None
    rows=[]
    # 以实际probe过的容器扫描清单为权威（含移动后的有效路径）
    for l in open(os.path.join(BASE,'ad_content_scan_v5.jsonl'),encoding='utf-8'):
        x=json.loads(l);rows.append({'relpath':x['rel'],'abspath':x['ap']})
    done=set()
    if os.path.exists(OUT):
        for l in open(OUT,encoding='utf-8'):
            try:done.add(json.loads(l)['rel'])
            except:pass
    t0=time.time();n=0
    for r in rows:
        rel=r['relpath'];ap=r['abspath']
        if rel in done:continue
        if limit and n>=limit:break
        rec={'rel':rel,'hits':[],'err':None}
        try:
            D=duration(ap)
            segs=[(0,min(90,D))]
            if D>180:segs.append((max(0,D-90),90))
            for ss,dd in segs:
                for k,fr in enumerate(grab_frames(ap,ss,dd)):
                    import numpy as np
                    arr=np.frombuffer(fr,dtype=np.uint8)
                    img=cv2.imdecode(arr,cv2.IMREAD_COLOR)
                    if img is None:continue
                    val=''
                    try:
                        v,_,_=qr.detectAndDecode(img)
                        if not v and det is not None:v,_,_=det.detectAndDecode(img)
                    except:v=''
                    if v:
                        t=ss+k*3
                        fn=f'{hashlib_md5(rel)}_{int(t)}.jpg'
                        open(os.path.join(HITDIR,fn),'wb').write(fr)
                        rec['hits'].append({'t':round(t,1),'data':v,'img':fn})
        except Exception as e:
            rec['err']=repr(e)
        with open(OUT,'a',encoding='utf-8') as o:
            o.write(json.dumps(rec,ensure_ascii=False)+'\n');o.flush()
        n+=1
        if n%50==0:
            el=time.time()-t0
            print(f'[{n}/{len(rows)}] {el/n:.1f}s/个 命中累计{sum(1 for _ in open(OUT,encoding="utf-8"))}',flush=True)

def hashlib_md5(s):
    import hashlib
    return hashlib.md5(s.encode()).hexdigest()[:12]

if __name__=='__main__':main()
