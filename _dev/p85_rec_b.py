# -*- coding: utf-8 -*-
"""录制/回放模块主体：功能框、录制注入、CDP 回放、增量内容采集"""
ROOT = r'D:\AIbrower\MediaEyeBrowser'
M = ROOT + r'\main.cpp'


def rep(old, new, tag, cnt=1):
    s = open(M, encoding='utf-8', errors='replace').read()
    n = s.count(old)
    assert n == cnt, '%s: 命中 %d' % (tag, n)
    open(M, 'w', encoding='utf-8', newline='').write(s.replace(old, new, cnt))
    print('ok:', tag)


MODULE = r'''
// ==================== 录制 / 回放（浏览动作） ====================
#define ID_RB_TIMER 3014
enum { RB_IDLE = 0, RB_REC = 1, RB_PLAY = 2 };
static int g_rbState = RB_IDLE;
static std::string g_rbSteps;        // 录制中的步骤（每行一个 JSON 对象）
static bool g_rbDirty = false;       // 有未保存的录制
static std::string g_rbPlaySteps;
static std::vector<std::string> g_rbPlayLines;
static int g_rbPlayIdx = 0, g_rbPlayLoop = 0;
static DWORD g_rbNextAt = 0;
static HWND g_rbBox = nullptr;

static void RbOnEvents(const std::string& json);
static void RbOnContent(const std::string& json, bool snap);
static void RbShowPlayMenu();
static void RbStartRecord();
static void RbStopRecord();
static void RbSaveRecording();

// 页面录制器：捕获点击/键盘/输入/滚动，批量回传
static const wchar_t* kRecorderJs = LR"JS((function(){
  if (window.__mebRec) { window.__mebRec.on = true; return 'on'; }
  function sel(el){ try{ if(!el||el.nodeType!==1) return '';
    if(el.id) return '#'+el.id;
    var p=[],n=el; while(n&&n.nodeType===1&&p.length<3){
      var s=n.tagName.toLowerCase();
      if(n.className&&typeof n.className==='string'){var c=n.className.trim().split(/\s+/)[0]; if(c)s+='.'+c;}
      p.unshift(s); n=n.parentElement;} return p.join('>'); }catch(e){ return ''; } }
  var R = {on:true, ev:[]};
  window.__mebRec = R;
  function push(o){ if(!R.on) return; R.ev.push(o); if(R.ev.length>200) R.ev.splice(0, 100); }
  window.addEventListener('click', function(e){ push({t:'click', x:e.clientX, y:e.clientY, sel:sel(e.target)}); }, true);
  window.addEventListener('keydown', function(e){ if(e.key==='Shift'||e.key==='Control'||e.key==='Alt') return;
    push({t:'key', vk:e.keyCode, key:(e.key||''), sel:sel(e.target)}); }, true);
  window.addEventListener('input', function(e){ push({t:'input', v:(e.target&&e.target.value||'').slice(0,300), sel:sel(e.target)}); }, true);
  var st=null; window.addEventListener('scroll', function(){
    if(st) return; st=setTimeout(function(){ st=null; push({t:'scroll', y:Math.round(window.scrollY)}); }, 500); }, true);
  setInterval(function(){ if(R.on && R.ev.length && window.chrome && chrome.webview){
    try{ chrome.webview.postMessage(JSON.stringify({cmd:'rec_evt', events:R.ev.splice(0,40)})); }catch(e){} } }, 500);
  return 'ok';
})())JS";

// 内容采集器：进入页面抓快照；滚动/点击后抓新增文本（含评论区虚拟列表）
static const wchar_t* kContentWatchJs = LR"JS((function(){
  if (window.__mebCap) return 'already';
  var seen = {}, timer = null, lastUrl = location.href;
  function hash(s){ var h=5381; for(var i=0;i<s.length;i++){ h=((h*33)^s.charCodeAt(i))>>>0; } return h+'_'+s.length; }
  function good(t){ if(!t) return false; t=t.replace(/\s+/g,' ').trim();
    if(t.length<12||t.length>1200) return false;
    if(/^(登录|注册|关注|点赞|收藏|分享|评论|回复|更多|展开|收起)$/.test(t)) return false;
    return true; }
  function grab(snap){
    var out=[], nodes=document.querySelectorAll('p,span,div,a,li,h1,h2,h3,h4,em,strong');
    for(var i=0;i<nodes.length;i++){
      var e=nodes[i]; if(!e.offsetParent) continue;
      var t=(e.innerText||'').replace(/\s+/g,' ').trim();
      if(!good(t)) continue;
      var h=hash(t); if(seen[h]) continue; seen[h]=1; out.push(t);
      if(out.length>=40) break;
    }
    if(out.length && window.chrome && chrome.webview){
      try{ chrome.webview.postMessage(JSON.stringify({cmd: snap?'content_snap':'content_inc',
            title: document.title||'', url: location.href,
            links: [].slice.call(document.querySelectorAll('a[href]')).slice(0,80).map(function(a){return {t:(a.innerText||'').trim().slice(0,80), u:a.href};}),
            items: out })); }catch(e){}
    }
  }
  window.__mebCap = 1;
  grab(true);
  var mo = new MutationObserver(function(){ if(timer) return;
    timer = setTimeout(function(){ timer=null; if(location.href!==lastUrl){ lastUrl=location.href; seen={}; grab(true); } else grab(false); }, 900); });
  try{ mo.observe(document.body, {childList:true, subtree:true, characterData:true}); }catch(e){}
  window.addEventListener('scroll', function(){ if(timer) return;
    timer=setTimeout(function(){ timer=null; grab(false); }, 700); }, {passive:true});
  window.addEventListener('click', function(){ if(timer) return;
    timer=setTimeout(function(){ timer=null; grab(false); }, 500); }, true);
  return 'ok';
})())JS";

// ---- 图标绘制：空闲=空心圆，录制=红实心，回放=绿三角 ----
static void RbDrawIcon(HDC dc, RECT r) {
    int cx = (r.left + r.right) / 2, cy = (r.top + r.bottom) / 2;
    int rad = (r.bottom - r.top) / 2 - D(7);
    if (rad < 5) rad = 5;
    if (g_rbState == RB_REC) {
        HBRUSH b = CreateSolidBrush(RGB(226, 74, 74));
        HGDIOBJ ob = SelectObject(dc, b);
        HGDIOBJ op = SelectObject(dc, GetStockObject(NULL_PEN));
        Ellipse(dc, cx - rad, cy - rad, cx + rad, cy + rad);
        SelectObject(dc, ob); SelectObject(dc, op); DeleteObject(b);
    } else if (g_rbState == RB_PLAY) {
        POINT p[3] = { { cx - rad + 1, cy - rad }, { cx - rad + 1, cy + rad }, { cx + rad + 1, cy } };
        HBRUSH b = CreateSolidBrush(RGB(46, 160, 87));
        HGDIOBJ ob = SelectObject(dc, b);
        HGDIOBJ op = SelectObject(dc, GetStockObject(NULL_PEN));
        Polygon(dc, p, 3);
        SelectObject(dc, ob); SelectObject(dc, op); DeleteObject(b);
    } else {
        HPEN pen = CreatePen(PS_SOLID, (std::max)(1, D(2)), g_chromeTextOn);
        HGDIOBJ op = SelectObject(dc, pen);
        HGDIOBJ ob = SelectObject(dc, GetStockObject(NULL_BRUSH));
        Ellipse(dc, cx - rad, cy - rad, cx + rad, cy + rad);
        SelectObject(dc, ob); SelectObject(dc, op); DeleteObject(pen);
        HBRUSH b = CreateSolidBrush(g_chromeTextOn);
        HGDIOBJ ob2 = SelectObject(dc, b);
        Ellipse(dc, cx - D(2), cy - D(2), cx + D(2) + 1, cy + D(2) + 1);
        SelectObject(dc, ob2); DeleteObject(b);
    }
}

// ---- 功能框 ----
static void RbUpdateBox();
static LRESULT CALLBACK RbBoxProc(HWND h, UINT m, WPARAM w, LPARAM l) {
    if (m == WM_PAINT) {
        PAINTSTRUCT ps; HDC dc = BeginPaint(h, &ps);
        RECT rc; GetClientRect(h, &rc);
        HBRUSH bg = CreateSolidBrush(g_chromeActive);
        FillRect(dc, &rc, bg);
        DeleteObject(bg);
        HPEN pen = CreatePen(PS_SOLID, 1, BlendCol(g_chromeActive, g_chromeTextOn, 18));
        HGDIOBJ op = SelectObject(dc, pen);
        HGDIOBJ ob = SelectObject(dc, GetStockObject(NULL_BRUSH));
        RoundRect(dc, 0, 0, rc.right - 1, rc.bottom - 1, D(10), D(10));
        SelectObject(dc, ob); SelectObject(dc, op); DeleteObject(pen);
        EndPaint(h, &ps);
        return 0;
    }
    if (m == WM_DRAWITEM) {
        DRAWITEMSTRUCT* ds = (DRAWITEMSTRUCT*)l;
        RECT r = ds->rcItem;
        bool pressed = (ds->itemState & ODS_SELECTED) != 0;
        COLORREF bg = BlendCol(g_chromeActive, g_chromeTextOn, pressed ? 12 : 6);
        HRGN hr = CreateRoundRectRgn(r.left + 1, r.top + 1, r.right, r.bottom, D(7), D(7));
        HBRUSH b = CreateSolidBrush(bg);
        FillRgn(dc, hr, b);
        DeleteObject(b); DeleteObject(hr);
        wchar_t txt[48] = {};
        GetWindowTextW(ds->hwndItem, txt, 48);
        SetBkMode(dc, TRANSPARENT);
        SetTextColor(dc, IsWindowEnabled(ds->hwndItem) ? g_chromeTextOn : RGB(150, 152, 158));
        HFONT of = (HFONT)SelectObject(dc, GetFontBm());
        DrawTextW(dc, txt, -1, &r, DT_CENTER | DT_VCENTER | DT_SINGLELINE);
        SelectObject(dc, of);
        return TRUE;
    }
    if (m == WM_LBUTTONDOWN) { ReleaseCapture(); SendMessageW(h, WM_NCLBUTTONDOWN, HTCAPTION, 0); return 0; }
    if (m == WM_ACTIVATE && LOWORD(w) == WA_INACTIVE) { ShowWindow(h, SW_HIDE); return 0; }
    if (m == WM_COMMAND) {
        int id = LOWORD(w);
        if (id == ID_RBOX_PLAY) {
            if (g_rbState == RB_PLAY) { KillTimer(g_hwnd, ID_RB_TIMER); g_rbState = RB_IDLE; RbUpdateBox(); }
            else { RbShowPlayMenu(); }
        } else if (id == ID_RBOX_REC) {
            if (g_rbState == RB_REC) RbStopRecord();
            else RbStartRecord();
        } else if (id == ID_RBOX_SAVE) {
            RbSaveRecording();
        }
        return 0;
    }
    return DefWindowProcW(h, m, w, l);
}

static void RbUpdateBox() {
    if (!g_rbBox) return;
    SetWindowTextW(GetDlgItem(g_rbBox, ID_RBOX_PLAY), g_rbState == RB_PLAY ? L"■ 停止" : L"▶ 播放");
    SetWindowTextW(GetDlgItem(g_rbBox, ID_RBOX_REC), g_rbState == RB_REC ? L"■ 停止录制" : L"● 录制");
    EnableWindow(GetDlgItem(g_rbBox, ID_RBOX_REC), g_rbState != RB_PLAY);
    EnableWindow(GetDlgItem(g_rbBox, ID_RBOX_SAVE), g_rbDirty && g_rbState != RB_REC);
    InvalidateRect(g_rbBox, nullptr, TRUE);
    HWND icon = GetDlgItem(g_hwnd, ID_BTN_REC);
    if (icon) InvalidateRect(icon, nullptr, FALSE);
}

static void RbShowBox() {
    static bool cls = false;
    if (!cls) {
        WNDCLASSW wc = {}; wc.lpfnWndProc = RbBoxProc; wc.hInstance = GetModuleHandleW(nullptr);
        wc.hCursor = LoadCursorW(nullptr, IDC_ARROW); wc.lpszClassName = L"MEBRecBox"; wc.style = CS_DROPSHADOW;
        RegisterClassW(&wc); cls = true;
    }
    if (!g_rbBox) {
        g_rbBox = CreateWindowExW(WS_EX_TOPMOST | WS_EX_TOOLWINDOW, L"MEBRecBox", L"", WS_POPUP,
                                  0, 0, D(250), D(64), g_hwnd, nullptr, GetModuleHandleW(nullptr), nullptr);
        struct { int id; const wchar_t* t; int x; int w; } B[] = {
            { ID_RBOX_PLAY, L"▶ 播放", 10, 72 }, { ID_RBOX_REC, L"● 录制", 88, 82 }, { ID_RBOX_SAVE, L"💾 保存", 176, 64 } };
        for (auto& b : B) {
            HWND hb = CreateWindowExW(0, L"BUTTON", b.t, WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                                      D(b.x), D(14), D(b.w), D(36), g_rbBox, (HMENU)(INT_PTR)b.id,
                                      GetModuleHandleW(nullptr), nullptr);
            SendMessageW(hb, WM_SETFONT, (WPARAM)GetFontBm(), TRUE);
        }
    }
    RECT ar = { 0 }, wr = { 0 };
    HWND icon = GetDlgItem(g_hwnd, ID_BTN_REC);
    GetWindowRect(icon ? icon : g_hwnd, &ar);
    GetWindowRect(g_rbBox, &wr);
    int w = wr.right - wr.left, h = wr.bottom - wr.top;
    int x = ar.left + (ar.right - ar.left) / 2 - w / 2;
    int y = ar.bottom + 6;
    int sw = GetSystemMetrics(0), sh = GetSystemMetrics(1);
    if (x + w > sw - 8) x = sw - 8 - w;
    if (x < 8) x = 8;
    if (y + h > sh - 8) y = ar.top - h - 6;
    ::SetWindowPos(g_rbBox, HWND_TOPMOST, x, y, w, h, SWP_SHOWWINDOW | SWP_NOACTIVATE);
    RbUpdateBox();
}

// ---- 录制 ----
static void RbStartRecord() {
    BrowserTab* t = ActiveTab();
    if (!t || !t->webview) { ToastMsg("请先在网页标签中打开页面再录制"); return; }
    g_rbSteps.clear(); g_rbDirty = false; g_rbState = RB_REC;
    t->webview->ExecuteScript(kRecorderJs, nullptr);
    RbUpdateBox();
    ToastMsg("开始录制浏览动作（点击/输入/滚动），再点「停止录制」");
}
static void RbStopRecord() {
    BrowserTab* t = ActiveTab();
    if (t && t->webview) t->webview->ExecuteScript(L"window.__mebRec&&(window.__mebRec.on=false); true;", nullptr);
    g_rbState = RB_IDLE;
    g_rbDirty = !g_rbSteps.empty();
    RbUpdateBox();
    ToastMsg(g_rbDirty ? "录制结束：点「保存」命名后即可重复播放" : "录制结束：没有捕获到动作");
}

// ---- 回放（CDP 可信事件） ----
static void RbCdp(const std::wstring& js) {
    BrowserTab* t = ActiveTab();
    if (!t || !t->webview) return;
    RunCdp(t->webview.Get(), L"Input.dispatchMouseEvent", js, [](HRESULT, const std::wstring&) {});
}
static void RbPlayStep(const std::string& line) {
    if (line.empty()) return;
    // 极简字段抽取（避免依赖 JSON 解析路径）
    auto num = [&](const char* key) -> int {
        std::string k = std::string("\"") + key + "\":";
        size_t p = line.find(k); if (p == std::string::npos) return 0;
        p += k.size(); while (p < line.size() && line[p] == ' ') p++;
        bool neg = (p < line.size() && line[p] == '-'); if (neg) p++;
        int v = 0; while (p < line.size() && isdigit((unsigned char)line[p])) { v = v * 10 + (line[p] - '0'); p++; }
        return neg ? -v : v;
    };
    auto str = [&](const char* key) -> std::string {
        std::string k = std::string("\"") + key + "\":\"";
        size_t p = line.find(k); if (p == std::string::npos) return "";
        p += k.size(); std::string out;
        for (; p < line.size() && line[p] != '"'; p++) { if (line[p] == '\\' && p + 1 < line.size()) p++; out += line[p]; }
        return out;
    };
    std::wstring ev;
    if (line.find("\"t\":\"click\"") != std::string::npos) {
        int x = num("x"), y = num("y");
        wchar_t b1[256], b2[256], b3[256];
        swprintf(b1, 256, L"{\"type\":\"mouseMoved\",\"x\":%d,\"y\":%d}", x, y);
        swprintf(b2, 256, L"{\"type\":\"mousePressed\",\"x\":%d,\"y\":%d,\"button\":\"left\",\"buttons\":1,\"clickCount\":1}", x, y);
        swprintf(b3, 256, L"{\"type\":\"mouseReleased\",\"x\":%d,\"y\":%d,\"button\":\"left\",\"buttons\":0,\"clickCount\":1}", x, y);
        RbCdp(b1); Sleep(60); RbCdp(b2); Sleep(40); RbCdp(b3);
    } else if (line.find("\"t\":\"key\"") != std::string::npos) {
        int vk = num("vk");
        if (vk > 0 && vk < 256) {
            BrowserTab* t = ActiveTab();
            if (t && t->webview) {
                wchar_t d[192], u[192];
                swprintf(d, 192, L"{\"type\":\"keyDown\",\"windowsVirtualKeyCode\":%d}", vk);
                swprintf(u, 192, L"{\"type\":\"keyUp\",\"windowsVirtualKeyCode\":%d}", vk);
                RunCdp(t->webview.Get(), L"Input.dispatchKeyEvent", d, [](HRESULT, const std::wstring&) {});
                Sleep(30);
                RunCdp(t->webview.Get(), L"Input.dispatchKeyEvent", u, [](HRESULT, const std::wstring&) {});
            }
        }
    } else if (line.find("\"t\":\"scroll\"") != std::string::npos) {
        int y = num("y");
        RECT rc = { 0 }; GetClientRect(g_hwnd, &rc);
        wchar_t b[256];
        swprintf(b, 256, L"{\"type\":\"mouseWheel\",\"x\":%d,\"y\":%d,\"deltaX\":0,\"deltaY\":%d}",
                 rc.right / 2, rc.bottom / 2, (std::max)(240, (y % 600) + 240));
        RbCdp(b);
    } else if (line.find("\"t\":\"input\"") != std::string::npos) {
        std::string v = str("v");
        BrowserTab* t = ActiveTab();
        if (t && t->webview && !v.empty()) {
            std::wstring p = L"{\"text\":\"" + u8to16(v) + L"\"}";
            RunCdp(t->webview.Get(), L"Input.insertText", p, [](HRESULT, const std::wstring&) {});
        }
    }
}
static void RbPlayTick() {
    if (g_rbState != RB_PLAY) { KillTimer(g_hwnd, ID_RB_TIMER); return; }
    if (GetTickCount() < g_rbNextAt) return;
    if (g_rbPlayIdx >= (int)g_rbPlayLines.size()) {
        if (g_rbPlayLoop) g_rbPlayIdx = 0;
        else { KillTimer(g_hwnd, ID_RB_TIMER); g_rbState = RB_IDLE; RbUpdateBox(); ToastMsg("播放完成"); return; }
    }
    RbPlayStep(g_rbPlayLines[(size_t)g_rbPlayIdx++]);
    g_rbNextAt = GetTickCount() + 700;
}
static void RbStartPlayback(const std::string& steps, bool loop) {
    g_rbPlayLines.clear();
    size_t p = 0;
    while (p < steps.size()) {
        size_t q = steps.find('\n', p);
        if (q == std::string::npos) q = steps.size();
        std::string ln = steps.substr(p, q - p);
        if (ln.find('{') != std::string::npos) g_rbPlayLines.push_back(ln);
        p = q + 1;
    }
    if (g_rbPlayLines.empty()) { ToastMsg("该方案没有可播放的动作"); return; }
    g_rbPlayIdx = 0; g_rbPlayLoop = loop ? 1 : 0; g_rbState = RB_PLAY; g_rbNextAt = 0;
    SetTimer(g_hwnd, ID_RB_TIMER, 150, nullptr);
    RbUpdateBox();
    ToastMsg(loop ? "循环播放中（再点停止结束）" : "开始播放");
}
static void RbShowPlayMenu() {
    auto& C = AppCore::inst();
    HMENU m = CreatePopupMenu();
    int idx = 1;
    std::vector<std::pair<int, std::string>> act;   // id=action_plan id
    std::vector<std::pair<int, std::string>> brw;   // 参数方案
    for (auto& a : C.listActionPlans()) { AppendMenuW(m, MF_STRING, 1000 + idx, (L"🎬 " + u8to16(a.name)).c_str()); act.push_back({1000 + idx, a.steps}); idx++; }
    if (!act.empty()) AppendMenuW(m, MF_SEPARATOR, 0, nullptr);
    for (auto& p : C.plans) { AppendMenuW(m, MF_STRING, 2000 + idx, (L"⚙ " + u8to16(p.name) + L"（参数方案）").c_str()); brw.push_back({2000 + idx, p.name}); idx++; }
    POINT pt; GetCursorPos(&pt);
    int r = TrackPopupMenu(m, TPM_RETURNCMD | TPM_LEFTBUTTON, pt.x, pt.y, 0, g_hwnd, nullptr);
    if (r == 0) { DestroyMenu(m); return; }
    int loop = 0;
    if (r >= 1000) {   // 动作方案：Shift 键 = 循环播放
        loop = (GetKeyState(VK_SHIFT) & 0x8000) ? 1 : 0;
        for (auto& x : act) if (x.first == r) { RbStartPlayback(x.second, loop != 0); break; }
    } else {
        for (auto& x : brw) if (x.first == r) { StartBrowse(x.second.empty() ? "generic" : x.second); break; }
    }
    DestroyMenu(m);
}
static void RbSaveRecording() {
    if (g_rbSteps.empty()) { ToastMsg("没有可保存的录制内容"); return; }
    BrowserTab* t = ActiveTab();
    std::wstring cur = t ? t->url : L"";
    BmDlgCtx r = ShowBmDlg(g_hwnd, L"保存录制方案", L"录制方案", cur, 0);
    if (!r.ok || r.name.empty()) return;
    int nid = AppCore::inst().saveActionPlan(u16to8(r.name), "", g_rbSteps);
    if (nid > 0) { g_rbDirty = false; RbUpdateBox(); ToastMsg("录制方案已保存：" + u16to8(r.name)); }
    else ToastMsg("保存失败");
}
static void RbOnEvents(const std::string& json) {
    if (g_rbState != RB_REC) return;
    size_t p = json.find('[');
    if (p == std::string::npos) return;
    for (size_t i = p; i < json.size(); i++) {
        if (json[i] != '{') continue;
        int depth = 0; size_t j = i;
        for (; j < json.size(); j++) {
            if (json[j] == '{') depth++;
            else if (json[j] == '}') { depth--; if (depth == 0) break; }
        }
        if (j >= json.size()) break;
        g_rbSteps += json.substr(i, j - i + 1) + "\n";
        i = j;
    }
    PushState();
}
static void RbOnContent(const std::string& json, bool snap) {
    auto& C = AppCore::inst();
    BrowserTab* t = ActiveTab();
    std::string plat = t ? t->platform : "";
    size_t u = json.find("\"url\":\"");
    std::string url;
    if (u != std::string::npos) { size_t s2 = u + 7; size_t e2 = s2; while (e2 < json.size() && json[e2] != '"') e2++; url = json.substr(s2, e2 - s2); }
    size_t it = json.find("\"items\":[");
    if (it == std::string::npos) return;
    size_t i = it + 9;
    while (i < json.size()) {
        while (i < json.size() && (json[i] == ' ' || json[i] == ',' || json[i] == '[')) i++;
        if (i >= json.size() || json[i] == ']') break;
        if (json[i] != '"') { i++; continue; }
        std::string txt; i++;
        for (; i < json.size() && json[i] != '"'; i++) {
            if (json[i] == '\\' && i + 1 < json.size()) {
                char c = json[i + 1];
                if (c == 'n') txt += ' '; else if (c == 'u') { i += 5; } else { txt += c; i++; }
                continue;
            }
            txt += json[i];
        }
        i++;
        if (txt.size() < 12) continue;
        std::string title = txt.size() > 60 ? txt.substr(0, 60) : txt;
        C.addPost(plat, title, "", url, txt, "");
    }
    if (snap) MobileDebug(("content-snap: " + url).c_str());
}
'''

