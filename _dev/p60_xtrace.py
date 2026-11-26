# -*- coding: utf-8 -*-
"""诊断插桩：提取链路追踪（仅当环境变量 MEB_TRACE_EXTRACT=1 时写 mobile_debug.log）"""
f = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = open(f, encoding='utf-8').read()


def rep(old, new, tag, cnt=1):
    global s
    n = s.count(old)
    assert n == cnt, '%s: %d' % (tag, n)
    s = s.replace(old, new)
    open(f, 'w', encoding='utf-8', newline='').write(s)
    print('ok:', tag)


# ① XTrace 助手 + 提取链路追踪（放在 ExtractFromPage 之前）
rep('''static void ExtractFromPage(ICoreWebView2* wv) {
    if (!wv || !g_extractCb) return;''',
    '''// 采集链路诊断：仅当环境变量 MEB_TRACE_EXTRACT=1 时输出（现场排查"刷了页却没进实时信息"）
static void XTrace(const char* fmt, ...) {
    static int on = -1;
    if (on < 0) { const char* e = getenv("MEB_TRACE_EXTRACT"); on = (e && e[0] == '1') ? 1 : 0; }
    if (!on) return;
    char buf[600];
    va_list ap;
    va_start(ap, fmt);
    _vsnprintf_s(buf, sizeof(buf), _TRUNCATE, fmt, ap);
    va_end(ap);
    MobileDebug((std::string("xtrace| ") + buf).c_str());
}

static void ExtractFromPage(ICoreWebView2* wv) {
    if (!wv || !g_extractCb) return;''', 'XTrace 助手')

rep('''    std::wstring js = L"window.__ME_PLAT='" + u8to16(g_extractPlatform) + L"';" + kExtractJs;
    wv->ExecuteScript(js.c_str(),
        Make<ScriptHandler>([](HRESULT, const std::wstring& jsonResult) {
            if (g_extractCb) g_extractCb(jsonResult.empty() ? "[]" : u16to8(jsonResult));
        }).Get());''',
    '''    std::wstring js = L"window.__ME_PLAT='" + u8to16(g_extractPlatform) + L"';" + kExtractJs;
    XTrace("extract start plat=%s js=%d bytes", g_extractPlatform.c_str(), (int)js.size());
    wv->ExecuteScript(js.c_str(),
        Make<ScriptHandler>([](HRESULT hr, const std::wstring& jsonResult) {
            std::string r = u16to8(jsonResult);
            XTrace("extract script done hr=0x%08X raw=%d bytes head=%.160s", (unsigned)hr, (int)r.size(), r.c_str());
            if (g_extractCb) g_extractCb(jsonResult.empty() ? "[]" : u16to8(jsonResult));
        }).Get());''', 'ExecuteScript 回执追踪')

rep('''static void OnExtractResult(const std::string& jsonResult) {
    if (!g_streamEnabled) return;  // 信息流获取关闭：提取结果整体丢弃（不入流、不触发预警）''',
    '''static void OnExtractResult(const std::string& jsonResult) {
    if (!g_streamEnabled) { XTrace("drop: stream disabled"); return; }  // 信息流获取关闭：提取结果整体丢弃（不入流、不触发预警）''', 'OnExtractResult 开关追踪')

rep('''    Json outer = Json::parse(jsonResult);
    if (outer.type != Json::STR) return;
    Json arr = Json::parse(outer.str);
    if (arr.type != Json::ARR) return;''',
    '''    Json outer = Json::parse(jsonResult);
    if (outer.type != Json::STR) { XTrace("drop: outer not STR (%d bytes)", (int)jsonResult.size()); return; }
    Json arr = Json::parse(outer.str);
    if (arr.type != Json::ARR) { XTrace("drop: inner not ARR (%d bytes) head=%.120s", (int)outer.str.size(), outer.str.c_str()); return; }
    XTrace("items=%d aiFilter=%d plat=%s", (int)arr.arr.size(), (int)g_aiFilter, g_extractPlatform.c_str());''', 'OnExtractResult 解析追踪')

# ② 本地初筛丢弃原因计数（AI 过滤分支 + 普通分支）
rep('''            int dsev = 0;
            if (kwHitMem(t, "filter", pl, dsev) || IsAdLink(u) || IsAdLink(t)) continue;  // 本地初筛照常（分平台过滤词）''',
    '''            int dsev = 0;
            if (kwHitMem(t, "filter", pl, dsev) || IsAdLink(u) || IsAdLink(t)) {
                XTrace("filtered: t=%.60s u=%.60s", t.c_str(), u.c_str());
                continue;  // 本地初筛照常（分平台过滤词）
            }''', '本地初筛丢弃追踪')

rep('''        if (!g_aiCand.ti.empty() && !g_aiInFlight) {
            // 触发一批 LLM 判定
            int n = (int)g_aiCand.ti.size();''',
    '''        if (!g_aiCand.ti.empty() && !g_aiInFlight) {
            // 触发一批 LLM 判定
            int n = (int)g_aiCand.ti.size();
            XTrace("ai-gate batch=%d (llmBase=%d llmKey=%d)", n, (int)!g_llmBase.empty(), (int)!g_llmKey.empty());''', 'AI 门卫批次追踪')
print('插桩完成')
