# -*- coding: utf-8 -*-
# v5 字幕广告清理引擎：流复制重封装。行级口径与人工甄别(build_report_v5.classify A19/B13/C8/D23)严格对齐：
#  可见区(Dialogue/SRT cue/VTT cue)：只删 ①A类强引流词 ②明确联系方式/引流祈使(QQ群·微信·公众号·二维码·
#       请登陆/访问www·Download Links·Sponsored·本片由…制作分享·影视交流群) ③纯免责模板(仅供学习/24h删除/版权所有/侵权删除)；
#       默认保守——字幕组译制署名(枫雪/圣城/诸神/Kaizoku/ani-comic等，即使带组官网)、官方ourplanet、压制组tag、剧情台词 全部保留。
#  注释区(Comment/[ScriptInfo]的;与头部字段//、VTT NOTE，画面不可见)：删 A词/非工具URL/联系方式/纯免责；
#       工具注释(aegisub/vobsub/demon/anime-fansubs)与无URL的职员表(翻译:张三/Title:片名)保留。
import os,json,subprocess,re
BASE=os.path.dirname(os.path.abspath(__file__))
TMP=os.path.join(BASE,"clean_tmp_v5");os.makedirs(TMP,exist_ok=True)
from _env import tool as _tool
MM=_tool("mkvmerge");ME=_tool("mkvextract")
FF=_tool("ffmpeg");FP=_tool("ffprobe")
PREF="\\\\?\\"
def lp(p):return p if p.startswith(PREF) else PREF+p
URL=re.compile(r'(https?://|www\.\b|[a-z0-9][a-z0-9\-]{1,}\.(?:com|cn|net|org|me|cc|xyz|top|info|tv|club|site|online|shop|link|app|ly|gg|co\.uk|org\.uk|demon\.co\.uk)(?:[:/\s]|$))',re.I)
# A类人工确认强引流（可见/注释均删，压过署名）；含10-09已知广告特征
ATOK=['yydshd','bit.ly','tigole','gg.gg','110mb2','lwgod','yyets','cmct','lggzs','ysepan','link3.cc','ad0531','4ksg','4k时光']
# 工具署名白名单（注释URL保留）
TOOLTOK=['edensrising','demon.co.uk','anime-fansubs','aegisub','sourceforge','github.','gnu.org','videolan','ffmpeg.','x265','x264','mkvtoolnix','python.org','w3.org','microsoft.','apple.','vobsub','subtitleedit','popsub','srtedit','gabest','libass','matroska','fontforge','dejavu','noto','adobe','create font','font by','redcheek','default.net']
# 明确联系方式（不涉博彩/色情/约炮，避免D23剧情台词误杀）
CONTACT=re.compile(r'(qq\s*群\s*[:：]?\s*\d{5,}|q群\s*[:：]?\s*\d{5,}|企鹅群|群号\s*[:：]?\s*\d{5,}|欢迎加入\s*qq|qq\s*[:：]\s*\d{5,}|(加|加入)?(微信|vx|v信|薇信)\s*[:：]?\s*[a-z0-9][a-z0-9\-_]{4,}|微信号|加微信|微信群|公众号|二维码|扫码|加群|电影迷交流群|非影迷勿进|字幕组?(招新|招募|招人|招聘|诚招))',re.I)
# 引流祈使 / 资源站推广（精准，避免台词误杀）
PROMO=re.compile(r'(请\s*登\s*[陆錄]?\s*(www|http)|(欢迎|请|前往|立即)?\s*(访问|登[陆錄]|登录|点击)\s*https?|visit\s+https?|for\s+more\s*\.?\s*https?|sponsored\s*by.{0,40}(http|www)|download\s+[\d\w\s\.\-]{0,30}(google\s*drive|drive\s*links|bluray|2160p|links)|google\s*drive\s*links|更多(精彩)?(影视|影片|电影|资源|视频|剧集).{0,8}(访问|登陆|登錄|登录|请|网址|网站|http|www)|(获取|下载).{0,10}(地址|网址|链接|资源).{0,10}(http|www)|本(片|影片|电影)由.{0,24}(制作分享|分享)|网盘(下载|分享|链接)|蓝奏|阿里云盘|夸克)',re.I)
# 纯免责模板（标准免责套话；"仅供交流"这类普通署名不在内）
DISCLAIM=re.compile(r'(仅供.{0,4}学习|学习.{0,4}参考|请在?\s*24\s*小时|24\s*小时内?\s*删除|下载后.{0,8}删除|版权归.{0,14}所有|请勿?用于商业(用途)?|侵权.{0,14}(联系|删除|告知|下架))',re.I)
HEADER=re.compile(r'^(Title|Original Script|Original Translation|Original Timing|Synch Point|Script Updated By|Update Details|Translator|Proofreader|Timer|Encoder|Default Translation|编辑|翻译|校对|时间轴|监制|后期|压制|片源|统筹)\s*:',re.I)
# 可见区劳动署名保护：免责行若本质是字幕组/职员劳动署名（诸神/SGS这类"署名+仅供学习"）则保留，只删纯免责模板
KEEPSIGN=re.compile(r'(字幕组|诸神|kamigami|曙光社|本字幕由|整理修订|本集参与|片源(来自|[:：])|枫雪|fxdm|opfans|圣城|cnscg|kaizoku|ani-comic|漫游|popgo|dorafans|译制|翻译|校对|时间轴|监制|后期|压制|统筹|荣誉出品|榮譽出品|本影片由|translat)',re.I)
def is_tool(s):return any(k in s.lower() for k in TOOLTOK)
def strip(t):
    t=re.sub(r'\{[^}]*\}','',t);t=re.sub(r'<[^>]+>','',t)
    t=(t.replace('&nbsp;',' ').replace('&amp;','&').replace('&lt;','<').replace('&gt;','>')
        .replace('&#58;',':').replace('&#x3a;',':').replace('&lrm;','').replace('&#8206;',''))
    return t.replace('\\N','\n').replace('\\n','\n').replace('\\h',' ').strip()
