# -*- coding: utf-8 -*-
p = 'main.cpp'
s = open(p, encoding='utf-8').read()

# ===== E) OnCreate：aif 创建移到 cap 行（初始坐标 4,368,96,24）；cap 高 42 =====
oE1 = '''        // 「AI过滤」复选框：大模型剔除广告等无效信息后再入信息流（默认不勾）
        HWND aifR = CreateWindowW(L"BUTTON", L"", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                                  68, 34, 86, 26, hwnd, (HMENU)(INT_PTR)ID_STREAM_AIFILTER, nullptr, nullptr);
        SendMessageW(aifR, WM_SETFONT, (WPARAM)GetStockObject(DEFAULT_GUI_FONT), TRUE);
        EnableHover(aifR);'''
nE1 = '''        // 「AI研判」勾选框：创建于预警区标题行（SetLayout 负责最终定位）
        HWND aifR = CreateWindowW(L"BUTTON", L"", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                                  4, 368, 96, 24, hwnd, (HMENU)(INT_PTR)ID_STREAM_AIFILTER, nullptr, nullptr);
        SendMessageW(aifR, WM_SETFONT, (WPARAM)GetStockObject(DEFAULT_GUI_FONT), TRUE);
        EnableHover(aifR);'''
assert s.count(oE1) == 1
s = s.replace(oE1, nE1)

oE2 = '''                                   4, 372, 292, 24, g_rightHost, (HMENU)(INT_PTR)ID_ALERT_CAP, nullptr, nullptr);'''
nE2 = '''                                   104, 368, 200, 42, g_rightHost, (HMENU)(INT_PTR)ID_ALERT_CAP, nullptr, nullptr);'''
assert s.count(oE2) == 1
s = s.replace(oE2, nE2)

# ===== F) toggle toast 文案 =====
oF = '''            ToastMsg(g_aiFilter ? "AI 过滤已开启（需要系统设置中已配置大模型）" : "AI 过滤已关闭");'''
nF = '''            ToastMsg(g_aiFilter ? "AI 研判已开启：敏感命中/手工拖入的预警先经大模型研判再入库" : "AI 研判已关闭：预警直接入库");'''
assert s.count(oF) == 1
s = s.replace(oF, nF)

# ===== G) 状态更新函数 + 三流程调用 + 10s 自动清空 =====
oG = '''// 看门狗：批次发起 45s 仍无完成回调 → 强制按全部有效落库（防 LLM 线程异常卡死永久阻塞队列）
static void AiGateWatchdog() {'''
nG = '''// 更新预警区标题行状态 + panel 研判状态条
static void UpdateGateStatus(const std::string& txt, COLORREF color) {
    g_gateStatus = txt;
    g_gateStatusColor = color;
    g_gateStatusStamp = GetTickCount();
    if (g_alertCap) InvalidateRect(g_alertCap, nullptr, TRUE);
    // panel：工作台/预警管理页顶部状态条同步
    Json st = Json::makeObj();
    st.set("txt", Json::makeStr(txt));
    SendPanel("ai_gate_state", st);
}
// 看门狗：批次发起 45s 仍无完成回调 → 强制按全部有效落库（防 LLM 线程异常卡死永久阻塞队列）
static void AiGateWatchdog() {'''
assert s.count(oG) == 1
s = s.replace(oG, nG)

# G2: AiGateRun toast 换 UpdateGateStatus（黄）
oG2 = '''    ToastMsg("AI 研判中（" + std::to_string(n) + " 条，约 5~30 秒），完成后自动入库…");
    LlmAskAsync(LLM_ALERTGATE, g_aiGateSeq, sys, user);'''
nG2 = '''    UpdateGateStatus("⏳ AI 研判中（" + std::to_string(n) + " 条）…", RGB(230, 180, 60));
    ToastMsg("AI 研判中（" + std::to_string(n) + " 条，约 5~30 秒），完成后自动入库…");
    LlmAskAsync(LLM_ALERTGATE, g_aiGateSeq, sys, user);'''
assert s.count(oG2) == 1
s = s.replace(oG2, nG2)

# G3: AiGateDone 结果 → UpdateGateStatus（绿）
oG3 = '''    GateLog("RESULT kept=" + std::to_string(kept) + " dropped=" + std::to_string(dropped) +
            " remain=" + std::to_string(g_aiGateQ.size()));
    if (kept) PostMessage(g_hwnd, WM_APP_ALERT_UPDATE, 0, 0);'''
nG3 = '''    GateLog("RESULT kept=" + std::to_string(kept) + " dropped=" + std::to_string(dropped) +
            " remain=" + std::to_string(g_aiGateQ.size()));
    std::string stxt = kept ? ("✅ 有效 " + std::to_string(kept) + " 条已入库") : "已全部剔除（无有效预警）";
    if (dropped) stxt += " · 剔除 " + std::to_string(dropped) + " 条";
    UpdateGateStatus(stxt, RGB(90, 190, 120));
    if (kept) PostMessage(g_hwnd, WM_APP_ALERT_UPDATE, 0, 0);'''
assert s.count(oG3) == 1
s = s.replace(oG3, nG3)

# G4: tip timer 10s 清空状态（AiGateWatchdog 调用旁）
oG4 = '''            if (!g_consoleMode) TipPoll();
            AiGateWatchdog();  // AI 预警门卫看门狗（45s 无回强制落库）
            return 0;'''
nG4 = '''            if (!g_consoleMode) TipPoll();
            AiGateWatchdog();  // AI 预警门卫看门狗（45s 无回强制落库）
            if (!g_gateStatus.empty() && GetTickCount() - g_gateStatusStamp > 10000) {
                g_gateStatus.clear();
                UpdateGateStatus("", 0);
                if (g_alertCap) InvalidateRect(g_alertCap, nullptr, TRUE);
            }
            return 0;'''
assert s.count(oG4) == 1
s = s.replace(oG4, nG4)

# G5: BuildState 带 aiGate 状态（refresh 同步给 panel）
oG5 = '    st.set("aiFilter", Json::makeBool(g_aiFilter));'
nG5 = oG5 + '\n    st.set("aiGate", Json::makeStr(g_gateStatus));'
assert s.count(oG5) == 1
s = s.replace(oG5, nG5)

open(p, 'w', encoding='utf-8').write(s)
print('main part2 ok')
