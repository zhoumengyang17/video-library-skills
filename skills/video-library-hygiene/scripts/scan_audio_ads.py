# -*- coding: utf-8 -*-
# 全库音频口播广告检测：片头/片尾各90秒提取 -> faster-whisper(GPU) 识别 -> 广告关键词
# 只读视频盘，结果写工作目录；断点续跑；顺序读F
import json,os,sys,subprocess,re,time
import numpy as np
BASE=os.path.dirname(os.path.abspath(__file__))
from _env import tool as _tool
FF=_tool('ffmpeg');FP=_tool('ffprobe')
OUT=os.path.join(BASE,'audio_ads_scan.jsonl')
MODEL=os.environ.get('WHISPER_MODEL','Systran/faster-whisper-medium')
AD=re.compile(r'www\.|\.com|\.cn|网址|网站|公众号|微信|加群|qq群|企鹅群|群号|扫码|二维码|夸克|网盘|云盘|蓝奏|求片|找片|更多(?:精彩|影视|资源|大片)|关注(?:我|我们|公众号|账号)|下载(?:地址|链接|app|客户端)|引流|推广|店铺|淘宝|闲鱼|拼多多|抖音号|快手|主播|订阅(?:频道)?|赞助|打赏|感谢(?:支持|关注)|记得点赞|转发|收藏|每日更新|首发|无水印|高清资源|电影天堂|飘花|阳光电影|bt天堂|天堂电影',re.I)
# 正常片尾鸣谢/字幕组不算（保守：仅在同时出现强引流词时才报）
NORMAL=re.compile(r'谢谢观看|感谢观看|观看|鸣谢|出品|摄制|字幕组|译制|配音|仅供学习|版权所有|侵权')

def lp(p):return p if p.startswith('\\\\?\\') else '\\\\?\\'+p

def duration(ap):
    p=subprocess.run([FP,'-v','error','-show_entries','format=duration','-of','default=nw=1:nk=1',lp(ap)],capture_output=True,text=True)
    try:return float(p.stdout.strip())
    except:return 0.0

def audio_pcm(ap,ss,dd=90):
    cmd=[FF,'-v','error','-ss',str(ss),'-i',lp(ap),'-t',str(dd),'-vn','-ac','1','-ar','16000','-f','s16le','-']
    p=subprocess.run(cmd,capture_output=True)
    if not p.stdout:return None
    a=np.frombuffer(p.stdout,dtype=np.int16).astype(np.float32)/32768.0
    return a if len(a)>16000 else None

def main():
    limit=int(sys.argv[1]) if len(sys.argv)>1 else 0
    from faster_whisper import WhisperModel
    model=WhisperModel(MODEL,device='cuda',compute_type='float16')
    rows=[]
    for l in open(os.path.join(BASE,'ad_content_scan_v5.jsonl'),encoding='utf-8'):
        x=json.loads(l);rows.append((x['rel'],x['ap']))
    done=set()
    if os.path.exists(OUT):
        for l in open(OUT,encoding='utf-8'):
            try:done.add(json.loads(l)['rel'])
            except:pass
    t0=time.time();n=0
    for rel,ap in rows:
        if rel in done:continue
        if limit and n>=limit:break
        rec={'rel':rel,'texts':[],'ads':[],'err':None}
        try:
            D=duration(ap)
            segs=[('head',0)]
            if D>180:segs.append(('tail',max(0,D-90)))
            for tag,ss in segs:
                a=audio_pcm(ap,ss)
                if a is None:continue
                seg,_=model.transcribe(a,language='zh',vad_filter=True,
                                       vad_parameters=dict(min_silence_duration_ms=500),beam_size=5)
                txt=' '.join(s.text.strip() for s in seg).strip()
                if txt:
                    rec['texts'].append({'seg':tag,'text':txt})
                    for m in AD.finditer(txt):
                        ctx=txt[max(0,m.start()-12):m.end()+12]
                        rec['ads'].append({'seg':tag,'hit':m.group(),'ctx':ctx})
        except Exception as e:
            rec['err']=repr(e)
        with open(OUT,'a',encoding='utf-8') as o:
            o.write(json.dumps(rec,ensure_ascii=False)+'\n');o.flush()
        n+=1
        if n%25==0:
            print(f'[{n}/{len(rows)}] {(time.time()-t0)/n:.1f}s/个',flush=True)

if __name__=='__main__':main()
