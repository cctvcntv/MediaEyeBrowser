# -*- coding: utf-8 -*-
"""p234: 系统设置·敏感词管理 —— 分号分隔输入 + 预置涉军关键词
说明：这里维护的是「点🖱按钮时复制进剪贴板」的搜索词清单（ini sens_words），
      与「监控设置·敏感词库」（keywords 表，与或非组合预警规则）是两套不同用途。
      用户反馈的「没看到预置敏感词」指的正是这一处。"""
import io, sys
ROOT = r'D:\AIbrower\MediaEyeBrowser'
def load(p): return io.open(ROOT + '\\' + p, encoding='utf-8', newline='').read()
def save(p, s): io.open(ROOT + '\\' + p, 'w', encoding='utf-8', newline='').write(s)
fails = []
def rep(s, a, b, tag, cnt=1):
    if s.count(a) != cnt:
        fails.append('%s (count=%d)' % (tag, s.count(a))); return s
    print('[ok]', tag); return s.replace(a, b, cnt)

m = load('main.cpp')

# ---------- 1) 预置涉军搜索词 + 分号解析 ----------
PRESET = r'''// 预置「涉军搜索词」：点击工具栏 🖱 时轮流放进剪贴板，便于 Ctrl+V 填网页搜索框
// 注意：这里只放「纯词」（不含 ; | ! 运算符），组合规则请到 监控设置·敏感词库 维护
static const char* kSensPresets[] = {
    "军队","解放军","退役军人","军演","军事演习","国防","军费","征兵","军属","武警",
    "火箭军","航母","核潜艇","歼-20","运-20","东风-41","导弹","军工厂","军事基地","台海",
    "南海","边境冲突","军售","美军","北约","瓦格纳","军事情报","泄密","间谍","军人维权",
    "军转干部","优抚","军民融合","军工企业","特战","空降兵","海军陆战队","战区","集团军",
    "实弹射击","战备巡航","绕台","军机坠毁","演习事故","军车事故","部队腐败","军官落马",
};
static const int kSensPresetN = (int)(sizeof(kSensPresets) / sizeof(kSensPresets[0]));

// 统一分隔符解析：; ； | \n 都视为分隔（用户要求分号分隔，旧数据仍兼容）
static void SplitSensWords(const std::string& raw, std::vector<std::string>& out) {
    out.clear();
    std::string cur;
    for (size_t i = 0; i < raw.size();) {
        unsigned char c = (unsigned char)raw[i];
        bool sep = (c == '|' || c == '\n' || c == '\r' || c == ';');
        int skip = 1;
        if (!sep && c == 0xEF && i + 2 < raw.size()) {          // 全角；＝ E2 80 90 附近，实际 EF BC 9B
            if ((unsigned char)raw[i + 1] == 0xBC && (unsigned char)raw[i + 2] == 0x9B) { sep = true; skip = 3; }
            else if ((unsigned char)raw[i + 1] == 0xBD && (unsigned char)raw[i + 2] == 0x9C) { sep = true; skip = 3; }  // ｜
        }
        if (sep) {
            while (!cur.empty() && (cur.back() == ' ' || cur.back() == '\t')) cur.pop_back();
            size_t b = cur.find_first_not_of(" \t");
            if (b == std::string::npos) cur.clear(); else cur = cur.substr(b);
            if (!cur.empty()) out.push_back(cur);
            cur.clear();
            i += skip;
        } else { cur += raw[i]; i++; }
    }
    while (!cur.empty() && (cur.back() == ' ' || cur.back() == '\t')) cur.pop_back();
    if (!cur.empty()) out.push_back(cur);
}

'''
m = rep(m, '''// ---- 敏感词剪贴板：点击图标时先放一个敏感词，便于 Ctrl+V 填入网页输入框 ----''',
        PRESET + '''// ---- 敏感词剪贴板：点击图标时先放一个敏感词，便于 Ctrl+V 填入网页输入框 ----''',
        'main.cpp 预置涉军搜索词 + 分号解析器')

