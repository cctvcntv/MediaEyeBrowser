# -*- coding: utf-8 -*-
# p5: main.cpp — B: keyword rules (platform/sev/enabled) in extraction, tray notify push, kw_update/notify_set cmds
p = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
m = open(p, encoding='utf-8').read()
def rep(old, new, tag, n=1):
    global m
    assert m.count(old) == n, 'anchor x%s not unique/missing: %s' % (m.count(old), tag)
    m = m.replace(old, new)
    print('ok:', tag)

# B1 AiCand.sev
rep('struct AiCand { int seq = 0; std::vector<std::string> pl, ti, au, ur; std::vector<bool> hit; };',
    'struct AiCand { int seq = 0; std::vector<std::string> pl, ti, au, ur; std::vector<bool> hit; std::vector<int> sev; };',
    'B1 AiCand.sev')

# B2 AiGateItem.kwSev
rep('struct AiGateItem { std::string pl, ti, au, ur; bool fromDrop; };',
    'struct AiGateItem { std::string pl, ti, au, ur; bool fromDrop = false; int kwSev = 0; };',
    'B2 gate kwSev')

# B3 notify globals
rep('static DWORD g_aiGateStamp = 0;  // 当前批次发起时刻（看门狗 45s 强制落库用）',
    'static DWORD g_aiGateStamp = 0;  // 当前批次发起时刻（看门狗 45s 强制落库用）\n'
    '// ---- 预警推送（托盘气泡 + 系统提示音；1s 聚合防轰炸） ----\n'
    'static bool g_notifyOn = true;   // ini alert_notify（总开关）\n'
    'static int g_notifyMin = 3;      // ini alert_notify_min（>=此等级才推送）\n'
    'static int g_notifyPending = 0;  // 待推送聚合计数\n'
    'static std::string g_notifyPl, g_notifyTi;\n'
    'static int g_notifySev = 0;',
    'B3 notify globals')

# B4 fwd decls
rep('''static void JudgeLogWrite(int alertId, const std::string& pl, const std::string& ti,
                          const std::string& senti, int sev, const std::string& note);  // 前向''',
    '''static void JudgeLogWrite(int alertId, const std::string& pl, const std::string& ti,
                          const std::string& senti, int sev, const std::string& note);  // 前向
static void NotifyAlert(const std::string& pl, const std::string& ti, int sev);   // 前向
static void FlushAlertNotify();                                                    // 前向''',
    'B4 fwd decls')

# B5 AiGatePush fwd sig
rep('''static void AiGatePush(const std::string& pl, const std::string& ti, const std::string& au,
                         const std::string& ur, bool fromDrop);''',
    '''static void AiGatePush(const std::string& pl, const std::string& ti, const std::string& au,
                         const std::string& ur, bool fromDrop, int kwSev = 0);''',
    'B5 gate fwd sig')

# B6 AiGatePush definition body
rep('''static void AiGatePush(const std::string& pl, const std::string& ti, const std::string& au,
                       const std::string& ur, bool fromDrop) {
    if (g_aiJudge && !g_llmBase.empty() && !g_llmKey.empty()) {
        GateLog(std::string("PUSH queue=") + std::to_string(g_aiGateQ.size()) +
                " busy=" + (g_aiGateBusy ? "1" : "0") + " drop=" + (fromDrop ? "1" : "0") +
                " title=" + ti.substr(0, 60));
        g_aiGateQ.push_back(AiGateItem{pl, ti, au, ur, fromDrop});
        if (!g_aiGateBusy) AiGateRun();
    } else {
        GateLog(std::string("PUSH direct(no-ai) drop=") + (fromDrop ? "1" : "0") + " title=" + ti.substr(0, 60));
        auto& C = AppCore::inst();
        if (C.addAlert(pl, ti, au, fromDrop ? "负面" : "", fromDrop ? "拖入" : "敏感词命中", ur) > 0)
            PostMessage(g_hwnd, WM_APP_ALERT_UPDATE, 0, 0);
    }
}''',
    '''static void AiGatePush(const std::string& pl, const std::string& ti, const std::string& au,
                       const std::string& ur, bool fromDrop, int kwSev) {
    if (g_aiJudge && !g_llmBase.empty() && !g_llmKey.empty()) {
        GateLog(std::string("PUSH queue=") + std::to_string(g_aiGateQ.size()) +
                " busy=" + (g_aiGateBusy ? "1" : "0") + " drop=" + (fromDrop ? "1" : "0") +
                " kwSev=" + std::to_string(kwSev) + " title=" + ti.substr(0, 60));
        g_aiGateQ.push_back(AiGateItem{pl, ti, au, ur, fromDrop, kwSev});
        if (!g_aiGateBusy) AiGateRun();
    } else {
        GateLog(std::string("PUSH direct(no-ai) drop=") + (fromDrop ? "1" : "0") + " title=" + ti.substr(0, 60));
        auto& C = AppCore::inst();
        int lv0 = (kwSev >= 1 && kwSev <= 5) ? kwSev : 3;
        if (C.addAlert(pl, ti, au, fromDrop ? "负面" : "", fromDrop ? "拖入" : "敏感词命中", ur, lv0) > 0) {
            NotifyAlert(pl, ti, lv0);
            PostMessage(g_hwnd, WM_APP_ALERT_UPDATE, 0, 0);
        }
    }
}''',
    'B6 gate def')

