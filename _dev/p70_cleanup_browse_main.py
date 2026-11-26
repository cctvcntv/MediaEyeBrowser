# -*- coding: utf-8 -*-
"""p70: 清理自动浏览 / 浏览方案 / 录制回放死代码（main.cpp）
每步独立落盘，断言唯一锚点。
"""
import io, re, sys

P = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(P, 'r', encoding='utf-8').read()
orig_len = len(s)


def rep(old, new, tag):
    global s
    n = s.count(old)
    if n != 1:
        print('[FAIL] %s: anchor count=%d' % (tag, n))
        sys.exit(1)
    s = s.replace(old, new)
    io.open(P, 'w', encoding='utf-8').write(s)
    print('[ok] %s (len=%d)' % (tag, len(s)))


def cut(start, end, tag):
    """删除 [start, end) 区间（end 锚点保留）"""
    global s
    i = s.find(start)
    if i < 0 or s.count(start) != 1:
        print('[FAIL] %s: start anchor count=%d' % (tag, s.count(start)))
        sys.exit(1)
    j = s.find(end, i + len(start))
    if j < 0:
        print('[FAIL] %s: end anchor not found' % tag)
        sys.exit(1)
    removed = s[i:j].count('\n')
    s = s[:i] + s[j:]
    io.open(P, 'w', encoding='utf-8').write(s)
    print('[ok] %s: removed %d lines (len=%d)' % (tag, removed, len(s)))


# ---------- 1. 宏与全局变量 ----------
rep("static const int kHotkeyBrowse = 0xC0A1;     // Ctrl+Alt+A 自动浏览启停（避开网页 Ctrl+A 全选）\n", "", 'kHotkeyBrowse')
rep("#define ID_BROWSE_START 6001\n#define ID_BROWSE_STOP 6002\n#define ID_BROWSE_MODE 6003\n", "", 'ID_BROWSE_* defines')
rep("#define ID_BROWSE_TIMER 5001\n", "", 'ID_BROWSE_TIMER')
rep("#define ID_RBOX_PLAY 7101\n#define ID_RBOX_REC 7102\n#define ID_RBOX_SAVE 7103\n", "", 'ID_RBOX_* defines')
rep("static int g_sensIdx = 0;                       // 轮换游标（ini: sens_idx）        // 录制/播放浏览动作（收藏与保存之间）",
    "static int g_sensIdx = 0;                       // 轮换游标（ini: sens_idx）", 'sensIdx comment')
rep("#define ID_TASK_START_TIMER 5012    // 任务：搜索结果就绪后开始下滑采集\n",
    "#define ID_TASK_START_TIMER 5012    // 任务：搜索结果就绪后开始下滑采集\n#define ID_TASK_SCROLL_TIMER 5013   // 任务：执行期每秒下滑一屏（滚动到底自动回顶循环）\n",
    'ID_TASK_SCROLL_TIMER')

# ---------- 2. 前向声明：只保留仍在用的 Rb* ----------
rep("""static void RbOnEvents(const std::string& json);
static void RbOnContent(const std::string& json, bool snap);
static void RbShowPlayMenu();
static void RbStartRecord();
static void RbStopRecord();
static void RbSaveRecording();
static void RbDrawIcon(HDC dc, RECT rc);
static void RbShowBox();
static void RbInjectContentWatch(ICoreWebView2* wv);
static void RbLoadSensWords();
static bool RbCopySensWord();
static void RbStartPlayback(const std::string& steps, bool loop);
static void RbUpdateBox();""",
    """static void RbOnContent(const std::string& json, bool snap);
static void RbDrawIcon(HDC dc, RECT rc);
static void RbInjectContentWatch(ICoreWebView2* wv);
static void RbLoadSensWords();
static bool RbCopySensWord();""", 'forward decls')

rep("""static bool IsAdLink(const std::string& s);
static void RbOnEvents(const std::string& json);
static void RbOnContent(const std::string& json, bool snap);""",
    """static bool IsAdLink(const std::string& s);
static void RbOnContent(const std::string& json, bool snap);""", 'dup decls 4427')

