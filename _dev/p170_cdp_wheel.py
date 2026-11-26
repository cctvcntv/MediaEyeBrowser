# -*- coding: utf-8 -*-
"""p170: 滚动改用 CDP 真滚轮（浏览器自己决定滚哪个容器，等价人手滚轮）+ JS 兜底自愈

根因：JS 版滚动在抖音「精选/推荐」这类虚拟列表里滚的是内部容器，页面上看不出变化
（用户：开了但没在刷）。改用 CDP Input.dispatchMouseEvent(mouseWheel) 发真实滚轮事件，
若连续两拍探测到页面没位移，再用 JS 找可滚容器兜底。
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


# 1) 前向声明 RunCdp（引擎在它定义之前）
rep("""// ==================== 自动刷屏（自动键鼠）引擎 ====================
static void AutoScrollPushState(bool force = false);""",
    """// ==================== 自动刷屏（自动键鼠）引擎 ====================
static void AutoScrollPushState(bool force = false);
static void RunCdp(ICoreWebView2* wv, const std::wstring& method, const std::wstring& params,
                   std::function<void(HRESULT, const std::wstring&)> cb);   // 定义在后部""",
    'RunCdp 前向声明')

# 2) 探测状态
rep("""static std::wstring g_asLastErr;""",
    """static std::wstring g_asLastErr;
static int    g_asPosProbe = -1;        // 上一次探测到的滚动位置
static int    g_asStuck    = 0;         // 连续未位移次数（触发 JS 兜底）""",
    '探测状态')

# 3) 探测脚本 + CDP 滚轮 + 自愈逻辑，替换 tick 里的执行段
rep("""    g_asScrolls++;
    const int seq = g_asScrolls;
    t->webview->ExecuteScript(AutoScrollJs().c_str(),
        Make<ScriptHandler>([seq](HRESULT hr, const std::wstring& jr) {
            // ret>0=本次滚动像素；-1=到底/滚不动；-2=脚本异常
            if (seq == 1 || seq % 10 == 0)
                MobileDebug(("autoscroll: scroll #" + std::to_string(seq) + " ret=" +
                             u16to8(jr).substr(0, 10)).c_str());
        }).Get());
    AutoScrollScheduleNext();
    AutoScrollPushState();""",
    """    g_asScrolls++;
    const int seq = g_asScrolls;
    // ① 真滚轮：CDP 合成 mouseWheel（浏览器自己决定滚哪个容器，等价人手滚轮，后台也生效）
    {
        wchar_t p[256];
        _snwprintf_s(p, _TRUNCATE,
                     L"{\\"type\\":\\"mouseWheel\\",\\"x\\":320,\\"y\\":300,\\"deltaX\\":0,\\"deltaY\\":%d}",
                     g_asStep);
        RunCdp(t->webview.Get(), L"Input.dispatchMouseEvent", p,
               [seq](HRESULT hr, const std::wstring&) {
                   if (seq == 1 || seq % 20 == 0)
                       MobileDebug(("autoscroll: wheel #" + std::to_string(seq) +
                                    " hr=" + std::to_string((int)hr)).c_str());
               });
    }
    // ② 自愈探测：连续两拍没位移 → 用 JS 找可滚容器兜底（部分站点不吃合成滚轮）
    t->webview->ExecuteScript(
        L"(function(){try{var m=0;var d=document.scrollingElement||document.documentElement;"
        L"if(d&&d.scrollTop>m)m=d.scrollTop;"
        L"var all=document.querySelectorAll('div,main,section,article');"
        L"for(var i=0;i<all.length;i++){var e=all[i],r=e.getBoundingClientRect();"
        L"if(r.width<200||r.height<200)continue;var oy=getComputedStyle(e).overflowY;"
        L"if((oy==='auto'||oy==='scroll'||oy==='overlay')&&e.scrollHeight>e.clientHeight+150&&e.scrollTop>m)m=e.scrollTop;}"
        L"return Math.round(m);}catch(e){return -1;}})()",
        Make<ScriptHandler>([seq](HRESULT hr, const std::wstring& jr) {
            int pos = atoi(u16to8(jr).c_str());
            if (pos < 0) return;
            if (g_asPosProbe == pos) {
                g_asStuck++;
                if (g_asStuck >= 2 && BrowserTab* b = nullptr) {}
                if (g_asStuck >= 2) {
                    for (auto& tt : g_tabs) if (tt.id == g_asTabId && tt.webview) {
                        tt.webview->ExecuteScript(AutoScrollJs().c_str(), nullptr);
                        MobileDebug("autoscroll: js-fallback scroll");
                        break;
                    }
                    g_asStuck = 0;
                }
            } else {
                g_asStuck = 0;
            }
            g_asPosProbe = pos;
            if (seq == 1 || seq % 20 == 0)
                MobileDebug(("autoscroll: pos=" + std::to_string(pos) +
                             " stuck=" + std::to_string(g_asStuck)).c_str());
        }).Get());
    AutoScrollScheduleNext();
    AutoScrollPushState();""",
    'CDP 滚轮 + 自愈兜底')

# 4) 启动时重置探测
rep("""    g_asLastErr.clear();
    g_asRun = true;""",
    """    g_asLastErr.clear();
    g_asPosProbe = -1;
    g_asStuck = 0;
    g_asRun = true;""", '启动重置探测')

print('done')
