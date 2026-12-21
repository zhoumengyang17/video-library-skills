# -*- coding: utf-8 -*-
import os
from _env import env_dir, long_path
names=["16.第十一个前锋_12_1080P.ass",
"Spider.Man.2002.4K.REMASTERED.Bluray.1080p.TrueHD.x264-Grym.简英1.ass",
"Spider-Man.3.2007.2160p.BluRay.REMUX.HEVC.DTS-HD.MA.TrueHD.7.1.Atmos-FGT.zh.ass",
"Spider-Man.Homecoming.2017.2160p.BluRay.REMUX.HEVC.DTS-HD.MA.TrueHD.7.1.Atmos-FGT.ass",
"Spider-Man.Far.from.Home.2019.2160p.BluRay.REMUX.HEVC.DTS-HD.MA.TrueHD.7.1.Atmos-FGT.chs.ass",
"Spider-Man.Far.from.Home.2019.2160p.BluRay.REMUX.HEVC.DTS-HD.MA.TrueHD.7.1.Atmos-FGT.chs.eng.ass",
"Batman.Begins.2005.BluRay.2160p.x265.10bit.4Audio.mUHD-FRDS.chs&eng.ass",
"The.Dark.Knight.2008.BluRay.2160p.x265.10bit.4Audio.mUHD-FRDS.chs&eng.ass",
"The.Dark.Knight.Rises.2012.BluRay.2160p.x265.10bit.4Audio.mUHD-FRDS.chs&eng.ass",
"圣诞颂歌.A.Christmas.Carol.2009.1080p.BluRay.H264.AAC-RARBG.ChsEngA.ass",
"幻想曲.2000.Fantasia.2000.1999.1080p.BluRay.H264.AAC-RARBG.ass",
"06.贝克街的亡灵_02_1080P.ass","07.迷宫的十字路口_03_1080P.ass","08.银翼的魔术师_04_1080P.ass",
"10.侦探们的镇魂歌_06_1080P.ass","23.绀青之拳_19_1080P.ass"]
root=long_path(env_dir("VIDEO_LIBRARY_ROOT"));found={}
for dp,dn,fs in os.walk(root):
    for f in fs:
        if f in names:
            p=os.path.join(dp,f).replace("\\\\?\\","")
            found[f]=(p,os.path.exists(os.path.join(dp,f+".subbak")))
for n in names:
    if n in found:p,b=found[n];print(("有.subbak(v4处理过)" if b else "无.subbak(未处理)"),"|",n)
    else:print("*** 未找到文件:",n)