def has_atok(s):
    sl=s.lower();return any(k in sl for k in ATOK)
def kill_visible(s0):
    s=strip(s0)
    if not s:return False
    if has_atok(s):return True
    if CONTACT.search(s):return True
    if PROMO.search(s):return True
    if DISCLAIM.search(s) and not KEEPSIGN.search(s):return True
    return False
def kill_comment(s0):
    s=strip(s0)
    if not s:return False
    if has_atok(s):return True
    if URL.search(s):
        return not is_tool(s)   # 非工具的网址注释(组BBS/来源站)按授权删；工具模板留
    if CONTACT.search(s):return True
    if DISCLAIM.search(s):return True
    return False
# ===== ASS/SSA =====
def edit_ass(txt):
    lines=txt.splitlines();fmt=None
    for ln in lines:
        if ln.startswith("Format:") and fmt is None and "Start" in ln:fmt=[c.strip() for c in ln[7:].split(",")]
    if not fmt:return txt+"\n",0,0,0
    dcl={};cmcl={};bad_d=set();bad_c=set()
    for i,ln in enumerate(lines):
        st=ln.strip()
        if st.startswith("Dialogue:") or st.startswith("Comment:"):
            cols=ln[ln.find(":")+1:].split(",",len(fmt)-1)
            if len(cols)!=len(fmt):continue
            d=dict(zip(fmt,cols))
            (dcl if st.startswith("Dialogue:") else cmcl).setdefault(d["Start"],[]).append((i,d["Text"]))
    for s,items in dcl.items():
        if kill_visible(" ".join(strip(x) for _,x in items)):
            for i,_ in items:bad_d.add(i)
    for s,items in cmcl.items():
        if kill_comment(" ".join(strip(x) for _,x in items)):
            for i,_ in items:bad_c.add(i)
    for i,ln in enumerate(lines):
        st=ln.strip();body=None
        if st.startswith(";"):body=st.lstrip(";").strip()
        elif st.startswith("//"):body=st[2:].strip()
        elif HEADER.match(st):body=st
        if body is not None and kill_comment(body):bad_c.add(i)
    allbad=bad_d|bad_c
    out=[ln for i,ln in enumerate(lines) if i not in allbad]
    total=sum(len(v) for v in dcl.values())
    return "\n".join(out)+"\n",total,len(bad_d),len(bad_c)
# ===== SRT =====
def edit_srt(txt):
    blocks=re.split(r'\n\s*\n',txt.replace("\r","").strip());bad=set();tot=0
    for k,b in enumerate(blocks):
        bl=[x for x in b.splitlines() if x!=""]
        ti=1 if len(bl)>=2 and "-->" in bl[1] else 0
        if len(bl)<=ti or "-->" not in bl[ti]:continue
        tot+=1
        if kill_visible(strip(" ".join(bl[ti+1:]))):bad.add(k)
    kept=[b for k,b in enumerate(blocks) if k not in bad];res=[];n=0
    for b in kept:
        bl=[x for x in b.splitlines() if x!=""]
        ti=1 if len(bl)>=2 and "-->" in bl[1] else 0
        if len(bl)<=ti or "-->" not in bl[ti]:res.append(b.strip());continue
        n+=1;res.append("\n".join([str(n)]+bl[ti:]))
    return "\n\n".join(res)+"\n",tot,len(bad),0
