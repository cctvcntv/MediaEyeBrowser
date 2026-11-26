# -*- coding: utf-8 -*-
"""p174: ① 右栏三按钮间距再缩 2/3 ② 新增 md_play（在当前标签用 CDP 试运行脚本步骤）

步骤 JSON（与鼠标大师共用同一份文件）：
  {"type":"move","x":..,"y":..,"dur":ms,"time":sec}
  {"type":"click|dblclick|rclick","x":..,"y":..,"time":sec}
  {"type":"scroll","dx":..,"dy":..,"time":sec}
  {"type":"key","key":"enter","time":sec}
  {"type":"text","text":"...","time":sec}
  {"type":"wait","time":sec}
  {"type":"goto","text":"https://...","time":sec}
time = 该步开始前的等待秒数（鼠标大师录制格式也是 time，兼容）
"""
import io
import sys

MAIN = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(MAIN, 'r', encoding='utf-8', newline='').read()


def rep(old, new, tag, cnt=1):
    global s
    if s.count(old) != cnt:
        print('[FAIL] %s count=%d' % (tag, s.count(old)))
        sys.exit(1)
    s = s.replace(old, new, cnt)
    io.open(MAIN, 'w', encoding='utf-8', newline='').write(s)
    print('[ok] %s' % tag)


# ---------------- ① 间距再缩 2/3 ----------------
rep("        const int hh = 26, gapH = D(3);   // 间隔收紧，避免「开始刷屏」压到右侧「实时信息」标签",
    "        const int hh = 26, gapH = D(1);   // 间隔已收到最小（1px），按钮文字间不再留白",
    '按钮间距 3 → 1')
rep("    int w = 29 + tw + 6;\n    return w < 44 ? 44 : w;",
    "    int w = 29 + tw + 4;\n    return w < 44 ? 44 : w;", '复选框内边距 6→4')
rep("            int w = UnD(MeasPhys(bf ? bf : GetFontBm(), txt)) + 18;   // 左右各 9 设计像素内边距",
    "            int w = UnD(MeasPhys(bf ? bf : GetFontBm(), txt)) + 14;   // 左右各 7 设计像素内边距",
    '按钮内边距 18→14')

