# -*- coding: utf-8 -*-
"""p254b（C++ 部分二）：面板命令 + PushState + 迁移调用 + 翻译（本地/大模型）"""
import io, sys

MAIN = r"D:\AIbrower\MediaEyeBrowser\main.cpp"
src = io.open(MAIN, encoding="utf-8", newline="").read()
applied = []


def rep(old, new, tag, count=1):
    global src
    n = src.count(old)
    if n != count:
        print("[FAIL] %s 期望 %d 实际 %d" % (tag, count, n))
        print("       %r" % (old[:140],))
        sys.exit(1)
    src = src.replace(old, new, count)
    applied.append(tag)


# ---------- 1 PushState：下发渠道列表 + 翻译引擎 ----------
rep('''    st.set("llmFilterPrompt", Json::makeStr(g_llmFilterPrompt));''',
    '''    st.set("llmFilterPrompt", Json::makeStr(g_llmFilterPrompt));
    st.set("trEngine", Json::makeStr(g_trEngine));
    {
        Json chs = Json::makeArr();
        for (auto& c : AppCore::inst().listLlmChannels()) {
            Json o = Json::makeObj();
            o.set("id", Json::makeNum(c.id));
            o.set("name", Json::makeStr(c.name));
            o.set("base", Json::makeStr(c.base));
            o.set("model", Json::makeStr(c.model));
            o.set("models", Json::makeStr(c.models));
            o.set("keyMasked", Json::makeStr(c.key.empty() ? "" : (c.key.substr(0, 5) + "****" + c.key.substr(c.key.size() > 9 ? c.key.size() - 4 : c.key.size()))));
            o.set("hasKey", Json::makeBool(!c.key.empty()));
            o.set("isDefault", Json::makeBool(c.isDefault));
            chs.push(o);
        }
        st.set("llmChannels", chs);
    }''',
    "1 PushState 渠道与引擎")

# ---------- 2 启动时迁移旧 ini 配置（紧随 LoadLlmCfgFromIni 调用之后）----------
cand = [m for m in __import__("re").finditer(r"LoadLlmCfgFromIni\(\)\s*;", src)]
if not cand:
    print("[FAIL] 2 未找到 LoadLlmCfgFromIni() 调用")
    sys.exit(1)
idx = cand[-1].end()
src = src[:idx] + "\n    MigrateLlmChannelFromIni();   // 旧单渠道 ini → 渠道表（幂等）\n    ApplyDefaultLlmChannel();     // 默认渠道 → g_llm*（所有 AI 功能沿用）\n    g_trEngine = IniGetLine(\"translate_engine\").empty() ? \"local\" : IniGetLine(\"translate_engine\");" + src[idx:]
applied.append("2 启动迁移+默认渠道解析+引擎读取")

# ---------- 3 命令：渠道 CRUD / 获取模型 / 翻译 ----------
NEW_CMDS = '''    } else if (cmd == "llm_ch_list") {
        Json arr = Json::makeArr();
        for (auto& c : AppCore::inst().listLlmChannels()) {
            Json o = Json::makeObj();
            o.set("id", Json::makeNum(c.id));
            o.set("name", Json::makeStr(c.name));
            o.set("base", Json::makeStr(c.base));
            o.set("model", Json::makeStr(c.model));
            o.set("models", Json::makeStr(c.models));
            o.set("hasKey", Json::makeBool(!c.key.empty()));
            o.set("isDefault", Json::makeBool(c.isDefault));
            arr.push(o);
        }
        PushState();
    } else if (cmd == "llm_ch_save") {
        std::string name = P("name"), base = P("base"), key = P("key"), model = P("model"), models = P("models");
        int id = (int)PN("id");
        if (base.empty()) { ToastMsg("请填写接口地址（如 https://api.deepseek.com/v1）"); }
        else {
            if (name.empty()) name = base;
            int nid = AppCore::inst().saveLlmChannel(id, name, base, key, model, models);
            if (nid > 0) { ApplyDefaultLlmChannel(); PushState(); ToastMsg(id > 0 ? "渠道已更新" : "渠道已新增"); }
            else ToastMsg("渠道保存失败");
        }
    } else if (cmd == "llm_ch_del") {
        int id = (int)PN("id");
        if (id > 0 && AppCore::inst().delLlmChannel(id)) {
            ApplyDefaultLlmChannel(); PushState(); ToastMsg("渠道已删除");
        } else ToastMsg("删除失败");
    } else if (cmd == "llm_ch_default") {
        int id = (int)PN("id");
        if (id > 0 && AppCore::inst().setDefaultLlmChannel(id)) {
            ApplyDefaultLlmChannel(); PushState();
            ToastMsg("默认模型已切换：" + g_llmModel);
        } else ToastMsg("切换失败");
    } else if (cmd == "llm_models") {
        // 获取模型列表（GET {base}/models，Key 可来自表单或已保存渠道）
        std::string base = P("base"), key = P("key");
        int id = (int)PN("id");
        if (base.empty() || key.empty()) {
            for (auto& c : AppCore::inst().listLlmChannels())
                if (c.id == id) { if (base.empty()) base = c.base; if (key.empty()) key = c.key; }
        }
        if (base.empty()) { PanelSendJson("llm_models", "{\\"ok\\":false,\\"msg\\":\\"请先填写接口地址\\"}"); }
        else {
            std::string b = base, k = key;
            std::thread([b, k]() {
                std::string url = b;
                if (url.size() && url.back() == '/') url.pop_back();
                std::string resp;
                bool ok = HttpGetJsonAuth(url + "/models", k, 20, resp);
                auto ids = ok ? ExtractModelIds(resp) : std::vector<std::string>();
                Json d = Json::makeObj();
                d.set("ok", Json::makeBool(!ids.empty()));
                if (ids.empty())
                    d.set("msg", Json::makeStr(ok ? "接口返回里没有模型（检查地址是否以 /v1 结尾）"
                                                  : "请求失败：检查地址、Key 与网络"));
                Json arr = Json::makeArr();
                for (auto& s : ids) arr.push(Json::makeStr(s));
                d.set("models", arr);
                PanelSendJson("llm_models", d.dump());
            }).detach();
        }
    } else if (cmd == "llm_ch_test") {
        int id = (int)PN("id");
        for (auto& c : AppCore::inst().listLlmChannels())
            if (c.id == id) { g_llmBase = c.base; g_llmModel = c.model; g_llmKey = c.key; break; }
        if (g_llmBase.empty() || g_llmKey.empty()) ToastMsg("请先保存接口地址与 API Key");
        else LlmAskAsync(LLM_TEST, 0, "你是连接测试助手", "请只回复两个字：正常");
    } else if (cmd == "tr_engine") {
        std::string e = P("engine");
        if (e == "local" || e == "llm") {
            g_trEngine = e;
            IniSetLine("translate_engine", e);
            ToastMsg(e == "local" ? "翻译引擎：本地离线模型" : "翻译引擎：大模型（默认渠道）");
        }
    } else if (cmd == "tr_llm") {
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
                PanelSendJson("tr_llm", d.dump());
            }).detach();
        }
    } else if (cmd == "ai_judge") {'''
rep('    } else if (cmd == "ai_judge") {', NEW_CMDS, "3 新增 8 个面板命令")

io.open(MAIN, "w", encoding="utf-8", newline="").write(src)
print("[OK] main.cpp 应用 %d 处：" % len(applied))
for a in applied:
    print("     -", a)
