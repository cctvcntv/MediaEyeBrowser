# -*- coding: utf-8 -*-
p = 'main.cpp'
s = open(p, encoding='utf-8').read()

# ---- 1) 全局：AI 过滤飞行标志/序号（顶部声明区 g_aiCand 后补）----
o0 = 'static AiCand g_aiCand;\n'
n0 = o0 + 'static bool g_aiInFlight = false;   // 有一批正在交 LLM 判定中（期间新提取合并进当前批）\nstatic int g_aiSeq = 0;\n'
assert s.count(o0) == 1
s = s.replace(o0, n0)

# ---- 2) OnExtractResult：AI 过滤模式改收集候选，否则原路入库 ----
o1 = '''    for (auto& item : arr.arr) {
        std::string t = item.get("t") ? item.get("t")->str : "";
        if (t.empty()) continue;
        std::string u = item.get("u") ? item.get("u")->str : "";
        std::string a = item.get("a") ? item.get("a")->str : "";
        // 过滤：命中过滤词 OR 判定为广告链接 → 不入信息流
        if (kwHitMem(t, "filter") || IsAdLink(u) || IsAdLink(t)) continue;
        bool hit = kwHitMem(t, "sensitive");
        std::string pl = g_extractPlatform.empty() ? C.activePlatform : g_extractPlatform;
        if (pl.empty() || pl == "generic") pl = PlatformFromUrl(u);  // 从网页 URL 推断真实平台/域名
        // addPost 返回 true = 真正新增（去重忽略 false → 不再重复触发预警）
        if (C.addPost(pl, t, a, u, "", "")) {
            added++;
            if (hit) {  // 敏感词命中 → 同步进敏感信息库（含来源链接；已存在则跳过不重复告警）
                if (C.addAlert(pl, t, a, "", "敏感词命中", u) > 0) warned++;
            }
        }
    }
    if (added) {
        C.noteRun(true, added);
        PostMessage(g_hwnd, WM_APP_STREAM_UPDATE, 0, 0);  // 刷新右侧实时流
        if (warned) PostMessage(g_hwnd, WM_APP_ALERT_UPDATE, 0, 0);  // 刷新预警列表
        Json st = Json::makeObj();
        st.set("msg", Json::makeStr("情报+" + std::to_string(added) + " 预警+" + std::to_string(warned)));
        SendPanel("browse", st);
        SendPanel("posts", BuildState().get("stream") ? *BuildState().get("stream") : Json::makeArr());
    }
}'''
n1 = '''    auto addOne = [&](const std::string& pl, const std::string& t, const std::string& a,
                      const std::string& u, bool hit, int& addedN, int& warnedN) {
        // addPost 返回 true = 真正新增（去重忽略 false → 不再重复触发预警）
        if (C.addPost(pl, t, a, u, "", "")) {
            addedN++;
            if (hit) {  // 敏感词命中 → 同步进敏感信息库（含来源链接；已存在则跳过不重复告警）
                if (C.addAlert(pl, t, a, "", "敏感词命中", u) > 0) warnedN++;
            }
        }
    };
    if (g_aiFilter) {
        // AI 过滤模式：先收集本批候选（已过本地过滤词/广告特征初筛），交 LLM 判定有效后再入库
        for (auto& item : arr.arr) {
            std::string t = item.get("t") ? item.get("t")->str : "";
            if (t.empty()) continue;
            std::string u = item.get("u") ? item.get("u")->str : "";
            std::string a = item.get("a") ? item.get("a")->str : "";
            if (kwHitMem(t, "filter") || IsAdLink(u) || IsAdLink(t)) continue;  // 本地初筛照常
            bool hit = kwHitMem(t, "sensitive");
            std::string pl = g_extractPlatform.empty() ? C.activePlatform : g_extractPlatform;
            if (pl.empty() || pl == "generic") pl = PlatformFromUrl(u);
            g_aiCand.pl.push_back(pl);
            g_aiCand.ti.push_back(t);
            g_aiCand.au.push_back(a);
            g_aiCand.ur.push_back(u);
            g_aiCand.hit.push_back(hit);
        }
        if (!g_aiCand.ti.empty() && !g_aiInFlight) {
            // 触发一批 LLM 判定
            int n = (int)g_aiCand.ti.size();
            std::string user;
            for (int i = 0; i < n; i++) {
                user += "[" + std::to_string(i) + "] ";
                user += g_aiCand.ti[i];
                user += " | 平台:" + (g_aiCand.pl[i].empty() ? "未知" : g_aiCand.pl[i]);
                if (!g_aiCand.ur[i].empty()) user += " | " + g_aiCand.ur[i];
                user += "\\n";
            }
            g_aiInFlight = true;
            g_aiSeq++;
            std::string sys = "你是信息流内容质量审核员。用户会提供一批从网页抓取的信息条目（[序号] 标题 | 平台 | 链接），"
                              "请剔除其中属于广告、营销推广、抽奖、无关推荐、纯导航等无效信息。"
                              "只输出应保留的有效信息序号，格式为 JSON 数组，例如 [0,2,4]。不要输出其它内容。";
            LlmAskAsync(LLM_FILTER, g_aiSeq, sys, user);
        }
        return;  // AI 过滤模式：入库由回调统一完成
    }
    for (auto& item : arr.arr) {
        std::string t = item.get("t") ? item.get("t")->str : "";
        if (t.empty()) continue;
        std::string u = item.get("u") ? item.get("u")->str : "";
        std::string a = item.get("a") ? item.get("a")->str : "";
        // 过滤：命中过滤词 OR 判定为广告链接 → 不入信息流
        if (kwHitMem(t, "filter") || IsAdLink(u) || IsAdLink(t)) continue;
        bool hit = kwHitMem(t, "sensitive");
        std::string pl = g_extractPlatform.empty() ? C.activePlatform : g_extractPlatform;
        if (pl.empty() || pl == "generic") pl = PlatformFromUrl(u);  // 从网页 URL 推断真实平台/域名
        addOne(pl, t, a, u, hit, added, warned);
    }
    if (added) {
        C.noteRun(true, added);
        PostMessage(g_hwnd, WM_APP_STREAM_UPDATE, 0, 0);  // 刷新右侧实时流
        if (warned) PostMessage(g_hwnd, WM_APP_ALERT_UPDATE, 0, 0);  // 刷新预警列表
        Json st = Json::makeObj();
        st.set("msg", Json::makeStr("信息+" + std::to_string(added) + " 预警+" + std::to_string(warned)));
        SendPanel("browse", st);
        SendPanel("posts", BuildState().get("stream") ? *BuildState().get("stream") : Json::makeArr());
    }
}'''
assert s.count(o1) == 1, 'OnExtract body'
s = s.replace(o1, n1)