# ---------- 3. 拟人点读链接选择器 ----------
cut("// 候选内容链接（供拟人点读）：可视区内站内正文链接，避开导航/页脚/广告词",
    "static void RunCdp(ICoreWebView2* wv, const std::wstring& method, const std::wstring& params,",
    'kLinkPickJs')

# ---------- 4. Brw* 动作 + StopBrowse ----------
cut("// 键盘动作：真人常用 PageDown / PageUp / Home 翻页，而不是一直滚轮",
    "// 手机视图模拟：选了移动 UA 时", 'Brw* + StopBrowse')

# ---------- 5. 拟人游移 + BrowseTick + StartBrowse ----------
cut("// 拟人鼠标游移：光标在内容区内缓慢小步移动（模拟真人视线跟随）",
    "// ---------------- 标签管理 ----------------", 'BrowseTick + StartBrowse')

# ---------- 6. rec_evt 消息分发 ----------
rep('                        if (s.find(L"rec_evt") != std::wstring::npos) { RbOnEvents(u16to8(s)); return S_OK; }\n',
    "", 'rec_evt dispatch')

# ---------- 7. 导航完成时的站点方案套用 ----------
cut("                            // 页面加载型采集也要跟随站点方案：导航到已绑定方案的站点时先套用其参数，",
    "                            // 登录态自动检测：平台登录后", 'nav plan apply')

# ---------- 8. 入库闸门日志 ----------
rep("""                    "extract-store: storePosts=%d plan=%s id=%d core=%p title=%.24s",
                    C.storePosts ? 1 : 0, C.activePlanName.c_str(), C.activePlanId, (void*)&C, t.c_str());""",
    """                    "extract-store: storePosts=%d core=%p title=%.24s",
                    C.storePosts ? 1 : 0, (void*)&C, t.c_str());""", 'extract-store log')

# ---------- 9. BuildState：不再推送 bp / plans / actions ----------
cut('    Json bpj = Json::makeObj();', '    Json alsOut = Json::makeArr();', 'BuildState bp/plans/actions')

# ---------- 10. ini：删 SaveBrowseToIni，LoadBrowseFromIni 仅恢复入库开关 ----------
cut("static void SaveBrowseToIni() {", "static int LoadBrowseFromIni() {", 'SaveBrowseToIni')
rep("""    auto& bp = AppCore::inst().bp;
    bp.anthropo = ReadIniInt(all, "browse_anthropo", 1) != 0;
    bp.speed = ReadIniInt(all, "browse_speed", 1);
    bp.clickLinks = ReadIniInt(all, "browse_click", 1) != 0;
    bp.maxMin = ReadIniInt(all, "browse_maxmin", 5);
    bp.readSec = ReadIniInt(all, "browse_readsec", 4);
    bp.mouseMove = ReadIniInt(all, "browse_mouse", 1) != 0;
    AppCore::inst().storePosts = ReadIniInt(all, "browse_store", 0) != 0;""",
    """    // 自动浏览已下线：只保留"采集内容入库"开关（旧键 browse_store 兼容读取）
    AppCore::inst().storePosts = ReadIniInt(all, "browse_store", 0) != 0;""", 'LoadBrowseFromIni body')

# ---------- 11. sync_chrome 的 browse 推送 ----------
rep("""        SendPanel("acc_sync", st);
        SendPanel("browse", st);""",
    """        SendPanel("acc_sync", st);""", 'sync_chrome browse push')

# ---------- 12. 面板命令：start_browse / stop_browse / browse_set / plan_* / action_* / rec_* ----------
cut('    } else if (cmd == "start_browse") {', '    } else if (cmd == "clear_data") {', 'panel cmds')

