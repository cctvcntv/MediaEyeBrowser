# -*- coding: utf-8 -*-
"""出厂测试钩子：环境变量 MEB_TEST_PANEL_CMD=1 时，可经 WM_APP_TEST_CMD 读取
   _dev/panel_cmd.json 并走**与面板完全相同的** HandlePanelMessage 分发，
   用于自动化端到端验证面板命令（post_page/post_del/post_clear/post_to_alert 等）。
   未设该环境变量时零影响（正常运行不读取任何文件）。"""
f = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = open(f, encoding='utf-8').read()


def rep(old, new, tag, cnt=1):
    global s
    n = s.count(old)
    assert n == cnt, '%s: %d' % (tag, n)
    s = s.replace(old, new)
    open(f, 'w', encoding='utf-8', newline='').write(s)
    print('ok:', tag)


rep('''#define WM_APP_STREAM_UPDATE (WM_APP + 12)''',
    '''#define WM_APP_STREAM_UPDATE (WM_APP + 12)
#define WM_APP_TEST_CMD (WM_APP + 21)   // 出厂测试：投递面板命令（需环境变量 MEB_TEST_PANEL_CMD=1）''', 'define')

rep('''void HandlePanelMessage(const std::string& msg);''',
    '''void HandlePanelMessage(const std::string& msg);
// 出厂测试入口：从 _dev/panel_cmd.json 读取 {"cmd":..,"params":{..}} 并交给面板命令分发器
static void RunTestPanelCmd() {
    if (!getenv("MEB_TEST_PANEL_CMD")) return;
    FILE* f = nullptr;
    if (_wfopen_s(&f, L"_dev\\\\panel_cmd.json", L"rb") != 0 || !f) return;
    std::string js;
    char buf[4096];
    size_t n = fread(buf, 1, sizeof(buf) - 1, f);
    buf[n] = 0;
    js = buf;
    fclose(f);
    if (!js.empty()) HandlePanelMessage(js);
}''', '测试入口')

rep('''    case WM_APP_STREAM_UPDATE:
        RefreshStreamList();
        return 0;''',
    '''    case WM_APP_STREAM_UPDATE:
        RefreshStreamList();
        return 0;
    case WM_APP_TEST_CMD:
        RunTestPanelCmd();
        return 0;''', '消息分支')
print('测试钩子完成')
