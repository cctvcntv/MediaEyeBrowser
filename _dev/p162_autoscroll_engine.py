# -*- coding: utf-8 -*-
"""p162: 新增「自动刷屏（自动键鼠）」引擎 + 右栏按钮改为 开始/停止刷屏 + 面板命令
生产级要点：
- 单一定时器（500ms tick），按「下次到期时间」调度，带 ±抖动，避免机械节奏被风控识别；
- 每次滚动距离也抖动，并随机插入“阅读停顿”，模拟人；
- 计划时长到点自动停；标签被关闭/切走/应用退出都自动清理（KillTimer），不留悬挂定时器；
- 所有配置持久化到 mediaeye.ini，运行状态 1s 节流推面板；
- 全链路 try 保护 + 日志（mobile_debug.log），异常不会把主线程带崩；
- 脚本管理（MouseDash macros）做严格入参校验（禁路径穿越、限大小/数量）。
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


# ---------- 1) 常量与全局状态 ----------
step("""#define ID_STREAM_LIST 6101   // 实时信息流 ListView""",
     """#define ID_AUTOSCROLL_TIMER 8102  // 自动刷屏定时器（500ms tick，按到期时间调度）
#define ID_STREAM_LIST 6101   // 实时信息流 ListView""", '定时器 id')

step("""static bool g_aiFilter = false;   // AI 过滤（勾选后采集内容经 LLM 剔除广告等无效信息再入流）""",
     """static bool g_aiFilter = false;   // AI 过滤（勾选后采集内容经 LLM 剔除广告等无效信息再入流）

// ---------------- 自动刷屏（自动键鼠）状态 ----------------
static bool   g_asRun = false;          // 是否正在刷屏
static double g_asInterval = 4.0;       // 基准间隔（秒）
static double g_asJitter   = 0.35;      // 间隔抖动比例（0~0.9）
static int    g_asStep     = 780;       // 单次滚动像素（基准）
static int    g_asDurMin   = 30;        // 计划时长（分钟；0=不限）
static double g_asPausePct = 0.12;      // 插入“阅读停顿”的概率
static int    g_asTabId    = 0;         // 目标标签 id（0=跟随当前标签）
static DWORD  g_asStartTick = 0;        // 开始时间
static DWORD  g_asNextDue  = 0;         // 下次滚动到期 tick
static int    g_asScrolls  = 0;         // 已滚动次数
static DWORD  g_asLastPush = 0;         // 状态推送节流
static std::wstring g_asLastErr;        // 最近一次异常（面板可见）""", '自动刷屏状态')