# B7 AiGateDone: kwSev fallback + notify
rep('''        int lv = (sev[i] >= 1 && sev[i] <= 5) ? sev[i] : 3;
        int nid = C.addAlert(g_aiGateQ[i].pl, g_aiGateQ[i].ti, g_aiGateQ[i].au, senti, note2, g_aiGateQ[i].ur, lv);
        if (nid > 0) {
            kept++;
            JudgeLogWrite(nid, g_aiGateQ[i].pl, g_aiGateQ[i].ti, senti, lv, note2);  // 门卫研判留痕
        }''',
    '''        int lv = (sev[i] >= 1 && sev[i] <= 5) ? sev[i]
                 : ((g_aiGateQ[i].kwSev >= 1 && g_aiGateQ[i].kwSev <= 5) ? g_aiGateQ[i].kwSev : 3);
        int nid = C.addAlert(g_aiGateQ[i].pl, g_aiGateQ[i].ti, g_aiGateQ[i].au, senti, note2, g_aiGateQ[i].ur, lv);
        if (nid > 0) {
            kept++;
            JudgeLogWrite(nid, g_aiGateQ[i].pl, g_aiGateQ[i].ti, senti, lv, note2);  // 门卫研判留痕
            NotifyAlert(g_aiGateQ[i].pl, g_aiGateQ[i].ti, lv);                        // 入库即推送
        }''',
    'B7 gate done')

# B8 notify implementations (after SendJudgeLogList)
rep('''    st.set("items", arr);
    SendPanel("judge_log", st);
}''',
    '''    st.set("items", arr);
    SendPanel("judge_log", st);
}

// ---- 预警推送：新预警入库时登记，WM_TIMER 每秒聚合发出（防批量轰炸） ----
static void NotifyAlert(const std::string& pl, const std::string& ti, int sev) {
    if (!g_notifyOn || !g_hwnd || sev < g_notifyMin) return;
    if (g_notifyPending == 0) { g_notifyTi = ti; g_notifyPl = pl; g_notifySev = sev; }
    g_notifyPending++;
}
static void FlushAlertNotify() {
    if (g_notifyPending <= 0 || !g_hwnd) return;
    NOTIFYICONDATAW nid = {};
    nid.cbSize = sizeof(nid);
    nid.hWnd = g_hwnd;
    nid.uID = 1;
    nid.uFlags = NIF_INFO;
    nid.dwInfoFlags = NIIF_WARNING;
    std::wstring title = L"⚠ 新预警（Lv" + std::to_wstring(g_notifySev) + L"）" +
                         (g_notifyPl.empty() ? L"" : L" · " + u8to16(g_notifyPl));
    if (title.size() > 63) title = title.substr(0, 63);
    wcscpy_s(nid.szInfoTitle, title.c_str());
    std::wstring body = u8to16(g_notifyTi);
    if (g_notifyPending > 1) body += L"（等 " + std::to_wstring(g_notifyPending) + L" 条）";
    if (body.size() > 255) body = body.substr(0, 255);
    wcscpy_s(nid.szInfo, body.c_str());
    Shell_NotifyIconW(NIM_MODIFY, &nid);
    MessageBeep(0x30);  // 系统提示音
    g_notifyPending = 0;
}''',
    'B8 notify funcs')

