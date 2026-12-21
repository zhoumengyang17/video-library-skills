# -*- coding: utf-8 -*-
import os,json,subprocess
BASE=os.path.dirname(os.path.abspath(__file__))
from _env import env_dir, tool as _tool
FF=_tool("ffmpeg")
ROOT=env_dir("VIDEO_LIBRARY_ROOT",required=False)
def lp(p):return p if p.startswith("\\\\?\\") else "\\\\?\\"+p
files=json.load(open(os.path.join(BASE,"verify_list.json"),encoding="utf-8"))
files=[(f,os.path.getsize(lp(f)) if os.path.exists(lp(f)) else 0) for f in files]
files.sort(key=lambda x:x[1])
bad=[]
for i,(f,sz) in enumerate(files):
    if sz==0:
        bad.append((f,"文件不存在"));continue
    r=subprocess.run([FF,"-v","error","-xerror","-i",lp(f),"-f","null","-"],capture_output=True,text=True,timeout=1800)
    err=[l for l in r.stderr.splitlines() if "non monotonically increasing dts" not in l]
    if err:
        bad.append((f,err[:3]))
    print("[%d/%d] %s %s"%(i+1,len(files),"OK" if not (err and f) else "BAD",(f.replace(lp(ROOT),"") if ROOT and f.startswith(lp(ROOT)) else f).split(os.sep)[-1][:38]),flush=True)
json.dump({"total":len(files),"bad":bad},open(os.path.join(BASE,"verify_play_result.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=1)
print("\n完成: 共%d 坏%d"%(len(files),len(bad)))
for b in bad:print("  BAD:",b[0],b[1])
