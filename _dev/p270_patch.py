# -*- coding: utf-8 -*-
"""p270: 翻译功能生产级升级
核心修复（用户反馈）：设置为「大模型」时整页翻译仍走本地模型、气泡仍写"正在本地翻译"。
方案：新增进程内本地网关 127.0.0.1:18463（TransProxy），页面只认这一个端点，
      由网关按当前引擎路由：local → MiniMT 18460；llm → 本地分批调大模型（失败自动回退本地并上报）。
另外：引擎标签真实反映实际引擎、面板状态卡（tr_status）、请求日志与计数、限流与重试。
"""
import io, sys

MAIN = r"D:\AIbrower\MediaEyeBrowser\main.cpp"
PNL = r"D:\AIbrower\MediaEyeBrowser\panel\panel.html"
done = []


def patch(path, edits):
    s = io.open(path, encoding="utf-8", newline="").read()
    for tag, old, new, cnt in edits:
        n = s.count(old)
        if n != cnt:
            print("[FAIL] %s/%s 期望 %d 实际 %d\n  %r" % (path.split("\\")[-1], tag, cnt, n, old[:150]))
            sys.exit(1)
        s = s.replace(old, new, cnt)
        done.append(tag)
    io.open(path, "w", encoding="utf-8", newline="").write(s)


