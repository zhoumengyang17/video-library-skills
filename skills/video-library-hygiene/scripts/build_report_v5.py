# -*- coding: utf-8 -*-
import os,json,csv,hashlib
from openpyxl import Workbook,load_workbook
from openpyxl.styles import Font,PatternFill,Alignment,Border,Side
from openpyxl.utils import get_column_letter
BASE=os.path.dirname(os.path.abspath(__file__))
def J(n):return os.path.join(BASE,n)
# ---------- 读数据 ----------
tot_size=0; nvid=0
with open(J("all_videos_v5.csv"),encoding="utf-8-sig",newline="") as f:
    for row in csv.DictReader(f):
        nvid+=1
        try:tot_size+=int(row.get("size_bytes") or 0)
        except:pass
TiB=tot_size/1024**4
# 容器
container=[]
for line in open(J("ad_content_scan_v5.jsonl"),encoding="utf-8"):
    container.append(json.loads(line))
n_cont=len(container)
n_font=0;n_pic_stream=0
def is_pic(s):
    s=s.lower();return ("image/jpeg" in s or "image/png" in s or "video/mjpeg" in s or "video/png" in s)
def is_font(s):
    s=s.lower()
    return (".ttf" in s or ".otf" in s or ".ttc" in s or "font/ttf" in s or "font/otf" in s
            or "font/collection" in s or "opentype" in s or "font-sfnt" in s)
for r in container:
    for c in r.get("covers",[])+r.get("attach",[]):
        s=str(c)
        if is_pic(s):n_pic_stream+=1
        elif is_font(s):n_font+=1
# 字幕
subs=[]
for line in open(J("subtitle_scan_v5.jsonl"),encoding="utf-8"):
    subs.append(json.loads(line))
n_sub=len(subs)
def texts_of(r,key):
    out=[]
    for t in r.get("tracks",[]):
        for a in t.get(key,[]):
            s=a if isinstance(a,str) else json.dumps(a,ensure_ascii=False)
            s=s.replace("\\N"," ").replace("\n"," ").strip()
            out.append(s)
    # 去重保序
    seen=set();res=[]
    for s in out:
        if s and s not in seen:seen.add(s);res.append(s)
    return res
vis_rows=[];com_rows=[];credit=set();disclaim=set()
for r in subs:
    rel=r.get("rel","")
    if any(t.get("credit_vis") or t.get("credit_com") for t in r.get("tracks",[])):credit.add(rel)
    if any(t.get("disclaim") for t in r.get("tracks",[])):disclaim.add(rel)
    v=texts_of(r,"ads_vis");c=texts_of(r,"ads_com")
    if v:vis_rows.append((rel,v))
    if c:com_rows.append((rel,c))
# 分类
def classify(blob):
    b=blob
    for k in ["YYDSHD","bit.ly/AnimeRG","tigole","gg.gg/110mb2","LWgod","YYeTs","cmct.cc","CMCT"]:
        if k in b:return "A"
    if "ourplanet" in b.lower():return "C"
    for k in ["fxdm.net","opfans.org","kaizoku-fansubs","cnscg.com","CnSCG","ani-comic","lloup.com"]:
        if k in b:return "B"
    return "D"
cat={"A":[],"B":[],"C":[],"D":[]}
for rel,v in vis_rows:
    blob=" ".join(v)
    cat[classify(blob)].append((rel,v))
nA,nB,nC,nD=[len(cat[k]) for k in "ABCD"]
assert (nA,nB,nC,nD)==(19,13,8,23),(nA,nB,nC,nD)
assert nA+nB+nC+nD==len(vis_rows)==63,(nA+nB+nC+nD,len(vis_rows))
# 封面
uniq=json.load(open(J("unique_covers_v5.json"),encoding="utf-8"))
uniq_keys=[k for k in uniq if k!="EMPTY"]
n_unique=len(uniq_keys); n_empty=sum(1 for r in (json.loads(l) for l in open(J("cover_inventory_v5.jsonl"),encoding="utf-8")) if r.get("md5")=="EMPTY")
def rel_by_md5(md5):
    for line in open(J("cover_inventory_v5.jsonl"),encoding="utf-8"):
        r=json.loads(line)
        if r.get("md5")==md5:return r.get("rel","")
    return ""