# 插入到 WndProc 之前
anchor = '// ---------------- 窗口 ----------------'
s = open(M, encoding='utf-8', errors='replace').read()
assert s.count(anchor) == 1
s = s.replace(anchor, MODULE + '\n' + anchor, 1)
open(M, 'w', encoding='utf-8', newline='').write(s)
print('ok: 模块插入')

# 前向声明（供 1460 行的消息处理器调用）
rep('''static bool IsAdLink(const std::string& s);''',
'''static bool IsAdLink(const std::string& s);
static void RbOnEvents(const std::string& json);
static void RbOnContent(const std::string& json, bool snap);''', '前向声明')

# 消息分支
rep('''                        if (s.find(L"page_scroll") != std::wstring::npos) {''',
'''                        if (s.find(L"rec_evt") != std::wstring::npos) { RbOnEvents(u16to8(s)); return S_OK; }
                        if (s.find(L"content_inc") != std::wstring::npos) { RbOnContent(u16to8(s), false); return S_OK; }
                        if (s.find(L"content_snap") != std::wstring::npos) { RbOnContent(u16to8(s), true); return S_OK; }
                        if (s.find(L"page_scroll") != std::wstring::npos) {''', '消息分支')

# 命令：点图标打开功能框
rep('''        if (id == ID_BTN_ADDBM) { AddCurrentToBookmarks(); return 0; }  // 地址栏 ⭐ 收藏当前页''',
'''        if (id == ID_BTN_ADDBM) { AddCurrentToBookmarks(); return 0; }  // 地址栏 ⭐ 收藏当前页
        if (id == ID_BTN_REC) { RbShowBox(); return 0; }                 // 录制/播放功能框''', '点击图标')

# 绘制分支
rep('''    else if (id == ID_BTN_SAVEPAGE) return L"保存网页";''',
'''    else if (id == ID_BTN_REC) { RbDrawIcon(dc, r); return true; }
    else if (id == ID_BTN_SAVEPAGE) return L"保存网页";''', '图标绘制')

# 定时器：播放推进
rep('''        if (wp == ID_ACCT_VERIFY_TIMER) {''',
'''        if (wp == ID_RB_TIMER) { RbPlayTick(); return 0; }
        if (wp == ID_ACCT_VERIFY_TIMER) {''', '播放定时器')

print('阶段二完成')