# ---------- 13. 任务执行：改为轻量下滑采集 ----------
rep("""static void StartTaskBrowse() {
    KillTimer(g_hwnd, ID_TASK_START_TIMER);
    auto& C = AppCore::inst();
    if (C.browsing) return;
    C.storePosts = true;   // 采集任务必须入库（避免"刷不到信息"）
    StartBrowse(g_taskPlat.empty() ? "generic" : g_taskPlat);
    ToastMsg("任务执行中：" + g_taskPlat + (g_taskMode == "search" ? (" · 搜索「" + g_taskKw + "」") : " · 信息流") +
             " → 自动下滑采集（实时入库）");
    MobileDebug("task: browse started");
}""",
    """// 任务执行器（原「自动浏览引擎」唯一仍需要的部分）：
// 每秒下滑一屏，滚动到底自动回到页顶形成循环；每 3 拍提取一次当前页。
// 信息流开启时正文由内容采集器（content_snap/content_inc）持续追加，这里只负责"翻动"。
static bool g_taskBusy = false;      // 任务执行中（同一时刻只允许一个任务标签在跑）
static int g_taskTicks = 0;
static const int kTaskMaxTicks = 300;   // 单次任务上限 300 拍（5 分钟）

static const wchar_t* kTaskScrollJs =
    L"(() => { const d=document.documentElement;"
    L" if (innerHeight + scrollY >= d.scrollHeight - 80) window.scrollTo({top:0,behavior:'auto'});"
    L" else window.scrollBy({top: innerHeight*0.75, behavior:'smooth'}); return true; })()";

static void TaskScrollStop(const char* why) {
    g_taskBusy = false;
    KillTimer(g_hwnd, ID_TASK_SCROLL_TIMER);
    MobileDebug(why ? why : "task: stop");
}

static void TaskScrollTick() {
    if (!g_taskBusy) { KillTimer(g_hwnd, ID_TASK_SCROLL_TIMER); return; }
    BrowserTab* t = ActiveTab();
    if (!t || !t->webview || t->id != g_taskTabId) { TaskScrollStop("task: tab gone, stop"); return; }
    if (++g_taskTicks > kTaskMaxTicks) { TaskScrollStop("task: max ticks reached, stop"); return; }
    t->webview->ExecuteScript(kTaskScrollJs, nullptr);
    if (g_taskTicks % 3 == 0) {                 // 每 3 拍提取一次（滚动加载后的新内容）
        g_extractPlatform = g_taskPlat;
        g_extractCb = OnExtractResult;
        ExtractFromPage(t->webview.Get());
    }
}

static void StartTaskBrowse() {
    KillTimer(g_hwnd, ID_TASK_START_TIMER);
    auto& C = AppCore::inst();
    if (g_taskBusy) return;
    C.storePosts = true;   // 采集任务必须入库（避免"刷不到信息"）
    g_taskBusy = true;
    g_taskTicks = 0;
    SetTimer(g_hwnd, ID_TASK_SCROLL_TIMER, 1000, nullptr);
    ToastMsg("任务执行中：" + g_taskPlat + (g_taskMode == "search" ? (" · 搜索「" + g_taskKw + "」") : " · 信息流") +
             " → 自动下滑采集（实时入库）");
    MobileDebug("task: scroll started");
}""", 'StartTaskBrowse -> task engine')

rep("""    if (C.browsing) { ToastMsg("已有浏览在进行，任务将稍后执行"); return; }""",
    """    if (g_taskBusy) { ToastMsg("已有任务在执行，本次任务将稍后执行"); return; }""", 'StartTask busy guard')

# ---------- 14. 启动：不再加载浏览方案 ----------
rep("""        LoadBrowseFromIni();             // 恢复拟人浏览参数（兼容旧 ini）
        AppCore::inst().loadPlans();     // 多方案：读库（空库写入 4 套内置预设）
        if (const AppCore::BrowsePlan* dp = AppCore::inst().defaultPlan()) {
            AppCore::inst().bp = dp->p;  // 生效参数以默认方案为准
            AppCore::inst().activePlanId = dp->id;
            AppCore::inst().activePlanName = dp->name;
            MobileDebug(("bp-source: startup default=" + dp->name + " store=" + std::to_string(AppCore::inst().storePosts ? 1 : 0)).c_str());
        }""",
    """        LoadBrowseFromIni();             // 恢复采集入库开关（旧 ini 键 browse_store 兼容）""", 'startup plans')

# ---------- 15. 录制 / 回放模块 ----------
cut("// ==================== 录制 / 回放（浏览动作） ====================",
    "// 页面录制器：捕获点击/键盘/输入/滚动", 'rb statics')