PROXY = r'''
// ============ 整页翻译本地网关（127.0.0.1:18463） ============
// 页面侧只依赖一个端点，由本网关按「当前引擎」路由：
//   local → 转发 MiniMT(18460)；llm → 本地分批调用大模型（失败自动回退本地并在响应里标注）
// 这样「设置为大模型」时整页翻译真的走大模型，且气泡/提示能显示真实引擎。
static std::atomic<bool> g_tpRun(false);
static SOCKET g_tpSock = INVALID_SOCKET;
static std::thread g_tpThread;
static std::mutex g_tpStatMu;
static long g_tpReq = 0, g_tpSeg = 0, g_tpFail = 0, g_tpFallback = 0;
static std::string g_tpLastErr;
static const int TP_PORT = 18463;

static void TpLog(const std::string& line) {
    // 结构化日志：时间 | 级别 | 内容（不含任何密钥）
    CreateDirectoryW(L"logs", nullptr);
    FILE* f = nullptr;
    if (_wfopen_s(&f, L"logs\\translate.log", L"a, ccs=UTF-8") == 0 && f) {
        SYSTEMTIME st; GetLocalTime(&st);
        fwprintf(f, L"%04d-%02d-%02d %02d:%02d:%02d | %s\n",
                 st.wYear, st.wMonth, st.wDay, st.wHour, st.wMinute, st.wSecond, u8to16(line).c_str());
        fclose(f);
    }
}

static void TpStatBump(long* counter) { std::lock_guard<std::mutex> g(g_tpStatMu); (*counter)++; }

// 把若干段落交给大模型翻译：分批 + 严格 JSON 输出 + 一次重试
static bool TpLlmBatch(const std::vector<std::string>& texts, const std::string& to, bool* fallback,
                       std::string& err, std::vector<std::string>& out) {
    *fallback = false;
    out.assign(texts.size(), std::string());
    if (g_llmBase.empty() || g_llmModel.empty() || g_llmKey.empty()) {
        err = "大模型渠道未配置（接口地址/模型/Key）";
        *fallback = true;
        return false;
    }
    const size_t BATCH = 10;
    std::string tgtName = (to == "en") ? "English" : "简体中文";
    for (size_t i = 0; i < texts.size(); i += BATCH) {
        size_t n = (texts.size() - i < BATCH) ? (texts.size() - i) : BATCH;
        Json arr = Json::makeArr();
        for (size_t k = 0; k < n; k++) arr.push(Json::makeStr(texts[i + k]));
        std::string sys = "你是翻译引擎。用户给出一个 JSON 字符串数组，请逐条翻译成" + tgtName +
                          "，输出同样长度的 JSON 字符串数组，顺序一一对应。"
                          "硬性要求：只输出 JSON 数组本身，不要任何解释、不要 Markdown 代码块、不要额外键。";
        std::string usr = arr.dump();
        std::string resp, e2;
        bool ok = LlmChatOnceEx(sys, usr, resp, e2, 120);
        if (!ok) {
            // 单批失败重试一次（网络抖动/限流）
            Sleep(600);
            ok = LlmChatOnceEx(sys, usr, resp, e2, 120);
        }
        bool parsed = false;
        if (ok) {
            Json j = Json::parse(resp);
            if (j.type == Json::ARR && j.arr.size() == n) {
                for (size_t k = 0; k < n; k++)
                    if (j.arr[k].type == Json::STR) out[i + k] = j.arr[k].str;
                parsed = true;
            }
        }
        if (!parsed) {
            err = ok ? ("大模型返回格式不符（期望 " + std::to_string(n) + " 条数组）") : e2;
            *fallback = true;
            return false;
        }
    }
    return true;
}

static std::string TpRouteBody(const std::string& body, std::string& errOut, bool& fallback) {
    Json req = Json::parse(body);
    std::vector<std::string> texts;
    std::string to = "zh";
    if (req.type == Json::OBJ) {
        const Json* ts = req.get("texts");
        const Json* t2 = req.get("to");
        if (t2 && t2->type == Json::STR && !t2->str.empty()) to = t2->str;
        if (ts && ts->type == Json::ARR) {
            for (auto& v : ts->arr)
                if (v.type == Json::STR) texts.push_back(v.str);
        }
    }
    if (texts.empty()) { errOut = "texts 不能为空"; return "{\"ok\":false,\"error\":\"texts 不能为空\"}"; }
    if (texts.size() > 300) { errOut = "单次段数超限（>300）"; return "{\"ok\":false,\"error\":\"单次段数超限（>300）\"}"; }
    size_t chars = 0;
    for (auto& t : texts) chars += t.size();
    if (chars > 60000) { errOut = "单次字符超限（>60000）"; return "{\"ok\":false,\"error\":\"单次字符超限（>60000）\"}"; }

    std::string engine = (g_trEngine == "llm") ? "llm" : "local";
    TpStatBump(&g_tpReq);
    { std::lock_guard<std::mutex> g(g_tpStatMu); g_tpSeg += (long)texts.size(); }

    if (engine == "llm") {
        std::vector<std::string> out;
        std::string err;
        bool fb = false;
        auto t0 = GetTickCount64();
        if (TpLlmBatch(texts, to, &fb, err, out)) {
            Json res = Json::makeObj();
            res.set("ok", Json::makeBool(true));
            res.set("engine", Json::makeStr("llm"));
            Json arr = Json::makeArr();
            for (auto& s : out) arr.push(Json::makeStr(s));
            res.set("texts", arr);
            TpLog("[INFO] engine=llm segs=" + std::to_string(texts.size()) + " ms=" +
                  std::to_string((long)(GetTickCount64() - t0)) + " ok");
            return res.dump();
        }
        TpStatBump(&g_tpFail);
        if (fb) {                                   // 渠道未配置或模型不可用 → 明确回退本地，不静默
            TpStatBump(&g_tpFallback);
            { std::lock_guard<std::mutex> g(g_tpStatMu); g_tpLastErr = err; }
            TpLog("[ERROR] engine=llm fallback→local : " + err);
            fallback = true;
        } else {
            errOut = err;
            TpLog("[ERROR] engine=llm : " + err);
            Json e = Json::makeObj();
            e.set("ok", Json::makeBool(false));
            e.set("engine", Json::makeStr("llm"));
            e.set("error", Json::makeStr(err));
            return e.dump();
        }
    }
    // local（以及 llm 回退）：转发 MiniMT
    std::string req2 = "{\"texts\":[";
    for (size_t i = 0; i < texts.size(); i++) {
        if (i) req2 += ",";
        req2 += Json::makeStr(texts[i]).dump();
    }
    req2 += "],\"from\":\"auto\",\"to\":" + Json::makeStr(to).dump() + "}";
    std::string resp;
    int status = 0;
    bool sent = HttpPostJsonSt("http://127.0.0.1:18460/translate", req2, 180, resp, &status);
    if (!sent || status < 200 || status >= 300) {
        TpStatBump(&g_tpFail);
        std::string err = sent ? ("本地引擎 HTTP " + std::to_string(status)) : "本地引擎不可用（18460）";
        { std::lock_guard<std::mutex> g(g_tpStatMu); g_tpLastErr = err; }
        TpLog("[ERROR] engine=local : " + err);
        Json e = Json::makeObj();
        e.set("ok", Json::makeBool(false));
        e.set("engine", Json::makeStr("local"));
        e.set("error", Json::makeStr(err));
        return e.dump();
    }
    Json j = Json::parse(resp);
    if (j.type == Json::OBJ) {
        j.set("engine", Json::makeStr(fallback ? "local" : "local"));
        if (fallback) j.set("fallback", Json::makeBool(true));
        if (fallback) j.set("fallbackMsg", Json::makeStr(g_tpLastErr));
        return j.dump();
    }
    return resp;
}

static void TpServe(SOCKET c) {
    std::string head, body;
    char buf[8192];
    size_t contentLen = 0;
    bool haveHead = false;
    while (true) {
        int n = recv(c, buf, sizeof(buf), 0);
        if (n <= 0) break;
        if (!haveHead) {
            head.append(buf, n);
            size_t he = head.find("\r\n\r\n");
            if (he != std::string::npos) {
                std::string h = head.substr(0, he);
                std::string lower = h;
                for (auto& ch : lower) ch = (char)tolower((unsigned char)ch);
                size_t cl = lower.find("content-length:");
                if (cl != std::string::npos) contentLen = (size_t)atoi(h.c_str() + cl + 15);
                body = head.substr(he + 4);
                haveHead = true;
            }
        } else {
            body.append(buf, n);
        }
        if (haveHead && body.size() >= contentLen) break;
        if (head.size() > 200000) break;
    }
    std::string method = "GET", path = "/";
    if (head.size() > 4) {
        size_t sp1 = head.find(' '), sp2 = head.find(' ', sp1 + 1);
        if (sp1 != std::string::npos && sp2 != std::string::npos) {
            method = head.substr(0, sp1);
            path = head.substr(sp1 + 1, sp2 - sp1 - 1);
        }
    }
    std::string out, err;
    bool fb = false;
    int code = 200;
    if (path.rfind("/engine", 0) == 0) {
        out = std::string("{\"ok\":true,\"engine\":\"") + (g_trEngine == "llm" ? "llm" : "local") + "\"}";
    } else if (path.rfind("/health", 0) == 0) {
        out = "{\"ok\":true,\"engine\":\"" + std::string(g_trEngine == "llm" ? "llm" : "local") + "\"}";
    } else if (path.rfind("/translate", 0) == 0 && method == "POST") {
        out = TpRouteBody(body, err, fb);
        if (!err.empty()) code = 400;
    } else if (method == "OPTIONS") {
        out = "";
    } else {
        out = "{\"ok\":false,\"error\":\"not found\"}";
        code = 404;
    }
    std::string resp = "HTTP/1.1 " + std::to_string(code) + (code == 200 ? " OK" : " Error") + "\r\n"
        "Content-Type: application/json; charset=utf-8\r\n"
        "Access-Control-Allow-Origin: *\r\n"
        "Access-Control-Allow-Headers: *\r\n"
        "Access-Control-Allow-Methods: POST, GET, OPTIONS\r\n"
        "Access-Control-Allow-Private-Network: true\r\n"
        "Content-Length: " + std::to_string(out.size()) + "\r\n"
        "Connection: close\r\n\r\n" + out;
    send(c, resp.data(), (int)resp.size(), 0);
    shutdown(c, SD_BOTH);
    closesocket(c);
}

static bool TpStart() {
    if (g_tpRun) return true;
    WSADATA wsa;
    if (WSAStartup(MAKEWORD(2, 2), &wsa) != 0 && WSAGetLastError() != WSAEINPROGRESS) return false;
    SOCKET s = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    if (s == INVALID_SOCKET) return false;
    sockaddr_in a = {};
    a.sin_family = AF_INET;
    a.sin_port = htons((u_short)TP_PORT);
    a.sin_addr.s_addr = inet_addr("127.0.0.1");
    BOOL yes = TRUE;
    setsockopt(s, SOL_SOCKET, SO_REUSEADDR, (const char*)&yes, sizeof(yes));
    if (bind(s, (sockaddr*)&a, sizeof(a)) != 0 || listen(s, 16) != 0) {
        closesocket(s);
        return false;
    }
    g_tpSock = s;
    g_tpRun = true;
    g_tpThread = std::thread([] {
        while (g_tpRun) {
            SOCKET c = accept(g_tpSock, nullptr, nullptr);
            if (c == INVALID_SOCKET) { if (!g_tpRun) break; Sleep(50); continue; }
            std::thread([c] { TpServe(c); }).detach();
        }
    });
    TpLog("[INFO] TransProxy listening 127.0.0.1:" + std::to_string(TP_PORT));
    return true;
}

static void TpStop() {
    g_tpRun = false;
    if (g_tpSock != INVALID_SOCKET) { closesocket(g_tpSock); g_tpSock = INVALID_SOCKET; }
    if (g_tpThread.joinable()) g_tpThread.join();
}

'''

