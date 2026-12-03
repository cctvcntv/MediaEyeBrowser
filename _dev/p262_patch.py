# -*- coding: utf-8 -*-
"""p262: 翻译功能深度修复（本地状态码 + 大模型错误可见/长文本分段/输出清洗/超时）
1 server.py: ValueError → 400（原为 500）
2 HttpPostJson 增加可选状态码输出（不改老调用点，新增 HttpPostJsonSt）
3 LlmChatOnceEx：返回错误详情（HTTP 状态 + 响应片段）
4 tr_llm：长文本分段（≤3000 字/段）、动态超时、输出清洗（引号/代码块/前缀）、错误分级提示
5 panel: 90s 无回复自动恢复按钮；展示错误详情
"""
import io, sys

MAIN = r"D:\AIbrower\MediaEyeBrowser\main.cpp"
SRV = r"D:\AIbrower\MediaEyeBrowser\tools\MiniMT\server.py"
PNL = r"D:\AIbrower\MediaEyeBrowser\panel\panel.html"
ap = []


def patch(path, edits):
    s = io.open(path, encoding="utf-8", newline="").read()
    for tag, old, new, cnt in edits:
        n = s.count(old)
        if n != cnt:
            print("[FAIL] %s / %s 期望 %d 实际 %d" % (path.split("\\")[-1], tag, cnt, n))
            print("       %r" % (old[:140],))
            sys.exit(1)
        s = s.replace(old, new, cnt)
        ap.append("%s/%s" % (path.split("\\")[-1], tag))
    io.open(path, "w", encoding="utf-8", newline="").write(s)


# ---------------- server.py：400 ----------------
patch(SRV, [
    ("ValueError→400",
     '''        except KeyError as e:
            self._send(409, {"ok": False, "error": str(e)})''',
     '''        except ValueError as e:
            self._send(400, {"ok": False, "error": str(e)})
        except KeyError as e:
            self._send(409, {"ok": False, "error": str(e)})''', 1),
])

