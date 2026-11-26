# -*- coding: utf-8 -*-
p = 'main.cpp'
s = open(p, encoding='utf-8').read()

# ---- 1) 常量 ----
o0 = '#define ID_RIGHT_TOGGLE 6091'
n0 = o0 + '\n#define ID_STREAM_AIFILTER 6092   // 信息流「AI过滤」勾选（LLM 剔除广告等无效信息）'
assert s.count(o0) == 1
s = s.replace(o0, n0)

# ---- 2) ChromeDrawItem：复制启用块生成 AI过滤 块 ----
i0 = s.find('    if (id == ID_BM_STREAM_EN) {')
i1 = s.find('    if (id == ID_BM_MANAGE) {', i0)
assert 0 < i0 < i1, (i0, i1)
blk = s[i0:i1]
aif = (blk.replace('id == ID_BM_STREAM_EN', 'id == ID_STREAM_AIFILTER')
          .replace('bool on = g_streamEnabled;', 'bool on = g_aiFilter;')
          .replace('L"启用"', 'L"AI过滤"')
          .replace('    // 「启用」复选框：信息流信息获取总开关（勾选框 + 文字）',
                   '    // 「AI过滤」复选框：勾选后采集内容经大模型剔除广告等无效信息再入流（勾选框 + 文字）'))
s = s[:i1] + aif + s[i1:]

# ---- 3) 创建：enR 旁加 AI过滤 按钮 ----
o2 = '''        // 「启用」复选框：信息流获取总开关（位于"» 实时信息流"标签左侧）
        HWND enR = CreateWindowW(L"BUTTON", L"", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                                 4, 34, 62, 26, hwnd, (HMENU)(INT_PTR)ID_BM_STREAM_EN, nullptr, nullptr);
        SendMessageW(enR, WM_SETFONT, (WPARAM)GetStockObject(DEFAULT_GUI_FONT), TRUE);
        EnableHover(enR);'''
n2 = o2 + '''
        // 「AI过滤」复选框：大模型剔除广告等无效信息后再入信息流（默认不勾）
        HWND aifR = CreateWindowW(L"BUTTON", L"", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                                  68, 34, 86, 26, hwnd, (HMENU)(INT_PTR)ID_STREAM_AIFILTER, nullptr, nullptr);
        SendMessageW(aifR, WM_SETFONT, (WPARAM)GetStockObject(DEFAULT_GUI_FONT), TRUE);
        EnableHover(aifR);'''
assert s.count(o2) == 1
s = s.replace(o2, n2)

# ---- 4) SetLayout 标题行：启用 + AI过滤 + 实时信息流 三件 ----
o3 = '''        // 右栏标题行：「启用」复选框（信息流获取开关）+ » 实时信息流 标签
        HWND enB = GetDlgItem(g_hwnd, ID_BM_STREAM_EN);
        if (enB) {
            ShowWindow(enB, SW_SHOW);
            MoveWindow(enB, midW + 4, top + 34, 64, 26, TRUE);
        }
        if (tog) {
            ShowWindow(tog, SW_SHOW);
            MoveWindow(tog, midW + 72, top + 34, rightW - 76, 26, TRUE);
            SetWindowTextW(tog, L"» 实时信息流");
        }
    } else {
        HWND enB = GetDlgItem(g_hwnd, ID_BM_STREAM_EN);
        if (enB) ShowWindow(enB, SW_HIDE);
        if (tog) ShowWindow(tog, SW_HIDE);
    }'''
n3 = '''        // 右栏标题行：「启用」+「AI过滤」复选框 + » 实时信息流 标签
        HWND enB = GetDlgItem(g_hwnd, ID_BM_STREAM_EN);
        if (enB) {
            ShowWindow(enB, SW_SHOW);
            MoveWindow(enB, midW + 4, top + 34, 62, 26, TRUE);
        }
        HWND aifB = GetDlgItem(g_hwnd, ID_STREAM_AIFILTER);
        if (aifB) {
            ShowWindow(aifB, SW_SHOW);
            MoveWindow(aifB, midW + 68, top + 34, 86, 26, TRUE);
        }
        if (tog) {
            ShowWindow(tog, SW_SHOW);
            MoveWindow(tog, midW + 158, top + 34, rightW - 162, 26, TRUE);
            SetWindowTextW(tog, L"» 实时信息流");
        }
    } else {
        HWND enB = GetDlgItem(g_hwnd, ID_BM_STREAM_EN);
        if (enB) ShowWindow(enB, SW_HIDE);
        HWND aifB = GetDlgItem(g_hwnd, ID_STREAM_AIFILTER);
        if (aifB) ShowWindow(aifB, SW_HIDE);
        if (tog) ShowWindow(tog, SW_HIDE);
    }'''
assert s.count(o3) == 1
s = s.replace(o3, n3)

# ---- 5) WM_COMMAND toggle ----
o4 = '''        if (id == ID_BM_MANAGE) {
            // 信息流管理：展开/收缩右侧信息流面板（收藏栏最右按钮，始终靠右）
            g_rightShown = !g_rightShown;
            SetLayout();
            return 0;
        }'''
n4 = '''        if (id == ID_STREAM_AIFILTER) {
            // 「AI过滤」复选框：勾选后采集内容经大模型剔除广告等无效信息再入流
            g_aiFilter = !g_aiFilter;
            IniSetLine("stream_aifilter", g_aiFilter ? "1" : "0");
            HWND aifB = GetDlgItem(hwnd, id);
            if (aifB) InvalidateRect(aifB, nullptr, TRUE);
            ToastMsg(g_aiFilter ? "AI 过滤已开启（需要系统设置中已配置大模型）" : "AI 过滤已关闭");
            return 0;
        }
        if (id == ID_BM_MANAGE) {
            // 信息流管理：展开/收缩右侧信息流面板（收藏栏最右按钮，始终靠右）
            g_rightShown = !g_rightShown;
            SetLayout();
            return 0;
        }'''
assert s.count(o4) == 1
s = s.replace(o4, n4)

open(p, 'w', encoding='utf-8').write(s)
print('aifilter ui ok')
