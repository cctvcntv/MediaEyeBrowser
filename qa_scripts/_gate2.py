# -*- coding: utf-8 -*-
p = 'main.cpp'
s = open(p, encoding='utf-8').read()

code = r'''
static void AiGateRun();  // 前向（AiGatePush 先定义）
// ---- AI 预警门卫：入队（AI 过滤勾选且大模型可用 → 研判后入库；否则原样直接入库） ----
static void AiGatePush(const std::string& pl, const std::string& ti, const std::string& au,
                       const std::string& ur, bool fromDrop) {
    if (g_aiFilter && !g_llmBase.empty() && !g_llmKey.empty()) {
        g_aiGateQ.push_back(AiGateItem{pl, ti, au, ur, fromDrop});
        if (!g_aiGateBusy) AiGateRun();
    } else {
        auto& C = AppCore::inst();
        if (C.addAlert(pl, ti, au, fromDrop ? "负面" : "", fromDrop ? "拖入" : "敏感词命中", ur) > 0)
            PostMessage(g_hwnd, WM_APP_ALERT_UPDATE, 0, 0);
    }
}
static void AiGateRun() {
    if (g_aiGateBusy || g_aiGateQ.empty()) return;
    int n = (int)g_aiGateQ.size();
    if (n > 10) n = 10;  // 每批最多 10 条
    std::string user;
    for (int i = 0; i < n; i++) {
        user += "[" + std::to_string(i) + "] ";
        user += g_aiGateQ[i].fromDrop ? "(手工拖入预警)" : "(敏感词命中)";
        user += " 标题:" + g_aiGateQ[i].ti;
        user += " 平台:" + (g_aiGateQ[i].pl.empty() ? "未知" : g_aiGateQ[i].pl);
        if (!g_aiGateQ[i].ur.empty()) user += " 链接:" + g_aiGateQ[i].ur;
        user += "\n";
    }
    std::string sys = "你是舆情预警质量研判专家。每条候选预警请判断是否为值得留存的真实舆情（广告/推广/纯营销/无关内容应剔除），"
                      "并对保留项给出情感与五级严重度研判。严格只输出 JSON 数组（长度与条目数一致，不要其它文字、不要代码围栏），元素格式："
                      "{\"keep\":true或false,\"sentiment\":\"负面/中性/正面\",\"severity\":1到5的整数,\"note\":\"35字内研判要点\"}";
    g_aiGateSeq++;
    LlmAskAsync(LLM_ALERTGATE, g_aiGateSeq, sys, user);
}
static void AiGateDone(int seq, bool ok, const std::string& text) {
    if (!g_aiGateBusy) return;
    g_aiGateBusy = false;
    if (g_aiGateQ.empty()) return;
    auto& C = AppCore::inst();
    int n = (int)g_aiGateQ.size();
    if (n > 10) n = 10;
    std::vector<bool> keep(n, true);
    std::vector<std::string> sent(n), note(n);
    std::vector<int> sev(n, 0);
    if (ok) {
        // 解析 JSON 数组（剥 ``` 围栏）
        std::string s2 = text;
        size_t a = s2.find('[');
        size_t b = s2.rfind(']');
        if (a != std::string::npos && b > a) {
            Json j = Json::parse(s2.substr(a, b - a + 1));
            if (j.type == Json::ARR) {
                int m = (int)j.arr.size();
                for (int i = 0; i < n && i < m; i++) {
                    Json* o = &j.arr[i];
                    if (o->type != Json::OBJ) continue;
                    Json* kp = o->get("keep");
                    if (kp && (kp->type == Json::BOOL ? !kp->b : kp->num == 0)) keep[i] = false;
                    Json* sm = o->get("sentiment");
                    if (sm && sm->type == Json::STR) sent[i] = sm->str;
                    Json* sv = o->get("severity");
                    if (sv && (sv->type == Json::NUM)) sev[i] = (int)sv->num;
                    Json* no = o->get("note");
                    if (no && no->type == Json::STR) note[i] = no->str;
                }
            }
        }
    }
    int kept = 0, dropped = 0;
    for (int i = 0; i < n; i++) {
        if (!keep[i]) { dropped++; continue; }
        std::string note2 = note[i].empty() ? (g_aiGateQ[i].fromDrop ? "拖入" : "敏感词命中") : note[i];
        std::string senti = sent[i].empty() ? (g_aiGateQ[i].fromDrop ? "负面" : "") : sent[i];
        int lv = (sev[i] >= 1 && sev[i] <= 5) ? sev[i] : 3;
        if (C.addAlert(g_aiGateQ[i].pl, g_aiGateQ[i].ti, g_aiGateQ[i].au, senti, note2, g_aiGateQ[i].ur, lv) > 0) kept++;
    }
    g_aiGateQ.erase(g_aiGateQ.begin(), g_aiGateQ.begin() + n);
    if (kept) PostMessage(g_hwnd, WM_APP_ALERT_UPDATE, 0, 0);
    ToastMsg("AI 研判入库：有效 " + std::to_string(kept) + " 条" + (dropped ? "，剔除 " + std::to_string(dropped) + " 条" : ""));
    if (!g_aiGateQ.empty()) AiGateRun();
}
'''
o = '// 剥除 ```json 围栏等非 JSON 前缀'
assert s.count(o) == 1
s = s.replace(o, code + '\n' + o)
open(p, 'w', encoding='utf-8').write(s)
print('gate impl ok')
