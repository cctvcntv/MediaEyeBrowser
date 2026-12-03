# -*- coding: utf-8 -*-
"""p252: 一键网页翻译（本地离线 MiniMT）+ 工具栏翻译图标（亮/暗）+ 自动翻译勾选

改动清单（全部按唯一锚点定位，逐条校验）：
 1  ID 常量 / 窗口消息
 2  翻译状态变量 + ini 加载
 3  本地翻译服务进程管理 + JS 注入 + 开关/菜单（实现块）
 4  HoverBtnProc 右键 → 翻译菜单
 5  工具栏按钮创建（翻译图标在键鼠图标左侧）+ 布局/胶囊/地址栏宽度
 6  悬浮提示文案
 7  ChromeDrawItem 翻译图标绘制（开启=主色亮，关闭=灰暗）
 8  WM_COMMAND 左键切换
 9  WM_APP_TRANS_MENU / WM_APP_TRANS_AUTO 消息处理
10  NavigationCompleted → 自动翻译钩子
"""
import io, os, re, sys

MAIN = r"D:\AIbrower\MediaEyeBrowser\main.cpp"
SERVER = r"D:\AIbrower\MediaEyeBrowser\tools\MiniMT\server.py"

src = io.open(MAIN, encoding="utf-8", newline="").read()
orig_len = len(src)
applied = []


def rep(old, new, tag, count=1):
    global src
    n = src.count(old)
    if n != count:
        print("[FAIL] %s: 期望 %d 处，实际 %d 处" % (tag, count, n))
        print("       锚点: %r" % (old[:110],))
        sys.exit(1)
    src = src.replace(old, new, count)
    applied.append(tag)


# ---------------------------------------------------------------- 1 常量
rep("#define ID_BTN_REC 5114\n",
    "#define ID_BTN_REC 5114\n"
    "#define ID_BTN_TRANS 5115   // 一键网页翻译（本地离线；点击开关，右键菜单）\n",
    "1a ID_BTN_TRANS")

rep("#define WM_APP_RESTORE_CURSOR (WM_APP + 34)  // OLE 拖放结束后恢复鼠标光标（延迟收尾）\n",
    "#define WM_APP_RESTORE_CURSOR (WM_APP + 34)  // OLE 拖放结束后恢复鼠标光标（延迟收尾）\n"
    "#define WM_APP_TRANS_MENU (WM_APP + 36)   // 翻译图标右键菜单\n"
    "#define WM_APP_TRANS_AUTO (WM_APP + 37)   // 导航完成 → 自动翻译（wParam=标签 id）\n",
    "1b 消息")

# ---------------------------------------------------------------- 2 状态 + ini
rep("static COLORREF g_chromeAcc = RGB(13, 148, 180);  // 主色（hover 质感）\n",
    "static COLORREF g_chromeAcc = RGB(13, 148, 180);  // 主色（hover 质感）\n"
    "\n// ---- 一键网页翻译（本地离线 MiniMT）：状态 ----\n"
    "static bool  g_trOn = false;        // 翻译开关（图标亮=开）\n"
    "static bool  g_trAuto = false;      // 自动翻译其他语种页面\n"
    "static DWORD g_mtPid = 0;           // 由本进程拉起的本地翻译服务 PID（0=不是本进程起的）\n"
    "static bool  g_mtStarting = false;  // 启动中（防并发重复拉起）\n",
    "2a 状态变量")

rep('''static void LoadStreamEnabledFromIni() {
    g_streamEnabled = IniGetLine("stream_enabled") != "0";
}
''',
    '''static void LoadStreamEnabledFromIni() {
    g_streamEnabled = IniGetLine("stream_enabled") != "0";
}

// 网页翻译开关持久化（mediaeye.ini：translate_on=1/0、translate_auto=1/0）
static void LoadTranslateFromIni() {
    g_trOn   = IniGetLine("translate_on") == "1";
    g_trAuto = IniGetLine("translate_auto") == "1";
}
''',
    "2b ini 加载函数")

