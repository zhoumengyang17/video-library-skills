# -*- coding: utf-8 -*-
# 阶段2 v5：全量提取内嵌文本字幕，剥离ASS样式标签还原拆字广告，区分画面可见/仅注释，分流工具署名
import os,json,re,subprocess,csv,hashlib,shutil
BASE=os.path.dirname(os.path.abspath(__file__));PREF="\\\\?\\"
from _env import env_dir, tool as _tool
MERGE=_tool("mkvmerge");XTRACT=_tool("mkvextract")
FFMPEG=_tool("ffmpeg")
ROOT=env_dir("VIDEO_LIBRARY_ROOT",required=False)
SCAN=os.path.join(BASE,"ad_content_scan_v5.jsonl");V5=os.path.join(BASE,"all_videos_v5.csv")
OUT=os.path.join(BASE,"subtitle_scan_v5.jsonl");TMP=os.path.join(BASE,"subtmp_v5");os.makedirs(TMP,exist_ok=True)
TEXTMAP={"SubRip/SRT":".srt","SubRip":".srt","SubStationAlpha":".ass","SSA":".ass","WebVTT":".vtt"}
URL=re.compile(r'(https?://|www\.\b|[a-z0-9][a-z0-9\-]{1,}\.(?:com|cn|net|org|me|cc|xyz|top|info|tv|club|site|online|shop|link|app|co\.uk|org\.uk|demon\.co\.uk)(?:[:/\s]|$))',re.I)
PULL=re.compile(r'(qq群|q群|加群|微信群?|weixin|薇信|v信|vx[:： ]|公众号|二维码|扫码|客服(微信|qq|vx)|官方(微信|qq|微博)|加我(微信|qq|vx?|v信|群|客服)|抖音号|快手号|小红书|微博@|b站|哔哩哔哩|求片|获取更多|更多(精彩|内容|影片|电影|资源|剧集|视频)(请|访问|关注|搜索|登录|前往)?|访问[^，。；;\n]{0,12}(网站|网址|论坛|官网|主页)|影视(大全|论坛|工厂|天堂|联盟|站|下载)|泰泽|电影(天堂|网站|论坛|下载)|在线(观看|播放|看片|影院|视频)|网盘(下载|分享)|破解版|免费(看|下载|观看)(电影|影视|视频)|资源(下载站?|交流群|分享)|下载(地址|网址|网站|链接)|高清(下载|资源)|关注(我们|公众号|微信|微博|博主|up主|UP主|主播|频道|账号)|订阅(频道|账号|我们)|字幕组?(招新|招募|招人|招聘|诚招)|招(字幕|时间轴|后期|美工|压制|翻译|代理)|广告合作|商务合作|招商|招募?代理|淘宝|优惠券|网店|微店|博彩(网站|平台|开户|代理|娱乐)|在线(赌|博彩)|赌场(开户|注册|在线|网址)|赌(钱|场网站)|网络赌博|威尼斯人|太阳城|彩票(开户|平台|代理|娱乐)|成人(影片|视频|电影|网站|影院|在线|福利|视频)|色情|情色|裸聊|约炮|黄网)',re.I)
QQNUM=re.compile(r'(?:qq|q群|企鹅|群号?)[\s:：\-]{0,3}\d{5,}',re.I)
DISCLAIM=re.compile(r'(仅供.{0,6}学习|学习.{0,6}参考|请在?\s*24\s*小时|下载后.{0,8}删除|版权归.{0,14}所有|请勿用于商业(用途)?|侵权.{0,14}(联系|删除|告知))',re.I)
CREDIT=re.compile(r'(翻译|校对|监制|时间轴|后期|美工|统筹|总监|压制|片源|源\s*[:：]|制作|特效|润稿|校订|staff|translator|proofreader|timer|encoder|editor|翻译制作|字幕组)\s*[:：]?',re.I)
TOOLTOK=['edensrising','demon.co.uk','anime-fansubs','aegisub','sourceforge','github.','gnu.org','videolan','ffmpeg.','x265','x264','mkvtoolnix','python.org','w3.org','microsoft.','apple.','google.','vobsub','subtitleedit','popsub','srtedit','gabest','libass','matroska','fontforge','dejavu','noto','adobe','create font','font by']
def strip_ass(t):return re.sub(r'\{[^}]*\}','',t)
def strip_html(t):return re.sub(r'<[^>]+>','',t)
def is_tool_line(s):return any(k in s.lower() for k in TOOLTOK)
def classify_line(s):
    res=[]
    if URL.search(s):
        res.append(("ads_url" if not is_tool_line(s) else "tool_url",URL.search(s).group(0)))
    m=PULL.search(s)
    if m:res.append(("pull",m.group(0)))
    m=QQNUM.search(s)
    if m:res.append(("qqnum",m.group(0)))
    return res
def split_ass(t):
    vis=[];com=[]
    for line in t.splitlines():
        ls=line.strip()
        if ls.startswith("Dialogue:"):
            parts=ls.split(",",9)
            if len(parts)==10:vis.append(strip_ass(parts[9]).strip())
        elif ls.startswith("Comment:"):
            parts=ls.split(",",9)
            if len(parts)==10:com.append(strip_ass(parts[9]).strip())
        elif ls.startswith(";"):
            com.append(strip_ass(ls[1:]).strip())
        elif re.match(r'^(Title|Original Script|Original Translation|Original Timing|Synch Point|Script Updated By|Update Details|Translator|Proofreader|Timer|Encoder|Default Translation|编辑|翻译|校对|时间轴|监制|后期|压制|片源|统筹)\s*:',ls):
            com.append(strip_ass(ls).strip())
    return vis,com
