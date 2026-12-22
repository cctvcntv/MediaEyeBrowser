# -*- coding: utf-8 -*-
"""p302: 网页截图改为「整页截图」——captureBeyondViewport + clip=整页内容尺寸
- 先 Page.getLayoutMetrics 取 cssContentSize（回退 contentSize）→ 再带 clip 截整页
- 超长页自动降采样（上限 16000 CSS px 高），避免内存爆掉
- 新增命令 capture_page（params.path 可选，供自动化/脚本调用；不带 path 走保存对话框）
"""
import io, sys

MAIN = r"D:\AIbrower\MediaEyeBrowser\main.cpp"
done = []


def patch(edits):
    s = io.open(MAIN, encoding="utf-8", newline="").read()
    for tag, old, new, cnt in edits:
        n = s.count(old)
        if n != cnt:
            print("[FAIL] %s 期望 %d 实际 %d\n  %r" % (tag, cnt, n, old[:140]))
            sys.exit(1)
        s = s.replace(old, new, cnt)
        done.append(tag)
    io.open(MAIN, "w", encoding="utf-8", newline="").write(s)


OLD = '''// 截取当前页面（先弹保存对话框 → CDP 截图 → 写入所选路径）
static void CapturePage() {
    BrowserTab* t = ActiveTab();
    if (!t || !t->webview) { ToastMsg("当前没有可截图的页面"); return; }
    std::wstring path;
    if (!AskSavePath(L"web_" + TimestampName() + L".png",
                     L"PNG 图片 (*.png)\\0*.png\\0所有文件 (*.*)\\0*.*\\0\\0", L"png", path))
        return;  // 用户取消
    RunCdp(t->webview.Get(), L"Page.captureScreenshot", L"{\\"format\\":\\"png\\",\\"fromSurface\\":true}",
        [path](HRESULT err, const std::wstring& json) {
            if (FAILED(err) || json.empty()) { ToastMsg("网页截图失败"); return; }
            std::string s = u16to8(json);
            // {"data":"<base64>"} → 取 data 值
            size_t p = s.find("\\"data\\":\\"");
            if (p == std::string::npos) { ToastMsg("网页截图失败(无数据)"); return; }
            p += 8;
            size_t q = s.find('"', p);
            std::string b64 = q == std::string::npos ? s.substr(p) : s.substr(p, q - p);
            if (SaveBase64ToPath(path, u8to16(b64)))
                ToastMsg("网页截图已保存：" + u16to8(path));
            else ToastMsg("网页截图保存失败");
        });
}'''

NEW = '''// 从 CDP 返回的 JSON 文本里取 "key":<number>
static double CdpNum(const std::string& s, const char* key) {
    std::string k = std::string("\\"") + key + "\\":";
    size_t p = s.find(k);
    if (p == std::string::npos) return -1;
    p += k.size();
    while (p < s.size() && (s[p] == ' ' || s[p] == '\\t')) p++;
    char* end = nullptr;
    double v = strtod(s.c_str() + p, &end);
    return (end && end != s.c_str() + p) ? v : -1;
}

// 截取当前页面（整页）：CDP 截图 → 写入路径
// 流程：Page.getLayoutMetrics 取整页内容尺寸 → captureScreenshot + clip + captureBeyondViewport
//      超长页（>16000 CSS px）等比降采样，避免位图过大
static const double kCaptureMaxH = 16000.0;

static void CapturePageTo(const std::wstring& path) {
    BrowserTab* t = ActiveTab();
    if (!t || !t->webview) { ToastMsg("当前没有可截图的页面"); return; }
    ComPtr<ICoreWebView2> wv = t->webview;
    auto saveShot = [path](HRESULT err, const std::wstring& json, int pw, int ph) {
        if (FAILED(err) || json.empty()) { ToastMsg("网页截图失败"); return; }
        std::string s = u16to8(json);
        size_t p = s.find("\\"data\\":\\"");
        if (p == std::string::npos) { ToastMsg("网页截图失败(无数据)"); return; }
        p += 8;
        size_t q = s.find('"', p);
        std::string b64 = q == std::string::npos ? s.substr(p) : s.substr(p, q - p);
        if (SaveBase64ToPath(path, u8to16(b64))) {
            std::string dim = (pw > 0 && ph > 0) ? ("（整页 " + std::to_string(pw) + "×" + std::to_string(ph) + "）") : "";
            ToastMsg("网页截图已保存" + dim + "：" + u16to8(path));
        } else {
            ToastMsg("网页截图保存失败");
        }
    };
    RunCdp(wv.Get(), L"Page.getLayoutMetrics", L"{}",
        [path, wv, saveShot](HRESULT err, const std::wstring& json) {
            double w = -1, h = -1;
            if (SUCCEEDED(err) && !json.empty()) {
                std::string s = u16to8(json);
                // 优先 cssContentSize（CSS 像素，不受缩放影响），否则 contentSize
                size_t p = s.find("\\"cssContentSize\\":");
                std::string sub = (p != std::string::npos) ? s.substr(p) : s;
                if (p == std::string::npos) { size_t q2 = s.find("\\"contentSize\\":"); if (q2 != std::string::npos) sub = s.substr(q2); }
                w = CdpNum(sub, "width");
                h = CdpNum(sub, "height");
            }
            if (w <= 0 || h <= 0) {   // 取不到尺寸：退回可视区截图
                RunCdp(wv.Get(), L"Page.captureScreenshot", L"{\\"format\\":\\"png\\",\\"fromSurface\\":true}",
                    [saveShot](HRESULT e2, const std::wstring& j2) { saveShot(e2, j2, 0, 0); });
                return;
            }
            if (w < 1) w = 1;
            if (h < 1) h = 1;
            double scale = 1.0;
            if (h > kCaptureMaxH) scale = kCaptureMaxH / h;     // 超长页等比缩小
            wchar_t cfg[512];
            swprintf(cfg, 512,
                     L"{\\"format\\":\\"png\\",\\"fromSurface\\":true,\\"captureBeyondViewport\\":true,"
                     L"\\"clip\\":{\\"x\\":0,\\"y\\":0,\\"width\\":%.2f,\\"height\\":%.2f,\\"scale\\":%.4f}}",
                     w, h, scale);
            int pw = (int)(w * scale + 0.5), ph = (int)(h * scale + 0.5);
            RunCdp(wv.Get(), L"Page.captureScreenshot", cfg,
                [saveShot, pw, ph](HRESULT e3, const std::wstring& j3) { saveShot(e3, j3, pw, ph); });
        });
}

static void CapturePage() {
    BrowserTab* t = ActiveTab();
    if (!t || !t->webview) { ToastMsg("当前没有可截图的页面"); return; }
    std::wstring path;
    if (!AskSavePath(L"web_" + TimestampName() + L".png",
                     L"PNG 图片 (*.png)\\0*.png\\0所有文件 (*.*)\\0*.*\\0\\0", L"png", path))
        return;  // 用户取消
    CapturePageTo(path);
}'''

patch([
    ("1 CapturePage 整页化", OLD, NEW, 1),
    ("2 capture_page 命令",
     '    } else if (cmd == "acc_export_cookies") {',
     '    } else if (cmd == "capture_page") {\n'
     '        std::string cp = P("path");\n'
     '        if (!cp.empty()) CapturePageTo(u8to16(cp));   // 自动化/脚本：直接指定输出路径\n'
     '        else CapturePage();\n'
     '    } else if (cmd == "acc_export_cookies") {', 1),
])
print("[OK] 应用 %d 处: %s" % (len(done), ", ".join(done)))
