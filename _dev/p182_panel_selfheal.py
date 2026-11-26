# -*- coding: utf-8 -*-
"""p182: 工作台（面板）自愈 —— 面板 WebView2 掉了/卡死时点「工作台」不再无反应

根因：面板 WebView2 控制器一旦创建失败或渲染进程崩溃，g_panelWebview 为空/失联；
SetConsoleMode 只改标志位 + 重排布局，于是「工作台打不开」（点了没反应，或一片空白）。

修法：
1) InitPanel 幂等 + 提供 PanelUrl()；
2) 进控制台模式时若面板不存在 → 立即重建；
3) 看门狗（6s）：面板发 ping，面板回 pong；20s 没有 pong 或脚本调用失败 → 重新 Navigate 面板页（必要时重建）。
"""
import io
import sys

ROOT = r'D:\AIbrower\MediaEyeBrowser'

p = ROOT + r'\main.cpp'
s = io.open(p, 'r', encoding='utf-8', newline='').read()


def rep(old, new, tag, cnt=1):
    global s
    if s.count(old) != cnt:
        print('[FAIL] %s count=%d' % (tag, s.count(old)))
        sys.exit(1)
    s = s.replace(old, new, cnt)
    io.open(p, 'w', encoding='utf-8', newline='').write(s)
    print('[ok] %s' % tag)


# 1) 面板 URL 助手 + 状态位
rep("""// ---------------- 面板初始化 ----------------
static void InitPanel() {""",
    """// ---------------- 面板初始化 ----------------
static bool  g_panelInited = false;      // 是否已发起过创建（防重复）
static DWORD g_panelPongAt = 0;          // 最近一次面板 pong 时间（看门狗用）
static int   g_panelFail = 0;            // 面板脚本调用连续失败次数
static void InitPanel();
static void SetConsoleMode(bool on);

static std::wstring PanelUrl() {
    return L"https://panel/panel.html?v=20261110e";   // ?v= 破 WebView2 面板缓存（改 panel.html 必须同步 bump）
}

// 面板自愈：重建 / 重载（点「工作台」无反应、面板空白时用）
static void PanelHeal(const char* why) {
    MobileDebug((std::string("panel-heal: ") + why).c_str());
    if (!g_panelWebview) {
        g_panelInited = false;
        InitPanel();
        return;
    }
    g_panelFail = 0;
    g_panelPongAt = GetTickCount();
    g_panelWebview->Navigate(PanelUrl().c_str());
}

static void InitPanel() {
    if (g_panelInited || g_panelWebview) return;      // 幂等：只建一次
    g_panelInited = true;""", 'PanelUrl + PanelHeal + InitPanel 幂等')

# 2) Navigate 用 PanelUrl()
rep("""            wv3->Navigate(L"https://panel/panel.html?v=20261110d");  // ?v= 破 WebView2 面板缓存（改 panel.html 后必须同步 bump）""",
    """            wv3->Navigate(PanelUrl().c_str());""", 'InitPanel 用 PanelUrl')

# 3) 面板就绪时记 pong 时间
rep("""        // 通知主窗口：面板就绪
        PostMessage(g_hwnd, WM_APP_PANEL_READY, 0, 0);""",
    """        // 通知主窗口：面板就绪
        g_panelPongAt = GetTickCount();
        PostMessage(g_hwnd, WM_APP_PANEL_READY, 0, 0);""", '就绪记时')

# 4) 进控制台模式时面板缺失/失联 → 自愈
rep("""    bool changed = (g_consoleMode != on);
    g_consoleMode = on;
    SetLayout();
    if (changed) RefreshTabBar();
}""",
    """    bool changed = (g_consoleMode != on);
    g_consoleMode = on;
    SetLayout();
    if (changed) RefreshTabBar();
    // 面板掉了就是「工作台打不开」：缺 webview 重建，长时间没 pong 重载
    if (on) {
        if (!g_panelWebview) {
            PanelHeal("no panel webview on console mode");
        } else if (g_panelPongAt && (GetTickCount() - g_panelPongAt) > 20000) {
            PanelHeal("panel silent > 20s");
        }
    }
}""", 'SetConsoleMode 自愈')

