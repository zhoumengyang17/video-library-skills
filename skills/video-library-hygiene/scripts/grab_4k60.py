# -*- coding: utf-8 -*-
import json,os,subprocess
BASE=os.path.dirname(os.path.abspath(__file__))
from _env import env_dir, tool as _tool
FF=_tool("ffmpeg")
def lp(p):return p if p.startswith("\\\\?\\") else "\\\\?\\"+p
non=json.load(open(os.path.join(BASE,"nonvideo_files.json"),encoding="utf-8"))
k4k=None
for x in non:
    if "4k60" in x["rel"] and os.path.basename(x["rel"]).startswith("013"):k4k=x["ap"];break
formal=os.path.join(env_dir("VIDEO_LIBRARY_ROOT"),"动画&动漫","猫和老鼠","猫和老鼠157集","013.mp4")
def grab(ap,out,ss):
    r=subprocess.run([FF,"-v","error","-y","-ss",str(ss),"-i",lp(ap),"-frames:v","1","-vf","scale=960:-2",out],capture_output=True,text=True,timeout=120)
    return r.returncode,r.stderr[-200:]
if not k4k:
    raise SystemExit("nonvideo_files.json 中未找到 4k60 013 候选文件；请先完成枚举")
print("4K60文件:",os.path.basename(k4k))
print(grab(k4k,"frame_4k60.jpg",40))
print(grab(formal,"frame_formal.jpg",40))
for f in ("frame_4k60.jpg","frame_formal.jpg"):
    print(f,os.path.exists(f),os.path.getsize(f) if os.path.exists(f) else 0)
