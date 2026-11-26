# -*- coding: utf-8 -*-
p = 'main.cpp'
s = open(p, encoding='utf-8').read()

# ===== 1) 全局：g_aiJudge + g_alertJudge 句柄 + g_llmFilterPrompt =====
o1 = 'static bool g_aiFilter = false;   // 信息流 AI 过滤（勾选后采集经 LLM 去广告等无效信息）'
n1 = '''static bool g_aiFilter = false;   // AI 过滤（勾选后采集内容经 LLM 剔除广告等无效信息再入流）
static bool g_aiJudge = false;    // AI 研判（勾选后敏感命中/手工拖入预警先经 LLM 研判再入库）
static HWND g_alertJudge = nullptr;  // 预警区「AI研判」勾选框句柄（parent=rightHost，GetDlgItem 主窗不可达）
static std::string g_llmFilterPrompt;  // AI 过滤提示词（可在大模型设置中自定义）'''
assert s.count(o1) == 1
s = s.replace(o1, n1)

# ===== 2) 常量注释更新 =====
o2 = '#define ID_STREAM_AIFILTER 6093   // 信息流标题行「AI过滤」勾选（采集内容剔除广告等无效信息）\n#define ID_ALERT_JUDGE 6094     // 预警区标题行右侧「AI研判」勾选（与 6093 同状态 g_aiFilter）'
n2 = '#define ID_STREAM_AIFILTER 6093   // 信息流标题行「AI过滤」勾选（g_aiFilter：剔除广告等无效信息）\n#define ID_ALERT_JUDGE 6094     // 预警区标题行右侧「AI研判」勾选（g_aiJudge：入库预警先研判）'
assert s.count(o2) == 1
s = s.replace(o2, n2)

# ===== 3) OnCreate：jR 创建后存句柄 =====
o3 = '''        HWND jR = CreateWindowW(L"BUTTON", L"", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                                186, 368, 104, 24, g_rightHost, (HMENU)(INT_PTR)ID_ALERT_JUDGE, nullptr, nullptr);
        SendMessageW(jR, WM_SETFONT, (WPARAM)GetStockObject(DEFAULT_GUI_FONT), TRUE);
        EnableHover(jR);'''
n3 = '''        g_alertJudge = CreateWindowW(L"BUTTON", L"", WS_CHILD | WS_VISIBLE | BS_OWNERDRAW,
                                      186, 368, 104, 24, g_rightHost, (HMENU)(INT_PTR)ID_ALERT_JUDGE, nullptr, nullptr);
        SendMessageW(g_alertJudge, WM_SETFONT, (WPARAM)GetStockObject(DEFAULT_GUI_FONT), TRUE);
        EnableHover(g_alertJudge);'''
assert s.count(o3) == 1
s = s.replace(o3, n3)

# ===== 4) ChromeDrawItem：on 变量按 id 取各自开关 =====
o4 = '''    if (id == ID_STREAM_AIFILTER || id == ID_ALERT_JUDGE) {
        // 「AI过滤」/「AI研判」勾选（同一开关 g_aiFilter）：勾选后采集去广告 + 入库预警先经大模型研判
        bool isJudge = (id == ID_ALERT_JUDGE);
        bool on = g_aiFilter;'''
n4 = '''    if (id == ID_STREAM_AIFILTER || id == ID_ALERT_JUDGE) {
        // 「AI过滤」（g_aiFilter：采集去广告）与「AI研判」（g_aiJudge：入库预警先研判）为独立开关
        bool isJudge = (id == ID_ALERT_JUDGE);
        bool on = isJudge ? g_aiJudge : g_aiFilter;'''
assert s.count(o4) == 1
s = s.replace(o4, n4)

# ===== 5) AiGatePush：条件改 g_aiJudge =====
o5 = '''    if (g_aiFilter && !g_llmBase.empty() && !g_llmKey.empty()) {
        GateLog(std::string("PUSH queue=") + std::to_string(g_aiGateQ.size()) +'''
