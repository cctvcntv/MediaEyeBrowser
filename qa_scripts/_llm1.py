# -*- coding: utf-8 -*-
p = 'main.cpp'
s = open(p, encoding='utf-8').read()

# ---- 1) includes ----
o0 = '#include <shellapi.h>\n#include <oleidl.h>   // IDropTarget（网页链接拖入预警列表）\n#pragma comment(lib, "ole32.lib")'
n0 = '#include <shellapi.h>\n#include <oleidl.h>   // IDropTarget（网页链接拖入预警列表）\n#include <winhttp.h>  // LLM OpenAI 兼容 API\n#pragma comment(lib, "ole32.lib")\n#pragma comment(lib, "winhttp.lib")'
assert s.count(o0) == 1
s = s.replace(o0, n0)

# ---- 2) 常量区：LLM 完成消息 ----
o1 = '#define WM_APP_ICON_READY (WM_APP + 17)'
n1 = '#define WM_APP_LLM_DONE (WM_APP + 33)      // 大模型异步请求完成（wParam=kind, lParam=id）\n' + o1
assert s.count(o1) == 1
s = s.replace(o1, n1)

# ---- 3) 顶部全局：LLM 配置 + AI 过滤开关 + 请求种类 ----
o2 = 'static std::string g_defaultTabUrl;     // default new-tab url (empty=blank)'
n2 = (o2 + '\n'
      '// ---- 大模型（OpenAI 兼容 API）配置（mediaeye.ini llm_* 行）----\n'
      'static std::string g_llmBase = "https://api.deepseek.com/v1";\n'
      'static std::string g_llmModel = "deepseek-chat";\n'
      'static std::string g_llmKey;\n'
      'static std::string g_llmPrompt;   // 智能分析研判提示词（设置页可自定义）\n'
      'static bool g_aiFilter = false;   // 信息流 AI 过滤（勾选后采集经 LLM 去广告等无效信息）\n'
      'enum { LLM_FILTER = 1, LLM_JUDGE = 2, LLM_ANALYZE = 3, LLM_TEST = 4 };\n'
      '// AI 过滤待审候选（一次提取一批，交 LLM 判定哪些有效）\n'
      'struct AiCand { int seq = 0; std::vector<std::string> pl, ti, au, ur; std::vector<bool> hit; };\n'
      'static AiCand g_aiCand;\n'
      '// 完成回调结果：key = kind*100000+id → (ok, text)\n'
      'static std::map<int, std::pair<bool, std::string>> g_llmRes;\n'
      'static std::mutex g_llmMu;\n')
assert s.count(o2) == 1
s = s.replace(o2, n2)

# ---- 4) OnExtractResult 前置声明（LLM 主体在后部定义）----
o3 = 'static void OnExtractResult(const std::string& jsonResult) {'
n3 = ('static void LlmAskAsync(int kind, int id, const std::string& sys, const std::string& user);\n'
      'static void AiFlushFiltered(int seq, bool ok, const std::string& text);\n'
      + o3)
assert s.count(o3) == 1
s = s.replace(o3, n3)

open(p, 'w', encoding='utf-8').write(s)
print('llm prep ok')
