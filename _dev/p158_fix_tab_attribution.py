# -*- coding: utf-8 -*-
"""p158: 采集归属错乱 —— 消息无法区分是哪个标签发的，隐形巡检标签的页面被记到当前标签名下

现象：打开作者页/搜索页也会进记录；推荐流有时 0 条（巡检标签在后台频繁跳页，抢走/污染采集）；
      平台列与内容对不上。
根因：内容采集消息里只有 title/url/items，C++ 侧用 ActiveTab() 取平台、且无法判断是否为隐形标签。

修法：
1) 注入脚本时写入标签 id（window.__MEB_TAB=<id>），每条消息带上 tab；
2) C++ 按 tab 找到真实标签：找不到 / 该标签是隐形巡检 → 直接忽略（巡检页不该入库）；
   平台取该标签的 platform，为空则按 URL 反查；
3) 保留原有「非内容页（搜索/作者/undefined）不入库」闸门。
"""
import io
import sys

MAIN = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(MAIN, 'r', encoding='utf-8', newline='').read()


def step(old, new, tag, cnt=1):
    global s
    if s.count(old) != cnt:
        print('[FAIL] %s count=%d' % (tag, s.count(old)))
        sys.exit(1)
    s = s.replace(old, new, cnt)
    io.open(MAIN, 'w', encoding='utf-8', newline='').write(s)
    print('[ok] %s' % tag)


# 1) JS：消息里带 tab id
step("""      chrome.webview.postMessage(JSON.stringify({cmd:cmd, title:clip(title,120), url:clip(url,300), items:clean}));""",
     """      chrome.webview.postMessage(JSON.stringify({cmd:cmd, tab:(window.__MEB_TAB||0), title:clip(title,120), url:clip(url,300), items:clean}));""",
     'JS 消息带 tab id')

# 2) 注入时写入标签 id
step("""static void RbInjectContentWatch(ICoreWebView2* wv) {
    if (wv) wv->ExecuteScript(kContentWatchJs, nullptr);
}""",
     """static void RbInjectContentWatch(ICoreWebView2* wv, int tabId = 0) {
    if (!wv) return;
    std::wstring pre = L"window.__MEB_TAB=" + std::to_wstring(tabId) + L";";
    wv->ExecuteScript((pre + kContentWatchJs).c_str(), nullptr);
}""",
     '注入时写入 tab id')

# 3) 调用点：传标签 id
step("""                            RbInjectContentWatch(w);   // 增量内容采集（标题/链接/正文/评论）""",
     """                            RbInjectContentWatch(w, tabId);   // 增量内容采集（标题/链接/正文/评论；带标签归属）""",
     '调用点传 tabId')

# 4) C++：按 tab 归属，忽略隐形/未知标签
step("""    const std::string json = RbUnesc(raw);
    auto& C = AppCore::inst();
    BrowserTab* t = ActiveTab();
    std::string plat = t ? t->platform : "";""",
     """    const std::string json = RbUnesc(raw);
    auto& C = AppCore::inst();
    // 按消息里的 tab 定位来源标签：隐形巡检标签的页面不入库（否则用户页/搜索页会混进采集列表）
    int msgTab = 0;
    {
        size_t tp = json.find("\\"tab\\":");
        if (tp != std::string::npos) msgTab = atoi(json.c_str() + tp + 6);
    }
    BrowserTab* t = nullptr;
    if (msgTab) {
        for (auto& tt : g_tabs) if (tt.id == msgTab) { t = &tt; break; }
        if (!t) return;                    // 标签已关闭 → 丢弃
        if (t->hidden) return;             // 隐形巡检标签 → 丢弃
    } else {
        t = ActiveTab();                   // 老脚本/未注入 tab：退回当前标签
    }
    std::string plat = t ? t->platform : "";""",
     '按 tab 归属 + 忽略隐形标签')

print('done')
