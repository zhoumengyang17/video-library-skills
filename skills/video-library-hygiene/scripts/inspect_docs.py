# -*- coding: utf-8 -*-
import os,json,re,zipfile
BASE=os.path.dirname(os.path.abspath(__file__))
non=json.load(open(os.path.join(BASE,"nonvideo_files.json"),encoding="utf-8"))
docs=[x for x in non if x["ext"] in(".pdf",".docx",".torrent",".cue")]
for x in docs:
    print("="*90);print("%s  %.2fMB"%(x["rel"],max(x['size'],0)/1024**2))
    ap=x["ap"]
    if x["ext"]==".docx":
        try:
            z=zipfile.ZipFile(ap)
            xml=z.read("word/document.xml").decode("utf-8",errors="ignore")
            txt=re.sub(r"<[^>]+>"," ",xml);txt=re.sub(r"\s+"," ",txt)
            print("DOCX text:",txt[:600])
            print("URLs:",sorted(set(re.findall(r"(?i)(?:https?://|www\.)[^\s<>\"']+",txt))))
        except Exception as e:print("docx err",e)
    elif x["ext"]==".torrent":
        b=open(ap,"rb").read()
        urls=sorted(set(re.findall(rb"(?:https?|udp)://[^\x00-\x20\"'<>]+",b)))
        print("TORRENT trackers:")
        for u in urls[:20]:print("   ",u.decode("latin-1",errors="ignore"))
        # 文件名
        names=re.findall(rb"[\x20-\x7e]{4,}\.(?:mp4|mkv|avi|m2ts)",b)
        print("contains names:",[n.decode("latin-1") for n in names[:5]])
    elif x["ext"]==".cue":
        b=open(ap,"rb").read()
        print("CUE:",b[:400].decode("utf-8",errors="ignore"))
    elif x["ext"]==".pdf":
        txt=""
        try:
            from pypdf import PdfReader
        except:
            try:
                from PyPDF2 import PdfReader
            except:PdfReader=None
        if PdfReader:
            try:
                r=PdfReader(ap)
                print("pages:",len(r.pages))
                for pg in r.pages[:3]:txt+=(pg.extract_text() or "")
                print("PDF text sample:",re.sub(r'\s+',' ',txt)[:500])
                print("URLs:",sorted(set(re.findall(r"(?i)(?:https?://|www\.)[^\s\)\>\"']+",txt))))
            except Exception as e:print("pdf read err:",e)
        else:print("no pdf library available")
