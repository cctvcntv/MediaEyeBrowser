# -*- coding: utf-8 -*-
"""① 自动浏览热键 Ctrl+Alt+A 启停 ② 中键拖拽滚屏动作"""
ROOT = r'D:\AIbrower\MediaEyeBrowser'
H, C, M, P = ROOT + r'\core.h', ROOT + r'\core.cpp', ROOT + r'\main.cpp', ROOT + r'\panel\panel.html'


def rep(path, old, new, tag, cnt=1):
    s = open(path, encoding='utf-8', errors='replace').read()
    n = s.count(old)
    assert n == cnt, '%s: 命中 %d' % (tag, n)
    open(path, 'w', encoding='utf-8', newline='').write(s.replace(old, new, cnt))
    print('ok:', tag)


# ---------- 1. 热键 ----------
rep(M, '''static const int kHotkeyAddBm = 0xC0D0;      // Ctrl+D 收藏当前页''',
    '''static const int kHotkeyAddBm = 0xC0D0;      // Ctrl+D 收藏当前页
static const int kHotkeyBrowse = 0xC0A1;     // Ctrl+Alt+A 自动浏览启停（避开网页 Ctrl+A 全选）''', '热键常量')

rep(M, '''        else if (wp == kHotkeyFocusAddr) {  // Ctrl+L：聚焦地址栏并全选''',
'''        else if (wp == kHotkeyBrowse) {
            auto& C0 = AppCore::inst();
            if (C0.browsing) StopBrowse("自动浏览已停止（快捷键）");
            else {
                SetConsoleMode(false);                       // 若在工作台，先回浏览视图
                StartBrowse(C0.activePlatform.empty() ? "generic" : C0.activePlatform);
            }
        }
        else if (wp == kHotkeyFocusAddr) {  // Ctrl+L：聚焦地址栏并全选''', 'WM_HOTKEY 处理')

rep(M, '''        RegisterHotKey(hwnd, kHotkeyFocusAddr, MOD_CONTROL, 'L');  // Ctrl+L 聚焦地址栏''',
    '''        RegisterHotKey(hwnd, kHotkeyFocusAddr, MOD_CONTROL, 'L');  // Ctrl+L 聚焦地址栏
        RegisterHotKey(hwnd, kHotkeyBrowse, MOD_CONTROL | MOD_ALT, 'A');  // Ctrl+Alt+A 自动浏览启停''', '注册热键')

# ---------- 2. 方案参数：中键拖拽概率 ----------
rep(H, '''        int keyPct = 0;                          // 键盘翻页（PageDown/空格）占比 %''',
    '''        int midDragPct = 12;                     // 中键拖拽滚屏占比 %（真人常用中键自动滚动）
        int keyPct = 0;                          // 键盘翻页（PageDown/空格）占比 %''', 'BrowseParams.midDragPct')

rep(C, '''"topPct=%d|deepMin=%d|deepMax=%d|mouseSpeed=%d|keyPct=%d|extractSec=%d|store=%d",''',
    '''"topPct=%d|deepMin=%d|deepMax=%d|mouseSpeed=%d|midDragPct=%d|keyPct=%d|extractSec=%d|store=%d",''',
    'cfg 序列化添加 midDragPct')
rep(C, '''        p.clickPct, p.topPct, p.deepMin, p.deepMax, p.mouseSpeed, p.keyPct, p.extractSec, p.store ? 1 : 0);''',
    '''        p.clickPct, p.topPct, p.deepMin, p.deepMax, p.mouseSpeed, p.midDragPct, p.keyPct, p.extractSec, p.store ? 1 : 0);''',
    'cfg 序列化实参')
rep(C, '''            else if (k == "keyPct") p.keyPct = n < 0 ? 0 : (n > 100 ? 100 : n);''',
    '''            else if (k == "keyPct") p.keyPct = n < 0 ? 0 : (n > 100 ? 100 : n);
            else if (k == "midDragPct") p.midDragPct = n < 0 ? 0 : (n > 40 ? 40 : n);''', 'cfg 解析 midDragPct')

# ---------- 3. 中键拖拽滚屏实现 ----------
rep(M, '''static void BrwScrollPct(int frac) {''',
'''// 中键拖拽滚屏：按下中键 → 小幅拖动 → 松开；未产生位移时退回滚轮
static void BrwMidDragScroll() {
    BrowserTab* t = ActiveTab();
    if (!t || !t->webview) return;
    RECT rc = { 0 };
    GetClientRect(g_hwnd, &rc);
    int cx = rc.right / 2, cy = rc.bottom / 2;
    auto noop = [](HRESULT, const std::wstring&) {};
    wchar_t ev[320];
    swprintf(ev, 320, L"{\\"type\\":\\"mousePressed\\",\\"x\\":%d,\\"y\\":%d,\\"button\\":\\"middle\\","
                      L"\\"buttons\\":4,\\"clickCount\\":1}", cx, cy);
    RunCdp(t->webview.Get(), L"Input.dispatchMouseEvent", ev, noop);
    for (int k = 1; k <= 4; k++) {                      // 向下拖 40~120px，交给中键自动滚动
        swprintf(ev, 320, L"{\\"type\\":\\"mouseMoved\\",\\"x\\":%d,\\"y\\":%d,\\"button\\":\\"middle\\","
                          L"\\"buttons\\":4}", cx, cy + k * (10 + (rand() % 12)));
        RunCdp(t->webview.Get(), L"Input.dispatchMouseEvent", ev, noop);
        Sleep(60);
    }
    swprintf(ev, 320, L"{\\"type\\":\\"mouseReleased\\",\\"x\\":%d,\\"y\\":%d,\\"button\\":\\"middle\\","
                      L"\\"buttons\\":0,\\"clickCount\\":1}", cx, cy + 60);
    RunCdp(t->webview.Get(), L"Input.dispatchMouseEvent", ev, noop);
    // 兜底：合成事件未必触发渲染器的中键自动滚动 → 补一次滚轮，保证真的有位移
    swprintf(ev, 320, L"{\\"type\\":\\"mouseWheel\\",\\"x\\":%d,\\"y\\":%d,\\"deltaX\\":0,\\"deltaY\\":%d}",
             cx, cy, 300 + (rand() % 300));
    RunCdp(t->webview.Get(), L"Input.dispatchMouseEvent", ev, noop);
}

static void BrwScrollPct(int frac) {''', '中键拖拽实现')

