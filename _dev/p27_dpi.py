# -*- coding: utf-8 -*-
# p27: 进程改为 PerMonitorV2 DPI 感知；原生布局按设计像素→物理像素缩放；原生字体用 ClearType 高清字体
import re
f = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = open(f, encoding='utf-8').read()

def rep(old, new, tag, n=1):
    global s
    assert s.count(old) == n, 'anchor x%d: %s' % (s.count(old), tag)
    s = s.replace(old, new)
    print('ok:', tag)

# ---------- 1) 全局改名：几何调用统一走缩放包装 ----------
n_mw = s.count('MoveWindow(')
n_swp = s.count('SetWindowPos(')
n_cw = s.count('CreateWindowW(')
s = s.replace('MoveWindow(', 'MW(')
s = s.replace('SetWindowPos(', 'SWPD(')
s = s.replace('CreateWindowW(', 'CW(')
print('renamed: MoveWindow x%d -> MW, SetWindowPos x%d -> SWPD, CreateWindowW x%d -> CW' % (n_mw, n_swp, n_cw))

# ---------- 2) 基础设施 ----------
rep('''static int g_hostScalePct = 100;                     // 宿主缩放百分比（250 = 250%）
static double HostRasterScale() { return g_hostScalePct / 100.0; }''',
    '''// ---- DPI：进程声明 PerMonitorV2（app.manifest）；布局代码写"设计像素"(96dpi 基准)，
//      落地时用 D() 换算物理像素，客户区尺寸用 UnD() 换算回设计像素 ----
static int g_dpi = 96;
static inline int D(int v) { return MulDiv(v, g_dpi, 96); }
static inline int UnD(int v) { return MulDiv(v, 96, g_dpi); }
static double HostRasterScale() { return g_dpi / 96.0; }
// 客户区 → 设计像素矩形（布局计算统一用设计像素）
static RECT DesignClientRect(HWND h) {
    RECT r = {};
    GetClientRect(h, &r);
    r.right = UnD(r.right);
    r.bottom = UnD(r.bottom);
    return r;
}
static inline void MW(HWND h, int x, int y, int w, int hh, BOOL rep = TRUE) {
    ::MoveWindow(h, D(x), D(y), D(w), D(hh), rep);
}
static inline BOOL SWPD(HWND h, HWND after, int x, int y, int cx, int cy, UINT flags) {
    return ::SetWindowPos(h, after, D(x), D(y), D(cx), D(cy), flags);
}
static inline HWND CW(LPCWSTR cls, LPCWSTR txt, DWORD st, int x, int y, int w, int hh,
                      HWND parent, HMENU menu, HINSTANCE inst, LPVOID param) {
    return ::CreateWindowW(cls, txt, st, D(x), D(y), D(w), D(hh), parent, menu, inst, param);
}
// 原生控件统一字体：Microsoft YaHei UI 9pt @ 当前 DPI（ClearType）
static HFONT g_uiFont = nullptr;
static HFONT UiFont() {
    if (!g_uiFont) {
        LOGFONTW lf = {};
        lf.lfHeight = -MulDiv(9, g_dpi, 72);
        lf.lfWeight = FW_NORMAL;
        lf.lfCharSet = DEFAULT_CHARSET;
        lf.lfQuality = CLEARTYPE_QUALITY;
        wcscpy_s(lf.lfFaceName, L"Microsoft YaHei UI");
        g_uiFont = CreateFontIndirectW(&lf);
        if (!g_uiFont) {
            wcscpy_s(lf.lfFaceName, L"Microsoft YaHei");
            g_uiFont = CreateFontIndirectW(&lf);
        }
    }
    return g_uiFont;
}''',
    '2 infra')

# ---------- 3) 布局函数：客户区换算为设计像素 ----------
for fn in ['SetLayout', 'RefreshTabBar', 'RefreshBookmarkBar']:
    m = re.search(r'static void %s\(\) \{' % fn, s)
    assert m, fn
    seg_start = m.start()
    seg = s[seg_start:seg_start + 4000]
    old = 'RECT rc;\n    GetClientRect(g_hwnd, &rc);'
    assert seg.count(old) == 1, '%s rc anchor x%d' % (fn, seg.count(old))
    s = s[:seg_start] + seg.replace(old, 'RECT rc = DesignClientRect(g_hwnd);', 1) + s[seg_start + 4000:]
    print('ok: 3 %s design rect' % fn)

# ---------- 4) TipShow：坐标物理、尺寸设计 ----------
rep('    MW(g_tipWin, x, y, w, h, TRUE);',
    '    ::MoveWindow(g_tipWin, x, y, D(w), D(h), TRUE);   // x/y 为屏幕物理坐标，w/h 为设计像素',
    '4 tipshow')

# ---------- 5) 收藏面板弹层：尺寸设计、位置物理 ----------
rep('''    int availH = GetSystemMetrics(SM_CYSCREEN) - 40;
    int rows = (int)items.size();
    if (rows * kPnlRowH + (hasBack ? kPnlBackH : 0) + kPnlPad * 2 > availH)
        rows = (availH - (hasBack ? kPnlBackH : 0) - kPnlPad * 2) / kPnlRowH;
    if (rows < 1) rows = 1;
    int w = kPnlW, h = (hasBack ? kPnlBackH : 0) + rows * kPnlRowH + kPnlPad * 2;''',
    '''    const int rowH = D(kPnlRowH), backH = D(kPnlBackH), pad = D(kPnlPad);
    int availH = GetSystemMetrics(SM_CYSCREEN) - D(40);
    int rows = (int)items.size();
    if (rows * rowH + (hasBack ? backH : 0) + pad * 2 > availH)
        rows = (availH - (hasBack ? backH : 0) - pad * 2) / rowH;
    if (rows < 1) rows = 1;
    int w = D(kPnlW), h = (hasBack ? backH : 0) + rows * rowH + pad * 2;''',
    '5 bmpanel size')
rep('    SWPD(g_bmPanelHwnd, HWND_TOPMOST, left, top, w, h, SWP_NOACTIVATE);',
    '    ::SetWindowPos(g_bmPanelHwnd, HWND_TOPMOST, left, top, w, h, SWP_NOACTIVATE);   // left/top 物理，w/h 已按 DPI 换算',
    '5 bmpanel pos')

# ---------- 6) 控件字体：DEFAULT_GUI_FONT → UiFont() ----------
n_font = s.count('GetStockObject(DEFAULT_GUI_FONT)')
s = s.replace('GetStockObject(DEFAULT_GUI_FONT)', 'UiFont()')
print('ok: 6 font swap x%d' % n_font)

open(f, 'w', encoding='utf-8', newline='').write(s)
print('p27 core OK')
