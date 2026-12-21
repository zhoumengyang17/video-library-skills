# -*- coding: utf-8 -*-
# 图形字幕(PGS/DVD bitmap)提取、渲染、OCR、广告扫描
# 只读视频盘，结果写工作目录；支持断点续跑
import json,os,sys,subprocess,hashlib,time
BASE=os.path.dirname(os.path.abspath(__file__))
from _env import tool as _tool
FF=_tool('ffmpeg');FP=_tool('ffprobe')
MX=_tool('mkvextract')
OUT=os.path.join(BASE,'pgs_ocr_scan.jsonl')
TMP=os.path.join(BASE,'pgs_tmp');os.makedirs(TMP,exist_ok=True)
PGS_CODECS={'hdmv_pgs_subtitle','dvd_subtitle','hdmv_text_subtitle'}
import re
URLRE=re.compile(r'(?:https?://|www\.)[^\s,，。；;]+|[a-z0-9][a-z0-9-]{1,}\.(?:com|cn|net|org|me|cc|xyz|top|info|tv|club|site|online|shop|link|app|ly|gg|co\.uk)\b',re.I)
CONTACT=re.compile(r'qq群[:：]?\s*\d{5,}|企鹅群|群号\s*\d{5,}|微信[:：]?\s*[a-z0-9]{5,}|薇信|vx[:：]?\s*[a-z0-9]{5,}|公众号|扫码|加群|二维码|夸克|蓝奏|阿里云盘|网盘下载|分享官|求片|更多影视|访问www|登陆www|请登陆|for more|visit\s+http|sponsored|drive links',re.I)
ATOK=re.compile(r'yydshd|bit\.ly|tigole|gg\.gg|110mb2|lwgods?|yyets|cmct|lggzs|ysepan|link3\.cc|ad0531|4ksg|4k时光|4ksg|at008|redcheek',re.I)
# 白名单：工具/平台/职员（出现这些不算广告）
WHITE=re.compile(r'亚马逊|米高梅|出品|发行|译制|字幕组|翻译|校对|时间轴|监制|后期|压制|片源|统筹|特效|aegisub|x264|x265|ffmpeg|mkv|爱奇艺|腾讯|优酷|奈飞|netflix|仅供学习|24\s*小时|版权|侵权',re.I)
PNG_SIG=b'\x89PNG\r\n\x1a\n';IEND=b'\x00\x00\x00\x00IEND\xaeB`\x82'

def lp(p):return p if p.startswith('\\\\?\\') else '\\\\?\\'+p

def probe_pgs(ap):
    p=subprocess.run([FP,'-v','error','-show_streams','-of','json',lp(ap)],capture_output=True,text=True)
    out=[]
    try:streams=json.loads(p.stdout).get('streams',[])
    except:return out
    for s in streams:
        if s.get('codec_type')=='subtitle' and s.get('codec_name') in PGS_CODECS:
            out.append({'idx':s['index'],'codec':s['codec_name'],
                        'lang':(s.get('tags') or {}).get('language'),
                        'title':(s.get('tags') or {}).get('title')})
    return out

def extract_sup(ap,ext,idx,key):
    sup=os.path.join(TMP,key+'.sup')
    if ext=='.mkv':
        p=subprocess.run([MX,'tracks',lp(ap),f'{idx}:{sup}'],capture_output=True,text=True)
    else:
        p=subprocess.run([FF,'-v','error','-i',lp(ap),'-map',f'0:{idx}','-c:s','copy','-y',sup],capture_output=True,text=True)
    if not os.path.exists(sup) or os.path.getsize(sup)<100:return None
    return sup

def sup_size(sup):
    p=subprocess.run([FP,'-v','error','-show_streams','-of','json',sup],capture_output=True,text=True)
    try:
        s=json.loads(p.stdout)['streams'][0];return int(s.get('width') or 1920),int(s.get('height') or 1080)
    except:return 1920,1080

def render_frames(sup,w,h,fps=4):
    # overlay 渲染到黑底，输出 PNG 到管道
    cmd=[FF,'-v','error','-f','lavfi','-i',f'color=black:s={w}x{h}:r={fps}',
         '-i',sup,'-filter_complex','[0:v][1:s]overlay','-f','image2pipe','-c:v','png','-']
    pr=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    buf=b'';uniq=[];seen=set()
    while True:
        chunk=pr.stdout.read(1<<20)
        if not chunk:break
        buf+=chunk
        while IEND in buf:
            end=buf.find(IEND)+len(IEND)
            frame=buf[:end];buf=buf[end:]
            if frame.startswith(PNG_SIG):
                hsh=hashlib.md5(frame).hexdigest()
                if hsh not in seen:
                    seen.add(hsh);uniq.append(frame)
    pr.wait()
    return uniq

def main():
    limit=int(sys.argv[1]) if len(sys.argv)>1 else 0
    files=json.load(open(os.path.join(BASE,'pgs_files.json'),encoding='utf-8'))
    done=set()
    if os.path.exists(OUT):
        for l in open(OUT,encoding='utf-8'):
            try:done.add(json.loads(l)['rel'])
            except:pass
    import easyocr
    reader=easyocr.Reader(['ch_sim','en'],gpu=True,verbose=False)
    n=0
    for f in files:
        if f['rel'] in done:continue
        if limit and n>=limit:break
        rec={'rel':f['rel'],'tracks':[],'texts':[],'ads':[],'err':None}
        try:
            ext='.'+f['rel'].rsplit('.',1)[-1].lower()
            tracks=probe_pgs(f['ap'])
            for t in tracks:
                key=hashlib.md5((f['rel']+str(t['idx'])).encode()).hexdigest()
                sup=extract_sup(f['ap'],ext,t['idx'],key)
                if not sup:continue
                w,h=sup_size(sup)
                frames=render_frames(sup,w,h)
                texts=[]
                for fr in frames:
                    open(os.path.join(TMP,'_one.png'),'wb').write(fr)
                    r=reader.readtext(os.path.join(TMP,'_one.png'),detail=0,paragraph=True)
                    for tx in r:
                        tx=tx.strip()
                        if tx:texts.append(tx)
                rec['tracks'].append({'idx':t['idx'],'lang':t['lang'],'title':t['title'],'nframes':len(frames)})
                rec['texts'].extend(texts)
                try:os.remove(sup)
                except:pass
            # 广告扫描
            for tx in rec['texts']:
                ad=[]
                if ATOK.search(tx):ad.append('ATOK')
                if URLRE.search(tx) and not WHITE.search(tx):ad.append('URL')
                if CONTACT.search(tx) and not WHITE.search(tx):ad.append('CONTACT')
                if ad:rec['ads'].append({'text':tx,'tag':ad})
        except Exception as e:
            rec['err']=repr(e)
        with open(OUT,'a',encoding='utf-8') as o:
            o.write(json.dumps(rec,ensure_ascii=False)+'\n');o.flush()
        n+=1
        print(f'[{n}] {f["rel"][:60]} 字幕{len(rec["texts"])} 广告{len(rec["ads"])} err={rec["err"]}',flush=True)

if __name__=='__main__':main()
