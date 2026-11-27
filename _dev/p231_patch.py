import io
p = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(p, encoding='utf-8', newline='').read()

def rep(a, b, tag, cnt=1):
    global s
    if s.count(a) != cnt:
        print('[FAIL]', tag, 'count=%d' % s.count(a))
        return False
    s = s.replace(a, b, cnt)
    print('[ok]', tag)
    return True

# ---------------------------------------------------------------
# 长稳测试发现的真问题（R2 抖音 60min：入库 906 条后彻底停流）
#   根因：TabSleepTick 允许"刷屏目标标签"被休眠 → 渲染进程挂起
#         → CDP Input.dispatchMouseEvent 返回 E_INVALIDARG(0x80070057)
#         → 滚动位置恒 0、JS 兜底也无效、采集断流
# 修法：① 刷屏目标标签在刷屏期间永不休眠，且已被挂起的立即唤醒
#       ② 每拍滚动前自检：目标标签若处于 suspended 先 Resume 再滚
#       ③ 滚轮连续失败记为 stuck，触发 JS 兜底（原来只在"位置不变"时才兜底）
# ---------------------------------------------------------------

# ① TabSleepTick：刷屏目标标签豁免
rep('''    for (auto& t : g_tabs) {
        if (t.id == curId || !t.webview || t.suspended) continue;
        auto it = lastSeen.find(t.id);''',
'''    for (auto& t : g_tabs) {
        if (t.id == curId || !t.webview || t.suspended) continue;
        if (g_asRun && t.id == g_asTabId) continue;   // 刷屏目标标签绝不休眠（否则渲染进程挂起，采集断流）
        auto it = lastSeen.find(t.id);''',
    'TabSleepTick：刷屏目标标签豁免休眠')

# ② AutoScrollTick 开头：目标标签若被挂起则唤醒
old_head = '''static void AutoScrollTick() {
    if (!g_asRun) { KillTimer(g_hwnd, ID_AUTOSCROLL_TIMER); return; }'''
new_head = '''static void AutoScrollTick() {
    if (!g_asRun) { KillTimer(g_hwnd, ID_AUTOSCROLL_TIMER); return; }
    // 目标标签若被休眠（历史版本或其它路径触发），先唤醒再滚动，否则 CDP 输入全部失败
    for (auto& tt : g_tabs) {
        if (tt.id != g_asTabId || !tt.webview || !tt.suspended) continue;
        ComPtr<ICoreWebView2_3> wv3;
        if (SUCCEEDED(tt.webview->QueryInterface(IID_PPV_ARGS(&wv3))) && SUCCEEDED(wv3->Resume())) {
            tt.suspended = false;
            g_asPosProbe = -1;
            g_asStuck = 0;
            MobileDebug(("autoscroll: resume-suspended tab=" + std::to_string(tt.id)).c_str());
        }
        break;
    }'''
rep(old_head, new_head, 'AutoScrollTick：滚动前自检唤醒')

# ③ 滚轮失败纳入 stuck：失败即累计，达阈值走 JS 兜底（不再死等"位置不变"）
rep('''                   if (seq == 1 || seq % 20 == 0)
                       MobileDebug(("autoscroll: wheel #" + std::to_string(seq) +
                                    " hr=" + std::to_string((int)hr)).c_str());''',
'''                   if (FAILED(hr)) {                      // CDP 输入失败：按卡住处理，交给 JS 兜底
                       g_asStuck += 2;
                       if (seq % 20 == 1 || g_asStuck <= 2)
                           MobileDebug(("autoscroll: wheel-fail #" + std::to_string(seq) +
                                        " hr=" + std::to_string((int)hr)).c_str());
                   } else if (seq == 1 || seq % 20 == 0) {
                       MobileDebug(("autoscroll: wheel #" + std::to_string(seq) + " ok").c_str());
                   }''',
    '滚轮失败计入 stuck → 走 JS 兜底')

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('done')