# 5) 看门狗定时器
rep("""#define ID_MDPLAY_TIMER 8113""",
    """#define ID_MDPLAY_TIMER 8113
#define ID_PANEL_WD_TIMER 8105          // 面板看门狗（6s ping，20s 无响应则自愈）""", '看门狗定时器 id')

rep("""static void MdPlayTick() {""",
    """// 面板看门狗：控制台模式下 ping 面板，超时/失败则重载或重建
static void PanelWatchdogTick() {
    if (!g_consoleMode) return;
    if (!g_panelWebview) {
        if (g_panelInited) g_panelInited = false;
        PanelHeal("watchdog: no webview");
        return;
    }
    if (g_panelPongAt && (GetTickCount() - g_panelPongAt) > 20000) {
        PanelHeal("watchdog: no pong for 20s");
        return;
    }
    SendPanel("ping", Json::makeObj());          // 面板收到回 pong
    g_panelWebview->ExecuteScript(L"1", Make<ScriptHandler>([](HRESULT hr, const std::wstring&) {
        if (FAILED(hr)) {
            if (++g_panelFail >= 2) {            // 两次都失败 → 重载
                g_panelFail = 0;
                PanelHeal("watchdog: script failed");
            }
        } else {
            g_panelFail = 0;
        }
    }).Get());
}

static void MdPlayTick() {""", '看门狗实现')

# 6) WM_TIMER 分支
rep("""        if (wp == ID_MDPLAY_TIMER) { MdPlayTick(); return 0; }""",
    """        if (wp == ID_MDPLAY_TIMER) { MdPlayTick(); return 0; }
        if (wp == ID_PANEL_WD_TIMER) { PanelWatchdogTick(); return 0; }""", 'WM_TIMER 分派看门狗')

# 7) pong 命令
rep("""    } else if (cmd == "refresh_state") {""",
    """    } else if (cmd == "pong") {
        g_panelPongAt = GetTickCount();
        g_panelFail = 0;
    } else if (cmd == "panel_heal") {          // 面板自身诊断/手动恢复
        PanelHeal("panel request");
    } else if (cmd == "refresh_state") {""", 'pong / panel_heal 命令')

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('main.cpp done')

# 8) 启动看门狗定时器（找 WinMain 里 SetTimer 的地方）
s = io.open(p, 'r', encoding='utf-8', newline='').read()
anchor = None
for cand in ('    SetTimer(g_hwnd, ID_REPAINT_TIMER',
                 '    SetTimer(g_hwnd, ID_ACCT_VERIFY_TIMER'):
    if cand in s:
        anchor = cand
        break
if anchor is None:
    print('[warn] 未找到 SetTimer 启动点，需手工加看门狗定时器')
else:
    s = s.replace(anchor, "    SetTimer(g_hwnd, ID_PANEL_WD_TIMER, 6000, nullptr);   // 面板看门狗\n" + anchor, 1)
    io.open(p, 'w', encoding='utf-8', newline='').write(s)
    print('[ok] 看门狗定时器已启动')

# 9) 面板：ping → pong
pp = ROOT + r'\panel\panel.html'
t = io.open(pp, 'r', encoding='utf-8', newline='').read()
old = "  if (d.type === 'md_play') { mdRenderPlay(d.data || {}); }"
if t.count(old) != 1:
    print('[FAIL] panel ping anchor', t.count(old))
    sys.exit(1)
t = t.replace(old, old + "\n  if (d.type === 'ping') { call('pong', {}); return; }   // 面板看门狗应答")
io.open(pp, 'w', encoding='utf-8', newline='').write(t)
print('[ok] 面板加 ping→pong')

# 10) 文档缓存键同步（C4 用例要求）
for f, a, b in [('README.md', '20261110d', '20261110e'),
                ('docs/06-研发交接-20261106.md', '20261110d', '20261110e')]:
    fp = ROOT + '\\' + f.replace('/', '\\')
    x = io.open(fp, 'r', encoding='utf-8', newline='').read()
    n = x.count(a)
    io.open(fp, 'w', encoding='utf-8', newline='').write(x.replace(a, b))
    print('[ok] %s 缓存键 %d 处 → %s' % (f, n, b))
print('done')