# ---------- 2) 引擎实现（放在 RefreshStreamList 之后） ----------
anchor = """// 右键“加入过滤词库”（网址或标题 → keywords type=filter）"""
ENGINE = r'''// ==================== 自动刷屏（自动键鼠）引擎 ====================
static void AutoScrollPushState(bool force = false);

// 生成一次“像人”的滚动：距离抖动 + window.scrollBy + 合成 wheel 事件（兼容 swiper 型详情页）
static std::wstring AutoScrollJs() {
    wchar_t buf[1024];
    _snwprintf_s(buf, _TRUNCATE,
        L"(function(){try{"
        L"var step=%d*(0.85+Math.random()*0.30);"
        L"try{window.scrollBy({top:step,left:0,behavior:'smooth'});}catch(e){}"
        L"try{var t=document.scrollingElement||document.documentElement;if(t&&t.scrollTop>=0){} }catch(e){}"
        L"try{document.dispatchEvent(new WheelEvent('wheel',{deltaY:step,bubbles:true,cancelable:true}));}catch(e){}"
        L"try{var v=document.querySelector('[data-e2e=\"feed-active-video\"]');"
        L"if(v)v.dispatchEvent(new WheelEvent('wheel',{deltaY:step,bubbles:true,cancelable:true}));}catch(e){}"
        L"return step;}catch(e){return -1;}})()", g_asStep);
    return buf;
}

// 排下次到期时间：基准间隔 ± 抖动，并按概率插入“阅读停顿”（1.6~2.6 倍）
static void AutoScrollScheduleNext() {
    double j = g_asJitter;
    if (j < 0) j = 0;
    if (j > 0.9) j = 0.9;
    double r = (double)rand() / (double)RAND_MAX;      // 0..1
    double factor = 1.0 + (r * 2.0 - 1.0) * j;
    if (factor < 0.2) factor = 0.2;
    if (((double)rand() / RAND_MAX) < g_asPausePct) factor *= (1.6 + ((double)rand() / RAND_MAX) * 1.0);
    double iv = g_asInterval * factor;
    if (iv < 0.8) iv = 0.8;                            // 下限 0.8s，避免过密触发风控
    if (iv > 600) iv = 600;
    g_asNextDue = GetTickCount() + (DWORD)(iv * 1000.0);
}

static void AutoScrollStop(const char* reason) {
    if (!g_asRun) return;
    g_asRun = false;
    KillTimer(g_hwnd, ID_AUTOSCROLL_TIMER);
    MobileDebug((std::string("autoscroll: stop (") + (reason ? reason : "") + ") scrolls=" +
                 std::to_string(g_asScrolls) + " elapsed=" +
                 std::to_string((GetTickCount() - g_asStartTick) / 1000) + "s").c_str());
    AutoScrollPushState(true);
    ToastMsg(L"已停止刷屏");
    if (HWND b = GetDlgItem(g_hwnd, ID_BTN_STREAM_CLEAR)) SetWindowTextW(b, L"开始刷屏");
}

static void AutoScrollStart() {
    if (g_asRun) return;
    // 目标标签：优先当前标签，其次任一非隐形标签
    BrowserTab* t = ActiveTab();
    if (!t || t->hidden) {
        t = nullptr;
        for (auto& tt : g_tabs) if (!tt.hidden && tt.webview) { t = &tt; break; }
    }
    if (!t || !t->webview) { ToastMsg(L"请先在标签页打开要刷的网站（抖音/快手/B站/小红书等）"); return; }
    g_asTabId = t->id;
    g_asScrolls = 0;
    g_asStartTick = GetTickCount();
    g_asLastErr.clear();
    g_asRun = true;
    AutoScrollScheduleNext();
    SetTimer(g_hwnd, ID_AUTOSCROLL_TIMER, 500, nullptr);
    MobileDebug((std::string("autoscroll: start interval=") + std::to_string(g_asInterval) +
                 " jitter=" + std::to_string(g_asJitter) + " step=" + std::to_string(g_asStep) +
                 " durmin=" + std::to_string(g_asDurMin)).c_str());
    AutoScrollPushState(true);
    ToastMsg(L"开始刷屏（可在工作台 · 自动键鼠 里调整参数）");
    if (HWND b = GetDlgItem(g_hwnd, ID_BTN_STREAM_CLEAR)) SetWindowTextW(b, L"停止刷屏");
}

// 定时器回调：到期才滚，滚完排下一次；时长到点/标签消失自动停
static void AutoScrollTick() {
    if (!g_asRun) { KillTimer(g_hwnd, ID_AUTOSCROLL_TIMER); return; }
    DWORD now = GetTickCount();
    // 时长到点自动停（0 = 不限）
    if (g_asDurMin > 0 && (now - g_asStartTick) >= (DWORD)g_asDurMin * 60000u) {
        AutoScrollStop("duration");
        return;
    }
    // 目标标签还在吗
    BrowserTab* t = nullptr;
    for (auto& tt : g_tabs) if (tt.id == g_asTabId) { t = &tt; break; }
    if (!t || !t->webview || t->hidden) {
        AutoScrollStop("tab gone");
        g_asLastErr = L"目标标签已关闭，刷屏已停止";
        return;
    }
    if ((long)(now - g_asNextDue) < 0) return;          // 还没到点
    t->webview->ExecuteScript(AutoScrollJs().c_str(), nullptr);
    g_asScrolls++;
    AutoScrollScheduleNext();
    AutoScrollPushState();
}

static void AutoScrollPushState(bool force) {
    DWORD now = GetTickCount();
    if (!force && now - g_asLastPush < 900) return;
    g_asLastPush = now;
    Json o = Json::makeObj();
    o.set("on", Json::makeBool(g_asRun));
    o.set("interval", Json::makeNum(g_asInterval));
    o.set("jitter", Json::makeNum(g_asJitter));
    o.set("step", Json::makeNum(g_asStep));
    o.set("dur", Json::makeNum(g_asDurMin));
    o.set("scrolls", Json::makeNum(g_asScrolls));
    o.set("elapsed", Json::makeNum(g_asRun ? (int)((now - g_asStartTick) / 1000) : 0));
    o.set("err", Json::makeStr(u16to8(g_asLastErr)));
    SendPanel("autoscroll", o);
}

static void LoadAutoScrollFromIni() {
    std::string v;
    if (!(v = IniGetLine("as_interval")).empty()) { double d = atof(v.c_str()); if (d >= 0.5) g_asInterval = d; }
    if (!(v = IniGetLine("as_jitter")).empty())   { double d = atof(v.c_str()); if (d >= 0 && d <= 0.9) g_asJitter = d; }
    if (!(v = IniGetLine("as_step")).empty())     { int n = atoi(v.c_str()); if (n >= 100 && n <= 4000) g_asStep = n; }
    if (!(v = IniGetLine("as_dur")).empty())      { int n = atoi(v.c_str()); if (n >= 0 && n <= 1440) g_asDurMin = n; }
}
static void SaveAutoScrollToIni() {
    IniSetLine("as_interval", std::to_string(g_asInterval));
    IniSetLine("as_jitter", std::to_string(g_asJitter));
    IniSetLine("as_step", std::to_string(g_asStep));
    IniSetLine("as_dur", std::to_string(g_asDurMin));
}

// ==================== MouseDash 脚本（macros/*.json）管理 ====================
static std::wstring MdMacroDir() {
    wchar_t exe[MAX_PATH] = {};
    GetModuleFileNameW(nullptr, exe, MAX_PATH);
    std::wstring dir(exe);
    size_t sl = dir.find_last_of(L"\\/");
    dir = (sl != std::wstring::npos) ? dir.substr(0, sl + 1) : L"";
    return dir + L"tools\\MouseDash\\macros\\";
}
// 入参校验：只允许纯文件名（禁路径分隔符/上跳/非法字符），自动补 .json
static bool MdSafeName(const std::string& in, std::wstring& out, std::string& err) {
    std::string n = in;
    while (!n.empty() && (n.back() == ' ' || n.back() == '\t')) n.pop_back();
    while (!n.empty() && (n.front() == ' ' || n.front() == '\t')) n.erase(n.begin());
    if (n.empty()) { err = "脚本名不能为空"; return false; }
    if (n.size() > 64) { err = "脚本名过长（≤64 字符）"; return false; }
    if (n.find("..") != std::string::npos || n.find('/') != std::string::npos ||
        n.find('\\') != std::string::npos || n.find(':') != std::string::npos) {
        err = "脚本名不允许包含路径字符"; return false;
    }
    static const char* bad = "<>|\"?*";
    for (char c : bad) if (n.find(c) != std::string::npos) { err = "脚本名含非法字符"; return false; }
    if (n.size() < 5 || n.compare(n.size() - 5, 5, ".json") != 0) n += ".json";
    out = u8to16(n);
    return true;
}
static void MdListScripts() {
    Json arr = Json::makeArr();
    std::wstring dir = MdMacroDir();
    WIN32_FIND_DATAW fd;
    HANDLE h = FindFirstFileW((dir + L"*.json").c_str(), &fd);
    if (h != INVALID_HANDLE_VALUE) {
        do {
            if (fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) continue;
            std::wstring full = dir + fd.cFileName;
            // 事件数：快速统计文件里的 '{' 个数（macros 是事件数组 JSON）
            int events = 0;
            if (FILE* f = _wfopen(full.c_str(), L"rb")) {
                char buf[8192];
                size_t rd;
                while ((rd = fread(buf, 1, sizeof(buf), f)) > 0)
                    for (size_t i = 0; i < rd; i++) if (buf[i] == '{') events++;
                fclose(f);
            }
            ULARGE_INTEGER sz; sz.LowPart = fd.nFileSizeLow; sz.HighPart = fd.nFileSizeHigh;
            Json o = Json::makeObj();
            o.set("name", Json::makeStr(u16to8(fd.cFileName)));
            o.set("events", Json::makeNum(events));
            o.set("size", Json::makeNum((long long)sz.QuadPart));
            FILETIME ft = fd.ftLastWriteTime;
            ULARGE_INTEGER u; u.LowPart = ft.dwLowDateTime; u.HighPart = ft.dwHighDateTime;
            o.set("mtime", Json::makeNum((long long)((u.QuadPart / 10000000ULL) - 11644473600ULL)));
            arr.push(o);
        } while (FindNextFileW(h, &fd));
        FindClose(h);
    }
    SendPanel("md_scripts", arr);
}
static void MdWriteScript(const std::string& name, const std::string& content, bool overwrite) {
    std::wstring fn; std::string err;
    if (!MdSafeName(name, fn, err)) { SendPanel("md_result", Json::makeStr("失败：" + err)); return; }
    std::wstring full = MdMacroDir() + fn;
    if (!overwrite && GetFileAttributesW(full.c_str()) != INVALID_FILE_ATTRIBUTES) {
        SendPanel("md_result", Json::makeStr("失败：同名脚本已存在")); return;
    }
    if (content.size() > 4 * 1024 * 1024) { SendPanel("md_result", Json::makeStr("失败：脚本过大（>4MB）")); return; }
    CreateDirectoryW((MdMacroDir()).c_str(), nullptr);
    FILE* f = _wfopen(full.c_str(), L"wb");
    if (!f) { SendPanel("md_result", Json::makeStr("失败：无法写入文件（可能被占用）")); return; }
    fwrite(content.data(), 1, content.size(), f);
    fclose(f);
    SendPanel("md_result", Json::makeStr("已保存：" + u16to8(fn)));
    MdListScripts();
}
static void MdDeleteScript(const std::string& name) {
    std::wstring fn; std::string err;
    if (!MdSafeName(name, fn, err)) { SendPanel("md_result", Json::makeStr("失败：" + err)); return; }
    std::wstring full = MdMacroDir() + fn;
    if (!DeleteFileW(full.c_str())) { SendPanel("md_result", Json::makeStr("失败：删除不了（不存在或被占用）")); return; }
    SendPanel("md_result", Json::makeStr("已删除：" + u16to8(fn)));
    MdListScripts();
}
static void MdRenameScript(const std::string& name, const std::string& newName) {
    std::wstring a, b; std::string err;
    if (!MdSafeName(name, a, err) || !MdSafeName(newName, b, err)) {
        SendPanel("md_result", Json::makeStr("失败：" + err)); return;
    }
    std::wstring fa = MdMacroDir() + a, fb = MdMacroDir() + b;
    if (GetFileAttributesW(fb.c_str()) != INVALID_FILE_ATTRIBUTES) {
        SendPanel("md_result", Json::makeStr("失败：目标名已存在")); return;
    }
    if (!MoveFileW(fa.c_str(), fb.c_str())) { SendPanel("md_result", Json::makeStr("失败：重命名失败")); return; }
    SendPanel("md_result", Json::makeStr("已重命名：" + u16to8(a) + " → " + u16to8(b)));
    MdListScripts();
}
static void MdReadScript(const std::string& name) {
    std::wstring fn; std::string err;
    if (!MdSafeName(name, fn, err)) { SendPanel("md_result", Json::makeStr("失败：" + err)); return; }
    std::wstring full = MdMacroDir() + fn;
    std::string txt;
    if (FILE* f = _wfopen(full.c_str(), L"rb")) {
        char buf[8192]; size_t rd;
        while ((rd = fread(buf, 1, sizeof(buf), f)) > 0) txt.append(buf, rd);
        fclose(f);
    } else { SendPanel("md_result", Json::makeStr("失败：读不到脚本")); return; }
    if (txt.size() > 300000) txt = txt.substr(0, 300000);
    Json o = Json::makeObj();
    o.set("name", Json::makeStr(u16to8(fn)));
    o.set("content", Json::makeStr(txt));
    SendPanel("md_script", o);
}

'''
step(anchor, ENGINE + anchor, '自动刷屏引擎 + 脚本管理')
print('part1 done')