n5 = '''    if (g_aiJudge && !g_llmBase.empty() && !g_llmKey.empty()) {
        GateLog(std::string("PUSH queue=") + std::to_string(g_aiGateQ.size()) +'''
assert s.count(o5) == 1
s = s.replace(o5, n5)

# ===== 6) 过滤 sys：读自定义提示词（默认保持原样） =====
o6 = '''            std::string sys = "你是信息流内容质量审核员。用户会提供一批从网页抓取的信息条目（[序号] 标题 | 平台 | 链接），"
                              "请剔除其中属于广告、营销推广、抽奖、无关推荐、纯导航等无效信息。"
                              "只输出应保留的有效信息序号，格式为 JSON 数组，例如 [0,2,4]。不要输出其它内容。";
            LlmAskAsync(LLM_FILTER, g_aiSeq, sys, user);'''
n6 = '''            std::string sys = g_llmFilterPrompt;
            if (sys.empty())
                sys = "你是信息流内容质量审核员。用户会提供一批从网页抓取的信息条目（[序号] 标题 | 平台 | 链接），"
                      "请剔除其中属于广告、营销推广、抽奖、无关推荐、纯导航等无效信息。"
                      "只输出应保留的有效信息序号，格式为 JSON 数组，例如 [0,2,4]。不要输出其它内容。";
            LlmAskAsync(LLM_FILTER, g_aiSeq, sys, user);'''
assert s.count(o6) == 1
s = s.replace(o6, n6)

# ===== 7) ini 存取：+ai_judge +llm_filter_prompt =====
o7 = '''    IniSetLine("stream_aifilter", g_aiFilter ? "1" : "0");
}'''
n7 = '''    IniSetLine("stream_aifilter", g_aiFilter ? "1" : "0");
    IniSetLine("ai_judge", g_aiJudge ? "1" : "0");
    IniSetLine("llm_filter_prompt", g_llmFilterPrompt);
}'''
assert s.count(o7) == 1
s = s.replace(o7, n7)

o8 = '''    g_aiFilter = IniGetLine("stream_aifilter") == "1";
}'''
n8 = '''    g_aiFilter = IniGetLine("stream_aifilter") == "1";
    g_aiJudge = IniGetLine("ai_judge") == "1";
    g_llmFilterPrompt = IniGetLine("llm_filter_prompt");
}'''
assert s.count(o8) == 1
s = s.replace(o8, n8)

# ===== 8) llm_set：多收 filter_prompt / aijudge =====
o9 = '''        std::string b = P("base"), m = P("model"), k = P("key"), pr = P("prompt"), af = P("aifilter");
        if (!b.empty()) g_llmBase = b;
        if (!m.empty()) g_llmModel = m;
        if (!k.empty()) g_llmKey = k;
        g_llmPrompt = pr;
        g_aiFilter = (af == "1");
        SaveLlmCfgToIni();'''
n9 = '''        std::string b = P("base"), m = P("model"), k = P("key"), pr = P("prompt"), af = P("aifilter"),
                    fp = P("filter_prompt"), aj = P("aijudge");
        if (!b.empty()) g_llmBase = b;
        if (!m.empty()) g_llmModel = m;
        if (!k.empty()) g_llmKey = k;
        g_llmPrompt = pr;
        if (!fp.empty()) g_llmFilterPrompt = fp;   // 仅保存非空（清空=恢复默认）
        g_aiFilter = (af == "1");
        g_aiJudge = (aj == "1");
        SaveLlmCfgToIni();'''
assert s.count(o9) == 1
s = s.replace(o9, n9)

# ===== 9) BuildState：aiJudge + llmFilterPrompt =====
o10 = '    st.set("aiFilter", Json::makeBool(g_aiFilter));'
n10 = o10 + '''
    st.set("aiJudge", Json::makeBool(g_aiJudge));
    st.set("llmFilterPrompt", Json::makeStr(g_llmFilterPrompt));'''
assert s.count(o10) == 1
s = s.replace(o10, n10)

open(p, 'w', encoding='utf-8').write(s)
print('split part1 ok')
