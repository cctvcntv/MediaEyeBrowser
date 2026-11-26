# -*- coding: utf-8 -*-
m = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = open(m, encoding='utf-8').read()
def rep(old, new, tag):
    global s
    assert s.count(old) == 1, 'anchor x%d: %s' % (s.count(old), tag)
    s = s.replace(old, new)
    print('ok:', tag)

rep('static const wchar_t* kAppTitle = L"舆情AI安全浏览器";   // 程序名（窗口标题/单实例窗口匹配/属性一致）',
    '''static const wchar_t* kAppTitle = L"舆情AI安全浏览器";   // 程序名（窗口标题/单实例窗口匹配/属性一致）

// ---- 高 DPI 清晰度：进程保持 DPI 不感知（既有布局尺寸不变），
//      原生控件靠 manifest 的 gdiScaling 按物理 DPI 绘制，WebView2 靠 RasterizationScale 高清渲染 ----
static int g_hostScalePct = 100;                     // 宿主缩放百分比（250 = 250%）
static double HostRasterScale() { return g_hostScalePct / 100.0; }''',
    '1 helper')

rep('''    wcscpy_s(g_userData, (dir + L"webview2-data").c_str());''',
    '''    wcscpy_s(g_userData, (dir + L"webview2-data").c_str());

    // 探测宿主缩放倍率：物理分辨率 / 逻辑桌面宽（未感知进程下 GetSystemMetrics 返回逻辑值）
    {
        DEVMODEW dm = {};
        dm.dmSize = sizeof(dm);
        if (EnumDisplaySettingsW(nullptr, ENUM_CURRENT_SETTINGS, &dm) && dm.dmPelsWidth > 0) {
            int lw = GetSystemMetrics(SM_CXSCREEN);
            if (lw > 0) {
                int p = (int)((long long)dm.dmPelsWidth * 100 / lw);
                if (p >= 100 && p <= 500) g_hostScalePct = p;
            }
        }
    }''',
    '2 detect')

rep('''                RECT rc;
                GetClientRect(g_contentHost, &rc);
                c->put_Bounds(rc);''',
    '''                c->put_RasterizationScale(HostRasterScale());  // 网页内容按物理像素高清渲染（消除位图拉伸模糊）
                RECT rc;
                GetClientRect(g_contentHost, &rc);
                c->put_Bounds(rc);''',
    '3 tab raster')

rep('''        g_panelController = c;
        c->get_CoreWebView2(&g_panelWebview);''',
    '''        g_panelController = c;
        c->put_RasterizationScale(HostRasterScale());  // 控制台面板按物理像素高清渲染
        c->get_CoreWebView2(&g_panelWebview);''',
    '4 panel raster')

open(m, 'w', encoding='utf-8', newline='').write(s)
print('main.cpp patched OK')
