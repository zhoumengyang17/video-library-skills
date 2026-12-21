# -*- coding: utf-8 -*-
# v5: 全库容器内"夹带物"只读扫描（对齐当前实况15018）：format/stream tags、章节标题、附件/封面、字幕轨、数据流
import os,json,re,csv,subprocess,time
BASE=os.path.dirname(os.path.abspath(__file__));PREF="\\\\?\\"
from _env import tool as _tool
FFPROBE=_tool("ffprobe")
OUT=os.path.join(BASE,"ad_content_scan_v5.jsonl")
URL=re.compile(r'(https?://|www\.\b|[a-z0-9][a-z0-9\-]{1,}\.(com|cn|net|org|me|cc|xyz|top|info|tv|club|site|online|shop|link|app)([:/\s]|$))',re.I)
PULL=re.compile(r'(qq群|q群|加群|微信群?|weixin|薇信|vx[:： ]|公众号|二维码|扫码|求片|获取更多|更多(精彩|内容|影片|电影|资源|剧集|视频)(请|访问|关注|搜索|登录|前往)?|访问[^，。；;]{0,12}(网站|网址|论坛|官网|主页)|影视(大全|论坛|工厂|天堂|联盟)|泰泽|广告合作|商务合作|招商|招募代理|招代理|淘宝|优惠券|博彩|彩票|赌(博|场)|威尼斯人|太阳城|成人|色情|裸聊|约炮|菠菜|在线(观看|播放|看片)|网盘(下载|分享)|破解版|免费(看|下载)(电影|影视|视频)|关注(我们|公众号|微信|微博|博主|up|UP|主播)|订阅(频道|账号|我们)|抖音号|快手号|小红书|微博@?|加我|客服微信|官方微信)',re.I)
QQNUM=re.compile(r'(?:qq|q群|企鹅|群)[\s:：\-]{0,3}\d{5,}',re.I)
TOOL=re.compile(r'(x264|x265|libav(util|format|codec)|lavf|handbrake|ffmpeg|aegisub|easy\s*realmedia|mediainfo|tsmuxer|eac3to|makemkv|mkvmerge|libbluray|nero|megui|virtualdub|staxrip|ripbot|dvdfab|bytecopy|lossless|aac\s*lc|hevc|h\.?26[45]|avc)',re.I)
RELGRP=re.compile(r'(^|[\s\[\]\-_.])('+'|'.join(['FGT','RARBG','FRDS','CHD','WiKi','beAst','FLUX','CtrlHD','DEA','D-Z0N3','NCmt','HHWEB','bbq','b0mb','DON','EbP','FTW','HiFi','HiSD','KRaLiMaRKo','LRG','MTeam','NTb','PTer','QfG','ROCCaT','SbR','SiCFoN','TEPES','ViSUM','Z26','ZQ','BM','HDS','WebDL','GGK','OurTV','SPARKS','PSYCHD','Geek','CMRG','HONE','CAKES','SiC','TBS','4K4U','HQMUX','BHD','HDA','frugal','Tigole','QxP','ASM','SURCODE','dAV1nci','HiveWeb'])+r')($|[\s\]\-_.])',re.I)
CAST=re.compile(r'(actor|actress|character|written|directed|producer|music|cinematography|production|studio|publisher|distributor|composer|screenplay|executive|剪辑|配音|译制|翻译|校对|时间轴|监制|导演|主演|出品|发行|录音|美工|拟音|场记|剧务|制片)',re.I)
def ad_hits(text):
    if not text or not isinstance(text,str):return []
    hits=[]
    for label,rx in (("网址URL",URL),("引流文案",PULL),("QQ号/群号",QQNUM)):
        m=rx.search(text)
        if m:
            seg=m.group(0)
            if label=="网址URL" and not re.search(r'(https?://|www\.)',text,re.I):
                if TOOL.search(text) or CAST.search(text) or RELGRP.search(text):continue
            if label=="引流文案" and (TOOL.search(text) or CAST.search(text)):
                if not re.search(r'(微信|weixin|公众号|qq群|加群|二维码|扫码|求片|影视大全|泰泽|博彩|彩票|赌|成人|色情|淘宝|优惠券|抖音号|快手号|小红书|微博|客服)',text,re.I):continue
            hits.append("%s『%s』"%(label,seg))
    return hits
def probe(ap):
    try:
        p=subprocess.run([FFPROBE,"-v","error","-print_format","json","-show_format","-show_streams","-show_chapters",PREF+ap],
                         capture_output=True,timeout=90)
        return json.loads(p.stdout.decode("utf-8","ignore"))
    except Exception as e:
        return {"__err__":str(e)[:100]}
def main():
    rows=list(csv.DictReader(open(os.path.join(BASE,"all_videos_v5.csv"),encoding="utf-8-sig")))
    out=open(OUT,"w",encoding="utf-8");n=0;nhit=0;t0=time.time()
    for r in rows:
        ap=r["abspath"]
        d=probe(ap);n+=1
        rec={"ap":ap,"rel":r["relpath"],"hits":[],
             "covers":[],"attach":[],"textsub":[],"pgs":0,"datarail":[],"nch":0}
        if "__err__" in d:rec["err"]=d["__err__"];out.write(json.dumps(rec,ensure_ascii=False)+"\n");out.flush();continue
        fmt=d.get("format",{})
        for k,v in (fmt.get("tags") or {}).items():
            for h in ad_hits(str(v)):rec["hits"].append("format.%s=%s :: %s"%(k,str(v)[:120],h))
        for i,s in enumerate(d.get("streams",[])):
            ct=s.get("codec_type");cn=s.get("codec_name","");disp=s.get("disposition",{}) or {}
            tags=s.get("tags") or {}
            loc="s%d(%s/%s)"%(i,ct,cn)
            for k,v in tags.items():
                for h in ad_hits(str(v)):rec["hits"].append("%s.%s=%s :: %s"%(loc,k,str(v)[:120],h))
            if ct=="attachment" or (disp.get("attached_pic")==1) or (disp.get("timed_thumbnails")==1):
                fn=tags.get("FILENAME") or tags.get("filename") or ""
                mime=tags.get("MIMETYPE") or tags.get("mimetype") or cn
                rec["covers"].append("%s %s %s"%(loc,mime,fn))
            elif ct=="data":
                rec["datarail"].append("%s %s"%(loc,cn))
            elif ct=="subtitle":
                if cn.lower() in ("subrip","ass","ssa","mov_text","webvtt","srt","text","hdmv_text_subtitle","dvd_subtitle") and "pgs" not in cn.lower() and "dvd" not in cn.lower():
                    rec["textsub"].append("%s %s title=%s"%(i,cn,(tags.get("title") or "")[:30]))
                else:
                    rec["pgs"]+=1
        ch=d.get("chapters",[]) or [];rec["nch"]=len(ch)
        for c in ch:
            t=(c.get("tags") or {}).get("title","")
            for h in ad_hits(str(t)):rec["hits"].append("chapter%d=%s :: %s"%(c.get("id"),str(t)[:120],h))
        if rec["hits"]:nhit+=1
        out.write(json.dumps(rec,ensure_ascii=False)+"\n");out.flush()
        if n%200==0:print("阶段1 已扫%d/%d 命中%d %.0f个/分"%(n,len(rows),nhit,n/((time.time()-t0)/60)),flush=True)
    out.close();print("STAGE1_V5_DONE 共%d 命中%d -> %s"%(n,nhit,OUT))
if __name__=="__main__":main()