# 启动时调用
cand = [m.start() for m in re.finditer(r"LoadStreamEnabledFromIni\(\)\s*;", src)]
if not cand:
    print("[FAIL] 2c 未找到 LoadStreamEnabledFromIni() 的调用点")
    sys.exit(1)
# 取最后一处（调用点，非定义）
idx = cand[-1]
src = src[:idx] + "LoadStreamEnabledFromIni();\n    LoadTranslateFromIni();" + src[idx + len("LoadStreamEnabledFromIni();"):]
applied.append("2c 启动调用")

# ---------------------------------------------------------------- 3 实现块
IMPL = r'''
// ==================== 一键网页翻译（本地离线 MiniMT 服务） ====================
// 引擎：CTranslate2 + SentencePiece（OPUS-MT/Argos 模型），仅监听 127.0.0.1:18460，
// 全程本地推理不出网；页面翻译在 JS 侧遍历文本节点 → 批量调用本机服务 → 回填译文。

static std::wstring MtHome() {
    wchar_t exe[MAX_PATH] = {};
    GetModuleFileNameW(nullptr, exe, MAX_PATH);
    std::wstring dir = exe;
    std::wstring::size_type k = dir.find_last_of((wchar_t)92);
    if (k != std::wstring::npos) dir = dir.substr(0, k);
    return dir + (wchar_t)92 + L"tools" + (wchar_t)92 + L"MiniMT";
}

static bool MtFileExists(const std::wstring& p) {
    DWORD a = GetFileAttributesW(p.c_str());
    return a != INVALID_FILE_ATTRIBUTES && !(a & FILE_ATTRIBUTE_DIRECTORY);
}

// 端口探活（非阻塞 connect + 300ms select）
static bool MtPortOpen() {
    SOCKET s = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    if (s == INVALID_SOCKET) return false;
    sockaddr_in a = {};
    a.sin_family = AF_INET;
    a.sin_port = htons(18460);
    inet_pton(AF_INET, "127.0.0.1", &a.sin_addr);
    u_long nb = 1;
    ioctlsocket(s, FIONBIO, &nb);
    bool ok = false;
    if (connect(s, (sockaddr*)&a, sizeof(a)) == 0) ok = true;
    else if (WSAGetLastError() == WSAEWOULDBLOCK) {
        fd_set wf, ef;
        FD_ZERO(&wf); FD_SET(s, &wf);
        FD_ZERO(&ef); FD_SET(s, &ef);
        timeval tv = { 0, 300000 };
        int r = select(0, nullptr, &wf, &ef, &tv);
        if (r > 0 && FD_ISSET(s, &wf) && !FD_ISSET(s, &ef)) ok = true;
    }
    closesocket(s);
    return ok;
}

static void MtStopOurs();            // 前置声明

// 确保本地翻译服务在跑：优先发布版 MiniMT.exe，回退开发版 .venv\pythonw.exe server.py
static bool MtEnsure(bool quiet = false) {
    if (MtPortOpen()) return true;
    if (g_mtStarting) {                      // 别的线程正在拉起，等待就绪
        for (int i = 0; i < 80; i++) { if (MtPortOpen()) return true; Sleep(100); }
        return false;
    }
    g_mtStarting = true;
    std::wstring home = MtHome();
    std::wstring exe, cmd, work;
    const wchar_t sep = (wchar_t)92;
    const wchar_t qt = (wchar_t)34;
    if (MtFileExists(home + sep + L"MiniMT.exe")) {
        exe = home + sep + L"MiniMT.exe";
        cmd = qt + exe + qt;
    } else if (MtFileExists(home + sep + L".venv" + sep + L"Scripts" + sep + L"pythonw.exe")) {
        exe = home + sep + L".venv" + sep + L"Scripts" + sep + L"pythonw.exe";
        cmd = qt + exe + qt + L" " + qt + home + sep + L"server.py" + qt + L" --host 127.0.0.1 --port 18460";
    } else {
        g_mtStarting = false;
        if (!quiet) ToastMsg("翻译服务未安装：缺少 tools/MiniMT");
        return false;
    }
    work = home;
    if (!quiet) ToastMsg("正在启动本地翻译服务…");
    STARTUPINFOW si = { sizeof(si) };
    si.dwFlags = STARTF_USESHOWWINDOW;
    si.wShowWindow = SW_HIDE;
    PROCESS_INFORMATION pi = {};
    std::vector<wchar_t> buf(cmd.begin(), cmd.end());
    buf.push_back(0);
    BOOL okProc = CreateProcessW(nullptr, buf.data(), nullptr, nullptr, FALSE,
                                 CREATE_NO_WINDOW, nullptr, work.c_str(), &si, &pi);
    if (okProc) {
        g_mtPid = (DWORD)pi.dwProcessId;
        CloseHandle(pi.hThread);
        CloseHandle(pi.hProcess);
    }
    bool ready = false;
    for (int i = 0; i < 100; i++) { if (MtPortOpen()) { ready = true; break; } Sleep(100); }
    g_mtStarting = false;
    if (!ready && !quiet) ToastMsg(MtFileExists(home + sep + L"MiniMT.exe")
                                   ? "翻译服务启动超时（MiniMT.exe）"
                                   : "翻译服务启动超时（请检查 tools/MiniMT/.venv 与模型目录）");
    return ready;
}

static void MtStopOurs() {
    if (!g_mtPid) return;
    HANDLE h = OpenProcess(PROCESS_TERMINATE, FALSE, g_mtPid);
    if (h) { TerminateProcess(h, 0); CloseHandle(h); }
    g_mtPid = 0;
}

// ---- 页面侧脚本：遍历文本节点 → 批量 POST /translate → 回填，支持一键还原 ----
static const wchar_t kTranslateJs[] = LR"JS(
(function () {
  if (window.__mebTr) return 'mebtr-exists';
  var API = 'http://127.0.0.1:18460/translate';
  var SKIP = { SCRIPT:1, STYLE:1, NOSCRIPT:1, CODE:1, PRE:1, TEXTAREA:1, INPUT:1,
               SELECT:1, OPTION:1, SVG:1, CANVAS:1, IFRAME:1, KBD:1, SAMP:1, VAR:1, MATH:1 };
  var orig = new Map();
  var busy = false;

  function zhRatio(s) {
    var z = (s.match(/[\u4e00-\u9fff]/g) || []).length;
    var a = (s.match(/[A-Za-z]/g) || []).length;
    return (z + a) ? z / (z + a) : 0;
  }
  function toastEl() {
    var el = document.getElementById('meb-tr-toast');
    if (!el) {
      el = document.createElement('div');
      el.id = 'meb-tr-toast';
      el.setAttribute('data-meb-tr-keep', '1');
      el.style.cssText = 'position:fixed;z-index:2147483647;right:16px;bottom:16px;max-width:360px;' +
        'padding:8px 12px;border-radius:8px;font:13px/1.5 "Microsoft YaHei",sans-serif;' +
        'background:rgba(28,30,34,.92);color:#fff;box-shadow:0 4px 16px rgba(0,0,0,.28);' +
        'transition:opacity .25s;opacity:0;';
      (document.body || document.documentElement).appendChild(el);
    }
    return el;
  }
  function say(msg, hold) {
    try {
      var el = toastEl();
      el.textContent = msg;
      el.style.opacity = '1';
      if (hold) return;
      clearTimeout(el.__t);
      el.__t = setTimeout(function () { el.style.opacity = '0'; }, 2600);
    } catch (e) {}
  }
  function hide() { try { var el = document.getElementById('meb-tr-toast'); if (el) el.style.opacity = '0'; } catch (e) {} }

  function collect() {
    var out = [], root = document.body || document.documentElement;
    if (!root) return out;
    var w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, null);
    var n;
    while ((n = w.nextNode())) {
      var t = n.nodeValue;
      if (!t) continue;
      var s = t.trim();
      if (s.length < 2) continue;
      if (!/[A-Za-z\u00c0-\u024f\u0400-\u04ff\u3040-\u30ff\uac00-\ud7af\u0600-\u06ff\u0e00-\u0e7f]/.test(s)) continue;
      var p = n.parentElement;
      if (!p || SKIP[p.tagName]) continue;
      if (p.closest && p.closest('[contenteditable="true"],[data-meb-tr-keep]')) continue;
      if (p.offsetWidth === 0 && p.offsetHeight === 0) continue;
      if (orig.has(n)) continue;
      out.push([n, t]);
      if (out.length >= 5000) break;
    }
    return out;
  }

  function restore() {
    var n = 0;
    orig.forEach(function (v, k) { try { k.nodeValue = v; n++; } catch (e) {} });
    orig.clear();
    hide();
    return n;
  }

  function run() {
    if (busy) return 'busy';
    var pageZh = zhRatio(((document.body && document.body.innerText) || '').slice(0, 3000));
    if (pageZh > 0.35) { say('页面已是中文，无需翻译'); return 'is-zh'; }
    var nodes = collect();
    if (!nodes.length) { say('未找到可翻译的外文正文'); return 'empty'; }
    busy = true;
    var total = nodes.length, done = 0, t0 = Date.now(), failed = 0;
    say('正在本地翻译 0/' + total + ' 段…', true);
    var CH = 16;
    function step() {
      if (done >= total) {
        busy = false;
        var sec = ((Date.now() - t0) / 1000).toFixed(1);
        say('本地翻译完成：' + done + '/' + total + ' 段，' + sec + 's' +
            (failed ? '（' + failed + ' 段失败）' : ''));
        return;
      }
      var chunk = nodes.slice(done, done + CH);
      var body = { texts: chunk.map(function (x) { return x[1].trim(); }), from: 'auto', to: 'zh' };
      fetch(API, { method: 'POST', headers: { 'Content-Type': 'application/json' },
                   body: JSON.stringify(body) })
        .then(function (r) {
          if (!r.ok) throw new Error('HTTP ' + r.status);
          return r.json();
        })
        .then(function (j) {
          if (!j || !j.texts) throw new Error('bad response');
          for (var i = 0; i < chunk.length; i++) {
            var node = chunk[i][0], src = chunk[i][1], dst = j.texts[i];
            if (!dst || dst === src) continue;
            orig.set(node, src);
            var lead = src.match(/^\s*/)[0], tail = src.match(/\s*$/)[0];
            node.nodeValue = lead + dst + tail;
          }
          done += chunk.length;
          say('正在本地翻译 ' + Math.min(done, total) + '/' + total + ' 段…', true);
          step();
        })
        .catch(function (e) {
          failed += chunk.length;
          done += chunk.length;
          if (failed === chunk.length) {          // 首批就失败 → 直接终止，避免刷请求
            busy = false;
            say('翻译失败：' + (e && e.message ? e.message : e) + '（本地服务不可用）');
            return;
          }
          step();
        });
    }
    try { step(); } catch (e) { busy = false; say('翻译失败：' + e); }
    return 'started';
  }

  window.__mebTr = {
    run: run,
    restore: restore,
    isZh: function () { return zhRatio(((document.body && document.body.innerText) || '').slice(0, 3000)) > 0.35; },
    isBusy: function () { return busy; },
    count: function () { return orig.size; }
  };
  return 'mebtr-ok';
})();
)JS";

static BrowserTab* TabById(int id) {
    for (auto& t : g_tabs) if (t.id == id) return &t;
    return nullptr;
}

static void TransRestore(int tabId) {
    BrowserTab* t = TabById(tabId);
    if (!t || !t->webview) return;
    t->webview->ExecuteScript(L"window.__mebTr ? window.__mebTr.restore() : 0", nullptr);
}

// 注入脚本并翻译指定标签页（autoMode=true 表示由导航完成自动触发）
static void TransRunTab(int tabId, bool autoMode) {
    BrowserTab* t = TabById(tabId);
    if (!t || !t->webview) return;
    std::wstring url = t->url;
    if (url.empty() || url.find(L"about:") == 0 || url.find(L"chrome-error") != std::wstring::npos) {
        if (!autoMode) ToastMsg("当前页没有可翻译的内容");
        return;
    }
    if (!MtEnsure(!autoMode)) return;
    // 每次注入都幂等（脚本内部若已存在直接返回）
    t->webview->ExecuteScript(kTranslateJs, nullptr);
    t->webview->ExecuteScript(L"window.__mebTr ? window.__mebTr.run() : 'no-api'",
        Make<ScriptHandler>([autoMode](HRESULT hr, const std::wstring& res) {
            if (FAILED(hr)) { ToastMsg("翻译脚本执行失败"); return; }
            std::wstring r = res;
            if (r.size() > 1 && r.front() == L'"' && r.back() == L'"') r = r.substr(1, r.size() - 2);
            if (r == L"is-zh" && autoMode) return;         // 中文页面：自动模式静默跳过
            if (r == L"empty") { if (!autoMode) ToastMsg("未找到可翻译的外文正文"); }
            else if (r == L"busy") { if (!autoMode) ToastMsg("正在翻译中，请稍候…"); }
        }));
}

static void TransRestoreActive() {
    if (g_activeTab < 0) return;
    int tid = g_tabs[g_activeTab].id;
    TransRestore(tid);
}

static void TransRunActive(bool autoMode) {
    if (g_activeTab < 0) { if (!autoMode) ToastMsg("请先打开一个网页"); return; }
    TransRunTab(g_tabs[g_activeTab].id, autoMode);
}

static void TransRefreshBtn() {
    if (HWND b = GetDlgItem(g_hwnd, ID_BTN_TRANS)) InvalidateRect(b, nullptr, TRUE);
}

// 开关：亮=开（并立即翻译当前页），暗=关（还原原文）
static void TransSetOn(bool on) {
    if (on) {
        if (!MtEnsure(false)) { g_trOn = false; IniSetLine("translate_on", "0"); TransRefreshBtn(); return; }
        g_trOn = true;
        IniSetLine("translate_on", "1");
        TransRefreshBtn();
        ToastMsg(g_trAuto ? "网页翻译已开启（自动翻译：开）" : "网页翻译已开启（本地离线）");
        TransRunActive(false);
    } else {
        g_trOn = false;
        IniSetLine("translate_on", "0");
        TransRefreshBtn();
        TransRestoreActive();
        ToastMsg("网页翻译已关闭，已还原原文");
    }
}

static void TransShowMenu() {
    HMENU m = CreatePopupMenu();
    AppendOwned(m, 1, L"翻译此页", true, false);
    AppendOwned(m, 2, L"还原原文", true, false);
    AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
    AppendOwned(m, 3, L"自动翻译其他语种页面", true, g_trAuto);
    AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
    AppendOwned(m, 4, g_trOn ? L"关闭翻译" : L"开启翻译", true, false);
    AppendOwned(m, 5, L"翻译服务：检测状态", true, false);
    POINT pt = {};
    GetCursorPos(&pt);
    SetForegroundWindow(g_hwnd);
    int cmd = (int)TrackPopupMenu(m, TPM_RIGHTBUTTON | TPM_RETURNCMD | TPM_LEFTALIGN, pt.x, pt.y, 0, g_hwnd, nullptr);
    DestroyMenu(m);
    if (cmd == 1) { if (!g_trOn) { g_trOn = true; IniSetLine("translate_on", "1"); TransRefreshBtn(); } TransRunActive(false); }
    else if (cmd == 2) TransRestoreActive();
    else if (cmd == 3) {
        g_trAuto = !g_trAuto;
        IniSetLine("translate_auto", g_trAuto ? "1" : "0");
        ToastMsg(g_trAuto ? "已开启：打开其他语种页面时自动翻译" : "已关闭自动翻译");
        if (g_trAuto && !g_trOn) TransSetOn(true);
    }
    else if (cmd == 4) TransSetOn(!g_trOn);
    else if (cmd == 5) ToastMsg(MtPortOpen() ? "翻译服务运行中：127.0.0.1:18460（本地离线）"
                                             : "翻译服务未运行（点击图标即可拉起）");
}

// ==================== 一键网页翻译 结束 ====================

'''