rel_bushe=rel_by_md5("9aeb71d12d75cc9aef81e002db530f9e")
rel_meitou=rel_by_md5("4fdc5c116a4612d87c9c8fbe4ac7b432")
# 猫和老鼠 at008 文件名计数
at008=[r["rel"] for r in container if "at008" in r.get("rel","").lower()]
qiyi=[r for r in container if any("qiyi" in str(h).lower() for h in r.get("hits",[]))]
print("VID",nvid,"%.2fTiB"%TiB,"cont",n_cont,"picstream",n_pic_stream,"font",n_font)
print("sub",n_sub,"vis",len(vis_rows),"com",len(com_rows),"credit",len(credit),"disclaim",len(disclaim))
print("cat A/B/C/D",nA,nB,nC,nD,"unique",n_unique,"empty",n_empty)
print("at008",len(at008),"qiyi",len(qiyi))
print("bushe",rel_bushe[:40]);print("meitou",rel_meitou[:40])
# ================= 写 xlsx =================
wb=Workbook()
HDR=PatternFill("solid",fgColor="17365D");SUB=PatternFill("solid",fgColor="5B9BD5")
RED=PatternFill("solid",fgColor="F8CBAD");ORG=PatternFill("solid",fgColor="FCE4D6")
YEL=PatternFill("solid",fgColor="FFF2CC");GRN=PatternFill("solid",fgColor="E2EFDA");GRY=PatternFill("solid",fgColor="F2F2F2")
WF=Font(name="微软雅黑",bold=True,color="FFFFFF",size=11)
TF=Font(name="微软雅黑",bold=True,size=14,color="17365D")
BF=Font(name="微软雅黑",bold=True,size=10);NF=Font(name="微软雅黑",size=10)
thin=Side(style="thin",color="B8C7D9");BD=Border(left=thin,right=thin,top=thin,bottom=thin)
wrap=Alignment(horizontal="left",vertical="center",wrap_text=True)
ctr=Alignment(horizontal="center",vertical="center",wrap_text=True)
def style_header(ws,row,ncol,fill=SUB):
    for c in range(1,ncol+1):
        cell=ws.cell(row,c);cell.fill=fill;cell.font=WF;cell.alignment=ctr;cell.border=BD
def put(ws,r,c,v,font=NF,fill=None,al=wrap,border=True):
    cell=ws.cell(r,c,v);cell.font=font;cell.alignment=al
    if fill:cell.fill=fill
    if border:cell.border=BD
    return cell
def widths(ws,ws_w):
    for i,w in enumerate(ws_w,1):ws.column_dimensions[get_column_letter(i)].width=w
# ---- Sheet1 总览 ----
ws=wb.active;ws.title="①核查总览";widths(ws,[28,20,64])
ws.merge_cells("A1:C1");put(ws,1,1,"F盘视频库 容器内“夹带物”全量复查清单（2026-10-11 v5）",TF,al=ctr,border=False)
ws.row_dimensions[1].height=26
rows=[
 ("复查范围","","视频库全库（重组+新增后当前实况）"),
 ("正式视频总数",f"{nvid:,} 个",f"总容量 {TiB:.2f} TiB；清单 all_videos_v5.csv"),
 ("复查方式","","钻进每个容器：章节标题/容器与音视频流元数据标签/内嵌附件/封面海报流/文本字幕全文（非仅文件名）"),
 ("阶段1 容器扫描",f"{n_cont:,} 个","0 探测失败、0 额外 data 流；元数据/章节命中已逐条定性"),
 ("阶段2 字幕全文扫描",f"{n_sub:,} 个含文本字幕","mkvextract/ffmpeg 全量提取，剥离ASS样式/HTML还原拆字，区分画面可见 vs 仅注释；0 报错"),
 ("阶段3 封面导出+人工判定",f"{n_pic_stream} 张图片封面流",f"字节去重唯一 {n_unique} 张 + 自动提取失败 {n_empty} 张（已用mkvextract全部补提），合计 {n_unique+n_empty} 张已由AI逐张Read视觉判定；另 {n_font} 个字幕字体附件按白名单全部保留"),
 ("","",""),
 ("【核心结论】画面可见第三方引流广告（建议清理）",f"{nA} 个字幕文件","海贼王YYDSHD×8 / AnimeRG短链×3 / tigole×1 / 泰坦1080P电影迷群×2 / 哈利波特4龙网×1 / 金刚狼人人影视×2 / 哆啦CMCT×2"),
 ("【核心结论】泰坦4K 来源水印（容器+封面，建议清理）","1 个文件","视频流title『4K时光 4kSG.Com』且内嵌封面中央叠加彩色“4KSG”大字水印，同一文件"),
 ("【保留】字幕组/压制组劳动署名（画面可见组标）",f"{nB} 个文件","枫雪动漫/圣城家园CnSCG/kaizoku/ani-comic 等，属灰色项，按既往口径保留"),
 ("【保留】Netflix官方配套字幕",f"{nC} 个文件","纪录片《我们的星球》S01E01–E08 片尾多国语言“请访问 ourplanet.com”，系该片官方网站，非广告"),
 ("【排除】正则误伤的剧情台词",f"{nD} 个文件","“色情厨子/赌钱/稍微信任/约炮软件/动用更多资源”等台词，非广告"),
 ("【保留】字幕组劳动署名（汇总，含注释）",f"{len(credit):,} 个文件","字幕组/压制组劳动署名，非商业广告，保留"),
 ("【保留】免责声明",f"{len(disclaim)} 个文件","“仅供学习/24小时删除”类，非广告，保留"),
 ("【保留】仅注释(画面不可见)署名",f"{len(com_rows)} 个文件","漫游天下popgo/ani-comic/crunchyroll来源脚本/Aegisub模板等注释行，画面不显示，倾向保留"),
 ("【封面】人工判定结果",f"{n_unique+n_empty} 张",f"正规影片海报/片名卡 {n_unique+n_empty-4} 张；明确来源水印1(泰坦4KSG)、疑似论坛水印1(不射之射)、Baidu百科图源水印1(没头脑)、非官方拼贴无引流1(蜘蛛侠崭新之日)；二维码0、广告引流大图0"),
 ("【容器】非广告的来源/工具署名","","赛尔号rmvb的redcheek.net=RealVideo编码器工具署名；猫和老鼠37个f4v的qiyi creator=爱奇艺来源平台署名（均非第三方引流，保留）"),
 ("【待定】猫和老鼠文件名广告",f"{len(at008)} 个","56个f4v文件名带【www.at008.com】分发站广告（在文件名、不在容器内），是否改名待用户定"),
 ("","",""),
 ("【处置原则】","","本次为只读复查，未对F盘做任何清理/重封装/改名/删除；下列待拍板项均需用户授权后才执行，新片不在G盘备份、改前必须另行备份"),
]
r=2
for a,b,c in rows:
    put(ws,r,1,a,BF,YEL if a.startswith("【") else GRY)
    put(ws,r,2,b,BF,GRN if ("保留" in a or "正规" in c) else (RED if "建议清理" in a else None),ctr)
    put(ws,r,3,c,NF)
    r+=1