# B9 ini load/save (after LoadLlmCfgFromIni)
rep('''    g_aiJudge = IniGetLine("ai_judge") == "1";
    g_llmFilterPrompt = IniGetLine("llm_filter_prompt");
}''',
    '''    g_aiJudge = IniGetLine("ai_judge") == "1";
    g_llmFilterPrompt = IniGetLine("llm_filter_prompt");
}
static void SaveAlertCfgToIni() {
    IniSetLine("alert_notify", g_notifyOn ? "1" : "0");
    IniSetLine("alert_notify_min", std::to_string(g_notifyMin));
}
static void LoadAlertCfgFromIni() {
    std::string on = IniGetLine("alert_notify");
    if (!on.empty()) g_notifyOn = on == "1";
    std::string mn = IniGetLine("alert_notify_min");
    if (!mn.empty()) {
        int v = atoi(mn.c_str());
        if (v >= 1 && v <= 5) g_notifyMin = v;
    }
}''',
    'B9 ini cfg')

# B10 startup
rep('''        LoadLlmCfgFromIni();             // 恢复大模型配置与 AI 过滤开关
        LoadBrowseFromIni();             // 恢复拟人浏览参数''',
    '''        LoadLlmCfgFromIni();             // 恢复大模型配置与 AI 过滤开关
        LoadAlertCfgFromIni();           // 恢复预警推送设置
        LoadBrowseFromIni();             // 恢复拟人浏览参数''',
    'B10 startup')

# B11 BuildState expose
rep('    st.set("aiGate", Json::makeStr(g_gateStatus));',
    '    st.set("aiGate", Json::makeStr(g_gateStatus));\n'
    '    st.set("notifyOn", Json::makeBool(g_notifyOn));\n'
    '    st.set("notifyMin", Json::makeNum(g_notifyMin));',
    'B11 BuildState')

# B12 kw JSON builders — two blocks with different indents (AddToFilterLib 4sp / kw_list 8sp)
rep('''    for (auto& k : C.listKeywords()) {
        Json o = Json::makeObj();
        o.set("id", Json::makeNum(k.id));
        o.set("word", Json::makeStr(k.word));
        o.set("type", Json::makeStr(k.type));
        all.push(o);
    }''',
    '''    for (auto& k : C.listKeywords()) {
        Json o = Json::makeObj();
        o.set("id", Json::makeNum(k.id));
        o.set("word", Json::makeStr(k.word));
        o.set("type", Json::makeStr(k.type));
        o.set("platform", Json::makeStr(k.platform));
        o.set("sev", Json::makeNum(k.sev));
        o.set("enabled", Json::makeBool(k.enabled));
        all.push(o);
    }''',
    'B12 kw JSON AddToFilterLib')
rep('''        for (auto& k : C.listKeywords()) {
            Json o = Json::makeObj();
            o.set("id", Json::makeNum(k.id));
            o.set("word", Json::makeStr(k.word));
            o.set("type", Json::makeStr(k.type));
            all.push(o);
        }''',
    '''        for (auto& k : C.listKeywords()) {
            Json o = Json::makeObj();
            o.set("id", Json::makeNum(k.id));
            o.set("word", Json::makeStr(k.word));
            o.set("type", Json::makeStr(k.type));
            o.set("platform", Json::makeStr(k.platform));
            o.set("sev", Json::makeNum(k.sev));
            o.set("enabled", Json::makeBool(k.enabled));
            all.push(o);
        }''',
    'B12 kw JSON kw_list')

# B13 extraction kwHitMem (platform-aware + sev out)
rep('''    auto kwHitMem = [&kws](const std::string& text, const std::string& type) {
        for (auto& k : kws)
            if (k.type == type && !k.word.empty() && text.find(k.word) != std::string::npos) return true;
        return false;
    };''',
    '''    // 词库命中（平台/启用/等级规则）：type=filter 只看命中；sensitive 命中时 outSev=规则等级
    auto kwHitMem = [&kws](const std::string& text, const std::string& type,
                           const std::string& pl, int& outSev) {
        outSev = 0;
        for (auto& k : kws) {
            if (k.type != type || !k.enabled || k.word.empty()) continue;
            if (!k.platform.empty() && pl != k.platform) continue;  // 敏感词分平台策略
            if (text.find(k.word) == std::string::npos) continue;
            if (type == "sensitive" && k.sev >= 1 && k.sev <= 5) outSev = k.sev;
            return true;
        }
        return false;
    };''',
    'B13 kwHitMem')

