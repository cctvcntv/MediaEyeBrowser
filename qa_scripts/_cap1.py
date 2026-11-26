# -*- coding: utf-8 -*-
p = 'main.cpp'
s = open(p, encoding='utf-8').read()

# ===== A) ID 冲突修复：ID_STREAM_AIFILTER 6092 → 6093（6092 属于 ID_ALERT_CAP） =====
oA = '#define ID_STREAM_AIFILTER 6092   // 信息流「AI过滤」勾选（LLM 剔除广告等无效信息）'
nA = '#define ID_STREAM_AIFILTER 6093   // 预警区「AI研判」勾选（勾选后入库预警先经 LLM 研判）'
assert s.count(oA) == 1
s = s.replace(oA, nA)

# ===== B) 全局：状态文本（AiCand 区后） =====
oB = 'static DWORD g_aiGateStamp = 0;  // 当前批次发起时刻（看门狗 45s 强制落库用）'
nB = oB + '''
static std::string g_gateStatus;         // 预警区标题行第二行：AI 研判过程状态（空=隐藏）
static COLORREF g_gateStatusColor = 0;   // 状态颜色（0=默认灰）
static DWORD g_gateStatusStamp = 0;      // 状态设置时刻（10s 后自动清空）'''
assert s.count(oB) == 1
s = s.replace(oB, nB)

# ===== C) ChromeDrawItem：AIFILTER 文字改「AI研判」+ 新增 ID_ALERT_CAP 自绘分支（两行） =====
oC = '''        DrawTextW(dc, L"AI过滤", -1, &tr, DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS);
        SelectObject(dc, of);
        return true;
    }
    if (id == ID_BM_MANAGE) {'''
nC = '''        DrawTextW(dc, L"AI研判", -1, &tr, DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS);
        SelectObject(dc, of);
        return true;
    }
    if (id == ID_ALERT_CAP) {
        // 预警区标题行（42px 两行）：第一行标题；第二行 AI 研判过程状态（g_gateStatus）
        COLORREF bg = BlendCol(g_chromeActive, g_chromeTextOn, 5);
        int hoverProg = 0;
        auto ha = g_hoverAnim.find(ds->hwndItem);
        if (ha != g_hoverAnim.end()) hoverProg = ha->second;
        if (hoverProg > 0) bg = BlendCol(bg, g_chromeAcc, 14 * hoverProg / 100);
        HBRUSH bb = CreateSolidBrush(bg);
        FillRect(dc, &r, bb);
        DeleteObject(bb);
        SetBkMode(dc, TRANSPARENT);
        SetTextColor(dc, g_chromeTextOn);
        HFONT of = (HFONT)SelectObject(dc, GetFontBm());
        RECT t1 = { r.left + 8, r.top + 1, r.right - 6, r.top + 26 };
        DrawTextW(dc, L"⚠ 预警信息（右键条目移出）", -1, &t1, DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS);
        if (!g_gateStatus.empty()) {  // 第二行：AI 研判过程
            SetTextColor(dc, g_gateStatusColor ? g_gateStatusColor : g_chromeIcon);
            RECT t2 = { r.left + 10, r.top + 26, r.right - 6, r.bottom - 1 };
            DrawTextW(dc, u8to16(g_gateStatus).c_str(), -1, &t2, DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_END_ELLIPSIS);
        }
        SelectObject(dc, of);
        return true;
    }
    if (id == ID_BM_MANAGE) {'''
assert s.count(oC) == 1
s = s.replace(oC, nC)

# ===== D) SetLayout：顶部行去掉 AI过滤；预警标题行承载 aif 勾选（cap 42 高两行 + aif 左侧 24 高） =====
oD1 = '''    // 右栏内部：实时信息流（上）与预警信息（下）按高度均分（两种模式共用）
    if (rightW > 0) {
        int y2 = 64;                       // 流 ListView 顶（浏览控制区下方）
        int lvH = (h - 64 - 40) / 2 - 16;  // 每个列表高度（留预警标题 30 + 边距）
        if (lvH < 60) lvH = 60;
        int alertCapY = y2 + lvH + 4;
        int alertY = alertCapY + 28;
        int alertH = h - alertY - 6;
        if (alertH < 40) alertH = 40;
        MoveWindow(g_streamList, 4, y2, rightW - 8, lvH - 6, TRUE);
        MoveWindow(g_alertCap, 4, alertCapY, rightW - 8, 24, TRUE);
        MoveWindow(g_alertList, 4, alertY, rightW - 8, alertH, TRUE);
        // 右栏标题行：「启用」+「AI过滤」复选框 + » 实时信息流 标签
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
nD1 = '''    // 右栏内部：实时信息流（上）与预警信息（下）按高度均分（两种模式共用）
    if (rightW > 0) {
        int y2 = 64;                       // 流 ListView 顶（浏览控制区下方）
        int lvH = (h - 64 - 40) / 2 - 22;  // 每个列表高度（预警标题行加高到 46 承载 AI研判勾选+状态）
        if (lvH < 60) lvH = 60;
        int alertCapY = y2 + lvH + 4;
        int alertY = alertCapY + 46;
        int alertH = h - alertY - 6;
        if (alertH < 40) alertH = 40;
        MoveWindow(g_streamList, 4, y2, rightW - 8, lvH - 6, TRUE);
        // 「AI研判」勾选框（预警区标题行左侧，24 高）+ 预警标题/状态（右侧 42 高两行）
        HWND aifB = GetDlgItem(g_hwnd, ID_STREAM_AIFILTER);
        if (aifB) {
            ShowWindow(aifB, SW_SHOW);
            MoveWindow(aifB, 4, alertCapY, 96, 24, TRUE);
        }
        MoveWindow(g_alertCap, 104, alertCapY, rightW - 112, 42, TRUE);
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
assert s.count(oD1) == 1
s = s.replace(oD1, nD1)

open(p, 'w', encoding='utf-8').write(s)
print('main part1 ok')
