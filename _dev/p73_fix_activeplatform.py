# -*- coding: utf-8 -*-
"""p73: 恢复 activePlatform 字段 + 清掉 bookmarks.planId 推送"""
import io, sys
CH = r'D:\AIbrower\MediaEyeBrowser\core.h'
P = r'D:\AIbrower\MediaEyeBrowser\main.cpp'


def rep(path, old, new, tag):
    s = io.open(path, 'r', encoding='utf-8').read()
    if s.count(old) != 1:
        print('[FAIL] %s count=%d' % (tag, s.count(old))); sys.exit(1)
    io.open(path, 'w', encoding='utf-8').write(s.replace(old, new))
    print('[ok] %s' % tag)


rep(CH, """    std::vector<Post> streamBuf;      // 实时流（内存 2000 条滚动窗口；DB 全量不设限）""",
    """    // ---- 浏览状态 ----
    std::string activePlatform;       // 当前浏览的平台标签（采集归类用）
    std::vector<Post> streamBuf;      // 实时流（内存 2000 条滚动窗口；DB 全量不设限）""", 'core.h activePlatform')

rep(P, """        o.set("planId", Json::makeNum(b.planId));   // 专属浏览方案（0=跟随默认）
""", "", 'main.cpp bookmark planId push')
print('done')