cut("// 页面录制器：捕获点击/键盘/输入/滚动", "// 内容采集器：进入页面抓快照", 'kRecorderJs')
rep("""    COLORREF ink = (g_rbState == RB_REC) ? RGB(226, 74, 74)
                 : ((g_rbState == RB_PLAY) ? RGB(46, 160, 87) : g_chromeTextOn);""",
    """    COLORREF ink = g_chromeTextOn;   // 录制/回放已下线：图标常色""", 'RbDrawIcon ink')
cut("// ---- 功能框 ----", "// ---- 敏感词剪贴板", 'RbBox/RbShowBox')
cut("// 取“网页标签”（排除工作台面板自身，避免把录制器注入面板）",
    "static void RbOnContent(const std::string& raw, bool snap) {", 'Rb record/replay bodies')

# ---------- 16. 热键与右栏浏览控制按钮 ----------
rep("""        else if (wp == kHotkeyBrowse) {
            auto& C0 = AppCore::inst();
            if (C0.browsing) StopBrowse("自动浏览已停止（快捷键）");
            else {
                SetConsoleMode(false);                       // 若在工作台，先回浏览视图
                StartBrowse(C0.activePlatform.empty() ? "generic" : C0.activePlatform);
            }
        }
""", "", 'WM_HOTKEY browse')
rep("        if (false) RegisterHotKey(hwnd, kHotkeyBrowse, MOD_CONTROL | MOD_ALT, 'A');  // Ctrl+Alt+A 自动浏览启停\n",
    "", 'RegisterHotKey browse')
cut("        // 浏览控制区（右栏顶部）：自动浏览 / 停止 / 浏览方式",
    "        // 「启用」复选框：信息流获取总开关", 'right col browse buttons')

# ---------- 17. 右栏布局上移（原浏览控制行占 30px） ----------
rep("        int y2 = 64;                       // 流 ListView 顶（浏览控制区下方）",
    "        int y2 = 34;                       // 流 ListView 顶（标题行下方）", 'y2')
rep("        int lvH = (h - 64 - 40) / 2 - 16;  // 每个列表高度",
    "        int lvH = (h - 34 - 40) / 2 - 16;  // 每个列表高度", 'lvH')
rep("MW(clrB, midW + 158, top + 34, 62, 26, TRUE)", "MW(clrB, midW + 158, top + 4, 62, 26, TRUE)", 'clrB y')
rep("MW(lb1, 224, 34, rightW - 228, 26, TRUE)", "MW(lb1, 224, 4, rightW - 228, 26, TRUE)", 'lb1 y')
rep("MW(enB, midW + 4, top + 34, 62, 26, TRUE)", "MW(enB, midW + 4, top + 4, 62, 26, TRUE)", 'enB y')
rep("MW(aifB, midW + 68, top + 34, 86, 26, TRUE)", "MW(aifB, midW + 68, top + 4, 86, 26, TRUE)", 'aifB y')

# ---------- 18. WM_COMMAND：浏览按钮分支 ----------
cut("        // 右栏浏览控制（▶ 自动浏览 = 开始/停止切换）",
    "        // 信息流标签（右栏内标题）：不再响应展开/收缩", 'WM_COMMAND browse branches')

# ---------- 19. WM_TIMER ----------
rep("        if (wp == ID_RB_TIMER) { RbPlayTick(); return 0; }\n", "", 'ID_RB_TIMER')
rep("        if (wp == ID_BROWSE_TIMER) BrowseTick();\n", "", 'ID_BROWSE_TIMER')
rep("        if (wp == ID_TASK_START_TIMER) StartTaskBrowse();\n",
    "        if (wp == ID_TASK_START_TIMER) StartTaskBrowse();\n        if (wp == ID_TASK_SCROLL_TIMER) { TaskScrollTick(); return 0; }\n", 'task scroll timer')

# ---------- 20. 定时任务调度：browsing -> g_taskBusy ----------
rep("                if (!AppCore::inst().browsing) StartTask(dueId);",
    "                if (!g_taskBusy) StartTask(dueId);", 'dueTask guard')

io.open(P, 'w', encoding='utf-8').write(s)
print('---- done: %d -> %d bytes (removed %d lines approx)' % (orig_len, len(s), 0))