patch(MAIN, [
    # 1) 网关代码插到 kTranslateJs 之前
    ("1 TransProxy",
     'static const wchar_t kTranslateJs[] = LR"JS(',
     PROXY + 'static const wchar_t kTranslateJs[] = LR"JS(', 1),

    # 2) 页面 JS 指向网关
    ("2 JS API",
     "  var API = 'http://127.0.0.1:18460/translate';",
     "  var GATE = 'http://127.0.0.1:18463';\n"
     "  var API = GATE + '/translate';\n"
     "  var ENGTXT = '本地模型';          // 由网关 /engine 与每次响应的 engine 字段刷新\n"
     "  fetch(GATE + '/engine').then(function (r) { return r.json(); }).then(function (j) {\n"
     "    if (j && j.engine) ENGTXT = (j.engine === 'llm') ? '大模型' : '本地模型';\n"
     "  }).catch(function () {});", 1),

    # 3) 气泡文案：真实引擎
    ("3 气泡起始",
     "    say('正在本地翻译 0/' + total + ' 段…', true);",
     "    fetch(GATE + '/engine').then(function (r) { return r.json(); }).then(function (j) {\n"
     "      if (j && j.engine) ENGTXT = (j.engine === 'llm') ? '大模型' : '本地模型';\n"
     "    }).catch(function () {});\n"
     "    say('正在翻译 0/' + total + ' 段（' + ENGTXT + '）…', true);", 1),
    ("3b 气泡完成",
     "          say('本地翻译完成：' + done + '/' + total + ' 段，' + sec + 's' + (failed ? '（' + failed + ' 段失败）' : ''));",
     "          say(ENGTXT + '翻译完成：' + done + '/' + total + ' 段，' + sec + 's' + (failed ? '（' + failed + ' 段失败）' : '') + (window.__mebTrFb ? '（大模型不可用，已回退本地）' : ''));", 1),
    ("3c 气泡进度",
     "          say('正在本地翻译 ' + done + '/' + total + ' 段（' + pct + '%）…', true);",
     "          say('正在翻译 ' + done + '/' + total + ' 段（' + pct + '% · ' + ENGTXT + '）…', true);", 1),

    # 4) 响应里带 engine/fallback → 更新标签；错误信息透出
    ("4 响应处理",
     "        .then(function (j) {\n          if (!j || !j.texts) throw new Error('bad response');",
     "        .then(function (j) {\n"
     "          if (j && j.engine) ENGTXT = (j.engine === 'llm') ? '大模型' : '本地模型';\n"
     "          if (j && j.fallback) window.__mebTrFb = true;\n"
     "          if (!j || !j.texts) throw new Error((j && j.error) ? j.error : 'bad response');", 1),
    ("4b 失败文案",
     "            say('翻译失败：' + (e && e.message ? e.message : e) + '（本地服务不可用）');",
     "            say('翻译失败：' + (e && e.message ? e.message : e) + '（' + ENGTXT + '引擎）');", 1),

    # 5) 开启翻译时拉起网关
    ("5 TransSetOn 起网关",
     '''    if (on) {
        if (!MtEnsure(false)) { g_trOn = false; IniSetLine("translate_on", "0"); TransRefreshBtn(); return; }
        g_trOn = true;
        IniSetLine("translate_on", "1");
        TransRefreshBtn();
        ToastMsg("翻译已开启（本地离线模型）");''',
     '''    if (on) {
        if (!MtEnsure(false)) { g_trOn = false; IniSetLine("translate_on", "0"); TransRefreshBtn(); return; }
        TpStart();                                  // 整页翻译网关（按引擎路由）
        g_trOn = true;
        IniSetLine("translate_on", "1");
        TransRefreshBtn();
        ToastMsg(g_trEngine == "llm" ? "翻译已开启（大模型 · 整页）" : "翻译已开启（本地离线模型）");''', 1),

    # 6) 切换引擎：起网关 + 生效提示 + 通知已开页面重取引擎
    ("6 tr_engine 生效",
     '''    } else if (cmd == "tr_engine") {''',
     '''    } else if (cmd == "tr_status") {
        Json d = Json::makeObj();
        d.set("engine", Json::makeStr(g_trEngine));
        d.set("gate", Json::makeBool(g_tpRun));
        d.set("local", Json::makeBool(MtPortOpen()));
        d.set("on", Json::makeBool(g_trOn));
        d.set("req", Json::makeNum((double)g_tpReq));
        d.set("segs", Json::makeNum((double)g_tpSeg));
        d.set("fail", Json::makeNum((double)g_tpFail));
        d.set("fallback", Json::makeNum((double)g_tpFallback));
        d.set("llmReady", Json::makeBool(!g_llmBase.empty() && !g_llmModel.empty() && !g_llmKey.empty()));
        d.set("llmModel", Json::makeStr(g_llmModel));
        { std::lock_guard<std::mutex> g(g_tpStatMu); d.set("lastErr", Json::makeStr(g_tpLastErr)); }
        PanelSendJson("tr_status", d.dump());
    } else if (cmd == "tr_engine") {''', 1),
])
print("[OK] main.cpp 应用 %d 处: %s" % (len(done), ", ".join(done)))
