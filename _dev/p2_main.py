# -*- coding: utf-8 -*-
# p2: main.cpp — batch judge queue / judge-log persistence / daily summary / report export
p = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
m = open(p, encoding='utf-8').read()
def rep(old, new, tag):
    global m
    assert m.count(old) == 1, 'anchor not unique or missing: ' + tag
    m = m.replace(old, new)
    print('ok:', tag)

# M1 enum
rep('enum { LLM_FILTER = 1, LLM_JUDGE = 2, LLM_ANALYZE = 3, LLM_TEST = 4, LLM_ALERTGATE = 5 };',
    'enum { LLM_FILTER = 1, LLM_JUDGE = 2, LLM_ANALYZE = 3, LLM_TEST = 4, LLM_ALERTGATE = 5, LLM_BATCH = 6, LLM_SUMMARY = 7 };',
    'M1 enum')

# M2 globals: batch queue
rep('''static std::vector<AiGateItem> g_aiGateQ;
static bool g_aiGateBusy = false;
static int g_aiGateSeq = 0;''',
    '''static std::vector<AiGateItem> g_aiGateQ;
static bool g_aiGateBusy = false;
static int g_aiGateSeq = 0;
// ---- AI 批量研判队列（预警管理页勾选多条 → 批交 LLM 研判回写 + 记历史） ----
struct AiBatchItem { int aid = 0; std::string pl, ti, ur, note, sent; int sev = 3; };
static std::vector<AiBatchItem> g_batchQ;
static bool g_batchBusy = false;
static int g_batchSeq = 0;
static DWORD g_batchStamp = 0;''',
    'M2 globals')

# M3 forward declarations (before AiGatePush)
rep('''static void UpdateGateStatus(const std::string& txt, COLORREF color);  // 前向（AiGateRun 早于定义调用）''',
    '''static void UpdateGateStatus(const std::string& txt, COLORREF color);  // 前向（AiGateRun 早于定义调用）
static void JudgeLogWrite(int alertId, const std::string& pl, const std::string& ti,
                          const std::string& senti, int sev, const std::string& note);  // 前向
static void SendJudgeLogList();
static void BatchJudgePush(int aid, const std::string& pl, const std::string& ti, const std::string& ur,
                           const std::string& note, const std::string& sent, int sev);
static void BatchJudgeDone(int seq, bool ok, const std::string& text, bool force = false);
static void DailySummaryRun();
static void AlertReportExport(const std::string& range);''',
    'M3 fwd decls')

# M4 JudgeAlertDone: capture alert context + clamp + log history
rep('''static void JudgeAlertDone(int alertId, bool ok, const std::string& text) {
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
}''',
    '''static void JudgeAlertDone(int alertId, bool ok, const std::string& text) {
    auto& C = AppCore::inst();
    if (!ok || text.empty()) { ToastMsg("AI 研判失败：" + text.substr(0, 120)); return; }
    std::string apl, ati;
    for (auto& al : C.listAlerts())
        if (al.id == alertId) { apl = al.platform; ati = al.title; break; }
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
    if (sev < 1 || sev > 5) sev = 3;
    if (C.updateAlertJudge(alertId, senti, note, sev)) {
        JudgeLogWrite(alertId, apl, ati, senti, sev, note);  // 单条研判留痕
        ToastMsg("AI 研判完成：情感=" + senti + " 等级=" + std::to_string(sev));
        RefreshAlertList();
        PushState();
    }
}''',
    'M4 JudgeAlertDone')

# M5 AiGateDone kept-loop: log each kept alert
rep('''        int lv = (sev[i] >= 1 && sev[i] <= 5) ? sev[i] : 3;
        if (C.addAlert(g_aiGateQ[i].pl, g_aiGateQ[i].ti, g_aiGateQ[i].au, senti, note2, g_aiGateQ[i].ur, lv) > 0) kept++;''',
    '''        int lv = (sev[i] >= 1 && sev[i] <= 5) ? sev[i] : 3;
        int nid = C.addAlert(g_aiGateQ[i].pl, g_aiGateQ[i].ti, g_aiGateQ[i].au, senti, note2, g_aiGateQ[i].ur, lv);
        if (nid > 0) {
            kept++;
            JudgeLogWrite(nid, g_aiGateQ[i].pl, g_aiGateQ[i].ti, senti, lv, note2);  // 门卫研判留痕
        }''',
    'M5 gate log')

