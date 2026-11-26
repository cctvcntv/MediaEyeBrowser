# -*- coding: utf-8 -*-
"""p167: 重建 main.cpp 并一次性装回「自动刷屏 + 脚本管理」（修正版）

背景：p166 的括号配平替换误删了 main.cpp 约 4000 行（文件从 7952 行掉到 4282 行）。
本脚本从 p162 之前的备份恢复，再用「只插入不删除」的方式重新装上全部改动，
滚动脚本改用经 node --check 校验的干净实现。
"""
import io
import re
import shutil
import sys

ROOT = r'D:\AIbrower\MediaEyeBrowser'
MAIN = ROOT + r'\main.cpp'
BAK = ROOT + r'\_dev\main_before_p162.cpp'
JSF = ROOT + r'\_dev\chk\as_clean.js'

# ---------- 0) 恢复 ----------
shutil.copyfile(BAK, MAIN)
s = io.open(MAIN, 'r', encoding='utf-8', newline='').read()
print('[ok] 从备份恢复 main.cpp（%d 行）' % s.count('\n'))


def ins(anchor, add, tag, cnt=1):
    """在 anchor 之后插入（anchor 必须唯一）"""
    global s
    if s.count(anchor) != cnt:
        print('[FAIL] %s anchor=%d' % (tag, s.count(anchor)))
        sys.exit(1)
    s = s.replace(anchor, anchor + add, cnt)
    io.open(MAIN, 'w', encoding='utf-8', newline='').write(s)
    print('[ok] %s' % tag)


def rep(old, new, tag, cnt=1):
    global s
    if s.count(old) != cnt:
        print('[FAIL] %s anchor=%d' % (tag, s.count(old)))
        sys.exit(1)
    s = s.replace(old, new, cnt)
    io.open(MAIN, 'w', encoding='utf-8', newline='').write(s)
    print('[ok] %s' % tag)


# ---------- 1) 常量/全局 ----------
ins("""#define ID_STREAM_LIST 6101   // 实时信息流 ListView""",
    """
#define ID_AUTOSCROLL_TIMER 8102  // 自动刷屏定时器（500ms tick，按到期时间调度）""", '定时器 id')

ins("""static bool g_aiFilter = false;   // AI 过滤（勾选后采集内容经 LLM 剔除广告等无效信息再入流）""",
    """

// ---------------- 自动刷屏（自动键鼠）状态 ----------------
static bool   g_asRun = false;          // 是否正在刷屏
static double g_asInterval = 4.0;       // 基准间隔（秒）
static double g_asJitter   = 0.35;      // 间隔抖动比例（0~0.9）
static int    g_asStep     = 780;       // 单次滚动像素（基准）
static int    g_asDurMin   = 30;        // 计划时长（分钟；0=不限）
static double g_asPausePct = 0.12;      // 插入“阅读停顿”的概率
static int    g_asTabId    = 0;         // 目标标签 id
static DWORD  g_asStartTick = 0;
static DWORD  g_asNextDue  = 0;
static int    g_asScrolls  = 0;
static DWORD  g_asLastPush = 0;
static std::wstring g_asLastErr;""", '自动刷屏状态')

# ---------- 2) 滚动 JS（干净实现，node 已校验） ----------
js = io.open(JSF, encoding='utf-8').read().replace('STEPPX', '%d').rstrip('\n')
assert ')AS"' not in js

