# -*- coding: utf-8 -*-
# p31: ① favicon 抓取改为"多候选、取最大"（解决 DPI 下图标被放大模糊）
#      ② 收藏面板弹层内的 favicon 偏移 DPI 化  ③ 启动时补抓小/缺图标的收藏 favicon
f = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = open(f, encoding='utf-8').read()
def rep(old, new, tag, n=1):
    global s
    c = s.count(old)
    assert c >= 1, 'anchor x0: %s' % tag
    s = s.replace(old, new)
    print('ok: %s x%d' % (tag, c))

# ① 弹层 favicon 偏移
rep('                    g.DrawImage(ic, (INT)ir.left + 6, (INT)cy - 8, 16, 16);',
    '                    g.DrawImage(ic, (INT)ir.left + D(6), (INT)cy - D(8), D(16), D(16));',
    'panel favicon')

# ② FetchIconAsync：多候选取最大
rep('''        auto dl = [&](const wchar_t* u) { return URLDownloadToFileW(nullptr, u, path.c_str(), 0, nullptr) == S_OK; };
        std::wstring site = L"https://" + u8to16(host) + L"/favicon.ico";
        bool ok = dl(site.c_str());
        if (ok) {
            WIN32_FILE_ATTRIBUTE_DATA fd = {};
            if (GetFileAttributesExW(path.c_str(), GetFileExInfoStandard, &fd)) {
                // 404 页面或空文件视为失败（HTML 页面通常较大/文本）
                if (fd.nFileSizeLow < 200 || fd.nFileSizeLow > 800000) ok = false;
            } else ok = false;
        }
        if (!ok) {  // 备用：http
            std::wstring site2 = L"http://" + u8to16(host) + L"/favicon.ico";
            dl(site2.c_str());
        }''',
    '''        // 高 DPI 需要更大图标：按分辨率优先探测多个候选，保留最大的一个
        // （仅抓 /favicon.ico 通常只有 16px，被放大到 40px 物理像素会明显模糊）
        std::wstring hostw = u8to16(host);
        const wchar_t* cands[] = {
            L"/apple-touch-icon.png", L"/apple-touch-icon-precomposed.png",
            L"/favicon-192x192.png", L"/favicon-96x96.png", L"/favicon-64x64.png",
            L"/favicon-48x48.png", L"/favicon-32x32.png", L"/favicon.ico"
        };
        std::wstring tmp = path + L".tmp";
        DWORD bestSize = 0;
        for (auto c : cands) {
            bool got = false;
            for (const wchar_t* scheme : { L"https://", L"http://" }) {
                DeleteFileW(tmp.c_str());
                std::wstring u = std::wstring(scheme) + hostw + c;
                if (URLDownloadToFileW(nullptr, u.c_str(), tmp.c_str(), 0, nullptr) != S_OK) continue;
                WIN32_FILE_ATTRIBUTE_DATA fd = {};
                if (!GetFileAttributesExW(tmp.c_str(), GetFileExInfoStandard, &fd)) continue;
                DWORD sz = fd.nFileSizeLow;
                if (sz < 300 || sz > 2000000) continue;      // 空文件/错误页/异常大
                got = true;
                if (sz > bestSize) {                         // 文件大小≈图标维度，取最大
                    bestSize = sz;
                    MoveFileExW(tmp.c_str(), path.c_str(), MOVEFILE_REPLACE_EXISTING);
                }
                break;
            }
            (void)got;
            if (bestSize >= 2500) break;                     // 已拿到高清图标，不再降级探测
        }
        DeleteFileW(tmp.c_str());''',
    'fetch best icon')

# ③ 启动时补抓（缺图标或缓存过小的收藏，错峰后台补抓，最多 24 个）
rep('''        SetTimer(g_hwnd, ID_ACC_TIMER, 5000, nullptr);  // 启动后自动刷新各平台登录态''',
    '''        SetTimer(g_hwnd, ID_ACC_TIMER, 5000, nullptr);  // 启动后自动刷新各平台登录态
        // 启动补抓收藏图标：缺图标或缓存的仍是小图（<2KB≈16px）→ 后台错峰重抓高清版
        {
            EnsureIconDir();
            int fired = 0;
            for (auto& b : AppCore::inst().listBookmarks()) {
                if (b.isFolder || b.url.empty() || fired >= 24) continue;
                std::wstring p = g_iconDir + L"bm_" + std::to_wstring(b.id) + L".ico";
                WIN32_FILE_ATTRIBUTE_DATA fd = {};
                bool small = true;
                if (GetFileAttributesExW(p.c_str(), GetFileExInfoStandard, &fd) && fd.nFileSizeLow >= 2000)
                    small = false;   // 已是大图，跳过
                if (!small) continue;
                int id = b.id; std::string url = b.url;
                std::thread([id, url]() {
                    Sleep(400 + (id % 12) * 350);   // 错峰，避免启动瞬间并发
                    FetchIconAsync(id, url);
                }).detach();
                fired++;
            }
            if (fired) MobileDebug(("icon: prefetch fired=" + std::to_string(fired)).c_str());
        }''',
    'startup icon prefetch')

open(f, 'w', encoding='utf-8', newline='').write(s)
print('p31 OK')