rep("static void EnableHover(HWND h) {\n    if (!h) return;\n",
    IMPL + "static void EnableHover(HWND h) {\n    if (!h) return;\n",
    "3 实现块")

# ---------------------------------------------------------------- 4 右键菜单
rep("""    if (m == WM_MOUSEMOVE) {
        if (!GetPropW(h, L"ME_HOT")) {""",
    """    if (m == WM_RBUTTONUP && GetDlgCtrlID(h) == ID_BTN_TRANS) {
        PostMessageW(g_hwnd, WM_APP_TRANS_MENU, 0, 0);   // 翻译图标右键 → 设置菜单
        return 0;
    }
    if (m == WM_MOUSEMOVE) {
        if (!GetPropW(h, L"ME_HOT")) {""",
    "4 右键")

# ---------------------------------------------------------------- 5 创建 + 布局
rep('''            HWND st = CW(L"BUTTON", L"★", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                                    rcR - 200, 42, 34, 30, hwnd, (HMENU)(INT_PTR)ID_BTN_ADDBM, nullptr, nullptr);
            SendMessageW(st, WM_SETFONT, (WPARAM)GetFontBar(), TRUE);
            EnableHover(st);''',
    '''            HWND st = CW(L"BUTTON", L"★", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                                    rcR - 240, 42, 34, 30, hwnd, (HMENU)(INT_PTR)ID_BTN_ADDBM, nullptr, nullptr);
            SendMessageW(st, WM_SETFONT, (WPARAM)GetFontBar(), TRUE);
            EnableHover(st);
            // 一键网页翻译图标：紧邻键鼠图标左侧（亮=开启，暗=关闭）
            HWND trb = CW(L"BUTTON", L"译", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                                    rcR - 200, 42, 34, 30, hwnd, (HMENU)(INT_PTR)ID_BTN_TRANS, nullptr, nullptr);
            SendMessageW(trb, WM_SETFONT, (WPARAM)GetFontBar(), TRUE);
            EnableHover(trb);''',
    "5a 创建翻译按钮")

