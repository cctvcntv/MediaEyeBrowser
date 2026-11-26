# -*- coding: utf-8 -*-
"""p146: 修「实时信息点开的网页和标题对不上」

根因：勾选「AI过滤」后走 OnExtractResult 的候选分支，该分支**绕过了 addOne 里的 g_streamEnabled 判断**，
把「网页文本块」当成独立条目交给 LLM，再在 AiFlushFiltered 里 addPost —— 于是每次抽取都会产生
一批「有标题、无链接、无正文」的记录（库里 douyin 记录 1194 条里有 1010 条 url 为空），
列表里同一视频出现「有链接的一条 + 没链接的一条」，点没链接的那条就打不开/打开的不对。

修法（两层）：
1) 抽取链路不再产生无链接记录：AI 候选分支与直存分支都跳过 u 为空的条目；
   信息流开关开启时，抽取链路只把「敏感命中」送预警，不再单独建档（与 addOne 口径一致）。
2) 清掉库里历史垃圾记录：url 为空且 content 为空的记录（纯标题壳），仅删这类。
"""
import io
import sys

MAIN = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(MAIN, 'r', encoding='utf-8', newline='').read()


def step(old, new, tag, cnt=1):
    global s
    if s.count(old) != cnt:
        print('[FAIL] %s count=%d' % (tag, s.count(old)))
        sys.exit(1)
    s = s.replace(old, new, cnt)
    io.open(MAIN, 'w', encoding='utf-8', newline='').write(s)
    print('[ok] %s' % tag)


# ---- 1) AI 候选分支：跳过无链接条目；信息流开启时只送预警不建档 ----
step("""            int ksev = 0;
            bool hit = kwHitMem(t, "sensitive", pl, ksev);
            g_aiCand.pl.push_back(pl);
            g_aiCand.ti.push_back(t);
            g_aiCand.au.push_back(a);
            g_aiCand.ur.push_back(u);
            g_aiCand.hit.push_back(hit);
            g_aiCand.sev.push_back(ksev);""",
     """            int ksev = 0;
            bool hit = kwHitMem(t, "sensitive", pl, ksev);
            // 无链接的文本块不作为独立记录：整页/整视频一条记录由内容采集器维护，
            // 这里再建一条就是「有标题、无链接、无正文」的空壳（现象：点开网页和标题对不上）。
            if (u.empty()) { XTrace("skip no-url: %.40s", t.c_str()); continue; }
            if (g_streamEnabled) {   // 信息流已开启：抽取链路只负责预警，不再另建记录（与 addOne 口径一致）
                if (hit) AiGatePush(pl, t, a, u, false, ksev);
                continue;
            }
            g_aiCand.pl.push_back(pl);
            g_aiCand.ti.push_back(t);
            g_aiCand.au.push_back(a);
            g_aiCand.ur.push_back(u);
            g_aiCand.hit.push_back(hit);
            g_aiCand.sev.push_back(ksev);""", 'AI 候选分支跳过无链接')

# ---- 2) 直存分支：同样跳过无链接条目 ----
step("""        int dsev = 0;
        if (kwHitMem(t, "filter", pl, dsev) || IsAdLink(u) || IsAdLink(t)) continue;
        int ksev = 0;
        bool hit = kwHitMem(t, "sensitive", pl, ksev);
        addOne(pl, t, a, u, hit, ksev, added, warned);""",
     """        int dsev = 0;
        if (kwHitMem(t, "filter", pl, dsev) || IsAdLink(u) || IsAdLink(t)) continue;
        if (u.empty()) continue;   // 无链接文本块不单独建档（同上）
        int ksev = 0;
        bool hit = kwHitMem(t, "sensitive", pl, ksev);
        addOne(pl, t, a, u, hit, ksev, added, warned);""", '直存分支跳过无链接')

print('done')
