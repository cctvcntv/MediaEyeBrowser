"""p204_chrome_bars.py —— 标签栏 / 地址栏 高仿 Chrome 交互

标签栏：
  ① 中键点击标签 → 关闭该标签
  ② 右键标签 → 重新加载 / 复制标签页 / 关闭 / 关闭其他 / 关闭右侧
  ③ 标签条上滚轮 → 切换上一个/下一个标签
  ④ 标签条空白处双击 → 新建标签页
地址栏：
  ⑤ 网页内的 Ctrl+L / Ctrl+T / Ctrl+W / Ctrl+R（WebView2 AcceleratorKeyPressed 钩子，真正的 Chrome 行为）
  ⑥ 地址栏内 Esc → 还原为当前 URL 并回到网页；Alt+Enter → 在新标签打开
"""
import io, os, sys
ROOT = r'D:\AIbrower\MediaEyeBrowser'
def rd(p): return io.open(os.path.join(ROOT,p), encoding='utf-8', newline='').read()
def wr(p,s): io.open(os.path.join(ROOT,p), 'w', encoding='utf-8', newline='').write(s)
def rep(s,a,b,tag,cnt=1):
    if s.count(a)!=cnt: sys.exit('[FAIL] %s: 命中 %d（期望 %d）' % (tag, s.count(a), cnt))
    print('[ok] '+tag); return s.replace(a,b,cnt)

M = rd('main.cpp')

# ---------- ① 新消息 + 前台声明 ----------
M = rep(M, '#define WM_APP_CLOSE_TAB (WM_APP + 15)  // 延迟关闭标签（避免点击中的按钮被销毁）',
'''#define WM_APP_CLOSE_TAB (WM_APP + 15)  // 延迟关闭标签（避免点击中的按钮被销毁）
#define WM_APP_TAB_MENU  (WM_APP + 35)  // 右键标签 → Chrome 风格标签菜单（wp=标签索引）''', '新增 WM_APP_TAB_MENU')

# ---------- ② 标签按钮子类化（中键关闭 / 右键菜单） ----------
M = rep(M, '''static LRESULT CALLBACK BmBtnProc(HWND h, UINT m, WPARAM w, LPARAM l) {''',
'''// ---- Chrome 风格标签交互：中键关闭、右键菜单（标签按钮子类化）----
static WNDPROC g_tabBtnOrigProc = nullptr;
static void FocusAddressBar(bool selectAll);
static LRESULT CALLBACK TabBtnProc(HWND h, UINT m, WPARAM w, LPARAM l) {
    int idx = GetDlgCtrlID(h) - 3000;            // 标签按钮 id = 3000 + index
    if (m == WM_MBUTTONUP && idx >= 0 && idx < (int)g_tabs.size()) {
        PostMessageW(g_hwnd, WM_APP_CLOSE_TAB, (WPARAM)g_tabs[idx].id, 0);   // 中键关闭
        return 0;
    }
    if (m == WM_RBUTTONUP && idx >= 0 && idx < (int)g_tabs.size()) {
        PostMessageW(g_hwnd, WM_APP_TAB_MENU, (WPARAM)idx, 0);               // 右键标签菜单
        return 0;
    }
    return g_tabBtnOrigProc ? CallWindowProcW(g_tabBtnOrigProc, h, m, w, l) : DefWindowProcW(h, m, w, l);
}
static void AttachTabMouse(HWND btn) {
    if (!btn) return;
    WNDPROC cur = (WNDPROC)GetWindowLongPtrW(btn, GWLP_WNDPROC);
    if (cur == TabBtnProc) return;
    if (!g_tabBtnOrigProc) g_tabBtnOrigProc = cur;
    SetWindowLongPtrW(btn, GWLP_WNDPROC, (LONG_PTR)TabBtnProc);
}

static LRESULT CALLBACK BmBtnProc(HWND h, UINT m, WPARAM w, LPARAM l) {''', '标签按钮子类化')

# ---------- ③ 在 RefreshTabBar 里挂接 ----------
M = rep(M, '''        SendMessageW(btn, WM_SETFONT, (WPARAM)UiFont(), TRUE);
        EnableHover(btn);
        // 标签右侧关闭按钮（与标签同底色一体，自绘画 ✕）''',
'''        SendMessageW(btn, WM_SETFONT, (WPARAM)UiFont(), TRUE);
        EnableHover(btn);
        AttachTabMouse(btn);                    // Chrome 风格：中键关闭 / 右键菜单
        // 标签右侧关闭按钮（与标签同底色一体，自绘画 ✕）''', 'RefreshTabBar 挂接')