# ---------------- ② md_play 引擎 ----------------
rep("""// ==================== 自动刷屏（自动键鼠）引擎 ====================""",
    """// ==================== 脚本试运行（在当前标签用 CDP 回放动作） ====================
#define ID_MDPLAY_TIMER 8113
static std::vector<Json> g_mdSteps;
static int   g_mdIdx = -1;
static DWORD g_mdNextAt = 0;
static bool  g_mdPlaying = false;

static void MdPlayStop(const char* why) {
    if (g_mdPlaying) KillTimer(g_hwnd, ID_MDPLAY_TIMER);
    g_mdPlaying = false;
    g_mdIdx = -1;
    g_mdSteps.clear();
    MobileDebug((std::string("mdplay: stop (") + why + ")").c_str());
    Json o = Json::makeObj();
    o.set("on", Json::makeBool(false));
    o.set("why", Json::makeStr(why));
    SendPanel("md_play", o);
}

// 常用按键 → CDP 的 key/code/vk
static void MdKeyParams(const std::string& k0, std::wstring& key, std::wstring& code, int& vk) {
    std::string k = k0;
    for (auto& c : k) c = (char)tolower((unsigned char)c);
    if (k == "enter" || k == "return") { key = L"Enter"; code = L"Enter"; vk = 13; return; }
    if (k == "tab") { key = L"Tab"; code = L"Tab"; vk = 9; return; }
    if (k == "esc" || k == "escape") { key = L"Escape"; code = L"Escape"; vk = 27; return; }
    if (k == "space" || k == " ") { key = L" "; code = L"Space"; vk = 32; return; }
    if (k == "backspace") { key = L"Backspace"; code = L"Backspace"; vk = 8; return; }
    if (k == "delete" || k == "del") { key = L"Delete"; code = L"Delete"; vk = 46; return; }
    if (k == "up") { key = L"ArrowUp"; code = L"ArrowUp"; vk = 38; return; }
    if (k == "down") { key = L"ArrowDown"; code = L"ArrowDown"; vk = 40; return; }
    if (k == "left") { key = L"ArrowLeft"; code = L"ArrowLeft"; vk = 37; return; }
    if (k == "right") { key = L"ArrowRight"; code = L"ArrowRight"; vk = 39; return; }
    if (k == "home") { key = L"Home"; code = L"Home"; vk = 36; return; }
    if (k == "end") { key = L"End"; code = L"End"; vk = 35; return; }
    if (k == "pageup") { key = L"PageUp"; code = L"PageUp"; vk = 33; return; }
    if (k == "pagedown") { key = L"PageDown"; code = L"PageDown"; vk = 34; return; }
    if (k.size() == 1) {
        wchar_t ch = (wchar_t)k[0];
        key = std::wstring(1, ch);
        if (ch >= 'a' && ch <= 'z') { code = L"Key"; code += (wchar_t)toupper(ch); vk = toupper(ch); return; }
        if (ch >= '0' && ch <= '9') { code = L"Digit"; code += ch; vk = ch; return; }
        code = L"";
        vk = (int)ch;
        return;
    }
    key = u8to16(k0); code = L""; vk = 0;
}

static void MdDispatchStep(const Json& st) {
    BrowserTab* t = ActiveTab();
    if (!t || !t->webview) return;
    std::string type = st.get("type") ? st.get("type")->str : "";
    auto num = [&](const char* k) -> int {
        const Json* v = st.get(k);
        if (!v) return 0;
        return v->type == Json::NUM ? (int)v->num : atoi(v->str.c_str());
    };
    auto str = [&](const char* k) -> std::string {
        const Json* v = st.get(k);
        return v ? v->str : "";
    };
    if (type == "goto") {
        std::string u = str("text");
        if (u.rfind("http", 0) != 0) return;                 // 只允许 http(s)，防注入
        t->webview->Navigate(u8to16(u).c_str());
        return;
    }
    if (type == "move") {
        std::string p = "{\\"type\\":\\"mouseMoved\\",\\"x\\":" + std::to_string(num("x")) +
                        ",\\"y\\":" + std::to_string(num("y")) + "}";
        RunCdp(t->webview.Get(), L"Input.dispatchMouseEvent", u8to16(p), [](HRESULT, const std::wstring&) {});
        return;
    }
    if (type == "click" || type == "dblclick" || type == "rclick") {
        const wchar_t* btn = (type == "rclick") ? L"right" : L"left";
        int clicks = (type == "dblclick") ? 2 : 1;
        int x = num("x"), y = num("y");
        for (int i = 1; i <= clicks; i++) {
            wchar_t down[256], up[256];
            _snwprintf_s(down, _TRUNCATE,
                         L"{\\"type\\":\\"mousePressed\\",\\"x\\":%d,\\"y\\":%d,\\"button\\":\\"%s\\",\\"clickCount\\":%d}",
                         x, y, btn, i);
            _snwprintf_s(up, _TRUNCATE,
                         L"{\\"type\\":\\"mouseReleased\\",\\"x\\":%d,\\"y\\":%d,\\"button\\":\\"%s\\",\\"clickCount\\":%d}",
                         x, y, btn, i);
            RunCdp(t->webview.Get(), L"Input.dispatchMouseEvent", down, [](HRESULT, const std::wstring&) {});
            RunCdp(t->webview.Get(), L"Input.dispatchMouseEvent", up, [](HRESULT, const std::wstring&) {});
        }
        return;
    }
    if (type == "scroll") {
        wchar_t p[256];
        _snwprintf_s(p, _TRUNCATE,
                     L"{\\"type\\":\\"mouseWheel\\",\\"x\\":400,\\"y\\":300,\\"deltaX\\":%d,\\"deltaY\\":%d}",
                     num("dx"), num("dy"));
        RunCdp(t->webview.Get(), L"Input.dispatchMouseEvent", p, [](HRESULT, const std::wstring&) {});
        return;
    }
    if (type == "key") {
        std::wstring k, code; int vk = 0;
        MdKeyParams(str("key"), k, code, vk);
        if (k.empty()) return;
        std::wstring p = L"{\\"type\\":\\"rawKeyDown\\",\\"key\\":\\"" + k + L"\\",\\"windowsVirtualKeyCode\\":" +
                         std::to_wstring(vk) + L"}";
        RunCdp(t->webview.Get(), L"Input.dispatchKeyEvent", p, [](HRESULT, const std::wstring&) {});
        std::wstring p2 = L"{\\"type\\":\\"keyUp\\",\\"key\\":\\"" + k + L"\\",\\"windowsVirtualKeyCode\\":" +
                          std::to_wstring(vk) + L"}";
        RunCdp(t->webview.Get(), L"Input.dispatchKeyEvent", p2, [](HRESULT, const std::wstring&) {});
        return;
    }
    if (type == "text") {
        std::string txt = str("text");
        if (txt.empty()) return;
        std::string p = "{\\"text\\":" + Json::makeStr(txt).dump() + "}";
        RunCdp(t->webview.Get(), L"Input.insertText", u8to16(p), [](HRESULT, const std::wstring&) {});
        return;
    }
    // wait / 未知类型：只吃延时，不做动作
}

static void MdPlayTick() {
    if (!g_mdPlaying) { KillTimer(g_hwnd, ID_MDPLAY_TIMER); return; }
    DWORD now = GetTickCount();
    if ((long)(now - g_mdNextAt) < 0) return;
    if (g_mdIdx >= (int)g_mdSteps.size()) { MdPlayStop("done"); return; }
    const Json& st = g_mdSteps[g_mdIdx];
    MdDispatchStep(st);
    MobileDebug(("mdplay: step #" + std::to_string(g_mdIdx + 1) + "/" +
                 std::to_string((int)g_mdSteps.size()) + " " +
                 (st.get("type") ? st.get("type")->str : "?")).c_str());
    Json o = Json::makeObj();
    o.set("on", Json::makeBool(true));
    o.set("idx", Json::makeNum(g_mdIdx + 1));
    o.set("total", Json::makeNum((long long)g_mdSteps.size()));
    SendPanel("md_play", o);
    g_mdIdx++;
    if (g_mdIdx >= (int)g_mdSteps.size()) { g_mdNextAt = now + 60; return; }
    const Json& nx = g_mdSteps[g_mdIdx];
    double tsec = 0;
    if (const Json* v = nx.get("time")) tsec = (v->type == Json::NUM) ? v->num : atof(v->str.c_str());
    if (tsec < 0) tsec = 0;
    if (tsec > 600) tsec = 600;                     // 单步延时上限 10 分钟，防呆
    g_mdNextAt = now + (DWORD)(tsec * 1000.0);
}

static void MdPlayStart(const std::string& content) {
    MdPlayStop("restart");
    Json arr = Json::parse(content);
    if (arr.type != Json::ARR) { SendPanel("md_result", Json::makeStr("失败：脚本不是步骤数组")); return; }
    g_mdSteps = arr.arr;
    if (g_mdSteps.size() > 500) g_mdSteps.resize(500);
    if (g_mdSteps.empty()) { SendPanel("md_result", Json::makeStr("失败：脚本没有步骤")); return; }
    g_mdIdx = 0;
    g_mdPlaying = true;
    double t0 = 0;
    if (const Json* v = g_mdSteps[0].get("time")) t0 = (v->type == Json::NUM) ? v->num : atof(v->str.c_str());
    if (t0 < 0) t0 = 0; if (t0 > 600) t0 = 600;
    g_mdNextAt = GetTickCount() + (DWORD)(t0 * 1000.0);
    SetTimer(g_hwnd, ID_MDPLAY_TIMER, 60, nullptr);
    MobileDebug(("mdplay: start steps=" + std::to_string((int)g_mdSteps.size())).c_str());
}

// ==================== 自动刷屏（自动键鼠）引擎 ====================""",
    'md_play 引擎')

# WM_TIMER 分支
rep("""            if (wp == ID_AUTOSCROLL_TIMER) { AutoScrollTick(); return 0; }""",
    """            if (wp == ID_AUTOSCROLL_TIMER) { AutoScrollTick(); return 0; }
            if (wp == ID_MDPLAY_TIMER) { MdPlayTick(); return 0; }""",
    'WM_TIMER 分派 md_play')

# 命令分支
rep("""    } else if (cmd == "md_del") {
        MdDeleteScript(P("name"));""",
    """    } else if (cmd == "md_play") {
        MdPlayStart(P("content"));
    } else if (cmd == "md_play_stop") {
        MdPlayStop("panel");
    } else if (cmd == "md_del") {
        MdDeleteScript(P("name"));""",
    'md_play 命令')

print('done')
