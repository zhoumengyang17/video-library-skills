# -*- coding: utf-8 -*-
"""外置广告文件删除: 52 pdf + 1 txt + 1 html + 2 torrent = 56; legal_pdf(2阿凡达)保留不动。
默认dry-run仅核对; --apply执行os.remove。删除前校验basename白名单/完整路径,记录size+md5,落jsonl。G盘完整备份可回滚。"""
import os,json,sys,hashlib
from _env import env_dir
OUT=os.path.dirname(os.path.abspath(__file__));APPLY="--apply" in sys.argv
FROOT=env_dir("VIDEO_LIBRARY_ROOT");GROOT=env_dir("VIDEO_LIBRARY_BACKUP_ROOT",required=False)
findings=os.path.join(OUT,"findings.json")
if not os.path.isfile(findings):
    raise SystemExit("缺少 %s；请先完成扫描步骤生成 findings.json"%findings)
F=json.load(open(findings,encoding="utf-8"));ea=F["external_ad"]
PDF_NAME="更多资源请打开，长期刷新.pdf";TXT_NAME="Hao4K.txt";HTML_NAME="全球所有4K UHD原盘电影 第一时间首发.html"
targets=[]
for p in ea["ad_pdf_paths"]:targets.append((p,"pdf"))
for p in ea["hao4k_txt"]:targets.append((p,"txt"))
for p in ea["hao4k_html"]:targets.append((p,"html"))
for p in ea["torrents"]:targets.append((p,"torrent"))
torrent_allow=set(ea["torrents"])
def md5(p):
    h=hashlib.md5()
    with open(p,"rb") as fh:
        for b in iter(lambda:fh.read(1<<20),b""):h.update(b)
    return h.hexdigest()
def expected_ok(p,kind):
    b=os.path.basename(p)
    if kind=="pdf":return b==PDF_NAME
    if kind=="txt":return b==TXT_NAME
    if kind=="html":return b==HTML_NAME
    if kind=="torrent":return p in torrent_allow and b.lower().endswith(".torrent")
    return False
res=[];counts={}
for p,kind in targets:
    r={"file":p,"kind":kind};counts[kind]=counts.get(kind,0)+1
    if not expected_ok(p,kind):r["status"]="NAME_MISMATCH"
    elif not os.path.exists(p):r["status"]="MISSING"
    else:
        r["size"]=os.path.getsize(p)
        try:r["md5"]=md5(p)
        except Exception as ex:r["md5"]="ERR:%s"%ex
        if GROOT:
            gp=os.path.join(GROOT,os.path.relpath(p,FROOT));r["g_exists"]=os.path.exists(gp);r["g_backup"]=gp
        else:
            r["g_exists"]=None;r["g_backup"]=""
        if APPLY:
            try:os.remove(p);r["status"]="DELETED"
            except Exception as ex:r["status"]="DEL_FAIL:%s"%ex
        else:r["status"]="WOULD_DELETE"
    res.append(r)
with open(os.path.join(OUT,"external_clean_result.jsonl"),"w",encoding="utf-8") as fh:
    for r in res:fh.write(json.dumps(r,ensure_ascii=False)+"\n")
from collections import Counter
c=Counter(r["status"] for r in res)
print("目标总数=%d 分类=%s"%(len(targets),counts))
print("状态统计:",dict(c))
print("G盘备份覆盖: 有=%d 无=%d"%(sum(1 for r in res if r.get("g_exists")),sum(1 for r in res if r.get("g_exists") is False)))
for r in res:
    if r.get("g_exists") is False:print("  (无G备份,纯广告文件)",r["kind"],os.path.basename(r["file"]))
for r in res:
    if r["status"] not in ("DELETED","WOULD_DELETE"):print("  ⚠",r["status"],r["file"])
print("\nlegal_pdf(保留,脚本不触碰):")
for p in ea["legal_pdf"]:print("  KEEP",p, "存在" if os.path.exists(p) else "不存在!")
print("\n模式:","APPLY已删除" if APPLY else "DRY-RUN(未删除)")