# B14 addOne lambda passes kwSev
rep('''    auto addOne = [&](const std::string& pl, const std::string& t, const std::string& a,
                      const std::string& u, bool hit, int& addedN, int& warnedN) {
        // addPost 返回 true = 真正新增（去重忽略 false → 不再重复触发预警）
        if (C.addPost(pl, t, a, u, "", "")) {
            addedN++;
            if (hit) {  // 敏感词命中 → 预警入库（AI 过滤勾选时先经 LLM 研判）
                AiGatePush(pl, t, a, u, false);
            }
        }
    };''',
    '''    auto addOne = [&](const std::string& pl, const std::string& t, const std::string& a,
                      const std::string& u, bool hit, int kwSev, int& addedN, int& warnedN) {
        // addPost 返回 true = 真正新增（去重忽略 false → 不再重复触发预警）
        if (C.addPost(pl, t, a, u, "", "")) {
            addedN++;
            if (hit) {  // 敏感词命中 → 预警入库（AI 过滤勾选时先经 LLM 研判；kwSev=命中规则等级）
                AiGatePush(pl, t, a, u, false, kwSev);
            }
        }
    };''',
    'B14 addOne')

# B15 AI-filter candidate path
rep('''            if (kwHitMem(t, "filter") || IsAdLink(u) || IsAdLink(t)) continue;  // 本地初筛照常
            bool hit = kwHitMem(t, "sensitive");
            std::string pl = g_extractPlatform.empty() ? C.activePlatform : g_extractPlatform;
            if (pl.empty() || pl == "generic") pl = PlatformFromUrl(u);
            g_aiCand.pl.push_back(pl);
            g_aiCand.ti.push_back(t);
            g_aiCand.au.push_back(a);
            g_aiCand.ur.push_back(u);
            g_aiCand.hit.push_back(hit);''',
    '''            std::string pl = g_extractPlatform.empty() ? C.activePlatform : g_extractPlatform;
            if (pl.empty() || pl == "generic") pl = PlatformFromUrl(u);
            int dsev = 0;
            if (kwHitMem(t, "filter", pl, dsev) || IsAdLink(u) || IsAdLink(t)) continue;  // 本地初筛照常（分平台过滤词）
            int ksev = 0;
            bool hit = kwHitMem(t, "sensitive", pl, ksev);
            g_aiCand.pl.push_back(pl);
            g_aiCand.ti.push_back(t);
            g_aiCand.au.push_back(a);
            g_aiCand.ur.push_back(u);
            g_aiCand.hit.push_back(hit);
            g_aiCand.sev.push_back(ksev);''',
    'B15 AI cand path')

# B16 plain loop path
rep('''        if (kwHitMem(t, "filter") || IsAdLink(u) || IsAdLink(t)) continue;
        bool hit = kwHitMem(t, "sensitive");
        std::string pl = g_extractPlatform.empty() ? C.activePlatform : g_extractPlatform;
        if (pl.empty() || pl == "generic") pl = PlatformFromUrl(u);  // 从网页 URL 推断真实平台/域名
        addOne(pl, t, a, u, hit, added, warned);''',
    '''        std::string pl = g_extractPlatform.empty() ? C.activePlatform : g_extractPlatform;
        if (pl.empty() || pl == "generic") pl = PlatformFromUrl(u);  // 从网页 URL 推断真实平台/域名
        int dsev = 0;
        if (kwHitMem(t, "filter", pl, dsev) || IsAdLink(u) || IsAdLink(t)) continue;
        int ksev = 0;
        bool hit = kwHitMem(t, "sensitive", pl, ksev);
        addOne(pl, t, a, u, hit, ksev, added, warned);''',
    'B16 plain path')