# ---- 3) 完成回调函数（放 LLM 主模块后：锚 = "// ---------------- 面板命令处理 ----------------"）----
done = '''
// ---- LLM 完成回调处理（主线程，WM_APP_LLM_DONE 派发）----
// 取 JSON 数组/逗号数字串中的序号集合（LLM 输出"哪些信息有效"）
static void CollectIndices(const std::string& text, std::set<int>& out) {
    for (size_t i = 0; i < text.size(); i++) {
        if (text[i] >= '0' && text[i] <= '9') {
            int v = 0;
            while (i < text.size() && text[i] >= '0' && text[i] <= '9') { v = v * 10 + (text[i] - '0'); i++; }
            out.insert(v);
        }
    }
}
static void AiFlushFiltered(int seq, bool ok, const std::string& text) {
    g_aiInFlight = false;
    auto& C = AppCore::inst();
    int n = (int)g_aiCand.ti.size();
    std::vector<bool> keep(n, true);
    if (ok) {
        std::set<int> kept;
        CollectIndices(text, kept);
        if (!kept.empty()) {
            std::fill(keep.begin(), keep.end(), false);
            for (int i : kept) if (i >= 0 && i < n) keep[i] = true;
        }
    }
    // 去重保护：与库中/流中已有相同（标题+链接）的条目不重复（addPost 内部去重）
    int added = 0, warned = 0;
    for (int i = 0; i < n; i++) {
        if (!keep[i]) continue;  // AI 判定为广告等无效 → 丢弃
        if (C.addPost(g_aiCand.pl[i], g_aiCand.ti[i], g_aiCand.au[i], g_aiCand.ur[i], "", "")) {
            added++;
            if (g_aiCand.hit[i]) {
                if (C.addAlert(g_aiCand.pl[i], g_aiCand.ti[i], g_aiCand.au[i], "", "敏感词命中", g_aiCand.ur[i]) > 0) warned++;
            }
        }
    }
    g_aiCand = AiCand{};
    if (added) {
        C.noteRun(true, added);
        PostMessage(g_hwnd, WM_APP_STREAM_UPDATE, 0, 0);
        if (warned) PostMessage(g_hwnd, WM_APP_ALERT_UPDATE, 0, 0);
        Json st = Json::makeObj();
        st.set("msg", Json::makeStr("AI过滤:有效+" + std::to_string(added) + " 预警+" + std::to_string(warned) +
                                   " 剔除" + std::to_string(n - added)));
        SendPanel("browse", st);
        SendPanel("posts", BuildState().get("stream") ? *BuildState().get("stream") : Json::makeArr());
    }
}
// 剥除 ```json 围栏等非 JSON 前缀
static std::string StripFence(const std::string& in) {
    std::string s2 = in;
    size_t a = s2.find('{');
    size_t b = s2.rfind('}');
    if (a != std::string::npos && b != std::string::npos && b > a) return s2.substr(a, b - a + 1);
    return s2;
}
static void JudgeAlertDone(int alertId, bool ok, const std::string& text) {
    auto& C = AppCore::inst();
    if (!ok || text.empty()) { ToastMsg("AI 研判失败：" + text.substr(0, 120)); return; }
    std::string clean = StripFence(text);
    Json j = Json::parse(clean);
    if (j.type != Json::OBJ) { ToastMsg("AI 研判输出无法解析"); return; }
    std::string senti, note;
    int sev = 3;
    if (const Json* g = j.get("sentiment")) senti = g->str;
    if (const Json* g = j.get("severity")) sev = (int)g->num;
    if (const Json* g = j.get("note")) note = g->str;
    if (senti.empty()) senti = "中性";
    if (note.empty()) note = text.substr(0, 200);
    if (C.updateAlertJudge(alertId, senti, note, sev)) {
        ToastMsg("AI 研判完成：情感=" + senti + " 等级=" + std::to_string(sev));
        RefreshAlertList();
        PushState();
    }
}
static void AnalyzeDone(int id, bool ok, const std::string& text) {
    if (!ok || text.empty()) {
        SendPanel("ai_analysis", Json::makeObj());  // panel 显示错误态由空 text 区分？用空对象带 msg
        Json e = Json::makeObj();
        e.set("err", Json::makeStr("AI 分析失败（请检查大模型配置）：" + text.substr(0, 120)));
        SendPanel("ai_analysis", e);
        return;
    }
    Json o = Json::makeObj();
    o.set("text", Json::makeStr(text));
    SendPanel("ai_analysis", o);
}

// ---------------- 面板命令处理 ----------------'''
o3 = '\n// ---------------- 面板命令处理 ----------------'
assert s.count(o3) == 1
s = s.replace(o3, done)

# ---- 4) 前置声明 3 个 Done（放顶部 LLM 前向声明区）----
o4 = 'static void AiFlushFiltered(int seq, bool ok, const std::string& text);\n'
n4 = o4 + 'static void JudgeAlertDone(int alertId, bool ok, const std::string& text);\nstatic void AnalyzeDone(int id, bool ok, const std::string& text);\n'
assert s.count(o4) == 1
s = s.replace(o4, n4)

open(p, 'w', encoding='utf-8').write(s)
print('filter pipeline ok')