# 首启写入预置（替换原「示例敏感词1|2|3」占位）
m = rep(m, '''    g_sensWords.clear();
    std::string raw = IniGetLine("sens_words");
    if (raw.empty()) {                       // 首次运行：写入占位词，便于验证剪贴板链路
        raw = "示例敏感词1|示例敏感词2|示例敏感词3";
        IniSetLine("sens_words", raw);
    }
    std::string cur;
    for (char ch : raw) {
        if (ch == '|') { if (!cur.empty()) g_sensWords.push_back(cur); cur.clear(); }
        else cur += ch;
    }
    if (!cur.empty()) g_sensWords.push_back(cur);
    g_sensIdx = atoi(IniGetLine("sens_idx").c_str());''',
'''    g_sensWords.clear();
    std::string raw = IniGetLine("sens_words");
    if (raw.empty()) {                       // 首次运行：预置涉军搜索词（不再写「示例敏感词」占位）
        for (int i = 0; i < kSensPresetN; i++) raw += (raw.empty() ? "" : "|") + std::string(kSensPresets[i]);
        IniSetLine("sens_words", raw);
        IniSetLine("sens_preset_v1", "1");
    }
    SplitSensWords(raw, g_sensWords);        // 兼容 ; ； | 换行 四种分隔
    g_sensIdx = atoi(IniGetLine("sens_idx").c_str());''',
        'main.cpp 首启预置涉军搜索词')

# ---------- 2) 保存命令改为分号分隔 ----------
m = rep(m, '''        std::string txt = P("text");
        std::string packed;
        size_t p2 = 0;
        while (p2 <= txt.size()) {
            size_t q2 = txt.find('\\n', p2);
            if (q2 == std::string::npos) q2 = txt.size();
            std::string line = txt.substr(p2, q2 - p2);
            while (!line.empty() && (line.back() == '\\r' || line.back() == ' ')) line.pop_back();
            while (!line.empty() && line.front() == ' ') line.erase(line.begin());
            if (!line.empty()) packed += (packed.empty() ? "" : "|") + line;
            p2 = q2 + 1;
        }
        IniSetLine("sens_words", packed);''',
'''        // 输入支持分号分隔（; ；）——换行与旧竖线格式仍兼容；内部统一存 竖线 分隔
        std::string txt = P("text");
        std::vector<std::string> words;
        SplitSensWords(txt, words);
        std::string packed;
        for (auto& w : words) packed += (packed.empty() ? "" : "|") + w;
        IniSetLine("sens_words", packed);''',
        'main.cpp 保存命令改分号分隔')

# ---------- 3) 新增 sens_seed 命令（预置词补全，幂等） ----------
m = rep(m, '''    } else if (cmd == "alert_del") {''',
'''    } else if (cmd == "sens_seed") {
        // 一键补全预置涉军搜索词（幂等：已存在的跳过，不覆盖用户自建词）
        g_sensWords = std::vector<std::string>();
        { std::vector<std::string> cur; SplitSensWords(IniGetLine("sens_words"), cur); g_sensWords = cur; }
        int added = 0;
        for (int i = 0; i < kSensPresetN; i++) {
            std::string w = kSensPresets[i];
            bool exists = false;
            for (auto& x : g_sensWords) if (x == w) { exists = true; break; }
            if (!exists) { g_sensWords.push_back(w); added++; }
        }
        std::string packed;
        for (auto& w : g_sensWords) packed += (packed.empty() ? "" : "|") + w;
        IniSetLine("sens_words", packed);
        IniSetLine("sens_preset_v1", "1");
        Json st = Json::makeObj();
        st.set("msg", Json::makeStr(added > 0 ? ("已补全涉军搜索词 " + std::to_string(added) + " 个")
                                             : std::string("预置涉军搜索词已齐全")));
        st.set("sensWords", Json::makeStr(JoinSensWords()));
        SendPanel("settings", st);
        ToastMsg(added > 0 ? ("已补全涉军搜索词 " + std::to_string(added) + " 个") : "预置涉军搜索词已齐全");
    } else if (cmd == "alert_del") {''',
        'main.cpp sens_seed 命令')

