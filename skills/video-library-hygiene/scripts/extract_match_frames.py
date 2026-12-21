# -*- coding: utf-8 -*-
import os,subprocess,re,json
BASE=os.path.dirname(os.path.abspath(__file__))
from _env import env_dir, tool as _tool
FF=_tool("ffmpeg");FP=_tool("ffprobe")
def lp(p):return p if p.startswith("\\\\?\\") else "\\\\?\\"+p
M=os.path.join(env_dir("VIDEO_LIBRARY_ROOT"),"动画&动漫","猫和老鼠","方言版","东北方言版63集")
FD=os.path.join(BASE,"match_frames");os.makedirs(FD,exist_ok=True)
files=sorted(os.listdir(lp(M)),key=lambda f:int(re.search(r"第(\d+)集",f).group(1)))
layout={}
for f in files:
    ep=int(re.search(r"第(\d+)集",f).group(1))
    p=subprocess.run([FP,"-v","error","-select_streams","v","-show_entries","packet=pts_time","-of","csv=p=0",lp(os.path.join(M,f))],capture_output=True,text=True)
    n=0;nop=0
    for l in p.stdout.splitlines():
        l=l.strip().rstrip(",")
        if l=="N/A" or l.startswith("-922"):nop+=1
        elif l:
            try:
                if 0<=float(l)<100000:n+=1
            except:pass
    layout[ep]={"file":f,"normal":n,"nopts":nop}
def extract(src,frames,outpat):
    sel="select='"+"+".join("eq(n\\,%d)"%x for x in frames)+"'"
    subprocess.run([FF,"-v","error","-i",lp(src),"-vf",sel,"-fps_mode","vfr","-q:v","4",outpat],capture_output=True)
# 每集正常片段3帧 (正常帧的30/60/90%)
for ep,info in layout.items():
    n=info["normal"]
    frames=[int(n*0.3),int(n*0.6),int(n*0.9)]
    extract(os.path.join(M,info["file"]),frames,os.path.join(FD,"e%02d_%%d.jpg"%ep))
# 3个第二片段NOPTS3帧 (NOPTS的15/45/75%, 基于normal起点)
for ep in [32,33,61]:
    info=layout[ep];n=info["normal"];nop=info["nopts"]
    frames=[n+int(nop*0.15),n+int(nop*0.45),n+int(nop*0.75)]
    extract(os.path.join(M,info["file"]),frames,os.path.join(FD,"s%02d_%%d.jpg"%ep))
json.dump(layout,open(os.path.join(BASE,"layout.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=1)
nfiles=len(os.listdir(FD))
print("提取完成, match_frames目录%d张"%nfiles)