ENGINE = '''// ==================== 自动刷屏（自动键鼠）引擎 ====================
static void AutoScrollPushState(bool force = false);
static void AutoScrollScheduleNext();

// “像人”的一次滚动：距离抖动 → 先滚窗口，没动就找最外层可滚动容器，再兜底合成 wheel 事件
static std::wstring AutoScrollJs() {
    static const wchar_t* kAsJs = LR"AS(''' + js + ''')AS";
    wchar_t buf[2600];
    _snwprintf_s(buf, _TRUNCATE, kAsJs, g_asStep);
    return buf;
}

// 排下次到期：基准间隔 ± 抖动，并按概率插入“阅读停顿”（1.6~2.6 倍）
static void AutoScrollScheduleNext() {
    double j = g_asJitter;
    if (j < 0) j = 0;
    if (j > 0.9) j = 0.9;
    double r = (double)rand() / (double)RAND_MAX;
    double factor = 1.0 + (r * 2.0 - 1.0) * j;
    if (factor < 0.2) factor = 0.2;
    if (((double)rand() / RAND_MAX) < g_asPausePct) factor *= (1.6 + ((double)rand() / RAND_MAX));
    double iv = g_asInterval * factor;
    if (iv < 0.8) iv = 0.8;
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
    ToastMsg("已停止刷屏");
    if (HWND b = GetDlgItem(g_hwnd, ID_BTN_STREAM_CLEAR)) SetWindowTextW(b, L"开始刷屏");
}

static void AutoScrollStart() {
    if (g_asRun) return;
    BrowserTab* t = ActiveTab();
    if (!t || t->hidden || !t->webview) {
        t = nullptr;
        for (auto& tt : g_tabs) if (!tt.hidden && tt.webview) { t = &tt; break; }
    }
    if (!t || !t->webview) { ToastMsg("请先在标签页打开要刷的网站（抖音/快手/B站/小红书等）"); return; }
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
    ToastMsg("开始刷屏（可在工作台 · 自动键鼠 里调整参数）");
    if (HWND b = GetDlgItem(g_hwnd, ID_BTN_STREAM_CLEAR)) SetWindowTextW(b, L"停止刷屏");
}

static void AutoScrollTick() {
    if (!g_asRun) { KillTimer(g_hwnd, ID_AUTOSCROLL_TIMER); return; }
    DWORD now = GetTickCount();
    if (g_asDurMin > 0 && (now - g_asStartTick) >= (DWORD)g_asDurMin * 60000u) {
        AutoScrollStop("duration");
        return;
    }
    BrowserTab* t = nullptr;
    for (auto& tt : g_tabs) if (tt.id == g_asTabId) { t = &tt; break; }
    if (!t || !t->webview || t->hidden) { AutoScrollStop("tab gone"); return; }
    if ((long)(now - g_asNextDue) < 0) return;
    g_asScrolls++;
    const int seq = g_asScrolls;
    t->webview->ExecuteScript(AutoScrollJs().c_str(),
        Make<ScriptHandler>([seq](HRESULT hr, const std::wstring& jr) {
            // ret>0=本次滚动像素；-1=到底/滚不动；-2=脚本异常
            if (seq == 1 || seq % 10 == 0)
                MobileDebug(("autoscroll: scroll #" + std::to_string(seq) + " ret=" +
                             u16to8(jr).substr(0, 10)).c_str());
        }).Get());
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
    size_t sl = dir.find_last_of(L"\\\\/");
    dir = (sl != std::wstring::npos) ? dir.substr(0, sl + 1) : L"";
    return dir + L"tools\\\\MouseDash\\\\macros\\\\";
}
static bool MdSafeName(const std::string& in, std::wstring& out, std::string& err) {
    std::string n = in;
    while (!n.empty() && (n.back() == ' ' || n.back() == '\\t')) n.pop_back();
    while (!n.empty() && (n.front() == ' ' || n.front() == '\\t')) n.erase(n.begin());
    if (n.empty()) { err = "脚本名不能为空"; return false; }
    if (n.size() > 64) { err = "脚本名过长（≤64 字符）"; return false; }
    if (n.find("..") != std::string::npos || n.find('/') != std::string::npos ||
        n.find('\\\\') != std::string::npos || n.find(':') != std::string::npos) {
        err = "脚本名不允许包含路径字符"; return false;
    }
    static const char* bad = "<>|\\"?*";
    for (const char* pc = bad; *pc; ++pc)
        if (n.find(*pc) != std::string::npos) { err = "脚本名含非法字符"; return false; }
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
            int events = 0;
            if (FILE* f = _wfopen(full.c_str(), L"rb")) {
                char buf[8192]; size_t rd;
                while ((rd = fread(buf, 1, sizeof(buf), f)) > 0)
                    for (size_t i = 0; i < rd; i++) if (buf[i] == '{') events++;
                fclose(f);
            }
            ULARGE_INTEGER sz; sz.LowPart = fd.nFileSizeLow; sz.HighPart = fd.nFileSizeHigh;
            FILETIME ft = fd.ftLastWriteTime;
            ULARGE_INTEGER u; u.LowPart = ft.dwLowDateTime; u.HighPart = ft.dwHighDateTime;
            Json o = Json::makeObj();
            o.set("name", Json::makeStr(u16to8(fd.cFileName)));
            o.set("events", Json::makeNum(events));
            o.set("size", Json::makeNum((long long)sz.QuadPart));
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
    CreateDirectoryW(MdMacroDir().c_str(), nullptr);
    FILE* f = _wfopen(full.c_str(), L"wb");
    if (!f) { SendPanel("md_result", Json::makeStr("失败：无法写入（可能被鼠标大师占用）")); return; }
    fwrite(content.data(), 1, content.size(), f);
    fclose(f);
    SendPanel("md_result", Json::makeStr("已保存：" + u16to8(fn)));
    MdListScripts();
}
static void MdDeleteScript(const std::string& name) {
    std::wstring fn; std::string err;
    if (!MdSafeName(name, fn, err)) { SendPanel("md_result", Json::makeStr("失败：" + err)); return; }
    if (!DeleteFileW((MdMacroDir() + fn).c_str())) {
        SendPanel("md_result", Json::makeStr("失败：删除不了（不存在或被占用）")); return;
    }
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
    std::string txt;
    if (FILE* f = _wfopen((MdMacroDir() + fn).c_str(), L"rb")) {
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
ins("""// 右键“加入过滤词库”（网址或标题 → keywords type=filter）""", ENGINE, '引擎+脚本管理')

# ---------- 3) 面板命令 ----------
CMD = '''    } else if (cmd == "as_get") {
        AutoScrollPushState(true);
    } else if (cmd == "as_set") {
        double iv = PD("interval");
        double jt = PD("jitter");
        int stp = (int)PN("step"), dur = (int)PN("dur");
        if (iv >= 0.5 && iv <= 120) g_asInterval = iv;
        if (jt >= 0 && jt <= 0.9) g_asJitter = jt;
        if (stp >= 100 && stp <= 4000) g_asStep = stp;
        if (dur >= 0 && dur <= 1440) g_asDurMin = dur;
        SaveAutoScrollToIni();
        AutoScrollPushState(true);
        if (g_asRun) AutoScrollScheduleNext();
        SendPanel("md_result", Json::makeStr("刷屏参数已保存"));
    } else if (cmd == "as_start") {
        AutoScrollStart();
    } else if (cmd == "as_stop") {
        AutoScrollStop("panel");
    } else if (cmd == "md_list") {
        MdListScripts();
    } else if (cmd == "md_script") {
        MdReadScript(P("name"));
    } else if (cmd == "md_new") {
        MdWriteScript(P("name"), P("content").empty() ? std::string("[]") : P("content"), false);
    } else if (cmd == "md_save") {
        MdWriteScript(P("name"), P("content"), true);
    } else if (cmd == "md_del") {
        MdDeleteScript(P("name"));
    } else if (cmd == "md_rename") {
        MdRenameScript(P("name"), P("newName"));
'''
ins("""    } else if (cmd == "post_to_alert") {""", CMD, '面板命令', 1)

# PD 取值器（小数参数）
ins("""    auto PN = [&](const std::string& k) -> int {
        return (params && params->get(k)) ? (int)params->get(k)->num : 0;
    };""",
    """
    auto PD = [&](const std::string& k) -> double {       // 小数参数（间隔/抖动）必须按 double 取
        const Json* v = (params && params->get(k)) ? params->get(k) : nullptr;
        if (!v) return 0;
        if (!v->str.empty()) return atof(v->str.c_str());
        return v->num;
    };""", 'PD 取值器')

# ---------- 4) 定时器（插进既有 WM_TIMER 分支，避免重复 case 标签） ----------
ins("""    case WM_TIMER:
""", """        if (wp == ID_AUTOSCROLL_TIMER) { AutoScrollTick(); return 0; }
""", 'WM_TIMER 自动刷屏分支')

# ---------- 5) 右栏按钮：清空列表 → 开始/停止刷屏 ----------
rep("""        if (id == ID_BTN_STREAM_CLEAR) {
            // 清空实时信息列表：仅清内存流缓冲与列表视图（DB 已入库数据不受影响）
            AppCore::inst().streamBuf.clear();
            RefreshStreamList();
            SendPanel("posts", Json::makeArr());
            PushState();
            ToastMsg("已清空实时信息列表");
            return 0;
        }""",
    """        if (id == ID_BTN_STREAM_CLEAR) {
            // 「开始刷屏 / 停止刷屏」（原「清空列表」移到右栏右键菜单，仍在）
            if (g_asRun) AutoScrollStop("button");
            else AutoScrollStart();
            return 0;
        }""", '按钮命令 toggle')

rep("""                                 158, 34, 62, 26, hwnd, (HMENU)(INT_PTR)ID_BTN_STREAM_CLEAR, nullptr, nullptr);""",
    """                                 150, 34, 96, 26, hwnd, (HMENU)(INT_PTR)ID_BTN_STREAM_CLEAR, nullptr, nullptr);""",
    '按钮宽度')

rep("""        HWND clrR = CW(L"BUTTON", L"清空列表", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,""",
    """        HWND clrR = CW(L"BUTTON", L"开始刷屏", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,""",
    '按钮文案')

rep("""        if (clrB) { ShowWindow(clrB, SW_SHOW); MW(clrB, midW + 158, top + 4, 62, 26, TRUE); }""",
    """        if (clrB) { ShowWindow(clrB, SW_SHOW); MW(clrB, midW + 150, top + 4, 96, 26, TRUE); }""",
    '按钮布局')

rep("""    else if (id == ID_BTN_STREAM_CLEAR) return L"清空实时信息列表（不影响已入库数据）";""",
    """    else if (id == ID_BTN_STREAM_CLEAR) return L"开始/停止自动刷屏（参数在工作台 · 自动键鼠）";""",
    '按钮 tooltip')

# ---------- 6) 启动加载 + 缓存键 ----------
rep("""        ApplyTheme(LoadThemeFromIni());  // 恢复上次主题（面板 JS 会以 localStorage 同步并覆盖）""",
    """        ApplyTheme(LoadThemeFromIni());  // 恢复上次主题（面板 JS 会以 localStorage 同步并覆盖）
        LoadAutoScrollFromIni();         // 自动刷屏参数（间隔/抖动/步长/时长）""", '启动加载配置')

rep("""panel.html?v=20261106h""", """panel.html?v=20261106i""", '缓存键 → i')

print('done')