# 需要 JoinSensWords 小工具（把 g_sensWords 拼成换行文本给面板）
m = rep(m, '''// ---- 敏感词剪贴板：点击图标时先放一个敏感词，便于 Ctrl+V 填入网页输入框 ----''',
'''static std::string JoinSensWords();   // 定义见 RbLoadSensWords 之后
// ---- 敏感词剪贴板：点击图标时先放一个敏感词，便于 Ctrl+V 填入网页输入框 ----''',
        'main.cpp JoinSensWords 前置声明')

m = rep(m, '''static bool RbCopySensWord() {''',
'''// 面板展示用：每行一个（只读展示；保存时按分号/换行都能解析）
static std::string JoinSensWords() {
    std::string s;
    for (auto& w : g_sensWords) s += (s.empty() ? "" : "\\n") + w;
    return s;
}
static bool RbCopySensWord() {''',
        'main.cpp JoinSensWords 实现')

save('main.cpp', m)

# ---------- 4) 面板：提示改分号 + 预置按钮 + 用途说明 ----------
p = load('panel/panel.html')
p = rep(p, '''      <h3><span class="dot" style="background:linear-gradient(135deg,#f43f5e,#fb7185)"></span>敏感词管理
        <span class="dim" style="font-size:12px">— 点击工具栏鼠标图标时，自动把其中一个词放进剪贴板（轮换使用），便于 Ctrl+V 填入网页输入框</span></h3>
      <textarea id="sensWords" spellcheck="false" placeholder="每行一个敏感词，例如：&#10;关键词一&#10;关键词二"
        style="margin-top:6px;width:100%;height:132px;font-family:ui-monospace,Consolas,monospace;font-size:13px"></textarea>''',
'''      <h3><span class="dot" style="background:linear-gradient(135deg,#f43f5e,#fb7185)"></span>敏感词管理
        <span class="dim" style="font-size:12px">— 点击工具栏鼠标图标时，自动把其中一个词放进剪贴板（轮换使用），便于 Ctrl+V 填入网页输入框</span></h3>
      <textarea id="sensWords" spellcheck="false" placeholder="多个词用分号分隔，例如：军队;解放军;退役军人;军演;航母"
        style="margin-top:6px;width:100%;height:132px;font-family:ui-monospace,Consolas,monospace;font-size:13px"></textarea>
      <div class="dim" style="font-size:12px;margin-top:6px;line-height:1.7">
        💡 <b>分隔符</b>：分号 <code>;</code>（全角 <code>；</code> 自动识别）；换行、竖线 <code>|</code> 也兼容。<br>
        💡 这里维护的是<b>复制到剪贴板的搜索词</b>；需要「与/或/非组合匹配 → 命中预警」请到
        <a href="javascript:void 0" onclick="switchPage('monitor');call('panel_nav',{page:'monitor'})" style="color:var(--acc)">监控设置 · 敏感词库</a>。
      </div>''',
        'panel 敏感词管理提示改分号 + 用途说明')
p = rep(p, '''        <button type="button" class="sm" id="btnSensSave">保存敏感词</button>''',
        '''        <button type="button" class="sm" id="btnSensSave">保存敏感词</button>
        <button type="button" class="sm ghost" id="btnSensSeed" title="补全预置涉军搜索词（幂等，不覆盖已有词）">★ 预置涉军关键词</button>''',
        'panel 预置涉军关键词按钮')
p = rep(p, '''    if (t.id === 'btnSensSave') {''',
'''    if (t.id === 'btnSensSeed') {
      call('sens_seed');
      return;
    }
    if (t.id === 'btnSensSave') {''',
        'panel 预置按钮事件')
save('panel/panel.html', p)

# ---------- 5) 缓存键 bump ----------
m2 = load('main.cpp')
m2 = m2.replace('panel.html?v=20261127f', 'panel.html?v=20261127g')
save('main.cpp', m2)
print('[ok] main.cpp 缓存键 → 20261127g')
for doc in ('README.md', 'docs/06-研发交接-20261106.md'):
    s = load(doc)
    if 'v=20261127f' in s:
        save(doc, s.replace('v=20261127f', 'v=20261127g')); print('[ok]', doc)

print('\n=== 失败项 ===' if fails else '\n=== 全部补丁已应用 ===')
for f in fails: print('  FAIL', f)
sys.exit(1 if fails else 0)