def scan(t,kind):
    R=dict(ads_vis=[],ads_com=[],tool_vis=[],tool_com=[],credit_vis=0,credit_com=0,disclaim=[])
    if kind==".ass":vis,com=split_ass(t)
    elif kind==".vtt":
        vis=[];com=[]
        for line in t.splitlines():
            if line.strip().startswith("NOTE"):com.append(strip_html(strip_ass(line)))
            else:vis.append(strip_html(strip_ass(line)))
    else:
        vis=[strip_html(strip_ass(x)) for x in t.splitlines()];com=[]
    def feed(s,visible):
        if not s.strip():return
        cs=classify_line(s)
        has_strong=any(k in (a for a,_ in cs) for k in ("pull","qqnum")) or any(a=="ads_url" for a,_ in cs)
        for typ,kw in cs:
            item="[%s] %s"%(kw,s[:110])
            if typ=="tool_url":(R["tool_vis"] if visible else R["tool_com"]).append(item)
            elif typ=="ads_url":(R["ads_vis"] if visible else R["ads_com"]).append(item)
            else:(R["ads_vis"] if visible else R["ads_com"]).append(item)
        if not cs:
            if DISCLAIM.search(s) and not URL.search(s):
                if s[:90] not in R["disclaim"]:R["disclaim"].append(s[:90])
            elif CREDIT.search(s) and not has_strong:
                if visible:R["credit_vis"]+=1
                else:R["credit_com"]+=1
    for s in vis:feed(s,True)
    for s in com:feed(s,False)
    for k in ("ads_vis","ads_com","tool_vis","tool_com"):R[k]=R[k][:8]
    R["disclaim"]=R["disclaim"][:3]
    return R
def size_map():
    m={}
    for r in csv.DictReader(open(V5,encoding="utf-8-sig")):
        try:m[r["abspath"]]=int(r["size_bytes"])
        except:m[r["abspath"]]=0
    return m
def main():
    sizes=size_map();jobs={}
    for l in open(SCAN,encoding="utf-8"):
        r=json.loads(l)
        if r.get("textsub"):jobs[r["ap"]]=r["textsub"]
    jobs=sorted(jobs.items(),key=lambda x:sizes.get(x[0],0))
    done=set()
    if os.path.exists(OUT):
        for l in open(OUT,encoding="utf-8"):
            try:done.add(json.loads(l)["ap"])
            except:pass
    out=open(OUT,"a",encoding="utf-8");n=nav=ncom=0
    for ap,tsub in jobs:
        if ap in done:continue
        ext=os.path.splitext(ap)[1].lower();rec={"ap":ap,"rel":(os.path.relpath(ap,ROOT) if ROOT and os.path.isabs(ap) else ap),"method":"","tracks":[],"ads_vis_files":0,"ads_com_only":0,"err":""}
        h=hashlib.md5(ap.encode("utf-8")).hexdigest()[:10];wd=os.path.join(TMP,h);os.makedirs(wd,exist_ok=True)
        try:
            if ext==".mkv":
                rec["method"]="mkvextract"
                j=json.loads(subprocess.run([MERGE,"-J",PREF+ap],capture_output=True,timeout=120).stdout.decode("utf-8","ignore"))
                tt=[(tr["id"],tr.get("codec"),tr.get("properties",{}).get("language") or "",tr.get("properties",{}).get("track_name") or "")
                    for tr in j.get("tracks",[]) if tr.get("type")=="subtitles" and tr.get("codec") in TEXTMAP]
                spec=[];meta=[]
                for k,(tid,codec,lang,name) in enumerate(tt):
                    ke=TEXTMAP[codec];o=os.path.join(wd,"%d%s"%(k,ke));spec.append("%d:%s"%(tid,o));meta.append((tid,codec,lang,name,o,ke))
                if spec:subprocess.run([XTRACT,"tracks",PREF+ap]+spec,capture_output=True,timeout=3600)
                for tid,codec,lang,name,o,ke in meta:
                    t=open(o,encoding="utf-8",errors="ignore").read() if os.path.exists(o) else ""
                    R=scan(t,ke)
                    R.update({"tid":tid,"codec":codec,"lang":lang,"name":name[:30],"nchars":len(t)})
                    rec["tracks"].append(R)
            else:
                rec["method"]="ffmpeg"
                for it in tsub:
                    gi=int(it.split(" ")[0]);cn=it.split(" ")[1] if " " in it else ""
                    p=subprocess.run([FFMPEG,"-v","error","-nostdin","-i",PREF+ap,"-map","0:%d"%gi,"-f","srt","-"],capture_output=True,timeout=1800)
                    t=p.stdout.decode("utf-8","ignore");R=scan(t,".srt")
                    R.update({"tid":gi,"codec":cn,"lang":"","name":"","nchars":len(t)})
                    rec["tracks"].append(R)
        except Exception as e:rec["err"]=repr(e)[:150]
        vis=sum(len(t["ads_vis"]) for t in rec["tracks"]);com=sum(len(t["ads_com"]) for t in rec["tracks"])
        rec["n_ads_vis"]=vis;rec["n_ads_com"]=com
        if vis:nav+=1
        elif com:ncom+=1
        out.write(json.dumps(rec,ensure_ascii=False)+"\n");out.flush();n+=1
        shutil.rmtree(wd,ignore_errors=True)
        if n%25==0:print("阶段2 已扫 %d/%d，画面可见广告文件 %d，仅注释广告文件 %d"%(n,len(jobs),nav,ncom),flush=True)
    out.close()
    print("STAGE2_V5_DONE 本次%d/%d，画面可见广告文件%d，仅注释广告文件%d（%s）"%(n,len(jobs),nav,ncom,OUT))
if __name__=="__main__":main()