# ---------- ④ 地址栏：Esc 还原 / Alt+Enter 新标签 ----------
M = rep(M, '''static LRESULT CALLBACK AddrEditProc(HWND h, UINT m, WPARAM w, LPARAM l) {
    if (m == WM_KEYDOWN && w == VK_RETURN) { SendMessageW(g_hwnd, WM_COMMAND, ID_BTN_GO, 0); return 0; }''',
'''static LRESULT CALLBACK AddrEditProc(HWND h, UINT m, WPARAM w, LPARAM l) {
    if (m == WM_KEYDOWN && w == VK_RETURN) {
        // Chrome 行为：Alt+Enter = 在新标签页打开；Enter = 当前标签打开
        if (GetKeyState(VK_MENU) & 0x8000) {
            wchar_t buf[2048] = {};
            GetWindowTextW(h, buf, 2048);
            std::wstring u = buf;
            if (!u.empty() && u.find(L"://") == std::wstring::npos && u.find(L'.') != std::wstring::npos)
                u = L"https://" + u;
            if (!u.empty()) { CreateTab(u, ""); SetConsoleMode(false); }
            return 0;
        }
        SendMessageW(g_hwnd, WM_COMMAND, ID_BTN_GO, 0);
        return 0;
    }
    if (m == WM_KEYDOWN && w == VK_ESCAPE) {
        // Chrome 行为：Esc 放弃编辑，还原为当前页面地址并回到网页
        UpdateAddressBar();
        if (BrowserTab* t = ActiveTab()) if (t->controller) t->controller->MoveFocus(COREWEBVIEW2_MOVE_FOCUS_REASON_PROGRAMMATIC);
        return 0;
    }''', '地址栏 Esc / Alt+Enter')

# ---------- ⑤ Ctrl+L 等：聚焦地址栏助手 ----------
M = rep(M, '''// ---------------- 布局（控制台/浏览互斥 + 右栏实时流） ----------------''',
'''// Chrome 行为：Ctrl+L / F6 → 聚焦地址栏并全选
static void FocusAddressBar(bool selectAll) {
    if (!g_addrEdit) return;
    SetConsoleMode(false);
    UpdateAddressBar();
    SetFocus(g_addrEdit);
    if (selectAll) SendMessageW(g_addrEdit, EM_SETSEL, 0, -1);
}

// ---------------- 布局（控制台/浏览互斥 + 右栏实时流） ----------------''', 'FocusAddressBar')

# ---------- ⑥ WebView2 快捷键钩子（网页内也生效） ----------
M = rep(M, '''static void EnableHover(HWND h);  // 按钮 hover 微动效（定义于文件后部）''',
'''static void EnableHover(HWND h);  // 按钮 hover 微动效（定义于文件后部）

// ---- Chrome 风格网页内快捷键：Ctrl+L/T/W/R（WebView2 AcceleratorKeyPressed）----
struct AccelKeyHandler : public RuntimeClass<RuntimeClassFlags<ClassicCom>,
                                             ICoreWebView2AcceleratorKeyPressedEventHandler> {
    IFACEMETHODIMP Invoke(ICoreWebView2Controller* sender, ICoreWebView2AcceleratorKeyPressedEventArgs* args) override {
        if (!args) return S_OK;
        COREWEBVIEW2_KEY_EVENT_KIND kind;
        if (FAILED(args->get_KeyEventKind(&kind)) || kind != COREWEBVIEW2_KEY_EVENT_KIND_KEY_DOWN) return S_OK;
        UINT vk = 0;
        if (FAILED(args->get_VirtualKey(&vk))) return S_OK;
        const bool ctrl = (GetKeyState(VK_CONTROL) & 0x8000) != 0;
        if (!ctrl) return S_OK;
        if (vk == 'L') {                                  // 聚焦地址栏（全选）
            bool handled = g_addrEdit != nullptr;
            if (handled) { FocusAddressBar(true); args->put_Handled(TRUE); }
            return S_OK;
        }
        if (vk == 'T') {                                  // 新建标签页
            CreateTab(u8to16(platformHomeUrl(AppCore::inst().activePlatform)));
            args->put_Handled(TRUE);
            return S_OK;
        }
        if (vk == 'W') {                                  // 关闭当前标签页
            if (g_activeTab >= 0 && g_activeTab < (int)g_tabs.size()) {
                PostMessageW(g_hwnd, WM_APP_CLOSE_TAB, (WPARAM)g_tabs[g_activeTab].id, 0);
                args->put_Handled(TRUE);
            }
            return S_OK;
        }
        if (vk == 'R') {                                  // 重新加载
            if (BrowserTab* t = ActiveTab()) if (t->webview) { t->webview->Reload(); args->put_Handled(TRUE); }
            return S_OK;
        }
        return S_OK;
    }
};''', 'AccelKeyHandler')

io.open(os.path.join(ROOT,'main.cpp'),'w',encoding='utf-8',newline='').write(M)
print('\n步骤一完成：钩子与菜单定义已就位（下一步接 WndProc 分支与控制器注册）')
