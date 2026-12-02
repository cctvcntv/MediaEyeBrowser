# -*- coding: utf-8 -*-
"""p250: 弹出菜单全面服从主题（暗色）
  ① 剩余 39 项原生菜单项全部转自绘（含带勾选项）→ 暗色下不再是一块浅色系统菜单
  ② AppendOwned 内部自动 StyleMenu（菜单外围底色跟上主题，覆盖所有弹出点）
  ③ 主题底色画刷改为「颜色变化即重建」（原来是懒建一次，切主题后仍用旧色）
  ④ 书签管理器窗口 proc 补 WM_MEASUREITEM / WM_DRAWITEM（管理器的菜单也已改自绘）
"""
import io, re, sys
P = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(P, encoding='utf-8', newline='').read()

# ---------- ① AppendOwned 支持勾选 + 自动 StyleMenu ----------
a = '''static void AppendOwned(HMENU m, int id, const wchar_t* text, bool enabled = true) {
    g_owText[(UINT)id] = text;
    AppendMenuW(m, MF_OWNERDRAW | (enabled ? 0 : MF_GRAYED), (UINT_PTR)id, (LPCWSTR)(ULONG_PTR)id);
}'''
b = '''static void AppendOwned(HMENU m, int id, const wchar_t* text, bool enabled = true, bool checked = false) {
    g_owText[(UINT)id] = text;
    UINT fl = MF_OWNERDRAW;
    if (!enabled) fl |= MF_GRAYED;
    if (checked)  fl |= MF_CHECKED;
    AppendMenuW(m, fl, (UINT_PTR)id, (LPCWSTR)(ULONG_PTR)id);
    StyleMenu(m);                       // 每个菜单都设主题底色（覆盖所有弹出点，幂等）
}'''
if s.count(a) == 1: s = s.replace(a, b, 1); print('[ok] AppendOwned 支持 checked + 自动 StyleMenu')
else: print('[FAIL] AppendOwned 锚点 %d' % s.count(a)); sys.exit(1)

# 前置声明也跟着改（默认参数只在声明处写一次）
a2 = 'static void StyleMenu(HMENU m);                                    // ownerdraw 菜单主题（定义于文件后部）'
if s.count(a2) == 1:
    s = s.replace(a2, a2, 1)
print('[i] StyleMenu 前置声明保留')

# ---------- ③ 画刷按颜色重建 ----------
a = '''static HBRUSH g_owMenubg = nullptr;                // 弹出菜单外围底色
static void OwClear() { g_owText.clear(); }

static void OwEnsureBrush() {
    if (!g_owMenubg) g_owMenubg = CreateSolidBrush(g_chromeActive);
}'''
b = '''static HBRUSH g_owMenubg = nullptr;                // 弹出菜单外围底色
static COLORREF g_owMenubgCol = 0xFFFFFFFF;        // 该画刷对应的颜色（切主题后重建）
static void OwClear() { g_owText.clear(); }

static void OwEnsureBrush() {
    if (!g_owMenubg || g_owMenubgCol != g_chromeActive) {
        if (g_owMenubg) DeleteObject(g_owMenubg);
        g_owMenubg = CreateSolidBrush(g_chromeActive);
        g_owMenubgCol = g_chromeActive;
    }
}'''
if s.count(a) == 1: s = s.replace(a, b, 1); print('[ok] 菜单底色画刷按主题重建')
else: print('[FAIL] OwEnsureBrush 锚点 %d' % s.count(a)); sys.exit(1)

# ---------- ① 勾选绘制 ----------
a = '''    SetBkMode(dc, TRANSPARENT);
    SetTextColor(dc, grey ? BlendCol(g_chromeTextOn, g_chromeActive, 55) : g_chromeTextOn);
    HFONT of = (HFONT)SelectObject(dc, GetFontBm());
    RECT tr = r;
    tr.left += D(16);'''