rep("""    HWND star = GetDlgItem(g_hwnd, ID_BTN_ADDBM);
    if (star) MW(star, rc.right - 200, 30, 34, 30, TRUE);""",
    """    HWND star = GetDlgItem(g_hwnd, ID_BTN_ADDBM);
    if (star) MW(star, rc.right - 240, 30, 34, 30, TRUE);
    HWND trb = GetDlgItem(g_hwnd, ID_BTN_TRANS);
    if (trb) MW(trb, rc.right - 200, 30, 34, 30, TRUE);   // 翻译图标：键鼠图标左侧""",
    "5b 布局")

rep("        int addrW = rc.right - 172 - 152;  // 右端让出 ★/💾/📷/📥 四个按钮位",
    "        int addrW = rc.right - 212 - 152;  // 右端让出 ★/译/🖱/💾/📷/📥 五个按钮位",
    "5c 地址栏宽度")

rep("        int pillW = rc.right - D(160) - D(112);",
    "        int pillW = rc.right - D(206) - D(112);",
    "5d 胶囊宽度")

# ---------------------------------------------------------------- 6 提示
rep('    else if (id == ID_BTN_REC) return L"自动鼠标 · AI键鼠小助手";\n',
    '    else if (id == ID_BTN_REC) return L"自动鼠标 · AI键鼠小助手";\n'
    '    else if (id == ID_BTN_TRANS) return g_trOn ? L"网页翻译：已开启（本地离线，点击关闭 · 右键设置）"\n'
    '                                               : L"一键翻译为中文（本地离线，点击开启 · 右键设置）";\n',
    "6 悬浮提示")

