# -*- coding: utf-8 -*-
"""p141: 修复「点工作台-实时信息-列表链接后，面板自己被导航走，回不到工作台」

根因：我给实时信息表加的行链接是 `<a href="真实URL">`，而面板里只有 `.alink[data-alid]`
（预警列表）被委托点击拦截并 preventDefault；实时信息的 `data-postid` 没在任何拦截列表里
→ WebView2 直接在**面板自身**里打开该链接，工作台面板被外部网页顶掉，点标签也回不来（模式没变，是内容被换掉了）。

修法：
1) 面板 JS：委托点击同时处理 `.alink[data-postid]` 与 `tr[data-postid]`，preventDefault 后交给应用新开标签；
   删掉原先 #stBody 上重复的行点击绑定（否则会开两个标签）。
2) 应用侧兜底：面板 WebView2 的 NavigationStarting 拦截所有非 `https://panel/` 的导航 → 取消并对该 URL 新开标签。
   这样任何遗漏的面板内链接/表单跳转都不会再把工作台顶掉。
"""
import io
import sys

PANEL = r'D:\AIbrower\MediaEyeBrowser\panel\panel.html'
MAIN = r'D:\AIbrower\MediaEyeBrowser\main.cpp'

# ---------------- 1) 面板 JS ----------------
p = io.open(PANEL, 'r', encoding='utf-8', newline='').read()


def pstep(old, new, tag, cnt=1):
    global p
    if p.count(old) != cnt:
        print('[FAIL] %s count=%d' % (tag, p.count(old)))
        sys.exit(1)
    p = p.replace(old, new, cnt)
    io.open(PANEL, 'w', encoding='utf-8', newline='').write(p)
    print('[ok] %s' % tag)


pstep("""document.addEventListener('click', ev => {
  if (ev.target.closest && ev.target.closest('button')) return;  // 操作按钮（修改/删除）不触发行点击
  const el = ev.target.closest && ev.target.closest('.alink, .alrow');
  if (el && el.dataset.alid) {
    ev.preventDefault();  // 面板内不整页导航，改由应用新标签打开（等效 _blank）
    const a = (P.alerts || []).find(x => x.id === Number(el.dataset.alid));
    if (a && a.url && /^https?:\\/\\//.test(a.url)) call('open_url', {url: a.url, platform: a.platform || ''});
  }
});""",
     """document.addEventListener('click', ev => {
  if (ev.target.closest && ev.target.closest('button')) return;  // 操作按钮（修改/删除）不触发行点击
  // 预警信息列表：整行或标题链接
  const el = ev.target.closest && ev.target.closest('.alink, .alrow');
  if (el && el.dataset.alid) {
    ev.preventDefault();  // 面板内不整页导航，改由应用新标签打开（等效 _blank）
    const a = (P.alerts || []).find(x => x.id === Number(el.dataset.alid));
    if (a && a.url && /^https?:\\/\\//.test(a.url)) call('open_url', {url: a.url, platform: a.platform || ''});
    return;
  }
  // 实时信息采集列表：标题链接 / 整行（关键：这里必须 preventDefault，
  // 否则 WebView2 会把「面板自己」导航到该网址，工作台页面就被顶掉了，点标签也回不来）
  const stEl = ev.target.closest && ev.target.closest('a[data-postid], tr[data-postid]');
  if (stEl) {
    ev.preventDefault();
    const pid = stEl.dataset.postid || (stEl.closest('tr[data-postid]') || {}).dataset?.postid;
    const x = (stItems || []).find(y => String(y.id) === String(pid));
    if (x && x.url && /^https?:\\/\\//.test(x.url)) call('open_url', {url: x.url, platform: x.platform || ''});
  }
});""", '面板委托点击：实时信息链接')

pstep("""  // 行点击 → 打开原文（标题链接自身已处理，这里兜住整行点击）
  add('#stBody', 'click', e => {
    if (e.target.closest('button') || e.target.closest('input') || e.target.closest('a')) return;
    const tr = e.target.closest('tr[data-postid]');
    if (!tr) return;
    const x = (stItems || []).find(y => String(y.id) === tr.dataset.postid);
    if (x && x.url) openPostUrl(x.url);
  });""",
     """  // 行点击统一由文档级委托处理（见文件末尾 document.addEventListener('click', ...)），避免双重开标签""",
     '移除重复的行点击绑定')

# ---------------- 2) 应用侧兜底：面板不允许被导航到外部站点 ----------------
m = io.open(MAIN, 'r', encoding='utf-8', newline='').read()


def mstep(old, new, tag, cnt=1):
    global m
    if m.count(old) != cnt:
        print('[FAIL] %s count=%d' % (tag, m.count(old)))
        sys.exit(1)
    m = m.replace(old, new, cnt)
    io.open(MAIN, 'w', encoding='utf-8', newline='').write(m)
    print('[ok] %s' % tag)


# 新增一个可取消导航的处理器类（放在 NavStartHandler 之后）
mstep("""class CookieHandler : public RuntimeClass<RuntimeClassFlags<ClassicCom>,
                                          ICoreWebView2GetCookiesCompletedHandler> {""",
      """// 可取消的导航拦截（面板自身不允许被导航到外部站点）
class NavGuardHandler : public RuntimeClass<RuntimeClassFlags<ClassicCom>,
                                           ICoreWebView2NavigationStartingEventHandler> {
    std::function<void(const std::wstring&, bool* cancelled)> f;
public:
    explicit NavGuardHandler(std::function<void(const std::wstring&, bool*)> fn) : f(std::move(fn)) {}
    HRESULT STDMETHODCALLTYPE Invoke(ICoreWebView2*, ICoreWebView2NavigationStartingEventArgs* args) override {
        if (!args) return S_OK;
        LPWSTR uri = nullptr;
        args->get_Uri(&uri);
        std::wstring u = uri ? uri : L"";
        if (uri) CoTaskMemFree(uri);
        bool cancelled = false;
        f(u, &cancelled);
        if (cancelled) args->put_Cancel(TRUE);
        return S_OK;
    }
};

class CookieHandler : public RuntimeClass<RuntimeClassFlags<ClassicCom>,
                                          ICoreWebView2GetCookiesCompletedHandler> {""",
      '新增 NavGuardHandler')

# 面板 webview 就绪后挂上拦截
mstep("""        c->get_CoreWebView2(&g_panelWebview);
        if (!g_panelWebview) return E_FAIL;""",
      """        c->get_CoreWebView2(&g_panelWebview);
        if (!g_panelWebview) return E_FAIL;
        // 兜底：面板只允许停留在自身页面。任何外部跳转（含遗漏的 <a href>、表单提交）一律取消，
        // 改为应用新标签打开 —— 避免「点列表链接后工作台被网页顶掉、点标签也回不来」。
        g_panelWebview->add_NavigationStarting(
            Make<NavGuardHandler>([](const std::wstring& url, bool* cancelled) {
                if (url.rfind(L"https://panel/", 0) == 0) return;      // 面板自身页面放行
                if (url.rfind(L"about:", 0) == 0 || url.rfind(L"data:", 0) == 0) return;
                if (url.rfind(L"http://", 0) != 0 && url.rfind(L"https://", 0) != 0) return;
                *cancelled = true;
                CreateTab(url, "", 0);       // 外部链接 → 浏览器新标签
                SetConsoleMode(false);
                MobileDebug("panel-nav-blocked -> new tab");
            }).Get(), nullptr);""",
      '面板导航拦截')

print('done')