# ---------------- main.cpp ----------------
patch(MAIN, [
    # 2) 带状态码的 POST 变体
    ("2 HttpPostJsonSt",
     'static bool LlmChatOnce(const std::string& sys, const std::string& user, std::string& out) {',
     '''// 与 HttpPostJson 相同，但额外返回 HTTP 状态码（0 = 连接/发送失败），便于把错误原因透给用户
static bool HttpPostJsonSt(const std::string& url, const std::string& body, int sec,
                           std::string& resp, int* outStatus) {
    if (outStatus) *outStatus = 0;
    std::string scheme = "https", hostn, path = "/";
    size_t p = url.find("://");
    if (p != std::string::npos) { scheme = url.substr(0, p); p += 3; } else p = 0;
    size_t q = url.find('/', p);
    if (q == std::string::npos) { hostn = url.substr(p); } else { hostn = url.substr(p, q - p); path = url.substr(q); }
    INTERNET_PORT port = (scheme == "http") ? 80 : 443;
    bool tls = (scheme != "http");
    HINTERNET hs = WinHttpOpen(L"MediaEyeBrowser/1.0", WINHTTP_ACCESS_TYPE_DEFAULT_PROXY,
                               WINHTTP_NO_PROXY_NAME, WINHTTP_NO_PROXY_BYPASS, 0);
    if (!hs) return false;
    HINTERNET hc = WinHttpConnect(hs, u8to16(hostn).c_str(), port, 0);
    if (!hc) { WinHttpCloseHandle(hs); return false; }
    HINTERNET hr = WinHttpOpenRequest(hc, L"POST", u8to16(path).c_str(), nullptr,
                                      WINHTTP_NO_REFERER, WINHTTP_DEFAULT_ACCEPT_TYPES,
                                      tls ? WINHTTP_FLAG_SECURE : 0);
    if (!hr) { WinHttpCloseHandle(hc); WinHttpCloseHandle(hs); return false; }
    DWORD fl = SECURITY_FLAG_IGNORE_UNKNOWN_CA | SECURITY_FLAG_IGNORE_CERT_DATE_INVALID |
               SECURITY_FLAG_IGNORE_CERT_CN_INVALID | SECURITY_FLAG_IGNORE_CERT_WRONG_USAGE;
    WinHttpSetOption(hr, WINHTTP_OPTION_SECURITY_FLAGS, &fl, sizeof(fl));
    WinHttpSetTimeouts(hr, sec * 1000, sec * 1000, sec * 1000, sec * 1000);
    std::wstring hdr = L"Content-Type: application/json\\r\\n";
    if (!g_llmKey.empty()) hdr += L"Authorization: Bearer " + u8to16(g_llmKey) + L"\\r\\n";
    bool sent = false;
    if (WinHttpSendRequest(hr, hdr.c_str(), (DWORD)-1L, (LPVOID)body.data(), (DWORD)body.size(), (DWORD)body.size(), 0) &&
        WinHttpReceiveResponse(hr, nullptr)) {
        DWORD code = 0, sz = sizeof(code);
        WinHttpQueryHeaders(hr, WINHTTP_QUERY_STATUS_CODE | WINHTTP_QUERY_FLAG_NUMBER,
                            WINHTTP_HEADER_NAME_BY_INDEX, &code, &sz, WINHTTP_NO_HEADER_INDEX);
        if (outStatus) *outStatus = (int)code;
        DWORD avail = 0, total = 0;
        char buf[16384];
        while (WinHttpQueryDataAvailable(hr, &avail) && avail > 0) {
            DWORD rd = 0;
            if (WinHttpReadData(hr, buf, avail < sizeof(buf) ? avail : (DWORD)sizeof(buf), &rd) && rd > 0) {
                resp.append(buf, rd); total += rd;
            }
            if (total > 4000000) break;
        }
        sent = !resp.empty();
    }
    WinHttpCloseHandle(hr); WinHttpCloseHandle(hc); WinHttpCloseHandle(hs);
    return sent;
}

// 清洗大模型译文：去掉 ``` 代码块围栏、"译文："前缀、首尾成对引号
static std::string LlmCleanOutput(const std::string& in) {
    std::string s = in;
    while (!s.empty() && (s.back() == '\\n' || s.back() == '\\r' || s.back() == ' ')) s.pop_back();
    while (!s.empty() && (s.front() == '\\n' || s.front() == '\\r' || s.front() == ' ')) s.erase(s.begin());
    if (s.rfind("```", 0) == 0) {                       // ```lang\\n ... \\n```
        size_t nl = s.find('\\n');
        if (nl != std::string::npos) s = s.substr(nl + 1);
        size_t f = s.rfind("```");
        if (f != std::string::npos) s = s.substr(0, f);
    }
    auto stripPrefix = [&](const std::string& pfx) {
        if (s.rfind(pfx, 0) == 0) s = s.substr(pfx.size());
    };
    for (const char* pfx : { "\\xe8\\xaf\\x91\\xe6\\x96\\x87\\xef\\xbc\\x9a", "\\xe8\\xaf\\x91\\xe6\\x96\\x87:", "Translation:", "\\xe4\\xb8\\xad\\xe6\\x96\\x87\\xef\\xbc\\x9a" })
        stripPrefix(pfx);                                // 译文： / 译文: / Translation: / 中文：
    while (!s.empty() && (s.front() == ' ' || s.front() == '\\n')) s.erase(s.begin());
    if (s.size() >= 2) {                                 // 首尾成对引号
        char a = s.front(), b = s.back();
        if ((a == '"' && b == '"') || (a == '\\'' && b == '\\'')) s = s.substr(1, s.size() - 2);
    }
    return s;
}

static bool LlmChatOnce(const std::string& sys, const std::string& user, std::string& out) {''', 1),

    # 3) LlmChatOnceEx
    ("3 LlmChatOnceEx",
     '''// 异步大模型请求：后台线程调用，完成回主线程 WM_APP_LLM_DONE(kind, id)''',
     '''// 带错误详情的一次调用：status=HTTP 状态（0=网络/发送失败），err=可读原因
static bool LlmChatOnceEx(const std::string& sys, const std::string& user, std::string& out,
                          std::string& err, int timeoutSec) {
    if (g_llmBase.empty()) { err = "未配置接口地址（模型渠道）"; return false; }
    if (g_llmModel.empty()) { err = "当前渠道未选择默认模型"; return false; }
    if (g_llmKey.empty()) { err = "当前渠道未填写 API Key"; return false; }
    std::string url = g_llmBase;
    if (url.find("/chat/completions") == std::string::npos) {
        if (url.back() != '/') url += '/';
        url += "chat/completions";
    }
    Json msgs = Json::makeArr();
    Json s1 = Json::makeObj(); s1.set("role", Json::makeStr("system")); s1.set("content", Json::makeStr(sys)); msgs.push(s1);
    Json s2 = Json::makeObj(); s2.set("role", Json::makeStr("user"));   s2.set("content", Json::makeStr(user)); msgs.push(s2);
    Json body = Json::makeObj();
    body.set("model", Json::makeStr(g_llmModel));
    body.set("messages", msgs);
    std::string resp;
    int status = 0;
    bool sent = HttpPostJsonSt(url, body.dump(), timeoutSec, resp, &status);
    if (!sent) {
        err = (status == 0) ? "网络不可达或超时（检查接口地址 / 代理 / 防火墙）"
                            : ("HTTP " + std::to_string(status));
        if (!resp.empty() && resp.size() < 300) err += "：" + resp;
        return false;
    }
    Json j = Json::parse(resp);
    if (j.type == Json::OBJ) {
        const Json* e = j.get("error");
        if (e) {                                   // OpenAI 兼容错误体
            const Json* m = (e->type == Json::OBJ) ? e->get("message") : nullptr;
            err = "接口返回错误：" + std::string(m && m->type == Json::STR ? m->str : resp.substr(0, 200));
            return false;
        }
        const Json* ch = j.get("choices");
        if (ch && ch->type == Json::ARR && !ch->arr.empty()) {
            const Json* msg = ch->arr[0].get("message");
            const Json* c = msg ? msg->get("content") : nullptr;
            if (c && c->type == Json::STR) { out = LlmCleanOutput(c->str); return !out.empty(); }
        }
    }
    err = "响应格式异常：" + resp.substr(0, 200);
    return false;
}

// 异步大模型请求：后台线程调用，完成回主线程 WM_APP_LLM_DONE(kind, id)''', 1),
])

