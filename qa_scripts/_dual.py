# -*- coding: utf-8 -*-
p = 'main.cpp'
s = open(p, encoding='utf-8').read()

# ===== 1) 常量：6093 回顶部「AI过滤」；新增 6094 预警区「AI研判」 =====
o1 = '#define ID_STREAM_AIFILTER 6093   // 预警区「AI研判」勾选（勾选后入库预警先经 LLM 研判）'
n1 = '#define ID_STREAM_AIFILTER 6093   // 信息流标题行「AI过滤」勾选（采集内容剔除广告等无效信息）\n#define ID_ALERT_JUDGE 6094     // 预警区标题行右侧「AI研判」勾选（与 6093 同状态 g_aiFilter）'
assert s.count(o1) == 1
s = s.replace(o1, n1)

# ===== 2) OnCreate：aifR(6093) 回顶部行；新建 judgeR(6094, parent=g_rightHost) =====
o2 = '''        // 「AI研判」勾选框：创建于预警区标题行（SetLayout 负责最终定位）
        HWND aifR = CreateWindowW(L"BUTTON", L"", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                                  186, 368, 104, 24, hwnd, (HMENU)(INT_PTR)ID_STREAM_AIFILTER, nullptr, nullptr);
        SendMessageW(aifR, WM_SETFONT, (WPARAM)GetStockObject(DEFAULT_GUI_FONT), TRUE);
        EnableHover(aifR);'''
n2 = '''        // 「AI过滤」勾选框：信息流标题行（启用 右侧，SetLayout 负责最终定位）
        HWND aifR = CreateWindowW(L"BUTTON", L"", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                                  68, 34, 86, 26, hwnd, (HMENU)(INT_PTR)ID_STREAM_AIFILTER, nullptr, nullptr);
        SendMessageW(aifR, WM_SETFONT, (WPARAM)GetStockObject(DEFAULT_GUI_FONT), TRUE);
        EnableHover(aifR);'''
assert s.count(o2) == 1
s = s.replace(o2, n2)

o3 = '''        // ---- 预警信息区（实时信息流下方） ----
        g_alertCap = CreateWindowW(L"BUTTON", L"⚠ 预警信息（右键条目移出）", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,'''
n3 = '''        // ---- 预警信息区（实时信息流下方）：AI研判勾选（右）+ 状态行（左） ----
        HWND jR = CreateWindowW(L"BUTTON", L"", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                                186, 368, 104, 24, g_rightHost, (HMENU)(INT_PTR)ID_ALERT_JUDGE, nullptr, nullptr);
        SendMessageW(jR, WM_SETFONT, (WPARAM)GetStockObject(DEFAULT_GUI_FONT), TRUE);
        EnableHover(jR);
        g_alertCap = CreateWindowW(L"BUTTON", L"⚠ 预警信息（右键条目移出）", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,'''
assert s.count(o3) == 1
s = s.replace(o3, n3)

# ===== 3) SetLayout：顶部行恢复 en+aif+tog；预警行 cap 左 + judge 右 =====
o4 = '''        MoveWindow(g_streamList, 4, y2, rightW - 8, lvH - 6, TRUE);
        // 预警区标题行（单行 24）：左=AI 研判过程状态行；右=「AI研判」勾选框
        HWND aifB = GetDlgItem(g_hwnd, ID_STREAM_AIFILTER);
        if (aifB) {
            ShowWindow(aifB, SW_SHOW);
            MoveWindow(aifB, rightW - 108, alertCapY, 104, 24, TRUE);
        }
        MoveWindow(g_alertCap, 4, alertCapY, rightW - 116, 24, TRUE);
        MoveWindow(g_alertList, 4, alertY, rightW - 8, alertH, TRUE);
        // 右栏标题行：「启用」+ » 实时信息流 标签（AI 过滤已移至预警区标题行）
        HWND enB = GetDlgItem(g_hwnd, ID_BM_STREAM_EN);
        if (enB) {
            ShowWindow(enB, SW_SHOW);
            MoveWindow(enB, midW + 4, top + 34, 62, 26, TRUE);
        }
        if (tog) {
            ShowWindow(tog, SW_SHOW);
            MoveWindow(tog, midW + 68, top + 34, rightW - 72, 26, TRUE);
            SetWindowTextW(tog, L"» 实时信息流");
        }
    } else {'''
