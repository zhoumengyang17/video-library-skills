# -*- coding: utf-8 -*-
import json,os,subprocess
BASE=os.path.dirname(os.path.abspath(__file__))
from _env import env_dir, tool as _tool
FP=_tool("ffprobe")
def lp(p):return p if p.startswith("\\\\?\\") else "\\\\?\\"+p
non=json.load(open(os.path.join(BASE,"nonvideo_files.json"),encoding="utf-8"))
def find(subkw,namekw=None,ext=None):
    for x in non:
        if subkw in x["rel"] and (namekw is None or namekw in os.path.basename(x["rel"])) and (ext is None or x["ext"]==ext):
            return x["ap"]
    return None
samples=[
 ("正式库157集001",os.path.join(env_dir("VIDEO_LIBRARY_ROOT"),"动画&动漫","猫和老鼠","猫和老鼠157集","001.mp4")),
 ("珍藏版157集001",find("1940.猫和老鼠.50周年珍藏版157集","猫和老鼠（001）",".mp4")),
 ("4k60帧013",find("4k60帧","013",".mp4")),
 ("黄金合集EP01",find("黄金合集","EP01",".mkv")),
 ("161集001",find("全161集","001",".mp4")),
 ("194集样本",find("全194集","午夜小点心",".mkv")),
 ("新猫二季01",find("第二季全78集","01.mp4",".mp4")),
]
for label,ap in samples:
    if not ap or not os.path.exists(ap):print("%-16s 未找到"%label);continue
    r=subprocess.run([FP,"-v","error","-select_streams","v:0","-show_entries","stream=width,height,r_frame_rate","-of","json",lp(ap)],capture_output=True,text=True,timeout=60)
    try:
        s=json.loads(r.stdout)["streams"][0]
        print("%-16s %sx%s @ %s  (%s)"%(label,s.get("width"),s.get("height"),s.get("r_frame_rate"),os.path.basename(ap)[:40]))
    except Exception as e:
        print("%-16s 探测失败 %s"%(label,r.stderr[:80]))