ws.freeze_panes="A2"
# ---- Sheet2 真引流 ----
ws2=wb.create_sheet("②真引流待清理(20)");widths(ws2,[6,16,68,46,16])
ws2.merge_cells("A1:E1");put(ws2,1,1,"甄别出的第三方引流/来源水印（共20个对象：19个字幕广告文件 + 泰坦4K容器/封面1个）——均待授权，未清理",TF,al=ctr,border=False)
hdr=["序号","类别","相对路径","引流/水印内容（画面可见）","处置建议"]
for i,h in enumerate(hdr,1):put(ws2,2,i,h,WF,SUB,ctr)
def grp_name(blob):
    if "YYDSHD" in blob:return "海贼王·YYDSHD站点"
    if "AnimeRG" in blob:return "海贼王·AnimeRG(Discord)"
    if "tigole" in blob:return "海贼王·tigole(GoogleDrive)"
    if "gg.gg" in blob:return "泰坦1080P·电影迷交流群"
    if "LWgod" in blob:return "哈利波特4·梦幻天堂龙网"
    if "YYeTs" in blob:return "金刚狼·人人影视YYeTs"
    if "cmct" in blob.lower():return "哆啦A梦·CMCT压制组"
    return "其他"
rr=3;idx=1
for rel,v in sorted(cat["A"],key=lambda x:(grp_name(" ".join(x[1])),x[0])):
    blob=" / ".join(v)[:240]
    put(ws2,rr,1,idx,NF,RED,ctr);put(ws2,rr,2,grp_name(" ".join(v)),BF,RED,ctr)
    put(ws2,rr,3,rel,NF);put(ws2,rr,4,blob,NF,ORG);put(ws2,rr,5,"流复制去广告字幕事件/字幕轨，先验证后替换；改前另行备份",NF,YEL)
    rr+=1;idx+=1
