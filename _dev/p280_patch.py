# -*- coding: utf-8 -*-
"""p280: 大模型整页翻译并发化 + 限流 + 429 退避
- 令牌桶限流（默认 10 次/秒，ini translate_llm_qps）
- 并发闸门（默认 3 路，ini translate_llm_parallel）
- 429/5xx 指数退避重试（最多 3 次）
- 页面 JS：大模型引擎下改用 10 段/批、4 路并发（1 批 = 1 次大模型调用，进度更平滑）
- tr_status 增加 llmCalls / llmAvgMs / parallel / qps 指标
"""
import io, sys

MAIN = r"D:\AIbrower\MediaEyeBrowser\main.cpp"
done = []


def patch(path, edits):
    s = io.open(path, encoding="utf-8", newline="").read()
    for tag, old, new, cnt in edits:
        n = s.count(old)
        if n != cnt:
            print("[FAIL] %s/%s 期望 %d 实际 %d\n  %r" % (path.split("\\")[-1], tag, cnt, n, old[:160]))
            sys.exit(1)
        s = s.replace(old, new, cnt)
        done.append(tag)
    io.open(path, "w", encoding="utf-8", newline="").write(s)


# 1) 限流/并发/退避基础设施（插在 TpLog 之后）
INFRA = r'''
// ---- 大模型调用：令牌桶限流 + 并发闸门 + 429/5xx 退避（生产必需，否则整页并发会把渠道打满）----
static std::mutex g_tpLlmMu;
static std::condition_variable g_tpLlmCv;
static int g_tpLlmInflight = 0;
static int g_tpLlmParallel = 3;          // 并发上限（ini translate_llm_parallel）
static int g_tpLlmQps = 10;              // 每秒上限（ini translate_llm_qps）
static double g_tpLlmTokens = 10.0;      // 令牌桶当前令牌
static ULONGLONG g_tpLlmLastRefill = 0;
static long g_tpLlmCalls = 0, g_tpLlmMsTotal = 0, g_tpLlm429 = 0;

static void TpLlmLoadCfg() {
    std::string par = IniGetLine("translate_llm_parallel");
    std::string qps = IniGetLine("translate_llm_qps");
    int p = par.empty() ? 3 : atoi(par.c_str());
    int q = qps.empty() ? 10 : atoi(qps.c_str());
    if (p < 1) p = 1; if (p > 8) p = 8;
    if (q < 1) q = 1; if (q > 100) q = 100;
    g_tpLlmParallel = p;
    g_tpLlmQps = q;
}

// 取一个令牌（阻塞直到允许）；保证不超 QPS
static void TpLlmAcquireToken() {
    std::unique_lock<std::mutex> lk(g_tpLlmMu);
    for (;;) {
        ULONGLONG now = GetTickCount64();
        if (!g_tpLlmLastRefill) g_tpLlmLastRefill = now;
        double add = (double)(now - g_tpLlmLastRefill) * (double)g_tpLlmQps / 1000.0;
        if (add > 0) {
            g_tpLlmTokens += add;
            if (g_tpLlmTokens > g_tpLlmQps) g_tpLlmTokens = g_tpLlmQps;
            g_tpLlmLastRefill = now;
        }
        if (g_tpLlmTokens >= 1.0) { g_tpLlmTokens -= 1.0; return; }
        lk.unlock();
        Sleep(30);
        lk.lock();
    }
}

// 并发闸门（RAII）
struct TpLlmSlot {
    TpLlmSlot() {
        std::unique_lock<std::mutex> lk(g_tpLlmMu);
        g_tpLlmCv.wait(lk, [] { return g_tpLlmInflight < g_tpLlmParallel; });
        g_tpLlmInflight++;
    }
    ~TpLlmSlot() {
        { std::lock_guard<std::mutex> lk(g_tpLlmMu); g_tpLlmInflight--; }
        g_tpLlmCv.notify_one();
    }
};

static void TpLlmStatCall(long ms, bool was429) {
    std::lock_guard<std::mutex> lk(g_tpLlmMu);
    g_tpLlmCalls++;
    g_tpLlmMsTotal += ms;
    if (was429) g_tpLlm429++;
}

'''

patch(MAIN, [
    ("1 限流基础设施",
     'static void TpStatBump(long* counter) { std::lock_guard<std::mutex> g(g_tpStatMu); (*counter)++; }',
     'static void TpStatBump(long* counter) { std::lock_guard<std::mutex> g(g_tpStatMu); (*counter)++; }\n' + INFRA, 1),

    # 2) TpLlmBatch：并发闸门 + 令牌 + 退避重试
    ("2 批次并发与退避",
     '''        std::string resp, e2;
        bool ok = LlmChatOnceEx(sys, usr, resp, e2, 120);
        if (!ok) {
            // 单批失败重试一次（网络抖动/限流）
            Sleep(600);
            ok = LlmChatOnceEx(sys, usr, resp, e2, 120);
        }''',
     '''        std::string resp, e2;
        bool ok = false;
        for (int attempt = 0; attempt < 3; attempt++) {          // 429/5xx/网络：指数退避最多 3 次
            TpLlmAcquireToken();                                  // 全局 QPS 限流
            TpLlmSlot slot;                                       // 全局并发闸门
            auto c0 = GetTickCount64();
            ok = LlmChatOnceEx(sys, usr, resp, e2, 120);
            long ms = (long)(GetTickCount64() - c0);
            bool is429 = (e2.find("429") != std::string::npos);
            TpLlmStatCall(ms, is429);
            if (ok) break;
            bool retriable = is429 || e2.find("超时") != std::string::npos ||
                             e2.find("不可达") != std::string::npos ||
                             e2.find("HTTP 5") != std::string::npos;
            if (!retriable) break;
            if (attempt < 2) Sleep(400 * (attempt + 1) * (is429 ? 2 : 1));
        }''', 1),

    # 3) tr_status 增加大模型指标
    ("3 状态指标",
     '        d.set("llmModel", Json::makeStr(g_llmModel));',
     '''        d.set("llmModel", Json::makeStr(g_llmModel));
        {
            std::lock_guard<std::mutex> g(g_tpLlmMu);
            d.set("llmCalls", Json::makeNum((double)g_tpLlmCalls));
            d.set("llmAvgMs", Json::makeNum(g_tpLlmCalls ? (double)g_tpLlmMsTotal / (double)g_tpLlmCalls : 0));
            d.set("llm429", Json::makeNum((double)g_tpLlm429));
            d.set("parallel", Json::makeNum((double)g_tpLlmParallel));
            d.set("qps", Json::makeNum((double)g_tpLlmQps));
        }''', 1),

    # 5) 页面 JS：大模型引擎下 10 段/批、4 路并发
    ("5 JS 批参数",
     "    var CH = 24, PAR = 3;                        // 批 24 段，3 路并发（并行往返，CPU 侧仍串行）",
     '''    var isLLM = (ENGTXT === '大模型');
    var CH = isLLM ? 10 : 24;                    // 大模型：1 批 = 1 次调用，进度更平滑
    var PAR = isLLM ? 4 : 3;                     // 大模型：4 路并发（网关侧还有 QPS/并发闸门兜底）''', 1),
])
print("[OK] main.cpp 应用 %d 处: %s" % (len(done), ", ".join(done)))
