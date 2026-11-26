# -*- coding: utf-8 -*-
p = 'main.cpp'
s = open(p, encoding='utf-8').read()
o = '''    st.set("bookmarks", bms);
    st.set("defaultTab", Json::makeStr(g_defaultTabUrl));  // 默认新标签页 URL（空=空白页）'''
n = '''    st.set("bookmarks", bms);
    st.set("defaultTab", Json::makeStr(g_defaultTabUrl));  // 默认新标签页 URL（空=空白页）
    st.set("llmBase", Json::makeStr(g_llmBase));
    st.set("llmModel", Json::makeStr(g_llmModel));
    st.set("llmKey", Json::makeStr(g_llmKey));
    st.set("llmPrompt", Json::makeStr(g_llmPrompt));
    st.set("aiFilter", Json::makeBool(g_aiFilter));'''
assert s.count(o) == 1
s = s.replace(o, n)
open(p, 'w', encoding='utf-8').write(s)
print('buildstate llm ok')
