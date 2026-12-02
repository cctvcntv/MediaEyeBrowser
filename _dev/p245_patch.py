# -*- coding: utf-8 -*-
"""p245: 右键菜单改为 MFT_OWNERDRAW 风格 —— 系统负责弹出与输入，我们只负责画
   只转换 4 个主窗口菜单（收藏栏条目 / 标签 / 空白处 / 收藏夹弹窗条目），
   其它窗口（书签管理器等）的菜单保持原生，避免渲染空白。"""
import io, re, sys
P = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(P, encoding='utf-8', newline='').read()

CODE = r'''
// ==================== 自绘菜单项（MF_OWNERDRAW）：系统管输入，我们管画 ====================
static std::map<UINT, std::wstring> g_owText;      // itemID → 文案（菜单销毁后清空）
static HBRUSH g_owMenubg = nullptr;                // 弹出菜单外围底色
static void OwClear() { g_owText.clear(); }

static void OwEnsureBrush() {
    if (!g_owMenubg) g_owMenubg = CreateSolidBrush(g_chromeActive);
}

// 追加一个自绘菜单项（enabled=false → 灰化）
static void AppendOwned(HMENU m, int id, const wchar_t* text, bool enabled = true) {
    g_owText[(UINT)id] = text;
    AppendMenuW(m, MF_OWNERDRAW | (enabled ? 0 : MF_GRAYED), (UINT_PTR)id, (LPCWSTR)(ULONG_PTR)id);
}

// 菜单外围底色跟主题一致（消除系统灰边）
static void StyleMenu(HMENU m) {
    OwEnsureBrush();
    MENUINFO mi = { sizeof(mi) };
    mi.fMask = MIM_BACKGROUND | MIM_APPLYTOSUBMENUS;
    mi.hbrBack = g_owMenubg;
    SetMenuInfo(m, &mi);
}

static bool OwnedMenuMeasure(LPMEASUREITEMSTRUCT mis) {
    if (!mis || mis->CtlType != ODT_MENU) return false;
    auto it = g_owText.find((UINT)mis->itemID);
    if (it == g_owText.end()) return false;
    HDC dc = GetDC(g_hwnd ? g_hwnd : GetActiveWindow());
    HFONT of = (HFONT)SelectObject(dc, GetFontBm());
    SIZE sz = {};
    GetTextExtentPoint32W(dc, it->second.c_str(), (int)it->second.size(), &sz);
    SelectObject(dc, of);
    ReleaseDC(g_hwnd, dc);
    mis->itemWidth = sz.cx + D(64);      // 左右内边距
    mis->itemHeight = D(30);
    return true;
}

static bool OwnedMenuDraw(LPDRAWITEMSTRUCT dis) {
    if (!dis || dis->CtlType != ODT_MENU) return false;
    auto it = g_owText.find((UINT)dis->itemID);
    if (it == g_owText.end()) return false;
    HDC dc = dis->hDC;
    RECT r = dis->rcItem;
    bool sel = (dis->itemState & ODS_SELECTED) != 0;
    bool grey = (dis->itemState & (ODS_GRAYED | ODS_DISABLED)) != 0;
    OwEnsureBrush();
    FillRect(dc, &r, g_owMenubg);
    if (sel) {
        int pad = D(2);
        HRGN hr = CreateRoundRectRgn(r.left + D(4), r.top + pad, r.right - D(4), r.bottom - pad, D(10), D(10));
        HBRUSH hb = CreateSolidBrush(BlendCol(g_chromeActive, g_chromeTextOn, 8));
        FillRgn(dc, hr, hb);
        DeleteObject(hb);
        DeleteObject(hr);
    }
    SetBkMode(dc, TRANSPARENT);
    SetTextColor(dc, grey ? BlendCol(g_chromeTextOn, g_chromeActive, 55) : g_chromeTextOn);
    HFONT of = (HFONT)SelectObject(dc, GetFontBm());
    RECT tr = r;
    tr.left += D(16);
    tr.right -= D(12);
    DrawTextW(dc, it->second.c_str(), -1, &tr, DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS);
    SelectObject(dc, of);
    return true;
}

'''
anchor = 'static LRESULT CALLBACK MeMenuProc(HWND h, UINT m, WPARAM w, LPARAM l) {'
if s.count(anchor) == 1:
    s = s.replace(anchor, CODE + anchor, 1)
    print('[ok] 插入 ownerdraw 菜单基础设施')
else:
    print('[FAIL] 插入锚点 %d' % s.count(anchor)); sys.exit(1)

# ---- 主窗口 proc 里加 WM_MEASUREITEM / WM_DRAWITEM 处理 ----
hook = '''    case WM_APP_BM_MENU:'''
newhook = '''    case WM_MEASUREITEM: {                     // 自绘菜单项：量尺寸
        if (OwnedMenuMeasure((LPMEASUREITEMSTRUCT)l)) return TRUE;
        break;
    }
    case WM_DRAWITEM: {                        // 自绘菜单项：绘制
        if (OwnedMenuDraw((LPDRAWITEMSTRUCT)l)) return TRUE;
        break;
    }
    case WM_APP_BM_MENU:'''
if s.count(hook) == 1:
    s = s.replace(hook, newhook, 1)
    print('[ok] 主窗口 proc 加 WM_MEASUREITEM/WM_DRAWITEM')
else:
    print('[FAIL] proc 钩子锚点 %d' % s.count(hook)); sys.exit(1)

# ---- 只在 4 个目标菜单范围内把 MF_STRING 转成 AppendOwned ----
pat = re.compile(r'AppendMenuW\(m, (?:MF_STRING|MF_GRAYED \| MF_STRING|MF_STRING \| MF_GRAYED), (\d+), (L"[^"]*")\);')

def conv(block):
    def rep(mo):
        return 'AppendOwned(m, %s, %s);' % (mo.group(1), mo.group(2))
    return pat.subn(rep, block)

def span(start_marker, end_marker, label):
    global s
    i = s.find(start_marker)
    if i < 0:
        print('[FAIL] 找不到 %s' % start_marker); return 0
    j = s.find(end_marker, i + len(start_marker))
    if j < 0:
        print('[FAIL] 找不到 %s 的结束标记' % label); return 0
    blk = s[i:j]
    nb, k = conv(blk)
    s = s[:i] + nb + s[j:]
    print('[ok] %s：转换 %d 项' % (label, k))
    return k

total = 0
total += span('case WM_APP_BM_MENU: {', '\n    case WM_APP_', '收藏栏条目右键菜单')
total += span('case WM_APP_TAB_MENU:', '\n    case WM_APP_', '标签右键菜单')
total += span('case WM_APP_BM_EMPTY_MENU:', '\n    case WM_APP_', '收藏栏空白右键菜单')
total += span('case WM_RBUTTONUP: {                        // 条目右键', 'case WM_KEYDOWN:', '收藏夹弹窗条目右键菜单')
print('合计转换 %d 项' % total)

# ---- 4 个菜单在 TrackPopupMenu 之前套主题底色 ----
n = 0
pat2 = re.compile(r'(\n(\s*)int (?:r|cmd) = \(int\)TrackPopupMenu\(m, TPM_RIGHTBUTTON \| TPM_RETURNCMD)')
def rep2(mo):
    global n
    ind = mo.group(2)
    n += 1
    return ind + 'StyleMenu(m);\n' + mo.group(1)
s = pat2.sub(rep2, s)
print('[ok] StyleMenu 注入 %d 处' % n)

io.open(P, 'w', encoding='utf-8', newline='').write(s)
print('[done]')