# ---------------------------------------------------------------- 7 图标绘制
rep("        if (id == ID_BTN_ADDBM) {\n",
    '''        if (id == ID_BTN_TRANS) {
            // 「文A」合成图标：左侧「文」右侧「A」，开启=主色+淡主色底，关闭=灰
            COLORREF ink = g_trOn ? g_chromeAcc : g_chromeTextOff;
            int cy = (r.top + r.bottom) / 2;
            if (g_trOn) {
                HBRUSH ab = CreateSolidBrush(BlendCol(g_chromeActive, g_chromeAcc, 16));
                HRGN ar = CreateRoundRectRgn(r.left + D(2), r.top + D(3), r.right - D(2), r.bottom - D(3), D(7), D(7));
                FillRgn(dc, ar, ab);
                DeleteObject(ar);
                DeleteObject(ab);
            }
            HFONT f1 = GetFontBar();
            HFONT of1 = (HFONT)SelectObject(dc, f1);
            SetBkMode(dc, TRANSPARENT);
            SetTextColor(dc, ink);
            RECT rw = { r.left, r.top, r.left + (r.right - r.left) * 58 / 100, r.bottom };
            DrawTextW(dc, L"文", -1, &rw, DT_CENTER | DT_VCENTER | DT_SINGLELINE | DT_NOPREFIX);
            HFONT f2 = GetFontBar();
            HFONT of2 = (HFONT)SelectObject(dc, f2);
            RECT ra = { r.left + (r.right - r.left) * 52 / 100, r.top + D(2), r.right - D(3), r.bottom + D(2) };
            DrawTextW(dc, L"A", -1, &ra, DT_CENTER | DT_VCENTER | DT_SINGLELINE | DT_NOPREFIX);
            SelectObject(dc, of2);
            SelectObject(dc, of1);
            return true;
        }
        if (id == ID_BTN_ADDBM) {
''',
    "7 图标绘制")