b = '''    SetBkMode(dc, TRANSPARENT);
    SetTextColor(dc, grey ? BlendCol(g_chromeTextOn, g_chromeActive, 55) : g_chromeTextOn);
    HFONT of = (HFONT)SelectObject(dc, GetFontBm());
    RECT tr = r;
    tr.left += D(16);
    if (dis->itemState & ODS_CHECKED) {      // 勾选项：左侧画 ✓
        RECT cr = { r.left + D(6), r.top, r.left + D(20), r.bottom };
        DrawTextW(dc, L"\\x2713", -1, &cr, DT_CENTER | DT_VCENTER | DT_SINGLELINE);
        tr.left += D(14);
    }'''
if s.count(a) == 1: s = s.replace(a, b, 1); print('[ok] 勾选项绘制')
else: print('[FAIL] 勾选锚点 %d' % s.count(a)); sys.exit(1)

# ---------- ② 剩余原生项全部转自绘 ----------
pat = re.compile(r'AppendMenuW\(m, (?:MF_STRING|MF_STRING \| MF_GRAYED|MF_GRAYED \| MF_STRING), (\d+), (L"[^"]*")\);')
s, k = pat.subn(lambda mo: 'AppendOwned(m, %s, %s);' % (mo.group(1), mo.group(2)), s)
print('[ok] 原生项转自绘 %d 处' % k)

# 带勾选的特殊项
a = '''AppendMenuW(m, MF_STRING | (g_bmBarShown ? MF_CHECKED : 0), 4, L"显示书签栏");'''
b = '''AppendOwned(m, 4, L"显示书签栏", true, g_bmBarShown);'''
if s.count(a) == 1: s = s.replace(a, b, 1); print('[ok] 显示书签栏改自绘（带勾选）')
else: print('[i] 显示书签栏锚点 %d' % s.count(a))

# ---------- ④ 管理器窗口补 ownerdraw 消息处理 ----------
a = '''static LRESULT CALLBACK BmmProc(HWND h, UINT m, WPARAM w, LPARAM l) {
    switch (m) {'''
b = '''static LRESULT CALLBACK BmmProc(HWND h, UINT m, WPARAM w, LPARAM l) {
    switch (m) {
    case WM_MEASUREITEM:
        if (OwnedMenuMeasure((LPMEASUREITEMSTRUCT)l)) return TRUE;
        break;
    case WM_DRAWITEM:
        if (OwnedMenuDraw((LPDRAWITEMSTRUCT)l)) return TRUE;
        break;'''
if s.count(a) == 1: s = s.replace(a, b, 1); print('[ok] 管理器 proc 补 ownerdraw 处理')
else: print('[FAIL] BmmProc 锚点 %d' % s.count(a))

# ---------- 对话框输入框底色刷按主题重建 ----------
a = '''    case WM_CTLCOLOREDIT: {
        HDC dc = (HDC)w;
        SetBkColor(dc, BlendCol(g_chromeActive, g_chromeTextOn, 5));
        SetTextColor(dc, g_chromeTextOn);
        static HBRUSH br = nullptr;
        if (!br) br = CreateSolidBrush(BlendCol(g_chromeActive, g_chromeTextOn, 5));
        return (LRESULT)br;
    }'''
b = '''    case WM_CTLCOLOREDIT: {
        HDC dc = (HDC)w;
        COLORREF fc = BlendCol(g_chromeActive, g_chromeTextOn, 5);
        SetBkColor(dc, fc);
        SetTextColor(dc, g_chromeTextOn);
        static HBRUSH br = nullptr;
        static COLORREF brc = 0xFFFFFFFF;
        if (!br || brc != fc) { if (br) DeleteObject(br); br = CreateSolidBrush(fc); brc = fc; }
        return (LRESULT)br;
    }'''
if s.count(a) == 1: s = s.replace(a, b, 1); print('[ok] 对话框输入框底色刷按主题重建')
else: print('[i] CTLCOLOREDIT 锚点 %d' % s.count(a))

io.open(P, 'w', encoding='utf-8', newline='').write(s)
print('[done] 剩余原生项:', len(re.findall(r'AppendMenuW\(m, MF_STRING', s)))
