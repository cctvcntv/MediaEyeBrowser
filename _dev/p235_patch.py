# -*- coding: utf-8 -*-
"""p235: 系统设置「敏感词管理」→「自动检索关键词管理」；文本框改为 1 行高度（横向滚动）"""
import io, sys
ROOT = r'D:\AIbrower\MediaEyeBrowser'
def load(p): return io.open(ROOT + '\\' + p, encoding='utf-8', newline='').read()
def save(p, s): io.open(ROOT + '\\' + p, 'w', encoding='utf-8', newline='').write(s)
fails = []
def rep(s, a, b, tag, cnt=1):
    if s.count(a) != cnt:
        fails.append('%s (count=%d)' % (tag, s.count(a))); return s
    print('[ok]', tag); return s.replace(a, b, cnt)

p = load('panel/panel.html')
p = rep(p, '''      <h3><span class="dot" style="background:linear-gradient(135deg,#f43f5e,#fb7185)"></span>敏感词管理
        <span class="dim" style="font-size:12px">— 点击工具栏鼠标图标时，自动把其中一个词放进剪贴板（轮换使用），便于 Ctrl+V 填入网页输入框</span></h3>
      <textarea id="sensWords" spellcheck="false" placeholder="多个词用分号分隔，例如：军队;解放军;退役军人;军演;航母"
        style="margin-top:6px;width:100%;height:132px;font-family:ui-monospace,Consolas,monospace;font-size:13px"></textarea>''',
'''      <h3><span class="dot" style="background:linear-gradient(135deg,#f43f5e,#fb7185)"></span>自动检索关键词管理
        <span class="dim" style="font-size:12px">— 点击工具栏鼠标图标时，自动把其中一个关键词放进剪贴板（轮换使用），便于 Ctrl+V 填入网页输入框</span></h3>
      <textarea id="sensWords" rows="1" spellcheck="false" wrap="off"
        placeholder="多个关键词用分号分隔，例如：军队;解放军;退役军人;军演;航母"
        style="margin-top:6px;width:100%;height:34px;min-height:34px;line-height:20px;padding:6px 10px;resize:none;overflow-x:auto;overflow-y:hidden;white-space:pre;font-family:ui-monospace,Consolas,monospace;font-size:13px"></textarea>''',
        'panel 标题改「自动检索关键词管理」+ 文本框 1 行高')

p = rep(p, '''        💡 <b>分隔符</b>：分号 <code>;</code>（全角 <code>；</code> 自动识别）；换行、竖线 <code>|</code> 也兼容。<br>
        💡 这里维护的是<b>复制到剪贴板的搜索词</b>；需要「与/或/非组合匹配 → 命中预警」请到''',
'''        💡 <b>分隔符</b>：分号 <code>;</code>（全角 <code>；</code> 自动识别）；换行、竖线 <code>|</code> 也兼容。<br>
        💡 这里维护的是<b>自动检索用的关键词</b>（复制到剪贴板后粘贴到平台搜索框）；需要「与/或/非组合匹配 → 命中预警」请到''',
        'panel 说明文案与标题一致')

p = rep(p, '''        <button type="button" class="sm" id="btnSensSave">保存敏感词</button>''',
        '''        <button type="button" class="sm" id="btnSensSave">保存关键词</button>''',
        'panel 保存按钮文案')
save('panel/panel.html', p)

m = load('main.cpp')
m = rep(m, '''        st.set("msg", Json::makeStr("敏感词已保存（" + std::to_string(g_sensWords.size()) + " 个）"));''',
        '''        st.set("msg", Json::makeStr("关键词已保存（" + std::to_string(g_sensWords.size()) + " 个）"));''',
        'main.cpp 保存提示文案')
m = rep(m, '''        st.set("msg", Json::makeStr(added > 0 ? ("已补全涉军搜索词 " + std::to_string(added) + " 个")
                                             : std::string("预置涉军搜索词已齐全")));''',
        '''        st.set("msg", Json::makeStr(added > 0 ? ("已补全涉军关键词 " + std::to_string(added) + " 个")
                                             : std::string("预置涉军关键词已齐全")));''',
        'main.cpp 预置提示文案')
m = rep(m, '''        ToastMsg(added > 0 ? ("已补全涉军搜索词 " + std::to_string(added) + " 个") : "预置涉军搜索词已齐全");''',
        '''        ToastMsg(added > 0 ? ("已补全涉军关键词 " + std::to_string(added) + " 个") : "预置涉军关键词已齐全");''',
        'main.cpp 预置 Toast 文案')
m = m.replace('panel.html?v=20261127g', 'panel.html?v=20261127h')
save('main.cpp', m)
print('[ok] main.cpp 缓存键 → 20261127h')
for doc in ('README.md', 'docs/06-研发交接-20261106.md'):
    s = load(doc)
    if 'v=20261127g' in s:
        save(doc, s.replace('v=20261127g', 'v=20261127h')); print('[ok]', doc)

print('\n=== 失败项 ===' if fails else '\n=== 全部补丁已应用 ===')
for f in fails: print('  FAIL', f)
sys.exit(1 if fails else 0)