# ---------------------------------------------------------------- 8 点击切换
rep("        if (id == ID_BTN_ADDBM) { AddCurrentToBookmarks(); return 0; }  // 地址栏 ⭐ 收藏当前页\n",
    "        if (id == ID_BTN_TRANS) { TransSetOn(!g_trOn); return 0; }   // 一键网页翻译开关（亮/暗）\n"
    "        if (id == ID_BTN_ADDBM) { AddCurrentToBookmarks(); return 0; }  // 地址栏 ⭐ 收藏当前页\n",
    "8 点击切换")

# ---------------------------------------------------------------- 9 消息处理
rep("    case WM_APP_ICON_READY: {\n",
    """    case WM_APP_TRANS_MENU:
        TransShowMenu();
        return 0;
    case WM_APP_TRANS_AUTO:
        if (g_trOn && g_trAuto) TransRunTab((int)wp, true);
        return 0;
    case WM_APP_ICON_READY: {
""",
    "9 消息处理")

# ---------------------------------------------------------------- 10 自动翻译钩子
rep("                            ProbeLoginWall(w, g_extractPlatform);   // 登录墙检测（快手/小红书类静默失败）\n",
    "                            ProbeLoginWall(w, g_extractPlatform);   // 登录墙检测（快手/小红书类静默失败）\n"
    "                            // 自动翻译：开关+自动均开启时，等首屏渲染完再翻（其他语种才翻，中文页静默跳过）\n"
    "                            if (g_trOn && g_trAuto) {\n"
    "                                std::thread([tabId]() {\n"
    "                                    Sleep(1200);\n"
    "                                    if (g_hwnd) PostMessageW(g_hwnd, WM_APP_TRANS_AUTO, (WPARAM)tabId, 0);\n"
    "                                }).detach();\n"
    "                            }\n",
    "10 自动翻译钩子")

# ---------------------------------------------------------------- 写回
io.open(MAIN, "w", encoding="utf-8", newline="").write(src)
print("[OK] main.cpp 已更新：%d -> %d 字节，应用 %d 处改动" % (orig_len, len(src), len(applied)))
for a in applied:
    print("     -", a)

# ---------------------------------------------------------------- 服务端 PNA 头
sv = io.open(SERVER, encoding="utf-8", newline="").read()
if "Access-Control-Allow-Private-Network" not in sv:
    sv = sv.replace('        self.send_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")\n',
                    '        self.send_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")\n'
                    '        self.send_header("Access-Control-Allow-Private-Network", "true")   # https 页面 → 本机 http 服务（PNA）\n')
    io.open(SERVER, "w", encoding="utf-8", newline="").write(sv)
    print("[OK] server.py 已加 Access-Control-Allow-Private-Network 响应头")
else:
    print("[i] server.py 已含 PNA 头")
