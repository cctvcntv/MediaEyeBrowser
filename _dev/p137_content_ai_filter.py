# -*- coding: utf-8 -*-
"""p137: #3a 「AI过滤」作用到内容采集器（记录级）
- 新增 LLM_CONTENT=8：一条记录（一个页面/视频）作为一个候选，交给 LLM 判定是否有效
- 本地初筛：垃圾标题 / 广告链接 / 过滤词库（分平台）先剔除
- 判定保留 → appendContent 入库；判废 → 丢弃并写日志
"""
import io
import sys

MAIN = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(MAIN, 'r', encoding='utf-8', newline='').read()


def step(old, new, tag, cnt=1):
    global s
    if s.count(old) != cnt:
        print('[FAIL] %s count=%d' % (tag, s.count(old)))
        sys.exit(1)
    s = s.replace(old, new, cnt)
    io.open(MAIN, 'w', encoding='utf-8', newline='').write(s)
    print('[ok] %s' % tag)


# 1) 新增 LLM kind
step("enum { LLM_FILTER = 1, LLM_JUDGE = 2, LLM_ANALYZE = 3, LLM_TEST = 4, LLM_ALERTGATE = 5, LLM_BATCH = 6, LLM_SUMMARY = 7 };",
     "enum { LLM_FILTER = 1, LLM_JUDGE = 2, LLM_ANALYZE = 3, LLM_TEST = 4, LLM_ALERTGATE = 5, LLM_BATCH = 6, LLM_SUMMARY = 7,\n"
     "       LLM_CONTENT = 8 };   // 内容采集器的记录级 AI 过滤", '#3a-1 新增 LLM_CONTENT')

# 2) 过滤实现：插在 AiFlushFiltered 之后
anchor = "static void AiGateRun();  // 前向（AiGatePush 先定义）"
IMPL = r'''// ---------------- 内容采集器的 AI 过滤（记录级：一条记录 = 一个页面/视频） ----------------
struct AiContCand { std::vector<std::string> pl, ti, ur, tx; };
static AiContCand g_aiCont;
static bool g_aiContInFlight = false;
static int g_aiContSeq = 0;
static void AiContentFilterRun();

// 本地初筛：垃圾标题 / 广告链接 / 过滤词库（按平台生效）—— 本地就能判废的不占用 LLM
static bool ContentLocalReject(const std::string& plat, const std::string& title,
                               const std::string& url, std::string* why = nullptr) {
    if (title.size() < 4 || IsJunkTitle(title)) { if (why) *why = "junk-title"; return true; }
    if (!url.empty() && IsAdLink(url)) { if (why) *why = "ad-url"; return true; }
    if (IsAdLink(title)) { if (why) *why = "ad-title"; return true; }
    for (auto& k : AppCore::inst().listKeywords()) {
        if (k.type != "filter" || !k.enabled || k.word.empty()) continue;
        if (!k.platform.empty() && k.platform != plat) continue;
        if (title.find(k.word) != std::string::npos ||
            (!url.empty() && url.find(k.word) != std::string::npos)) {
            if (why) *why = "kw:" + k.word;
            return true;
        }
    }
    return false;
}

static void AiContentFilterRun() {
    if (g_aiContInFlight || g_aiCont.ti.empty()) return;
    int n = (int)g_aiCont.ti.size();
    std::string user;
    for (int i = 0; i < n; i++) {
        user += "[" + std::to_string(i) + "] ";
        user += g_aiCont.ti[i];
        user += " | 平台:" + (g_aiCont.pl[i].empty() ? std::string("未知") : g_aiCont.pl[i]);
        if (!g_aiCont.ur[i].empty()) user += " | " + g_aiCont.ur[i];
        user += "\n";
    }
    std::string sys = g_llmFilterPrompt;
    if (sys.empty())
        sys = "你是信息流内容质量审核员。用户会提供一批从网页采集的内容条目（[序号] 标题 | 平台 | 链接），"
              "请剔除其中属于广告、营销推广、抽奖、无关推荐、纯导航等无效信息。"
              "只输出应保留的有效信息序号，格式为 JSON 数组，例如 [0,2,4]。不要输出其它内容。";
    g_aiContInFlight = true;
    g_aiContSeq++;
    XTrace("ai-content-filter batch=%d", n);
    LlmAskAsync(LLM_CONTENT, g_aiContSeq, sys, user);
}

static void AiContentFilterDone(int seq, bool ok, const std::string& text) {
    (void)seq;
    g_aiContInFlight = false;
    auto& C = AppCore::inst();
    int n = (int)g_aiCont.ti.size();
    std::vector<bool> keep(n, true);
    if (ok) {
        std::set<int> kept;
        CollectIndices(text, kept);
        if (!kept.empty()) {
            std::fill(keep.begin(), keep.end(), false);
            for (int i : kept) if (i >= 0 && i < n) keep[i] = true;
        }
    }
    int keptN = 0;
    for (int i = 0; i < n; i++) {
        if (!keep[i]) {
            XTrace("ai-content-drop: %.50s", g_aiCont.ti[i].c_str());
            continue;
        }
        C.appendContent(g_aiCont.pl[i], g_aiCont.ti[i], g_aiCont.ur[i], g_aiCont.tx[i], nullptr);
        keptN++;
    }
    g_aiCont = AiContCand{};
    if (keptN) PostMessageW(g_hwnd, WM_APP_STREAM_UPDATE, 0, 0);
    XTrace("ai-content-filter done: keep=%d drop=%d", keptN, n - keptN);
}

'''
step(anchor, IMPL + anchor, '#3a-2 过滤实现')