# 泰坦4K容器/封面
t4=[r for r in container if "4K.120帧.泰坦尼克号" in r.get("rel","")]
t4rel=t4[0]["rel"] if t4 else "《泰坦尼克号》…\\4K.120帧.泰坦尼克号-1dab4e037894.mkv"
put(ws2,rr,1,idx,NF,RED,ctr);put(ws2,rr,2,"泰坦4K·4KSG来源站",BF,RED,ctr)
put(ws2,rr,3,t4rel,NF)
put(ws2,rr,4,"视频流title=『4K时光 4kSG.Com』；内嵌封面中央叠加彩色“4KSG”大字水印（画面无烧录水印，仅元数据+封面）",NF,ORG)
put(ws2,rr,5,"清除视频流title并替换/去除4KSG封面为官方海报；改前另行备份（新片不在G备份）",NF,YEL)
assert idx==20,idx
ws2.freeze_panes="A3"
# ---- Sheet3 字幕甄别 ----
ws3=wb.create_sheet("③字幕命中甄别");widths(ws3,[6,14,18,66,50])
ws3.merge_cells("A1:E1");put(ws3,1,1,"阶段2 字幕命中人工甄别：画面可见63（A真引流19/B组署名13/C官方8/D台词误伤23）+ 仅注释35",TF,al=ctr,border=False)
for i,h in enumerate(["序号","分类","位置(字幕轨)","相对路径","命中原文（去重）"],1):put(ws3,2,i,h,WF,SUB,ctr)
cmap=[("A","真·第三方引流",RED),("B","字幕组劳动署名(保留)",YEL),("C","Netflix官方(保留)",GRN),("D","剧情台词误伤(排除)",GRY)]
rr=3;k=1
for key,name,fill in cmap:
    for rel,v in sorted(cat[key]):
        tids=sorted({str(t) for t in []})
        # 收集轨号
        tids=[]
        for r0 in subs:
            if r0.get("rel")==rel:
                for t in r0.get("tracks",[]):
                    if t.get("ads_vis"):tids.append("轨%s(%s)"%(t.get("tid"),t.get("lang") or t.get("codec")))
        put(ws3,rr,1,k,NF,fill,ctr);put(ws3,rr,2,name,BF,fill,ctr)
        put(ws3,rr,3,"、".join(dict.fromkeys(tids))[:20],NF,fill,ctr)
        put(ws3,rr,4,rel,NF);put(ws3,rr,5," / ".join(v)[:400],NF)
        rr+=1;k+=1
# 仅注释
for rel,c in sorted(com_rows):
    mark="（已计入真引流，此处为其注释行）" if any(rel==x[0] for x in cat["A"]) else "画面不可见，倾向保留"
    put(ws3,rr,1,k,NF,GRY,ctr);put(ws3,rr,2,"仅注释(不可见)",BF,GRY,ctr);put(ws3,rr,3,"注释行",NF,GRY,ctr)
    put(ws3,rr,4,rel,NF);put(ws3,rr,5," / ".join(c)[:300]+"  ——"+mark,NF,GRY)
    rr+=1;k+=1
ws3.freeze_panes="A3"
# ---- Sheet4 封面 ----
ws4=wb.create_sheet("④封面判定");widths(ws4,[6,22,66,48,24])
ws4.merge_cells("A1:E1");put(ws4,1,1,f"阶段3 内嵌封面：图片封面流{n_pic_stream}张 → 去重唯一{n_unique}张 + 补提{n_empty}张 = {n_unique+n_empty}张全部人工逐张判定",TF,al=ctr,border=False)
summ=[
 ("图片封面流总数",f"{n_pic_stream} 张","video/png + video/mjpeg，已跳过全部 ttf/otf 字幕字体附件"),
 ("字节去重后唯一图",f"{n_unique} 张","unique_covers_v5.json"),
 ("自动提取失败(EMPTY)",f"{n_empty} 张","大REMUX封面帧靠后，已全部用 mkvextract attachments 补提成功并判定"),
 ("人工判定总数",f"{n_unique+n_empty} 张","由AI逐张Read视觉判定"),
 ("正规影片海报/片名卡",f"{n_unique+n_empty-4} 张","火影/上海美影经典动画/权游8季官方4K/神奇女侠/金刚狼/斗罗大陆腾讯官方/龙之谷/哪吒/宝莲灯/洛汗之战/阿凡达/猛禽小队等"),
 ("二维码 / 广告引流大图","0 张","未发现任何二维码或第三方广告引流海报"),
 ("字幕字体附件",f"{n_font} 个","ttf/otf，白名单全部保留，未导出未改动"),
]
rr=2
for a,b,c in summ:
    put(ws4,rr,1,"",border=False);put(ws4,rr,2,a,BF,GRN if "正规" in a or "0" in b else GRY)
    put(ws4,rr,3,b,BF,None,ctr);put(ws4,rr,4,c,NF);put(ws4,rr,5,"",border=False);rr+=1