# M6 big function block (after AiGateDone, before StripFence)
rep('''    ToastMsg("AI 研判入库：有效 " + std::to_string(kept) + " 条" + (dropped ? "，剔除 " + std::to_string(dropped) + " 条" : ""));
    if (!g_aiGateQ.empty()) AiGateRun();
}

// 剥除 ```json 围栏等非 JSON 前缀''',
    '''    ToastMsg("AI 研判入库：有效 " + std::to_string(kept) + " 条" + (dropped ? "，剔除 " + std::to_string(dropped) + " 条" : ""));
    if (!g_aiGateQ.empty()) AiGateRun();
}

// ================ AI 研判历史 / 批量研判 / 每日摘要 ================
static void JudgeLogWrite(int alertId, const std::string& pl, const std::string& ti,
                          const std::string& senti, int sev, const std::string& note) {
    AppCore::inst().addJudgeLog(alertId, pl, ti, senti, sev, note, g_llmModel);
}
static void SendJudgeLogList() {
    auto& C = AppCore::inst();
    Json arr = Json::makeArr();
    for (auto& j : C.listJudgeLogs(100)) {
        Json o = Json::makeObj();
        o.set("id", Json::makeNum(j.id));
        o.set("alertId", Json::makeNum(j.alertId));
        o.set("platform", Json::makeStr(j.platform));
        o.set("title", Json::makeStr(j.title));
        o.set("sentiment", Json::makeStr(j.sentiment));
        o.set("severity", Json::makeNum(j.severity));
        o.set("note", Json::makeStr(j.note));
        o.set("model", Json::makeStr(j.model));
        o.set("time", Json::makeStr(j.time));
        arr.push(o);
    }
    Json st = Json::makeObj();
    st.set("items", arr);
    SendPanel("judge_log", st);
}

// ---- AI 批量研判队列 ----
static void BatchJudgeRun();
static void BatchJudgePush(int aid, const std::string& pl, const std::string& ti, const std::string& ur,
                           const std::string& note, const std::string& sent, int sev) {
    g_batchQ.push_back(AiBatchItem{aid, pl, ti, ur, note, sent, sev});
    if (!g_batchBusy) BatchJudgeRun();
}
static void BatchJudgeRun() {
    if (g_batchBusy || g_batchQ.empty()) return;
    g_batchBusy = true;
    int n = (int)g_batchQ.size();
    if (n > 10) n = 10;
    std::string user;
    for (int i = 0; i < n; i++) {
        auto& it = g_batchQ[i];
        user += "[" + std::to_string(i) + "] ";
        user += "平台:" + (it.pl.empty() ? "未知" : it.pl);
        user += " 标题:" + it.ti;
        if (!it.ur.empty()) user += " 链接:" + it.ur;
        if (!it.note.empty()) user += " 现备注:" + it.note;
        user += " 现等级:" + std::to_string((it.sev >= 1 && it.sev <= 5) ? it.sev : 3);
        user += "\\n";
    }
    std::string sys = "你是舆情研判专家。对每条预警信息分别给出情感倾向与五级严重度研判（1最低5最高）及研判要点与处置建议。"
                      "严格只输出 JSON 数组（长度与条目数一致，不要其它文字、不要代码围栏），元素格式："
                      "{\\"sentiment\\":\\"负面/中性/正面\\",\\"severity\\":1到5的整数,\\"note\\":\\"80字内研判要点与处置建议\\"}";
    g_batchSeq++;
    g_batchStamp = GetTickCount();
    GateLog(std::string("BATCH RUN seq=") + std::to_string(g_batchSeq) + " n=" + std::to_string(n) +
            " remain=" + std::to_string(g_batchQ.size()));
    Json st = Json::makeObj();
    st.set("busy", Json::makeNum(1));
    st.set("n", Json::makeNum((int)g_batchQ.size()));
    st.set("msg", Json::makeStr("AI 批量研判中（共 " + std::to_string(g_batchQ.size()) + " 条，按批 10 条处理）…"));
    SendPanel("ai_batch", st);
    ToastMsg("AI 批量研判中（本批 " + std::to_string(n) + " 条，约 5~30 秒）…");
    LlmAskAsync(LLM_BATCH, g_batchSeq, sys, user);
}
static void BatchJudgeDone(int seq, bool ok, const std::string& text, bool force) {
    if (!force && !g_batchBusy) return;
    g_batchBusy = false;
    if (g_batchQ.empty()) return;
    auto& C = AppCore::inst();
    int n = (int)g_batchQ.size();
    if (n > 10) n = 10;
    std::vector<std::string> sent(n), note(n);
    std::vector<int> sev(n, 0);
    if (ok) {
        std::string s2 = text;
        size_t a = s2.find('[');
        size_t b = s2.rfind(']');
        if (a != std::string::npos && b > a) {
            Json j = Json::parse(s2.substr(a, b - a + 1));
            if (j.type == Json::ARR) {
                int mm = (int)j.arr.size();
                for (int i = 0; i < n && i < mm; i++) {
                    const Json* o = &j.arr[i];
                    if (o->type != Json::OBJ) continue;
                    const Json* sm = o->get("sentiment");
                    if (sm && sm->type == Json::STR) sent[i] = sm->str;
                    const Json* sv = o->get("severity");
                    if (sv && sv->type == Json::NUM) sev[i] = (int)sv->num;
                    const Json* no = o->get("note");
                    if (no && no->type == Json::STR) note[i] = no->str;
                }
            }
        }
    }
    int done = 0, failed = 0;
    for (int i = 0; i < n; i++) {
        if (!ok) { failed++; continue; }  // LLM 未返回 → 不做任何回写/留痕（原值保留，用户可重试）
        auto& it = g_batchQ[i];
        std::string s2 = sent[i].empty() ? (it.sent.empty() ? "中性" : it.sent) : sent[i];
        int v2 = (sev[i] >= 1 && sev[i] <= 5) ? sev[i] : ((it.sev >= 1 && it.sev <= 5) ? it.sev : 3);
        std::string n2 = note[i].empty() ? it.note : note[i];
        if (C.updateAlertJudge(it.aid, s2, n2, v2)) {
            done++;
            JudgeLogWrite(it.aid, it.pl, it.ti, s2, v2, n2.empty() ? "批量研判（未给出要点）" : n2);
        } else failed++;
    }
    g_batchQ.erase(g_batchQ.begin(), g_batchQ.begin() + n);
    GateLog("BATCH RESULT done=" + std::to_string(done) + " failed=" + std::to_string(failed) +
            " remain=" + std::to_string(g_batchQ.size()) + (ok ? "" : " llm-fail"));
    std::string msg;
    if (!ok) msg = "AI 批量研判失败（" + std::to_string(n) + " 条未处理，原值保留）";
    else msg = "批量研判完成 " + std::to_string(done) + " 条" + (failed ? "（" + std::to_string(failed) + " 条不存在）" : "");
    Json bj = Json::makeObj();
    bj.set("busy", Json::makeNum(0));
    bj.set("n", Json::makeNum(0));
    bj.set("msg", Json::makeStr(msg));
    SendPanel("ai_batch", bj);
    if (!ok) ToastMsg(msg + "：" + (text.empty() ? "接口无返回" : text.substr(0, 120)));
    else ToastMsg(msg);
    PostMessage(g_hwnd, WM_APP_ALERT_UPDATE, 0, 0);
    PushState();
    if (!g_batchQ.empty()) BatchJudgeRun();
}
// 批量研判看门狗：60s 无完成回调 → 强制收尾（防 LLM 线程异常卡死队列）
static void BatchJudgeWatchdog() {
    if (!g_batchBusy) return;
    if (GetTickCount() - g_batchStamp < 60000) return;
    GateLog("BATCH WATCHDOG force-finish after 60s");
    BatchJudgeDone(0, false, "", true);
}

// ---- 每日预警摘要（LLM 总览今日预警 → 结果展示 + 入研判历史） ----
static void SummaryDone(bool ok, const std::string& text) {
    Json o = Json::makeObj();
    if (!ok || text.empty()) {
        o.set("err", Json::makeStr("每日摘要生成失败（请检查大模型配置/网络）：" + text.substr(0, 120)));
    } else {
        o.set("text", Json::makeStr(text));
        JudgeLogWrite(0, "", "每日预警摘要", "", 0, text);
    }
    SendPanel("daily_done", o);
}
static void DailySummaryRun() {
    auto& C = AppCore::inst();
    SYSTEMTIME stt;
    GetLocalTime(&stt);
    char tbuf[16];
    sprintf_s(tbuf, "%04d-%02d-%02d", stt.wYear, stt.wMonth, stt.wDay);
    std::string today(tbuf);
    std::vector<Alert> td;
    for (auto& a : C.listAlerts())
        if (a.time.compare(0, 10, today) == 0) td.push_back(a);
    if (td.empty()) { ToastMsg("今日暂无预警信息，无需生成摘要"); return; }
    std::string user = "请对今日（" + today + "）的 " + std::to_string(td.size()) + " 条预警生成每日预警摘要：\\n";
    int cnt = 0;
    for (auto& al : td) {
        if (cnt >= 40) { user += "...(其余略)\\n"; break; }
        cnt++;
        user += "- [" + std::to_string(al.severity) + "级] " + (al.platform.empty() ? "未知平台" : al.platform) + " " + al.title;
        if (!al.note.empty()) user += "（" + al.note + "）";
        user += "\\n";
    }
    std::string sys = "你是资深舆情分析师。请基于上述今日预警信息输出每日预警摘要，要求：1) 用一句话概括今日总体舆情态势；"
                      "2) 列出现最值得关注的预警（每条：平台+标题+一句研判+建议动作）；3) 末尾给出总体处置建议。"
                      "全文 600 字以内，纯文字输出，不要 Markdown 标题、列表符号或代码围栏。";
    LlmAskAsync(LLM_SUMMARY, 0, sys, user);
    ToastMsg("每日预警摘要生成中…（今日 " + std::to_string(td.size()) + " 条预警）");
}

// 剥除 ```json 围栏等非 JSON 前缀''',
    'M6 funcs')