# B17 AiFlushFiltered push with sev
rep('                AiGatePush(g_aiCand.pl[i], g_aiCand.ti[i], g_aiCand.au[i], g_aiCand.ur[i], false);',
    '                AiGatePush(g_aiCand.pl[i], g_aiCand.ti[i], g_aiCand.au[i], g_aiCand.ur[i], false,\n'
    '                           i < (int)g_aiCand.sev.size() ? g_aiCand.sev[i] : 0);',
    'B17 flush push')

# B18 notify_set handler (before theme_set)
rep('''    } else if (cmd == "theme_set") {''',
    '''    } else if (cmd == "notify_set") {
        std::string on = P("on");
        if (!on.empty()) g_notifyOn = on == "1";
        int mn = PN("min");
        if (mn >= 1 && mn <= 5) g_notifyMin = mn;
        SaveAlertCfgToIni();
        Json st = Json::makeObj();
        st.set("msg", Json::makeStr("预警推送设置已保存" + std::string(g_notifyOn ? "（开启）" : "（关闭）")));
        SendPanel("browse", st);
        PushState();
    } else if (cmd == "theme_set") {''',
    'B18 notify_set handler')

# B18b kw_add extended + kw_update (real kw region; old kw_add block is unique)
rep('''    } else if (cmd == "kw_add") {
        std::string w = P("word"), ty = P("type");
        if (ty != "filter" && ty != "sensitive") ty = "filter";
        C.addKeyword(w, ty);
        Json st = Json::makeObj();
        st.set("msg", Json::makeStr("词条已添加：" + w));
        SendPanel("browse", st);
        PushState();
    } else if (cmd == "kw_del") {
        C.delKeyword(PN("id"));
        PushState();
    }''',
    '''    } else if (cmd == "kw_add") {
        std::string w = P("word"), ty = P("type");
        if (ty != "filter" && ty != "sensitive") ty = "filter";
        std::string kwpl = (ty == "sensitive") ? P("platform") : "";
        int kv = PN("sev");
        if (ty != "sensitive" || kv < 1 || kv > 5) kv = 3;
        C.addKeyword(w, ty, kwpl, kv);
        Json st = Json::makeObj();
        st.set("msg", Json::makeStr("词条已添加：" + w + (kwpl.empty() ? "" : "（" + kwpl + " Lv" + std::to_string(kv) + "）")));
        SendPanel("browse", st);
        PushState();
    } else if (cmd == "kw_update") {
        // 规则编辑：platform/sev/enabled 任一字段存在即更新（用 params 键存在性判定缺省）
        int kid = PN("id");
        if (params && params->get("platform")) C.kwSetPlatform(kid, P("platform"));
        if (params && params->get("sev")) {
            int kv2 = PN("sev");
            if (kv2 >= 1 && kv2 <= 5) C.kwSetSev(kid, kv2);
        }
        if (params && params->get("enabled")) C.kwSetEnabled(kid, P("enabled") == "1");
        PushState();
    } else if (cmd == "kw_del") {
        C.delKeyword(PN("id"));
        PushState();
    }''',
    'B18b kw handlers')

# B19 manual alert_add notify
rep('''    } else if (cmd == "alert_add") {
        C.addAlert(P("platform"), P("title"), P("author"), P("sentiment"), P("note"), P("url"));
        PostMessageW(g_hwnd, WM_APP_ALERT_UPDATE, 0, 0);
        PushState();
    }''',
    '''    } else if (cmd == "alert_add") {
        int nid = C.addAlert(P("platform"), P("title"), P("author"), P("sentiment"), P("note"), P("url"));
        if (nid > 0) NotifyAlert(P("platform"), P("title"), 3);  // 手动添加默认 3 级起推
        PostMessageW(g_hwnd, WM_APP_ALERT_UPDATE, 0, 0);
        PushState();
    }''',
    'B19 alert_add notify')

# B20 timer flush
rep('            BatchJudgeWatchdog();  // AI 批量研判看门狗（60s 无回强制收尾）',
    '            BatchJudgeWatchdog();  // AI 批量研判看门狗（60s 无回强制收尾）\n'
    '            FlushAlertNotify();        // 预警推送聚合发出（托盘气泡 + 提示音）',
    'B20 timer flush')

open(p, 'w', encoding='utf-8', newline='').write(m)
print('main.cpp B ALL OK')
