# -*- coding: utf-8 -*-
"""F3 修复（真实缺陷）：导航完成时用**当前 URL** 而不是标签创建时的 tabUrl。
   现象：同标签内跳转（地址栏输入/站内链接）后，history 记录 url=旧站 + title=新站，
   platform 也按旧站识别（DetectLogin 同理）。"""
f = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = open(f, encoding='utf-8').read()


def rep(old, new, tag, cnt=1):
    global s
    n = s.count(old)
    assert n == cnt, '%s: %d' % (tag, n)
    s = s.replace(old, new)
    open(f, 'w', encoding='utf-8', newline='').write(s)
    print('ok:', tag)


rep('''                            // 登录态自动检测：平台登录后 → 加入账号中心
                            DetectLogin(w, g_extractPlatform, u16to8(tabUrl));''',
    '''                            // 当前 URL：不能用创建标签时捕获的 tabUrl（站内跳转/地址栏导航后是旧值，
                            // 会导致 history 记录 url 与 title 错配、DetectLogin 按旧平台识别）
                            std::wstring curUrl = tabUrl;
                            {
                                LPWSTR src = nullptr;
                                if (SUCCEEDED(w->get_Source(&src)) && src) {
                                    curUrl = src;
                                    CoTaskMemFree(src);
                                }
                            }
                            // 登录态自动检测：平台登录后 → 加入账号中心
                            DetectLogin(w, g_extractPlatform, u16to8(curUrl));''', 'curUrl 计算 + DetectLogin')

rep('''                            w->ExecuteScript(L"document.title", Make<ScriptHandler>([tabId, tabUrl, hb](HRESULT, const std::wstring& json) {''',
    '''                            w->ExecuteScript(L"document.title", Make<ScriptHandler>([tabId, curUrl, hb](HRESULT, const std::wstring& json) {''',
    '内层 lambda 捕获 curUrl')

rep('''                                // 记录浏览历史（排除内部页面 file:// / about:）
                                std::string u8 = u16to8(tabUrl);''',
    '''                                // 记录浏览历史（排除内部页面 file:// / about:）
                                std::string u8 = u16to8(curUrl);''', 'history 用 curUrl')
print('F3 完成')
