# -*- coding: utf-8 -*-
p = 'main.cpp'
s = open(p, encoding='utf-8').read()

# ---- 1) 全局：时间戳 ----
o0 = 'static int g_aiGateSeq = 0;'
n0 = o0 + '\nstatic DWORD g_aiGateStamp = 0;  // 当前批次发起时刻（看门狗 45s 强制落库用）'
assert s.count(o0) == 1
s = s.replace(o0, n0)

# ---- 2) GateLog + AiGatePush/Run 日志 + AiGateDone force 参数 + 看门狗（放前向声明行后）----
o1 = 'static void AiGateRun();  // 前向（AiGatePush 先定义）'
n1 = o1 + '''
// 门卫调试日志（UTF-8 追加；gate_debug.log 于 exe 工作目录）
static void AiGateDone(int seq, bool ok, const std::string& text, bool force = false);  // 前向
static void GateLog(const std::string& msg) {
    FILE* f = nullptr;
    if (_wfopen_s(&f, L"gate_debug.log", L"ab") == 0 && f) {
        char ts[32];
        sprintf_s(ts, "[%u] ", (unsigned)GetTickCount());
        fwrite(ts, 1, strlen(ts), f);
        fwrite(msg.data(), 1, msg.size(), f);
        fwrite("\\n", 1, 1, f);
        fclose(f);
    }
}'''
assert s.count(o1) == 1
s = s.replace(o1, n1)

# ---- 3) AiGatePush 日志 ----
o2 = '''    if (g_aiFilter && !g_llmBase.empty() && !g_llmKey.empty()) {
        g_aiGateQ.push_back(AiGateItem{pl, ti, au, ur, fromDrop});
        if (!g_aiGateBusy) AiGateRun();
    } else {'''
n2 = '''    if (g_aiFilter && !g_llmBase.empty() && !g_llmKey.empty()) {
        GateLog(std::string("PUSH queue=") + std::to_string(g_aiGateQ.size()) +
                " busy=" + (g_aiGateBusy ? "1" : "0") + " drop=" + (fromDrop ? "1" : "0") +
                " title=" + ti.substr(0, 60));
        g_aiGateQ.push_back(AiGateItem{pl, ti, au, ur, fromDrop});
        if (!g_aiGateBusy) AiGateRun();
    } else {
        GateLog(std::string("PUSH direct(no-ai) drop=") + (fromDrop ? "1" : "0") + " title=" + ti.substr(0, 60));'''
assert s.count(o2) == 1
s = s.replace(o2, n2)

# ---- 4) AiGateRun：stamp + 日志 ----
o3 = '''    g_aiGateSeq++;
    ToastMsg("AI 研判中（" + std::to_string(n) + " 条，约 5~30 秒），完成后自动入库…");
    LlmAskAsync(LLM_ALERTGATE, g_aiGateSeq, sys, user);
}'''
n3 = '''    g_aiGateSeq++;
    g_aiGateStamp = GetTickCount();
    GateLog(std::string("RUN seq=") + std::to_string(g_aiGateSeq) + " n=" + std::to_string(n));
    ToastMsg("AI 研判中（" + std::to_string(n) + " 条，约 5~30 秒），完成后自动入库…");
    LlmAskAsync(LLM_ALERTGATE, g_aiGateSeq, sys, user);
}
// 看门狗：批次发起 45s 仍无完成回调 → 强制按全部有效落库（防 LLM 线程异常卡死永久阻塞队列）
static void AiGateWatchdog() {
    if (!g_aiGateBusy) return;
    if (GetTickCount() - g_aiGateStamp < 45000) return;
    GateLog("WATCHDOG force-flush after 45s");
    AiGateDone(0, false, "", true);
}'''
assert s.count(o3) == 1
s = s.replace(o3, n3)

# ---- 5) AiGateDone：force 参数 + 日志 ----
o4 = 'static void AiGateDone(int seq, bool ok, const std::string& text) {\n    if (!g_aiGateBusy) return;\n    g_aiGateBusy = false;\n    if (g_aiGateQ.empty()) return;'
n4 = 'static void AiGateDone(int seq, bool ok, const std::string& text, bool force) {\n    if (!force && !g_aiGateBusy) return;\n    g_aiGateBusy = false;\n    if (g_aiGateQ.empty()) return;\n    GateLog(std::string("DONE force=") + (force ? "1" : "0") + " ok=" + (ok ? "1" : "0") +\n            " textlen=" + std::to_string(text.size()) + " head=" + text.substr(0, 80));'
assert s.count(o4) == 1
s = s.replace(o4, n4)

# ---- 6) AiGateDone 结果日志 ----
o5 = '''    g_aiGateQ.erase(g_aiGateQ.begin(), g_aiGateQ.begin() + n);
    if (kept) PostMessage(g_hwnd, WM_APP_ALERT_UPDATE, 0, 0);'''
n5 = '''    g_aiGateQ.erase(g_aiGateQ.begin(), g_aiGateQ.begin() + n);
    GateLog("RESULT kept=" + std::to_string(kept) + " dropped=" + std::to_string(dropped) +
            " remain=" + std::to_string(g_aiGateQ.size()));
    if (kept) PostMessage(g_hwnd, WM_APP_ALERT_UPDATE, 0, 0);'''
assert s.count(o5) == 1
s = s.replace(o5, n5)

# ---- 7) WM_TIMER 挂看门狗 ----
o6 = '''        if (wp == ID_TIP_TIMER) {
            // 悬停提示：浏览模式轮询（顶部按钮提示 + 右栏展开时的 ListView 行提示）
            if (!g_consoleMode) TipPoll();
            return 0;
        }'''
n6 = '''        if (wp == ID_TIP_TIMER) {
            // 悬停提示：浏览模式轮询（顶部按钮提示 + 右栏展开时的 ListView 行提示）
            if (!g_consoleMode) TipPoll();
            AiGateWatchdog();  // AI 预警门卫看门狗（45s 无回强制落库）
            return 0;
        }'''
assert s.count(o6) == 1
s = s.replace(o6, n6)

open(p, 'w', encoding='utf-8').write(s)
print('gate diag ok')
