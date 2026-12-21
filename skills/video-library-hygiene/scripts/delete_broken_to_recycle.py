# -*- coding: utf-8 -*-
import os,ctypes
from ctypes import wintypes
PREF="\\\\?\\"
from _env import env_dir, long_path
ROOT=env_dir("VIDEO_LIBRARY_ROOT")
pairs=[
 (os.path.join(ROOT,"猪猪侠","06.幸福救援队","猪猪侠之幸福救援队 第02话 蓝光(1080P)-34-141.mp4"),
  os.path.join(ROOT,"猪猪侠","06.幸福救援队","猪猪侠之幸福救援队 第02话 蓝光(1080P)-34-141【已修复-缺开头约10秒】.mp4")),
 (os.path.join(ROOT,"猪猪侠","12.梦想守卫者","猪猪侠之梦想守卫者 第8集-蓝光1080P.qsv.flv.mp4"),
  os.path.join(ROOT,"猪猪侠","12.梦想守卫者","猪猪侠之梦想守卫者 第8集-蓝光1080P【已修复-缺开头约2分47秒】.mp4")),
]
def L(p):return long_path(p)
# 删前安全校验：损坏原件存在 + 修复件存在且非空
todel=[]
for broken,fixed in pairs:
    eb=os.path.exists(L(broken));ef=os.path.exists(L(fixed))
    sf=os.path.getsize(L(fixed)) if ef else 0
    print("损坏件存在=%s 修复件存在=%s(%.1fMB) | %s"%(eb,ef,sf/1048576,os.path.basename(broken)[:50]))
    if not eb:print("  损坏件已不在，跳过");continue
    if not (ef and sf>1_000_000):
        print("  *** 修复件缺失或过小，中止删除该件 ***");continue
    todel.append(broken)
if not todel:
    print("没有需要删除的文件。");raise SystemExit
class SHOP(ctypes.Structure):
    _fields_=[("hwnd",wintypes.HWND),("wFunc",wintypes.UINT),("pFrom",wintypes.LPCWSTR),
              ("pTo",wintypes.LPCWSTR),("fFlags",wintypes.DWORD),("fAborted",wintypes.BOOL),
              ("hMaps",ctypes.c_void_p),("lpszTitle",wintypes.LPCWSTR)]
FO_DELETE=3;FOF_SILENT=0x04;FOF_ALLOWUNDO=0x40;FOF_NOCONFIRMATION=0x10
buf=ctypes.create_unicode_buffer("\0".join(todel)+"\0\0")
fop=SHOP(0,FO_DELETE,ctypes.cast(buf,wintypes.LPCWSTR),None,
         FOF_SILENT|FOF_ALLOWUNDO|FOF_NOCONFIRMATION,False,None,None)
res=ctypes.windll.shell32.SHFileOperationW(ctypes.byref(fop))
print("SHFileOperation 返回码:",res,"(0=成功)")
print("\n--- 删除后核验 ---")
for broken,fixed in pairs:
    print("损坏件已移除=%s  修复件仍在=%s | %s"%(
        not os.path.exists(L(broken)),os.path.exists(L(fixed)),os.path.basename(fixed)[:55]))
