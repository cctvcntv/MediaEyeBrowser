# -*- coding: utf-8 -*-
p = 'main.cpp'
s = open(p, encoding='utf-8').read()

code = '''
// ================= 大模型接入（OpenAI 兼容 chat/completions，WinHTTP 同步 POST） =================
static bool HttpPostJson(const std::string& url, const std::string& body, int sec, std::string& resp) {
    std::string u = url;
    bool tls = (u.compare(0, 8, "https://") == 0);
    size_t hp = u.find("://");
    std::string rest = (hp != std::string::npos) ? u.substr(hp + 3) : u;
    size_t sp = rest.find('/');
    std::string host = (sp != std::string::npos) ? rest.substr(0, sp) : rest;
    std::string path = (sp != std::string::npos) ? rest.substr(sp) : "/";
    if (path.empty()) path = "/";
    int port = tls ? 443 : 80;
    std::string hostn = host;
    size_t colon = host.find(':');
    if (colon != std::string::npos) { port = atoi(host.c_str() + colon + 1); hostn = host.substr(0, colon); }
    HINTERNET hs = WinHttpOpen(L"MediaEyeBrowser/1.0", WINHTTP_ACCESS_TYPE_DEFAULT_PROXY,
                               WINHTTP_NO_PROXY_NAME, WINHTTP_NO_PROXY_BYPASS, 0);
    if (!hs) return false;
    HINTERNET hc = WinHttpConnect(hs, u8to16(hostn).c_str(), (INTERNET_PORT)port, 0);
    if (!hc) { WinHttpCloseHandle(hs); return false; }
    HINTERNET hr = WinHttpOpenRequest(hc, L"POST", u8to16(path).c_str(), nullptr,
                                      WINHTTP_NO_REFERER, WINHTTP_DEFAULT_ACCEPT_TYPES,
                                      tls ? WINHTTP_FLAG_SECURE : 0);
    if (!hr) { WinHttpCloseHandle(hc); WinHttpCloseHandle(hs); return false; }
    // 兼容自签/证书不匹配的本地与中转端点
    DWORD fl = SECURITY_FLAG_IGNORE_UNKNOWN_CA | SECURITY_FLAG_IGNORE_CERT_DATE_INVALID |
               SECURITY_FLAG_IGNORE_CERT_CN_INVALID | SECURITY_FLAG_IGNORE_CERT_WRONG_USAGE;
    WinHttpSetOption(hr, WINHTTP_OPTION_SECURITY_FLAGS, &fl, sizeof(fl));
    WinHttpSetTimeouts(hr, sec * 1000, sec * 1000, sec * 1000, sec * 1000);
    std::wstring hdr = L"Content-Type: application/json\\r\\n";
    if (!g_llmKey.empty()) hdr += L"Authorization: Bearer " + u8to16(g_llmKey) + L"\\r\\n";
    bool ok = false;
    if (WinHttpSendRequest(hr, hdr.c_str(), (DWORD)-1L, (LPVOID)body.data(),
                           (DWORD)body.size(), (DWORD)body.size(), 0))
        if (WinHttpReceiveResponse(hr, nullptr)) {
            DWORD avail = 0, total = 0;
            char buf[16384];
            while (WinHttpQueryDataAvailable(hr, &avail) && avail > 0) {
                DWORD rd = 0;
                if (WinHttpReadData(hr, buf, avail < sizeof(buf) ? avail : (DWORD)sizeof(buf), &rd) && rd > 0) {
                    resp.append(buf, rd);
                    total += rd;
                }
                if (total > 8000000) break;
            }
            ok = !resp.empty();
        }
    WinHttpCloseHandle(hr);
    WinHttpCloseHandle(hc);
    WinHttpCloseHandle(hs);
    return ok;
}
// 单次对话：返回 choices[0].message.content
static bool LlmChatOnce(const std::string& sys, const std::string& user, std::string& out) {
    if (g_llmBase.empty() || g_llmModel.empty()) return false;
    std::string url = g_llmBase;
    if (url.find("/chat/completions") == std::string::npos) {
        if (url.back() != '/') url += '/';
        url += "chat/completions";
    }
    Json body = Json::makeObj();
    body.set("model", Json::makeStr(g_llmModel));
    Json msgs = Json::makeArr();
    Json s1 = Json::makeObj();
    s1.set("role", Json::makeStr("system"));
    s1.set("content", Json::makeStr(sys));
    msgs.push(s1);
    Json s2 = Json::makeObj();
    s2.set("role", Json::makeStr("user"));
    s2.set("content", Json::makeStr(user));
    msgs.push(s2);
    Json body = Json::makeObj();
    body.set("model", Json::makeStr(g_llmModel));
    body.set("messages", msgs);
    std::string resp;
    if (!HttpPostJson(url, body.dump(), 120, resp)) return false;
    Json j = Json::parse(resp);
    if (j.type != Json::OBJ) return false;
    const Json* ch = j.get("choices");
    if (!ch || ch->type != Json::ARR || ch->arr.empty()) return false;
    const Json* msg = ch->arr[0].get("message");
    if (!msg) return false;
    const Json* c = msg->get("content");
    if (!c || c->type != Json::STR) return false;
    out = c->str;
    return !out.empty();
}
// 异步大模型请求：后台线程调用，完成回主线程 WM_APP_LLM_DONE(kind, id)
static void LlmAskAsync(int kind, int id, const std::string& sys, const std::string& user) {
    std::thread([kind, id, sys, user]() {
        std::string out;
        bool ok = LlmChatOnce(sys, user, out);
        {
            std::lock_guard<std::mutex> lk(g_llmMu);
            g_llmRes[kind * 100000 + id] = { ok, out };
        }
        PostMessageW(g_hwnd, WM_APP_LLM_DONE, (WPARAM)kind, (LPARAM)id);
    }).detach();
}
// 取回异步结果（主线程，完成后调用一次）
static bool LlmTakeResult(int kind, int id, std::string& out) {
    std::lock_guard<std::mutex> lk(g_llmMu);
    auto it = g_llmRes.find(kind * 100000 + id);
    if (it == g_llmRes.end()) return false;
    bool ok = it->second.first;
    out = it->second.second;
    g_llmRes.erase(it);
    return ok;
}
// ---- LLM 配置持久化（mediaeye.ini llm_* 行）----
static void SaveLlmCfgToIni() {
    IniSetLine("llm_base", g_llmBase);
    IniSetLine("llm_model", g_llmModel);
    IniSetLine("llm_key", g_llmKey);
    IniSetLine("llm_prompt", g_llmPrompt);
    IniSetLine("stream_aifilter", g_aiFilter ? "1" : "0");
}
static void LoadLlmCfgFromIni() {
    std::string b = IniGetLine("llm_base");
    if (!b.empty()) g_llmBase = b;
    std::string m = IniGetLine("llm_model");
    if (!m.empty()) g_llmModel = m;
    g_llmKey = IniGetLine("llm_key");
    g_llmPrompt = IniGetLine("llm_prompt");
    if (g_llmPrompt.empty())
        g_llmPrompt = "你是资深舆情分析师。请基于以下预警信息，从事件敏感性、传播态势、涉及主体、潜在风险四个维度进行专业研判：\\n"
                      "1) 输出总体研判（3-5 句）；2) 指出最值得关注的信息；3) 给出处置建议。";
    g_aiFilter = IniGetLine("stream_aifilter") == "1";
}

// ---------------- 面板命令处理 ----------------'''
o = '\n// ---------------- 面板命令处理 ----------------'
assert s.count(o) == 1
s = s.replace(o, code)

# 启动加载配置（LoadStreamEnabledFromIni 后）
o2 = '        LoadStreamEnabledFromIni();     // 恢复信息流获取开关\n'
n2 = o2 + '        LoadLlmCfgFromIni();             // 恢复大模型配置与 AI 过滤开关\n'
assert s.count(o2) == 1
s = s.replace(o2, n2)

open(p, 'w', encoding='utf-8').write(s)
print('llm core ok')