# 3) 回调派发
step("        if (kind == LLM_FILTER) AiFlushFiltered(rid, ok, out);",
     "        if (kind == LLM_FILTER) AiFlushFiltered(rid, ok, out);\n"
     "        if (kind == LLM_CONTENT) AiContentFilterDone(rid, ok, out);", '#3a-3 回调派发')

# 4) RbOnContent：先收集块，再按 AI 过滤决定入库
step("""    size_t i = it + 9;
    int nBlocks = 0;
    while (i < json.size()) {""",
     """    size_t i = it + 9;
    int nBlocks = 0;
    std::vector<std::string> blocks;   // 先收集，AI 过滤需要整条记录一起判定
    while (i < json.size()) {""", '#3a-4a 收集容器')

step("""        nBlocks++;
        // 一律按「一个页面/一个视频 = 一条记录」累积到全文：
        // 旧逻辑在信息流开关关闭时会把每个文本块各建一条，直接违背产品语义（一条视频拆几十条）。
        C.appendContent(plat, pageTitle, url, txt, nullptr);""",
     """        nBlocks++;
        blocks.push_back(txt);""", '#3a-4b 循环内只收集')

step("""    {
        char dbg[300];
        _snprintf_s(dbg, sizeof(dbg), _TRUNCATE, "content: %s%s blocks=%d url=%.60s",
                    pageTitle.c_str(), "", (int)nBlocks, url.c_str());
        MobileDebug(dbg);
    }""",
     """    // 入库：一律「一个页面/一个视频 = 一条记录」累积到全文。
    // 勾选「AI过滤」且已配置大模型时，整条记录先过本地初筛 + LLM 判定，有效才入库。
    if (!blocks.empty()) {
        const bool aiReady = g_aiFilter && !g_llmBase.empty() && !g_llmKey.empty();
        if (aiReady) {
            std::string why;
            if (ContentLocalReject(plat, pageTitle, url, &why)) {
                XTrace("content-filtered(local): %s url=%.60s", why.c_str(), url.c_str());
                return;
            }
            if (g_aiCont.ti.size() < 20) {   // 单批上限 20 条（LLM 未及时返回时丢弃溢出，避免拖爆内存）
                g_aiCont.pl.push_back(plat);
                g_aiCont.ti.push_back(pageTitle);
                g_aiCont.ur.push_back(url);
                std::string joined;
                for (auto& b : blocks) { joined += b; joined += "\\n"; }
                g_aiCont.tx.push_back(joined);
                AiContentFilterRun();
            } else {
                XTrace("ai-content-queue-full url=%.60s", url.c_str());
            }
            return;   // 入库由 LLM 回调统一完成
        }
        for (auto& b : blocks) C.appendContent(plat, pageTitle, url, b, nullptr);
    }
    {
        char dbg[300];
        _snprintf_s(dbg, sizeof(dbg), _TRUNCATE, "content: %s%s blocks=%d url=%.60s",
                    pageTitle.c_str(), "", (int)nBlocks, url.c_str());
        MobileDebug(dbg);
    }""", '#3a-4c 入库分支')

print('done part2')