# M7 handler branches (before bm_icons)
rep('''    } else if (cmd == "bm_icons") {
        // 面板快捷入口请求收藏网站图标（PNG data URL 数组）''',
    '''    } else if (cmd == "ai_judge_batch") {
        // 批量 AI 研判：面板勾选多条预警 → 入批量队列（每批≤10）研判回写
        if (g_llmBase.empty() || g_llmKey.empty()) { ToastMsg("请先在系统设置配置大模型"); return; }
        auto& Cc = AppCore::inst();
        auto als = Cc.listAlerts();
        const Json* ids = params ? params->get("ids") : nullptr;
        int pushed = 0;
        if (ids && ids->type == Json::ARR) {
            for (auto& v : ids->arr) {
                int aid = (int)v.num;
                for (auto& al : als) {
                    if (al.id == aid) {
                        BatchJudgePush(aid, al.platform, al.title, al.url, al.note, al.sentiment, al.severity);
                        pushed++;
                        break;
                    }
                }
            }
        }
        if (!pushed) ToastMsg("未选择可研判的预警");
    } else if (cmd == "judge_log_list") {
        SendJudgeLogList();
    } else if (cmd == "judge_log_del") {
        C.delJudgeLog(PN("id"));
        SendJudgeLogList();
    } else if (cmd == "judge_log_clear") {
        C.clearJudgeLogs();
        SendJudgeLogList();
        ToastMsg("AI 研判历史已清空");
    } else if (cmd == "daily_summary") {
        if (g_llmBase.empty() || g_llmKey.empty()) { ToastMsg("请先在系统设置配置大模型"); return; }
        DailySummaryRun();
    } else if (cmd == "report_export") {
        AlertReportExport(P("range") == "today" ? "today" : "all");
    } else if (cmd == "bm_icons") {
        // 面板快捷入口请求收藏网站图标（PNG data URL 数组）''',
    'M7 handler')