n4 = '''        MoveWindow(g_streamList, 4, y2, rightW - 8, lvH - 6, TRUE);
        // 预警区标题行（单行 24）：左=AI 研判过程状态行；右=「AI研判」勾选框
        HWND jgB = GetDlgItem(g_hwnd, ID_ALERT_JUDGE);
        if (jgB) {
            ShowWindow(jgB, SW_SHOW);
            MoveWindow(jgB, rightW - 108, alertCapY, 104, 24, TRUE);
        }
        MoveWindow(g_alertCap, 4, alertCapY, rightW - 116, 24, TRUE);
        MoveWindow(g_alertList, 4, alertY, rightW - 8, alertH, TRUE);
        // 右栏标题行：「启用」+「AI过滤」+ » 实时信息流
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
    } else {'''
assert s.count(o4) == 1
s = s.replace(o4, n4)

# else 隐藏分支补 judgeB
o5 = '''        HWND aifB = GetDlgItem(g_hwnd, ID_STREAM_AIFILTER);
        if (aifB) ShowWindow(aifB, SW_HIDE);
        if (tog) ShowWindow(tog, SW_HIDE);
    }
}'''
n5 = '''        HWND aifB = GetDlgItem(g_hwnd, ID_STREAM_AIFILTER);
        if (aifB) ShowWindow(aifB, SW_HIDE);
        HWND jgB = GetDlgItem(g_hwnd, ID_ALERT_JUDGE);
        if (jgB) ShowWindow(jgB, SW_HIDE);
        if (tog) ShowWindow(tog, SW_HIDE);
    }
}'''
assert s.count(o5) == 1
s = s.replace(o5, n5)

# ===== 4) ChromeDrawItem：6093 文字回「AI过滤」；复制 6093 分支为 6094「AI研判」 =====
o6 = '''    if (id == ID_STREAM_AIFILTER) {
        // 「AI过滤」复选框：勾选后采集内容经大模型剔除广告等无效信息再入流（勾选框 + 文字）'''
n6 = '''    if (id == ID_STREAM_AIFILTER || id == ID_ALERT_JUDGE) {
        // 「AI过滤」/「AI研判」勾选（同一开关 g_aiFilter）：勾选后采集去广告 + 入库预警先经大模型研判
        bool isJudge = (id == ID_ALERT_JUDGE);'''
assert s.count(o6) == 1
s = s.replace(o6, n6)

o7 = '''        DrawTextW(dc, L"AI研判", -1, &tr, DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS);
        SelectObject(dc, of);
        return true;
    }
    if (id == ID_ALERT_CAP) {'''
n7 = '''        DrawTextW(dc, isJudge ? L"AI研判" : L"AI过滤", -1, &tr, DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS);
        SelectObject(dc, of);
        return true;
    }
    if (id == ID_ALERT_CAP) {'''
assert s.count(o7) == 1
s = s.replace(o7, n7)

# ===== 5) WM_COMMAND：两 ID 同一 toggle；切换后两个框都重绘 =====
o8 = '''        if (id == ID_STREAM_AIFILTER) {
            // 「AI过滤」复选框：勾选后采集内容经大模型剔除广告等无效信息再入流
            g_aiFilter = !g_aiFilter;
            IniSetLine("stream_aifilter", g_aiFilter ? "1" : "0");
            HWND aifB = GetDlgItem(hwnd, id);
            if (aifB) InvalidateRect(aifB, nullptr, TRUE);'''
n8 = '''        if (id == ID_STREAM_AIFILTER || id == ID_ALERT_JUDGE) {
            // 「AI过滤」/「AI研判」复选框（同一开关）：采集去广告 + 入库预警先经大模型研判
            g_aiFilter = !g_aiFilter;
            IniSetLine("stream_aifilter", g_aiFilter ? "1" : "0");
            HWND aifB = GetDlgItem(hwnd, ID_STREAM_AIFILTER);
            if (aifB) InvalidateRect(aifB, nullptr, TRUE);
            HWND jgB = GetDlgItem(hwnd, ID_ALERT_JUDGE);
            if (jgB) InvalidateRect(jgB, nullptr, TRUE);'''
assert s.count(o8) == 1
s = s.replace(o8, n8)

open(p, 'w', encoding='utf-8').write(s)
print('dual checkbox ok')
