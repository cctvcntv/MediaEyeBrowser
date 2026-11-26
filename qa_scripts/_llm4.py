# -*- coding: utf-8 -*-
p = 'main.cpp'
s = open(p, encoding='utf-8').read()

# ---- 1) WndProc：WM_APP_LLM_DONE 派发（WM_APP_ICON_READY case 后）----
o1 = '''    case WM_APP_ICON_READY: {
        // favicon 下载完成：只加载该图标并局部重绘对应按钮（不重建整栏）
        g_iconFetching.erase((int)wp);
        RefreshBookmarkIcon((int)wp);
        return 0;
    }'''
n1 = o1 + '''
    case WM_APP_LLM_DONE: {
        // 大模型异步请求完成
        int kind = (int)wp, rid = (int)lp;
        std::string out;
        bool ok = LlmTakeResult(kind, rid, out);
        if (kind == LLM_FILTER) AiFlushFiltered(rid, ok, out);
        else if (kind == LLM_JUDGE) JudgeAlertDone(rid, ok, out);
        else if (kind == LLM_ANALYZE) AnalyzeDone(rid, ok, out);
        else if (kind == LLM_TEST) {
            if (ok) ToastMsg("大模型连接正常：" + out.substr(0, 90));
            else ToastMsg("大模型连接失败：" + out.substr(0, 140));
        }
        return 0;
    }'''
assert s.count(o1) == 1
s = s.replace(o1, n1)

# ---- 2) 预警 JSON 序列化加 severity（BuildState alerts 循环）----
o2 = '''        o.set("time", Json::makeStr(a.time));
        o.set("url", Json::makeStr(a.url));
        alsOut.push(o);'''
n2 = '''        o.set("time", Json::makeStr(a.time));
        o.set("url", Json::makeStr(a.url));
        o.set("severity", Json::makeNum(a.severity));
        alsOut.push(o);'''
assert s.count(o2) == 1
s = s.replace(o2, n2)

# ---- 3) HandlePanelMessage：新命令（theme_set 分支后追加）----
o3 = '''    } else if (cmd == "set_default_tab") {
        // 系统设置：保存默认新标签页网站（空 = 恢复空白页）
        SaveDefaultTabToIni(P("url"));
    }'''
n3 = o3 + '''
    } else if (cmd == "llm_set") {
        // 系统设置·大模型：保存配置与 AI 过滤状态
        std::string b = P("base"), m = P("model"), k = P("key"), pr = P("prompt"), af = P("aifilter");
        if (!b.empty()) g_llmBase = b;
        if (!m.empty()) g_llmModel = m;
        if (!k.empty()) g_llmKey = k;
        g_llmPrompt = pr;
        g_aiFilter = (af == "1");
        SaveLlmCfgToIni();
        ToastMsg("大模型配置已保存");
    } else if (cmd == "llm_test") {
        // 连通性测试
        if (g_llmBase.empty() || g_llmKey.empty()) { ToastMsg("请先填写大模型地址与 API Key"); }
        else LlmAskAsync(LLM_TEST, 0, "你是连接测试助手", "请只回复两个字：正常");
    } else if (cmd == "ai_judge") {
        // 单条预警 AI 研判（修正情感/等级/备注）
        int aid = (int)PN("id");
        if (aid <= 0) break;
        auto& Cc = AppCore::inst();
        bool found = false;
        for (auto& al : Cc.listAlerts())
            if (al.id == aid) {
                found = true;
                std::string sys = "你是舆情研判专家。请对下一条预警信息做专业研判，只输出 JSON（不要其它文字）："
                                  "{\\"sentiment\\":\\"负面/中性/正面\\",\\"severity\\":1-5的整数,"
                                  "\\"note\\":\\"研判要点与处置建议(80字内)\\"}。severity 1最低5最高。";
                std::string user = "平台:" + al.platform + "\\n标题:" + al.title +
                                   (al.url.empty() ? "" : "\\n链接:" + al.url) +
                                   (al.note.empty() ? "" : "\\n备注:" + al.note);
                LlmAskAsync(LLM_JUDGE, aid, sys, user);
                break;
            }
        if (!found) ToastMsg("预警不存在（可能已被删除）");
    } else if (cmd == "ai_analyze") {
        // 智能分析：全部预警交给 LLM 做专业研判总览
        if (g_llmBase.empty() || g_llmKey.empty()) { ToastMsg("请先在系统设置配置大模型"); break; }
        auto& Cc = AppCore::inst();
        auto als = Cc.listAlerts();
        if (als.empty()) { ToastMsg("暂无预警信息可分析"); break; }
        std::string user = "请对以下 " + std::to_string(als.size()) + " 条预警信息进行专业研判：\\n";
        int cnt = 0;
        for (auto& al : als) {
            if (cnt >= 60) { user += "...(其余略)\\n"; break; }
            cnt++;
            user += "- [" + std::to_string(al.severity) + "级] " + al.title +
                    " (平台:" + (al.platform.empty() ? "未知" : al.platform) +
                    ", 情感:" + (al.sentiment.empty() ? "未标" : al.sentiment) + ")";
            if (!al.url.empty()) user += " " + al.url;
            user += "\\n";
        }
        std::string sys = g_llmPrompt.empty()
            ? "你是资深舆情分析师。请基于预警信息，从事件敏感性、传播态势、涉及主体、潜在风险等维度给出总览研判与处置建议。"
            : g_llmPrompt;
        LlmAskAsync(LLM_ANALYZE, 0, sys, user);
        ToastMsg("AI 智能分析中…（数据量较大时需等待）");
    }'''
assert s.count(o3) == 1
s = s.replace(o3, n3)

open(p, 'w', encoding='utf-8').write(s)
print('handlers ok')