# ---------- 4. 引擎：把中键拖拽纳入动作权重 ----------
rep(M, '''    int scrollP = 100 - backP - clickP - topP;
    if (scrollP < 10) scrollP = 10;                 // 翻屏永远是主行为
    int r = rand() % 100;
    if (r < scrollP) {''',
'''    int midP = C.bp.midDragPct < 0 ? 0 : (C.bp.midDragPct > 40 ? 40 : C.bp.midDragPct);
    int scrollP = 100 - backP - clickP - topP - midP;
    if (scrollP < 10) { midP = 0; scrollP = 100 - backP - clickP - topP; }   // 翻屏保底
    int r = rand() % 100;
    if (r < midP) {                                 // 中键拖拽滚屏（模拟真人中键自动滚动）
        BrwMidDragScroll();
        C.browseAct = 1;
        C.browseRem = readBase + (int)(rand() % (dwellHi + 1));
        C.browseActName = "中键拖屏";
    } else if (r < midP + scrollP) {''', '动作权重含中键')

# ---------- 5. 命令/状态：midDragPct ----------
rep(M, '''            setI("keyPct", p.keyPct, 0, 100);''',
    '''            setI("keyPct", p.keyPct, 0, 100);
            setI("midDragPct", p.midDragPct, 0, 40);''', 'plan_save 参数')
rep(M, '''    bpj.set("keyPct", Json::makeNum(C.bp.keyPct));''',
    '''    bpj.set("keyPct", Json::makeNum(C.bp.keyPct));
    bpj.set("midDragPct", Json::makeNum(C.bp.midDragPct));''', 'PushState bp')
rep(M, '''        o.set("keyPct", Json::makeNum(p.keyPct));''',
    '''        o.set("keyPct", Json::makeNum(p.keyPct));
        o.set("midDragPct", Json::makeNum(p.midDragPct));''', 'PushState plans')

# ---------- 6. 面板：编辑器滑杆 + 热键提示 ----------
rep(P, '''        <label>键盘翻页占比 <span class="pe-out" id="peKeyOut">0 %</span>
          <input type="range" id="peKeyPct" data-k="keyPct" min="0" max="100"></label>''',
'''        <label>中键拖拽滚屏 <span class="pe-out" id="peMidOut">12 %</span>
          <input type="range" id="peMidDragPct" data-k="midDragPct" min="0" max="40"></label>
        <label>键盘翻页占比 <span class="pe-out" id="peKeyOut">0 %</span>
          <input type="range" id="peKeyPct" data-k="keyPct" min="0" max="100"></label>''', '编辑器加中键滑杆')

rep(P, '''  $('#peKeyOut').textContent = `${peVal('keyPct')} %`;''',
    '''  $('#peKeyOut').textContent = `${peVal('keyPct')} %`;
  if ($('#peMidOut')) $('#peMidOut').textContent = `${peVal('midDragPct')} %`;''', 'peSync 中键输出')

rep(P, '''    maxMin: 5, readSec: 4, dwellMax: 3, scrollMin: 45, scrollMax: 95,
    scrollSmooth: 1, backMin: 4, backMax: 16, backPct: 19, clickPct: 18, topPct: 8, deepMin: 9,
    deepMax: 16, mouseSpeed: 6, keyPct: 0, extractSec: 4, mouseMove: 1, clickLinks: 1, store: 1, anthropo: 1''',
'''    maxMin: 5, readSec: 4, dwellMax: 3, scrollMin: 45, scrollMax: 95,
    scrollSmooth: 1, backMin: 4, backMax: 16, backPct: 19, clickPct: 18, topPct: 8, deepMin: 9,
    deepMax: 16, mouseSpeed: 6, midDragPct: 12, keyPct: 0, extractSec: 4, mouseMove: 1, clickLinks: 1, store: 1, anthropo: 1''',
    '编辑器默认值')

rep(P, '''        <span class="dim" style="font-size:12px" id="brPlanHint">打开已绑定专属方案的网站后点开始，会自动套用该网站的方案</span>''',
'''        <span class="dim" style="font-size:12px" id="brPlanHint">打开已绑定专属方案的网站后点开始，会自动套用该网站的方案</span>
        <span class="dim" style="font-size:12px">快捷键 <b>Ctrl+Alt+A</b> 开始/停止自动浏览</span>''', '自动浏览页热键提示')

print('完成')
