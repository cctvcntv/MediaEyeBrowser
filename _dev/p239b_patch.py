# -*- coding: utf-8 -*-
"""p239b: 弹窗三处打磨
   1) 「返回上级」只在真正进入子文件夹后出现（用导航栈，不再按 folder==0 判断）
   2) 窗口加圆角 region → 四角不再露出残留像素（黑角）
   3) 无 favicon 时画占位（圆角块 + 首字符），避免一行空一条
"""
import io, sys
P = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(P, encoding='utf-8', newline='').read()
n = 0

# 1) 导航栈
a = '''static int  g_bmPopTop = 0;                          // 内容区首个条目在客户区的 y'''
b = '''static int  g_bmPopTop = 0;                          // 内容区首个条目在客户区的 y
static std::vector<int> g_bmPopStack;                // 进入子文件夹的导航栈（空=当前即入口文件夹）'''
if s.count(a) == 1:
    s = s.replace(a, b, 1); n += 1; print('[ok] 加导航栈')
else:
    print('[FAIL] 导航栈锚点 count=%d' % s.count(a))

a = '''static bool BmPopIsTop() { return g_bmPopFolder == 0; }'''
b = '''static bool BmPopIsTop() { return g_bmPopStack.empty(); }   // 未进入子文件夹 = 顶层（不显示返回行）'''
if s.count(a) == 1:
    s = s.replace(a, b, 1); n += 1; print('[ok] BmPopIsTop 改用导航栈')
else:
    print('[FAIL] BmPopIsTop 锚点 count=%d' % s.count(a))

# 2) 进入子文件夹 / 返回：维护栈
a = '''        if (idx == -2) {                        // 返回上级
            g_bmPopFolder = 0;
            BmPopLoad();'''
b = '''        if (idx == -2) {                        // 返回上级
            if (!g_bmPopStack.empty()) {
                g_bmPopFolder = g_bmPopStack.back();
                g_bmPopStack.pop_back();
            }
            BmPopLoad();'''
if s.count(a) == 1:
    s = s.replace(a, b, 1); n += 1; print('[ok] 返回上级走栈弹出')
else:
    print('[FAIL] 返回上级锚点 count=%d' % s.count(a))

a = '''            if (b.isFolder) {                   // 进入子文件夹
                g_bmPopFolder = b.id;
                BmPopLoad();'''
b = '''            if (b.isFolder) {                   // 进入子文件夹
                g_bmPopStack.push_back(g_bmPopFolder);
                g_bmPopFolder = b.id;
                BmPopLoad();'''
if s.count(a) == 1:
    s = s.replace(a, b, 1); n += 1; print('[ok] 进入子文件夹压栈')
else:
    print('[FAIL] 进入子文件夹锚点 count=%d' % s.count(a))

a = '''                if (b.isFolder) { g_bmPopFolder = b.id; BmPopLoad(); POINT a = { g_bmPopRc.left, g_bmPopRc.top }; BmPopSize(a); InvalidateRect(h, nullptr, FALSE); }'''
b = '''                if (b.isFolder) { g_bmPopStack.push_back(g_bmPopFolder); g_bmPopFolder = b.id; BmPopLoad(); POINT a = { g_bmPopRc.left, g_bmPopRc.top }; BmPopSize(a); InvalidateRect(h, nullptr, FALSE); }'''
if s.count(a) == 1:
    s = s.replace(a, b, 1); n += 1; print('[ok] 回车进入子文件夹也压栈')
else:
    print('[FAIL] 回车进入锚点 count=%d' % s.count(a))

# 3) 打开弹窗时清栈
a = '''    g_bmPopFolder = folderId;
    BmPopLoad();
    g_bmPopHot = -1;'''
b = '''    g_bmPopFolder = folderId;
    g_bmPopStack.clear();
    BmPopLoad();
    g_bmPopHot = -1;'''
if s.count(a) == 1:
    s = s.replace(a, b, 1); n += 1; print('[ok] 打开时清空导航栈')
else:
    print('[FAIL] 打开清栈锚点 count=%d' % s.count(a))

# 4) 圆角 region（消除四角残留像素）
a = '''    BmPopSize(anchor);
    ShowWindow(g_bmPopWnd, SW_SHOWNA);'''
b = '''    BmPopSize(anchor);
    {   // 窗口自身也做成圆角：四角不参与绘制，避免露出残留像素（黑角）
        RECT wr; GetWindowRect(g_bmPopWnd, &wr);
        int rad = D(20);
        HRGN rg = CreateRoundRectRgn(0, 0, wr.right - wr.left + 1, wr.bottom - wr.top + 1, rad, rad);
        SetWindowRgn(g_bmPopWnd, rg, TRUE);   // 系统接管 region，无需手动 Delete
    }
    ShowWindow(g_bmPopWnd, SW_SHOWNA);'''
if s.count(a) == 1:
    s = s.replace(a, b, 1); n += 1; print('[ok] 窗口圆角 region')
else:
    print('[FAIL] 圆角 region 锚点 count=%d' % s.count(a))

# 5) 无 favicon → 首字符占位
a = '''                if (ic) {
                    Gdiplus::Graphics g(dc);
                    g.SetInterpolationMode(Gdiplus::InterpolationModeHighQuality);
                    g.DrawImage(ic, (INT)icX, (INT)icY, D(16), D(16));
                }
            }
            HFONT of = (HFONT)SelectObject(dc, GetFontBm());
            SetTextColor(dc, g_chromeTextOn);
            RECT tr = { r.left + D(32), r.top, r.right - D(20), r.bottom };'''
b = '''                if (ic) {
                    Gdiplus::Graphics g(dc);
                    g.SetInterpolationMode(Gdiplus::InterpolationModeHighQuality);
                    g.DrawImage(ic, (INT)icX, (INT)icY, D(16), D(16));
                } else {                       // 无图标 → 首字符占位块（避免整行空一条）
                    std::wstring nm0 = u8to16(b.name);
                    HRGN ir = CreateRoundRectRgn(icX, icY, icX + D(16), icY + D(16), D(8), D(8));
                    HBRUSH ib = CreateSolidBrush(BlendCol(g_chromeActive, g_chromeTextOn, 18));
                    FillRgn(dc, ir, ib);
                    DeleteObject(ib); DeleteObject(ir);
                    if (!nm0.empty()) {
                        SetTextColor(dc, g_chromeTextOff);
                        HFONT of0 = (HFONT)SelectObject(dc, GetFontBm());
                        RECT cr = { icX, icY, icX + D(16), icY + D(16) };
                        std::wstring one(1, nm0[0]);
                        DrawTextW(dc, one.c_str(), -1, &cr, DT_CENTER | DT_VCENTER | DT_SINGLELINE);
                        SelectObject(dc, of0);
                    }
                }
            }
            HFONT of = (HFONT)SelectObject(dc, GetFontBm());
            SetTextColor(dc, g_chromeTextOn);
            RECT tr = { r.left + D(32), r.top, r.right - D(20), r.bottom };'''
if s.count(a) == 1:
    s = s.replace(a, b, 1); n += 1; print('[ok] favicon 占位')
else:
    print('[FAIL] favicon 占位锚点 count=%d' % s.count(a))

io.open(P, 'w', encoding='utf-8', newline='').write(s)
print('共 %d 处' % n)
sys.exit(0 if n == 8 else 1)