rr+=1
put(ws4,rr,1,"",border=False);ws4.merge_cells(start_row=rr,start_column=2,end_row=rr,end_column=5)
put(ws4,rr,2,"需关注的4张封面（明细）",WF,HDR,ctr);rr+=1
for i,h in enumerate(["序号","文件/片名","相对路径","封面问题","判定/建议"],1):put(ws4,rr,i,h,WF,SUB,ctr)
rr+=1
cover_issues=[
 ("泰坦尼克号4K",t4rel,"封面中央叠加彩色“4KSG”压制组大字水印（与视频流title 4K时光4kSG.Com同源）","明确来源水印，建议清理(待授权)",RED),
 ("不射之射",rel_bushe,"封面右下角模糊黄色小字，3×放大仍疑似“影视论坛”水印（低清老片）","疑似论坛水印，建议人工再确认后定夺",ORG),
 ("没头脑和不高兴",rel_meitou,"封面左下角有“Baidu 百科”图源水印","百科图源水印、非影视引流，可保留",YEL),
 ("蜘蛛侠：崭新之日","蜘蛛侠\\蜘蛛侠：崭新之日.mkv","封面为非官方拼贴海报（浩克/忍者等错置元素），无网址无二维码","无引流，仅封面质量存疑，可换官方海报",YEL),
]
for i,(name,rel,prob,judge,fill) in enumerate(cover_issues,1):
    put(ws4,rr,1,i,NF,fill,ctr);put(ws4,rr,2,name,BF,fill,ctr);put(ws4,rr,3,rel,NF)
    put(ws4,rr,4,prob,NF);put(ws4,rr,5,judge,NF,fill);rr+=1
# ---- Sheet5 容器层与保留项 ----
ws5=wb.create_sheet("⑤容器层与保留项");widths(ws5,[26,66,50])
ws5.merge_cells("A1:C1");put(ws5,1,1,"阶段1 容器层命中定性 + 灰色保留项 + 待拍板清单",TF,al=ctr,border=False)
for i,h in enumerate(["项目","位置/内容","定性与处置"],1):put(ws5,2,i,h,WF,SUB,ctr)
data5=[
 ("赛尔号大电影2.rmvb","元数据 Email/HomeWeb=redcheek.net","RealVideo/Helix(Easy RealMedia)编码器默认工具署名，白名单，非广告→保留",GRN),
 ("猫和老鼠50周年f4v ×37","容器 format.creator=www.qiyi.com","爱奇艺来源平台署名，非第三方引流→容器内保留",GRN),
 ("猫和老鼠50周年f4v ×56","文件名带【www.at008.com】分发站广告","在文件名、不在容器内；是否批量改名待用户定（可逆）",YEL),
 ("泰坦尼克号4K白星加长版","视频流title『4K时光 4kSG.Com』+封面4KSG水印","来源站点水印，新片不在G备份；是否清理待授权（详见Sheet②）",RED),
 ("字幕组劳动署名",f"{len(credit):,}个文件（含枫雪/圣城家园/漫游天下/海外fansub等）","非商业广告的劳动署名，按用户既往口径保留",GRN),
 ("免责声明",f"{len(disclaim)}个文件，“仅供学习/24小时删除”类","非广告，保留",GRN),
 ("字幕字体附件",f"{n_font}个 ttf/otf","字幕显示所需，全部保留",GRN),
 ("Netflix官方字幕",f"我们的星球8集 ourplanet.com","官方配套网站官方字幕，保留",GRN),
 ("赛尔号临时文件","动画&动漫\\赛尔号\\…\\赛尔号大电影2雷伊与迈尔斯.clean.tmp.mkv（约1018MB，静态非活跃下载）","删除/转正/保留待用户定，本次未动",YEL),
 ("备份盘","完整只读备份（可选）","只读保留可回滚；删除需用户明确授权（未授权）",YEL),
]
rr=3
for a,b,c,fill in data5:
    put(ws5,rr,1,a,BF,fill);put(ws5,rr,2,b,NF);put(ws5,rr,3,c,NF,fill);rr+=1
out=J("视频库夹带内容复查清单_20261011.xlsx")
wb.save(out)
# ---------- 回读校验 ----------
wb2=load_workbook(out)
print("SHEETS",wb2.sheetnames)
s2=wb2["②真引流待清理(20)"];n2=sum(1 for r in range(3,s2.max_row+1) if s2.cell(r,1).value)
s3=wb2["③字幕命中甄别"];n3=sum(1 for r in range(3,s3.max_row+1) if s3.cell(r,1).value)
print("Sheet2 rows(应20):",n2,"Sheet3 rows(应63+35=98):",n3)
assert n2==20,n2
assert n3==63+len(com_rows),n3
print("SAVED",out,os.path.getsize(out))
