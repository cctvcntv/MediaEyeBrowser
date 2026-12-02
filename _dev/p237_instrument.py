# -*- coding: utf-8 -*-
"""p237 临时取证：给收藏栏按钮的擦除/绘制与父窗擦除打点，定位「hover 闪」的绘制来源。
测完用 p237_revert.py 撤掉。"""
import io, sys
P = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(P, encoding='utf-8', newline='').read()
n = 0

# 1) 收藏栏按钮：擦背景
old = """    if (m == WM_ERASEBKGND) {
        int cid = GetDlgCtrlID(h);
        if (cid >= ID_BM_BASE && cid < ID_BM_MANAGE) return 1;   // 收藏项：自绘已铺满，禁止擦背景
    }"""
new = """    if (m == WM_ERASEBKGND) {
        int cid = GetDlgCtrlID(h);
        if (cid >= ID_BM_BASE && cid < ID_BM_MANAGE) {
            static int nErase = 0;
            if (++nErase <= 40) MobileDebug(("bm-erase cid=" + std::to_string(cid)).c_str());
            return 1;   // 收藏项：自绘已铺满，禁止擦背景
        }
    }"""
if s.count(old) == 1:
    s = s.replace(old, new, 1); n += 1; print('[ok] 打点 bm-erase')
else:
    print('[FAIL] bm-erase 锚点 count=%d' % s.count(old))

# 2) 收藏项绘制入口
old2 = """        if (idx >= 0 && idx < (int)bms.size()) {
            const Bookmark& bm = bms[idx];"""
new2 = """        if (idx >= 0 && idx < (int)bms.size()) {
            { static int nDraw = 0; if (++nDraw <= 40) MobileDebug(("bm-draw cid=" + std::to_string(id)).c_str()); }
            const Bookmark& bm = bms[idx];"""
if s.count(old2) == 1:
    s = s.replace(old2, new2, 1); n += 1; print('[ok] 打点 bm-draw')
else:
    print('[FAIL] bm-draw 锚点 count=%d' % s.count(old2))

# 3) 父窗擦背景
old3 = """    case WM_ERASEBKGND: {
        // 背景：内容区白 + 顶部标签栏条淡蓝（Chrome 顶部配色）
        HDC dc = (HDC)wp;"""
new3 = """    case WM_ERASEBKGND: {
        // 背景：内容区白 + 顶部标签栏条淡蓝（Chrome 顶部配色）
        HDC dc = (HDC)wp;
        { static int nWinErase = 0; if (++nWinErase <= 60) MobileDebug("win-erase"); }"""
if s.count(old3) == 1:
    s = s.replace(old3, new3, 1); n += 1; print('[ok] 打点 win-erase')
else:
    print('[FAIL] win-erase 锚点 count=%d' % s.count(old3))

io.open(P, 'w', encoding='utf-8', newline='').write(s)
print('共 %d 处' % n)
sys.exit(0 if n == 3 else 1)
