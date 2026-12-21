# -*- coding: utf-8 -*-
import os,json,ctypes
from ctypes import c_void_p,c_uint,c_ushort,c_wchar_p,create_unicode_buffer,Structure
BASE=os.path.dirname(os.path.abspath(__file__))
def load(p):
    m={}
    for l in open(os.path.join(BASE,p),encoding="utf-8"):
        try:r=json.loads(l);m[r["ap"]]=r
        except:pass
    return m
v4=load("probe_all_v4.jsonl")
cls=json.load(open(os.path.join(BASE,"final_playback_classification.json"),encoding="utf-8"))
targets=sorted({it[0] for it in cls["cant"] if it[0] in v4})
print("待删除死档数(应为58):",len(targets));assert len(targets)==58,"目标数不是58，中止"
FO_DELETE=3;FOF_SILENT=0x04;FOF_NOCONFIRMATION=0x10;FOF_ALLOWUNDO=0x40;FOF_NOERRORUI=0x400
class SHFILEOPSTRUCTW(Structure):
    _fields_=[("hwnd",c_void_p),("wFunc",c_uint),("pFrom",c_wchar_p),("pTo",c_wchar_p),
              ("fFlags",c_ushort),("fAnyOperationsAborted",c_uint),("hNameMappings",c_void_p),("lpszProgressTitle",c_wchar_p)]
def recycle(path):
    op=SHFILEOPSTRUCTW()
    op.hwnd=None;op.wFunc=FO_DELETE
    op.pFrom=path+"\0"   # c_wchar_p 接收含内嵌\0的str，末尾再带一个\0形成双\0终止
    op.pTo=None
    op.fFlags=FOF_ALLOWUNDO|FOF_NOCONFIRMATION|FOF_SILENT|FOF_NOERRORUI
    op.fAnyOperationsAborted=0;op.hNameMappings=None;op.lpszProgressTitle=None
    ret=ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    return ret,op.fAnyOperationsAborted
log=open(os.path.join(BASE,"deleted_cant.jsonl"),"w",encoding="utf-8")
ok=0;fail=[]
for ap in targets:
    if not os.path.exists(ap):
        fail.append((ap,"删除前已不存在"));continue
    size=v4[ap]["disk_size"]
    try:
        ret,aborted=recycle(ap)
        if os.path.exists(ap):
            fail.append((ap,"仍存在 ret=%s aborted=%s"%(ret,aborted)))
        else:
            ok+=1;log.write(json.dumps({"ap":ap,"rel":v4[ap]["rel"],"size":size,"result":"TRASHED"},ensure_ascii=False)+"\n");log.flush()
    except Exception as e:
        fail.append((ap,repr(e)))
log.close()
print("成功送入回收站:",ok);print("失败:",len(fail))
for ap,why in fail:print("  FAIL",why,"|",ap)
remain=[ap for ap in targets if os.path.exists(ap)]
print("复查仍存在死档数(应为0):",len(remain))
print("删除后正式视频预计数: 14681 -",ok,"=",14681-ok)
