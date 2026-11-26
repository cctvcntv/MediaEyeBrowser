# -*- coding: utf-8 -*-
"""p136: 修复三个问题（C++ 侧）
#1 「工作台」打不开：隐形巡检标签在 WebView2 就绪回调里被强制铺满内容区 + 显示，
   盖住了工作台面板；且 SetConsoleMode 同状态直接 return，点标签无法纠正。
#2 未勾选「启用」也在采集入库：RbOnContent 没有判 g_streamEnabled。
#3a 「AI过滤」对内容采集器无效：只在 OnExtractResult（链接抽取）里判了 g_aiFilter，
   内容采集器 path 完全没有过 LLM 过滤。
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


# ---------------- #1a CreateTab：隐形/控制台下不要铺满显示 ----------------
step("""                t.webview->Navigate(t.url.c_str());
                ApplyRasterScale(c);   // 网页内容按物理像素高清渲染（消除位图拉伸模糊）
                RECT rc;
                GetClientRect(g_contentHost, &rc);
                c->put_Bounds(rc);
                c->put_IsVisible(TRUE);""",
     """                t.webview->Navigate(t.url.c_str());
                ApplyRasterScale(c);   // 网页内容按物理像素高清渲染（消除位图拉伸模糊）
                // 只有「前台可见标签」才铺满内容区并显示：
                // 隐形巡检标签已在上面摆到屏幕外；控制台（工作台）模式下网页层必须保持隐藏，
                // 否则新建的隐形标签会把工作台面板整个盖住（现象：点工作台没反应）。
                if (!t.hidden) {
                    RECT rc;
                    GetClientRect(g_contentHost, &rc);
                    c->put_Bounds(rc);
                    c->put_IsVisible(g_consoleMode ? FALSE : TRUE);
                }""", '#1a CreateTab 可见性')

# ---------------- #1b SetConsoleMode：同状态也重排（纠正被意外显示的网页层） ----------------
step("""static void SetConsoleMode(bool on) {
    if (g_consoleMode == on) return;
    g_consoleMode = on;
    SetLayout();
}""",
     """static void SetConsoleMode(bool on) {
    // 状态相同也要重排一次：历史上出现过「模式=控制台、网页层却被显示」的错位，
    // 点「工作台」标签时直接 return 会导致点了没反应（工作台打不开）。
    bool changed = (g_consoleMode != on);
    g_consoleMode = on;
    SetLayout();
    if (changed) RefreshTabBar();
}""", '#1b SetConsoleMode 幂等重排')

# ---------------- #1c SetLayout 控制台分支：隐藏所有前台标签，隐形标签摆屏外 ----------------
step("""        if (g_panelController) g_panelController->put_Bounds(RECT{0, 0, D(midW), D(h)});
        if (BrowserTab* t = ActiveTab(); t && t->controller) t->controller->put_IsVisible(FALSE);""",
     """        if (g_panelController) g_panelController->put_Bounds(RECT{0, 0, D(midW), D(h)});
        // 控制台模式：所有前台网页标签一律隐藏（不只当前标签），隐形巡检标签摆到屏幕外继续渲染
        for (auto& tt : g_tabs) {
            if (!tt.controller) continue;
            if (tt.hidden) {
                tt.controller->put_Bounds(RECT{ -20000, -20000, 2, 2 });
                tt.controller->put_IsVisible(TRUE);
            } else {
                tt.controller->put_IsVisible(FALSE);
            }
        }""", '#1c SetLayout 控制台分支')

# ---------------- #1d SetLayout 浏览分支：隐形标签始终摆屏外 ----------------
step("""        if (BrowserTab* t = ActiveTab(); t && t->controller) {
            t->controller->put_IsVisible(TRUE);
            if (!t->hidden) t->controller->put_Bounds(RECT{0, 0, D(midW), D(h)});
        }""",
     """        if (BrowserTab* t = ActiveTab(); t && t->controller) {
            t->controller->put_IsVisible(TRUE);
            if (!t->hidden) t->controller->put_Bounds(RECT{0, 0, D(midW), D(h)});
        }
        // 隐形巡检标签不许占内容区：统一摆到屏幕外
        for (auto& tt : g_tabs) {
            if (tt.hidden && tt.controller) tt.controller->put_Bounds(RECT{ -20000, -20000, 2, 2 });
        }""", '#1d SetLayout 浏览分支摆屏外')

# ---------------- #2 信息流开关未启用 → 不采集 ----------------
step("""static void RbOnContent(const std::string& raw, bool snap) {
    const std::string json = RbUnesc(raw);
    auto& C = AppCore::inst();""",
     """static void RbOnContent(const std::string& raw, bool snap) {
    // 右栏「启用」未勾选时一律不采集（历史行为：关掉后仍会入库，用户可见记录乱增）
    if (!g_streamEnabled) return;
    const std::string json = RbUnesc(raw);
    auto& C = AppCore::inst();""", '#2 采集受「启用」开关控制')

print('done part1')
