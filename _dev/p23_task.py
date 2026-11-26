# -*- coding: utf-8 -*-
# p23: 任务中心真正执行（打开平台→[搜索注入]→拟人下滑采集入库）+ 调度/手动执行修复
m = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = open(m, encoding='utf-8').read()
def rep(old, new, tag):
    global s
    assert s.count(old) == 1, 'anchor x%d: %s' % (s.count(old), tag)
    s = s.replace(old, new)
    print('ok:', tag)

# 1) 新定时器 id
rep('#define ID_TASK_TIMER 5002',
    '#define ID_TASK_TIMER 5002\n#define ID_TASK_INJECT_TIMER 5011   // 任务：页面加载后注入搜索关键词\n#define ID_TASK_START_TIMER 5012    // 任务：搜索结果就绪后开始下滑采集',
    '1 timer ids')

# 2) 任务执行实现块（放在「面板命令处理」之前；ToastMsg 已在 3687 前向声明）
task_block = '''// ---------------- 任务执行（打开平台 → [搜索关键词] → 拟人下滑采集入库） ----------------
static std::string g_taskKw, g_taskPlat, g_taskMode;
static int g_taskId = 0, g_taskTabId = 0;
static bool g_taskFallbackUsed = false;

static std::string UrlEncodeU8(const std::string& s) {
    static const char* hex = "0123456789ABCDEF";
    std::string out;
    for (unsigned char c : s) {
        if ((c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') ||
            c == '-' || c == '_' || c == '.' || c == '~') out.push_back((char)c);
        else { out.push_back('%'); out.push_back(hex[c >> 4]); out.push_back(hex[c & 15]); }
    }
    return out;
}

// 平台搜索结果页 URL（搜索框注入失败时的兜底）
static std::string SearchUrlFor(const std::string& plat, const std::string& kw) {
    if (kw.empty()) return "";
    std::string q = UrlEncodeU8(kw);
    if (plat == "douyin")      return "https://www.douyin.com/search/" + q;
    if (plat == "bilibili")    return "https://search.bilibili.com/all?keyword=" + q;
    if (plat == "weibo")       return "https://s.weibo.com/weibo?q=" + q;
    if (plat == "xiaohongshu") return "https://www.xiaohongshu.com/search_result?keyword=" + q;
    if (plat == "toutiao")     return "https://so.toutiao.com/search?keyword=" + q;
    if (plat == "zhihu")       return "https://www.zhihu.com/search?type=content&q=" + q;
    if (plat == "kuaishou")    return "https://www.kuaishou.com/search/video?searchKey=" + q;
    if (plat == "baidu")       return "https://www.baidu.com/s?wd=" + q;
    if (plat == "tieba")       return "https://tieba.baidu.com/f/search/res?qw=" + q;
    return "";
}

// JS 单引号字符串转义
static std::string JsQuote(const std::string& s) {
    std::string o = "'";
    for (char c : s) {
        if (c == '\\\\') o += "\\\\\\\\";
        else if (c == '\\'') o += "\\\\'";
        else if (c == '\\n' || c == '\\r' || c == '\\t') o += ' ';
        else o += c;
    }
    return o + "'";
}

// 首页搜索框注入脚本（多选择器 + 原生 setter + Enter + 搜索按钮兜底），返回 'OK'/'NOSEARCH'
static std::wstring BuildSearchJs(const std::string& kw) {
    std::string js =
        "(()=>{try{const kw=" + JsQuote(kw) + ";"
        "const sels=['input[data-e2e=\\"searchbar-input\\"]','input[type=search]','input[placeholder*=\\"搜索\\"]','input[placeholder*=\\"搜\\"]',"
        "'input[name=q]','input[name=keyword]','input[aria-label*=\\"搜索\\"]','#searchbox input','.search-input input','input#kw',"
        "'input[placeholder*=\\"Search\\"]','input[aria-label*=\\"Search\\"]'];"
        "let el=null;for(const s of sels){const n=document.querySelector(s);if(n&&n.offsetParent!==null){el=n;break;}}"
        "if(!el){const all=[...document.querySelectorAll('input')];el=all.find(x=>x.offsetParent!==null&&/search|搜索|搜/i.test((x.placeholder||'')+(x.name||'')+(x.id||'')))||null;}"
        "if(!el)return 'NOSEARCH';"
        "el.focus();"
        "const setter=Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype,'value').set;"
        "setter.call(el,kw);"
        "el.dispatchEvent(new Event('input',{bubbles:true}));"
        "el.dispatchEvent(new Event('change',{bubbles:true}));"
        "[['keydown'],['keypress'],['keyup']].forEach(a=>el.dispatchEvent(new KeyboardEvent(a[0],{key:'Enter',code:'Enter',keyCode:13,which:13,bubbles:true,cancelable:true})));"
        "const btns=['[data-e2e=\\"searchbar-button\\"]','button[type=submit]','.search-btn','.nav-search-btn','[class*=search] button'];"
        "for(const b of btns){const n=document.querySelector(b);if(n&&n.offsetParent!==null){n.click();break;}}"
        "return 'OK';}catch(e){return 'ERR:'+e.message;}})();";
    return u8to16(js);
}

static void StartTaskBrowse() {
    KillTimer(g_hwnd, ID_TASK_START_TIMER);
    auto& C = AppCore::inst();
    if (C.browsing) return;
    C.storePosts = true;   // 采集任务必须入库（避免"刷不到信息"）
    StartBrowse(g_taskPlat.empty() ? "generic" : g_taskPlat);
    ToastMsg("任务执行中：" + g_taskPlat + (g_taskMode == "search" ? (" · 搜索「" + g_taskKw + "」") : " · 信息流") +
             " → 自动下滑采集（实时入库）");
    MobileDebug("task: browse started");
}

// 页面加载后：搜索模式注入关键词；随后开始拟人下滑采集
static void TaskInjectStep() {
    KillTimer(g_hwnd, ID_TASK_INJECT_TIMER);
    BrowserTab* t = ActiveTab();
    if (!t || !t->webview) { MobileDebug("task: no active tab"); return; }
    if (g_taskMode == "search" && !g_taskKw.empty()) {
        t->webview->ExecuteScript(BuildSearchJs(g_taskKw).c_str(),
            Make<ScriptHandler>([](HRESULT hr, const std::wstring& res) {
                std::string r = u16to8(res);
                MobileDebug(("task: search inject -> " + r).c_str());
                if (r.find("OK") == std::string::npos && !g_taskFallbackUsed) {
                    g_taskFallbackUsed = true;
                    std::string u = SearchUrlFor(g_taskPlat, g_taskKw);
                    if (!u.empty() && ActiveTab() && ActiveTab()->webview) {
                        ActiveTab()->webview->Navigate(u8to16(u).c_str());
                        MobileDebug("task: search fallback -> " + u);
                    }
                }
            }).Get());
        SetTimer(g_hwnd, ID_TASK_START_TIMER, 7000, nullptr);  // 等结果页渲染
        MobileDebug("task: injected, waiting results");
    } else {
        StartTaskBrowse();
    }
}

// 启动一个任务：打开平台首页（+搜索）→ 下滑采集
static void StartTask(int id) {
    auto& C = AppCore::inst();
    Task found; bool ok = false;
    for (auto& t : C.listTasks()) if (t.id == id) { found = t; ok = true; break; }
    if (!ok) return;
    if (C.browsing) { ToastMsg("已有浏览在进行，任务将稍后执行"); return; }
    g_taskId = found.id; g_taskPlat = found.platform; g_taskMode = found.mode; g_taskKw = found.keyword;
    g_taskFallbackUsed = false;
    std::string home = platformHomeUrl(found.platform);
    if (home.empty()) home = SearchUrlFor(found.platform, found.keyword);
    if (home.empty()) { ToastMsg("任务执行失败：该平台暂不支持"); return; }
    // 关闭上一轮任务标签，避免标签堆积
    for (size_t i = 0; i < g_tabs.size(); i++) {
        if (g_tabs[i].id == g_taskTabId) { CloseTab((int)i); break; }
    }
    C.activePlatform = found.platform;
    CreateTab(u8to16(home), found.platform);
    if (!g_tabs.empty()) g_taskTabId = g_tabs.back().id;
    SetConsoleMode(false);   // 切浏览模式，确保页面真实渲染与采集
    C.runTask(found.id);     // 计数 + last_run
    PushState();
    ToastMsg("任务启动：" + found.name + "（" + found.platform + "）→ 打开首页" +
             (found.mode == "search" && !found.keyword.empty() ? "，稍后输入关键词「" + found.keyword + "」" : ""));
    MobileDebug(("task: start id=" + std::to_string(found.id) + " plat=" + found.platform +
                 " mode=" + found.mode + " kw=" + found.keyword).c_str());
    SetTimer(g_hwnd, ID_TASK_INJECT_TIMER, 6000, nullptr);
}

// ---------------- 面板命令处理 ----------------'''
rep('// ---------------- 面板命令处理 ----------------', task_block, '2 task block')