# ===== VTT =====
def edit_vtt(txt):
    lines=txt.replace("\r","").splitlines();out=[];i=0;tot=dc=cc=0
    while i<len(lines):
        ln=lines[i]
        if ln.strip().startswith("NOTE"):
            note=[ln];i+=1
            while i<len(lines) and lines[i].strip()!="":note.append(lines[i]);i+=1
            if kill_comment(strip(" ".join(note))):cc+=1
            else:out.extend(note)
            continue
        if "-->" in ln:
            block=[ln];i+=1
            while i<len(lines) and lines[i].strip()!="":block.append(lines[i]);i+=1
            tot+=1
            if kill_visible(strip(" ".join(block[1:]))):dc+=1
            else:out.extend(block)
            continue
        out.append(ln);i+=1
    return "\n".join(out)+"\n",tot,dc,cc
def run(cmd,t=900):return subprocess.run(cmd,capture_output=True,text=True,timeout=t)
TEXTMAP={"SubRip/SRT":"srt","SubRip":"srt","SubStationAlpha":"ass","SSA":"ass","WebVTT":"vtt"}
def find_and_edit_mkv(ap):
    j=json.loads(run([MM,"-J",lp(ap)],300).stdout);found=[]
    for t in j["tracks"]:
        if not(t["type"]=="subtitles" and t.get("codec") in TEXTMAP):continue
        tid=t["id"];sx=TEXTMAP[t["codec"]];raw=os.path.join(TMP,"%d_%d.%s"%(os.getpid(),tid,sx))
        run([ME,"tracks",lp(ap),"%d:%s"%(tid,raw)],3600)
        if not os.path.exists(raw):continue
        txt=open(raw,encoding="utf-8",errors="replace").read()
        new,tot,dc,cc=edit_ass(txt) if sx=="ass" else(edit_vtt(txt) if sx=="vtt" else edit_srt(txt))
        if dc>0 or cc>0:
            p=t.get("properties",{})
            found.append(dict(tid=tid,sx=sx,lang=t.get("language"),name=t.get("track_name"),
                              dflt=p.get("default_track"),forced=p.get("forced_track"),new=new,tot=tot,dc=dc,cc=cc))
        try:os.remove(raw)
        except OSError:pass
    return found
def find_and_edit_mp4(ap):
    j=json.loads(run([FP,"-v","error","-show_streams","-of","json",lp(ap)],300).stdout);found=[]
    for s in j.get("streams",[]):
        if s["codec_type"]!="subtitle":continue
        idx=s["index"];raw=os.path.join(TMP,"%d_%d.srt"%(os.getpid(),idx))
        run([FF,"-v","error","-nostdin","-i",lp(ap),"-map","0:%d"%idx,"-c:s","srt","-f","srt","-y",raw],1800)
        if not os.path.exists(raw):continue
        txt=open(raw,encoding="utf-8",errors="replace").read();new,tot,dc,cc=edit_srt(txt)
        if dc>0 or cc>0:found.append(dict(idx=idx,lang=s.get("tags",{}).get("language"),new=new,tot=tot,dc=dc,cc=cc))
        try:os.remove(raw)
        except OSError:pass
    return found
def remux_mkv(ap,found,outp):
    excl="!"+",".join(str(f["tid"]) for f in found)
    cmd=[MM,"-o",lp(outp),"--subtitle-tracks",excl,lp(ap)];subs=[]
    for f in found:
        if f.get("tot",0)>0 and f["tot"]==f["dc"]:continue
        sub=os.path.join(TMP,"%d_news_%d.%s"%(os.getpid(),f["tid"],f["sx"]))
        open(sub,"w",encoding="utf-8").write(f["new"]);subs.append(sub)
        if f["lang"]:cmd+=["--language","0:"+f["lang"]]
        if f["name"]:cmd+=["--track-name","0:"+f["name"]]
        cmd+=["--default-track","0:"+("yes" if f["dflt"] else "no"),
              "--forced-track","0:"+("yes" if f["forced"] else "no"),sub]
    r=run(cmd,14400)
    for s in subs:
        try:os.remove(s)
        except OSError:pass
    return r
def remux_mp4(ap,found,outp):
    drop=[f["idx"] for f in found if f.get("tot",0)>0 and f["tot"]==f["dc"]]
    keep=[f for f in found if not(f.get("tot",0)>0 and f["tot"]==f["dc"])]
    if keep:return None
    cmd=[FF,"-y","-v","error","-nostdin","-i",lp(ap),"-map","0:v?","-map","0:a?","-map","0:s?"]
    for idx in drop:cmd+=["-map","-0:%d"%idx]
    cmd+=["-c","copy","-map_metadata","0","-map_chapters","0",lp(outp)]
    return run(cmd,7200)
