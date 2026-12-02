# -*- coding: utf-8 -*-
"""p237_revert: 撤掉 hover 闪排查时加的临时打点（bm-erase / bm-draw / win-erase）"""
import io, sys
P = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(P, encoding='utf-8', newline='').read()
n = 0

a1 = '''        if (cid >= ID_BM_BASE && cid < ID_BM_MANAGE) {
            if (cid == ID_BM_BASE || cid == ID_BM_BASE + 1) MobileDebug(("bm-erase cid=" + std::to_string(cid)).c_str());
            return 1;   // 收藏项：自绘已铺满，禁止擦背景
        }'''
b1 = '''        if (cid >= ID_BM_BASE && cid < ID_BM_MANAGE) return 1;   // 收藏项：自绘已铺满，禁止擦背景'''
if s.count(a1) == 1:
    s = s.replace(a1, b1, 1); n += 1; print('[ok] 撤 bm-erase 打点')

a2 = '''            if (id == ID_BM_BASE || id == ID_BM_BASE + 1) MobileDebug(("bm-draw cid=" + std::to_string(id)).c_str());
'''
if s.count(a2) == 1:
    s = s.replace(a2, '', 1); n += 1; print('[ok] 撤 bm-draw 打点')

a3 = '''        { static int nWinErase = 0; if (++nWinErase <= 4000) MobileDebug("win-erase"); }
'''
if s.count(a3) == 1:
    s = s.replace(a3, '', 1); n += 1; print('[ok] 撤 win-erase 打点')

io.open(P, 'w', encoding='utf-8', newline='').write(s)
print('共撤 %d 处' % n)
for tag in ('bm-erase', 'bm-draw', 'win-erase'):
    print('  残留 %s: %d' % (tag, s.count(tag)))
sys.exit(0 if n == 3 else 1)