# 4) tr_llm 重写
patch(MAIN, [
    ("4 tr_llm 分段+清洗+错误分级",
     '''    } else if (cmd == "tr_llm") {
        std::string text = P("text"), target = P("target");
        if (text.empty()) { PanelSendJson("tr_llm", "{\\"ok\\":false,\\"msg\\":\\"请先输入要翻译的文本\\"}"); }
        else {
            auto t0 = GetTickCount64();
            std::string sys = "你是专业翻译引擎。把用户给出的文本准确、通顺地翻译成" +
                              std::string(target == "en" ? "英文" : "简体中文") +
                              "。要求：只输出译文，不要解释、不要加引号、保留原文换行与专有名词。";
            std::thread([text, sys, t0]() {
                std::string out;
                bool ok = LlmChatOnce(sys, text, out);
                Json d = Json::makeObj();
                d.set("ok", Json::makeBool(ok && !out.empty()));
                if (!ok || out.empty()) d.set("msg", Json::makeStr("大模型调用失败：检查「模型设置」里的渠道与 API Key"));
                d.set("text", Json::makeStr(out));
                Json nums = Json::makeArr();
                d.set("ms", Json::makeNum((double)(GetTickCount64() - t0)));
                PanelSendThreadSafe("tr_llm", d.dump());
            }).detach();
        }''',
     '''    } else if (cmd == "tr_llm") {
        std::string text = P("text"), target = P("target");
        if (text.empty()) { PanelSendJson("tr_llm", "{\\"ok\\":false,\\"engine\\":\\"llm\\",\\"msg\\":\\"请先输入要翻译的文本\\"}"); }
        else {
            auto t0 = GetTickCount64();
            std::string sys = "你是专业翻译引擎。把用户给出的文本准确、通顺地翻译成" +
                              std::string(target == "en" ? "English" : "简体中文") +
                              "。硬性要求：只输出译文，不要任何解释、前后缀、引号或 Markdown 代码块；"
                              "保留原文的段落分隔与专有名词。";
            std::thread([text, sys, t0]() {
                // 长文本分段：每段 ≤3000 字符，按空行/换行切，避免超出上下文或超时
                std::vector<std::string> segs;
                {
                    std::string cur;
                    size_t i = 0;
                    while (i < text.size()) {
                        size_t nl = text.find('\\n', i);
                        std::string line = text.substr(i, (nl == std::string::npos ? text.size() : nl) - i);
                        if (!cur.empty() && cur.size() + line.size() + 1 > 3000) { segs.push_back(cur); cur.clear(); }
                        if (line.size() > 3000) {                 // 单行超长：硬切
                            if (!cur.empty()) { segs.push_back(cur); cur.clear(); }
                            for (size_t k = 0; k < line.size(); k += 3000) segs.push_back(line.substr(k, 3000));
                        } else {
                            cur += (cur.empty() ? "" : "\\n") + line;
                        }
                        i = (nl == std::string::npos) ? text.size() : nl + 1;
                    }
                    if (!cur.empty()) segs.push_back(cur);
                }
                std::string outAll, errMsg;
                bool allOk = true;
                for (auto& seg : segs) {
                    if (seg.empty()) continue;
                    std::string part, err;
                    int tmo = 30 + (int)(seg.size() / 40);         // 动态超时：3k 字 ≈ 105s 上限
                    if (tmo > 180) tmo = 180;
                    bool ok = LlmChatOnceEx(sys, seg, part, err, tmo);
                    if (!ok) { allOk = false; errMsg = err; break; }
                    if (!outAll.empty()) outAll += "\\n";
                    outAll += part;
                }
                Json d = Json::makeObj();
                d.set("engine", Json::makeStr("llm"));
                d.set("ok", Json::makeBool(allOk && !outAll.empty()));
                if (!allOk || outAll.empty())
                    d.set("msg", Json::makeStr(errMsg.empty() ? "大模型返回空译文" : errMsg));
                else
                    d.set("text", Json::makeStr(LlmCleanOutput(outAll)));
                d.set("segs", Json::makeNum((double)segs.size()));
                d.set("ms", Json::makeNum((double)(GetTickCount64() - t0)));
                PanelSendThreadSafe("tr_llm", d.dump());
            }).detach();
        }''', 1),
])