# M8a WndProc LLM_DONE branch
rep('''        else if (kind == LLM_ALERTGATE) AiGateDone(rid, ok, out);
        else if (kind == LLM_TEST) {''',
    '''        else if (kind == LLM_ALERTGATE) AiGateDone(rid, ok, out);
        else if (kind == LLM_BATCH) BatchJudgeDone(rid, ok, out);
        else if (kind == LLM_SUMMARY) SummaryDone(ok, out);
        else if (kind == LLM_TEST) {''',
    'M8a WndProc branch')

# M8b watchdog
rep('''            AiGateWatchdog();  // AI 预警门卫看门狗（45s 无回强制落库）''',
    '''            AiGateWatchdog();  // AI 预警门卫看门狗（45s 无回强制落库）
            BatchJudgeWatchdog();  // AI 批量研判看门狗（60s 无回强制收尾）''',
    'M8b watchdog')

# M9 report builder + export (after AskSavePath def, before SaveBase64ToPath)
rep('''    if (!GetSaveFileNameW(&ofn)) return false;  // 用户取消
    outPath = file;
    return true;
}

static bool SaveBase64ToPath''',
    '''    if (!GetSaveFileNameW(&ofn)) return false;  // 用户取消
    outPath = file;
    return true;
}

// ---------------- 预警分析报告导出（Markdown + UTF-8 BOM） ----------------
static std::string MdEsc(const std::string& s) {
    std::string o;
    for (char ch : s) {
        if (ch == '\\r' || ch == '\\n') o += ' ';
        else if (ch == '|') o += ' ';
        else o += ch;
    }
    return o;
}
static std::string BuildAlertReportMd(const std::string& range) {
    auto& C = AppCore::inst();
    SYSTEMTIME stt;
    GetLocalTime(&stt);
    char tbuf[32];
    sprintf_s(tbuf, "%04d-%02d-%02d %02d:%02d", stt.wYear, stt.wMonth, stt.wDay, stt.wHour, stt.wMinute);
    char d10[16];
    sprintf_s(d10, "%04d-%02d-%02d", stt.wYear, stt.wMonth, stt.wDay);
    std::vector<Alert> als;
    for (auto& a : C.listAlerts())
        if (range != "today" || a.time.compare(0, 10, d10) == 0) als.push_back(a);
    std::map<std::string, int> plat, sent;
    int lv[6] = { 0, 0, 0, 0, 0, 0 };
    for (auto& a : als) {
        plat[a.platform.empty() ? "未知" : a.platform]++;
        sent[a.sentiment.empty() ? "未标" : a.sentiment]++;
        lv[(a.severity >= 1 && a.severity <= 5) ? a.severity : 3]++;
    }
    std::string md = "# 舆情预警分析报告\\n\\n- 生成时间：" + std::string(tbuf) +
                     "\\n- 统计范围：" + (range == "today" ? "今日预警" : "全部预警") +
                     "\\n- 预警总数：" + std::to_string(als.size()) + " 条\\n\\n";
    md += "## 一、等级分布\\n\\n| 等级 | 数量 |\\n|---|---|\\n";
    for (int i = 5; i >= 1; i--) md += "| " + std::to_string(i) + " 级 | " + std::to_string(lv[i]) + " |\\n";
    md += "\\n## 二、平台分布\\n\\n| 平台 | 数量 |\\n|---|---|\\n";
    for (auto& pp : plat) md += "| " + MdEsc(pp.first) + " | " + std::to_string(pp.second) + " |\\n";
    md += "\\n## 三、情感分布\\n\\n| 情感 | 数量 |\\n|---|---|\\n";
    for (auto& pp : sent) md += "| " + MdEsc(pp.first) + " | " + std::to_string(pp.second) + " |\\n";
    md += "\\n## 四、预警明细（按等级降序）\\n\\n| 时间 | 平台 | 等级 | 情感 | 标题 | 研判/备注 |\\n|---|---|---|---|---|---|\\n";
    std::vector<Alert> sorted = als;
    std::sort(sorted.begin(), sorted.end(), [](const Alert& x, const Alert& y) {
        return x.severity > y.severity || (x.severity == y.severity && x.id > y.id); });
    for (auto& a : sorted)
        md += "| " + MdEsc(a.time) + " | " + MdEsc(a.platform) + " | " + std::to_string(a.severity) +
               " | " + MdEsc(a.sentiment) + " | " + MdEsc(a.title) + " | " + MdEsc(a.note) + " |\\n";
    md += "\\n> 由 MediaEyeBrowser 生成";
    return md;
}
static void AlertReportExport(const std::string& range) {
    std::string md = "\\xEF\\xBB\\xBF" + BuildAlertReportMd(range);  // UTF-8 BOM
    std::wstring path;
    if (!AskSavePath(L"alert_report_" + TimestampName() + L".md",
                     L"Markdown 报告 (*.md)\\0*.md\\0文本文件 (*.txt)\\0*.txt\\0所有文件 (*.*)\\0*.*\\0\\0",
                     L"md", path))
        return;
    FILE* f = nullptr;
    if (_wfopen_s(&f, path.c_str(), L"wb") == 0 && f) {
        fwrite(md.data(), 1, md.size(), f);
        fclose(f);
        ToastMsg("报告已导出 → " + u16to8(path));
    } else ToastMsg("报告导出失败（无法写入文件）");
}

static bool SaveBase64ToPath''',
    'M9 report export')

open(p, 'w', encoding='utf-8', newline='').write(m)
print('main.cpp patched ALL OK')