# 3) 手动「执行」按钮：真正跑任务
rep('''    } else if (cmd == "run_task") {
        C.runTask(PN("id"));
        PushState();''',
    '''    } else if (cmd == "run_task") {
        StartTask(PN("id"));   // 真正执行：打开平台（+搜索）→ 拟人下滑采集''',
    '3 run_task')

# 4) 调度到点：按任务的平台/关键词执行（原来固定 generic 导致采集不到）
rep('''        if (wp == ID_TASK_TIMER) {
            AppCore::inst().taskTick();
            if (AppCore::inst().dueTaskId) {
                // 到期任务：在默认平台执行一轮浏览
                AppCore::inst().dueTaskId = 0;
                if (!AppCore::inst().browsing) StartBrowse("generic");
            }
        }''',
    '''        if (wp == ID_TASK_TIMER) {
            AppCore::inst().taskTick();
            if (AppCore::inst().dueTaskId) {
                // 到期任务：按任务自身的平台/模式/关键词执行（搜索 → 下滑采集入库）
                int dueId = AppCore::inst().dueTaskId;
                AppCore::inst().dueTaskId = 0;
                if (!AppCore::inst().browsing) StartTask(dueId);
            }
        }''',
    '4 scheduler')

# 5) 新定时器分支
rep('''        if (wp == ID_BROWSE_TIMER) BrowseTick();''',
    '''        if (wp == ID_BROWSE_TIMER) BrowseTick();
        if (wp == ID_TASK_INJECT_TIMER) TaskInjectStep();
        if (wp == ID_TASK_START_TIMER) StartTaskBrowse();''',
    '5 timers')

# 6) 状态输出补 lastRun（面板显示上次执行）
rep('''        o.set("count", Json::makeNum(t.count));
        tasks.push(o);''',
    '''        o.set("count", Json::makeNum(t.count));
        o.set("lastRun", Json::makeNum((double)t.lastRun));
        tasks.push(o);''',
    '6 state lastRun')

open(m, 'w', encoding='utf-8', newline='').write(s)
print('p23 ALL OK')