# 5) 面板：超时恢复 + 错误详情 + 分段信息
patch(PNL, [
    ("5a 错误详情与分段",
     '''    if (x.ok && x.text) { dst.value = x.text;
      $('#trMeta').textContent = (x.engine === 'local' ? '· 本地模型' : '· 大模型') +
        ' · ' + (x.ms || 0) + ' ms' + (x.from ? ' · 源语言 ' + x.from : ''); }
    else { dst.value = ''; showToast(x.msg || '大模型翻译失败'); }''',
     '''    clearTimeout(window.__trTimer);
    if (x.ok && x.text) { dst.value = x.text;
      $('#trMeta').textContent = (x.engine === 'local' ? '· 本地模型' : '· 大模型') +
        ' · ' + (x.ms || 0) + ' ms' + (x.from ? ' · 源语言 ' + x.from : '') +
        (x.segs > 1 ? ' · ' + x.segs + ' 段' : ''); }
    else { dst.value = ''; showToast((x.engine === 'llm' ? '大模型翻译失败：' : '本地翻译失败：') + (x.msg || '未知错误')); }''', 1),
    ("5b 超时恢复",
     '''  // 两种引擎都经 C++ 代理（面板 https 源直连本地 http 会触发 PNA/CORS 限制）
  call(eng === 'llm' ? 'tr_llm' : 'tr_local', { text: src, target });
  btn.__t0 = t0;
}''',
     '''  // 两种引擎都经 C++ 代理（面板 https 源直连本地 http 会触发 PNA/CORS 限制）
  call(eng === 'llm' ? 'tr_llm' : 'tr_local', { text: src, target });
  btn.__t0 = t0;
  // 兜底：120s 无回复则恢复按钮（避免网络卡死时按钮永久禁用）
  clearTimeout(window.__trTimer);
  window.__trTimer = setTimeout(function () {
    if (btn.disabled) { btn.disabled = false; btn.textContent = '翻译'; showToast('翻译超时（120s 无响应），请检查模型渠道或本地服务'); }
  }, 120000);
}''', 1),
])
print("[OK] 应用 %d 处：" % len(ap))
for a in ap:
    print("     -", a)
