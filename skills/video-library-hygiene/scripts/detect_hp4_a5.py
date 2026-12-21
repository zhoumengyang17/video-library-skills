# -*- coding: utf-8 -*-
import os,json,subprocess,re
BASE=os.path.dirname(os.path.abspath(__file__));PREF="\\\\?\\"
from _env import tool as _tool
FF=_tool("ffmpeg")
ap=None
for l in open(os.path.join(BASE,"deep_new_decode.jsonl"),encoding="utf-8"):
    r=json.loads(l)
    if "Goblet" in r["ap"]:ap=r["ap"];break
# 视频结束点 9425.6s 之后，第5条音频(stream idx5 = 0:a:4)到9968s 共约543s
p=subprocess.run([FF,"-nostdin","-ss","9426","-i",PREF+ap,"-map","0:a:4","-t","542",
                  "-af","volumedetect","-f","null","-"],capture_output=True,timeout=300)
err=p.stderr.decode("utf-8","ignore")
mean=re.search(r"mean_volume:\s*(\S+)\s*dB",err)
mx=re.search(r"max_volume:\s*(\S+)\s*dB",err)
print("哈4 视频结束后那条AC3音轨(0:a:4) 末尾542s:")
print("  mean_volume=",mean.group(1) if mean else "?","dB")
print("  max_volume =",mx.group(1) if mx else "?","dB")
# 对照：正片里同一音轨一段音量
p2=subprocess.run([FF,"-nostdin","-ss","3000","-i",PREF+ap,"-map","0:a:4","-t","120",
                   "-af","volumedetect","-f","null","-"],capture_output=True,timeout=120)
e2=p2.stderr.decode("utf-8","ignore")
m2=re.search(r"mean_volume:\s*(\S+)\s*dB",e2);x2=re.search(r"max_volume:\s*(\S+)\s*dB",e2)
print("对照 正片3000s处120s: mean=",m2.group(1) if m2 else "?","max=",x2.group(1) if x2 else "?","dB")
