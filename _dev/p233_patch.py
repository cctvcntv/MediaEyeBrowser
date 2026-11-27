# -*- coding: utf-8 -*-
"""p233: 敏感词规则升级（分号分隔 + 与/或/非组合匹配）+ 预置涉军敏感词库"""
import io, sys

ROOT = r'D:\AIbrower\MediaEyeBrowser'
def load(p):
    return io.open(ROOT + '\\' + p, encoding='utf-8', newline='').read()
def save(p, s):
    io.open(ROOT + '\\' + p, 'w', encoding='utf-8', newline='').write(s)

fails = []
def rep(s, a, b, tag, cnt=1):
    if s.count(a) != cnt:
        fails.append('%s (count=%d)' % (tag, s.count(a)))
        return s
    print('[ok]', tag)
    return s.replace(a, b, cnt)

# =====================================================================
# 1) core.h —— 规则表达式接口 + 预置词库接口
# =====================================================================
h = load('core.h')
h = rep(h, '''struct HistoryItem {''', '''// 敏感词/过滤词「规则表达式」：';' = 与（全部满足），'|' = 或（任一满足，优先级低于与），前缀 '!' = 非（不得出现）
// 全角 ；｜！，、 自动归一为半角；组件内允许混用，例："军演;!招聘"、"演习|演练;伤亡"
std::string KwRuleNormalize(const std::string& raw);
bool KwRuleMatch(const std::string& rule, const std::string& text);

struct HistoryItem {''', 'core.h 规则表达式声明')

h = rep(h, '''    std::vector<Kw> listKeywords();''',
        '''    std::vector<Kw> listKeywords();
    int seedMilitaryKeywords();   // 预置涉军敏感词库（幂等：已存在的跳过），返回新增条数''',
        'core.h seedMilitaryKeywords 声明')
save('core.h', h)

# =====================================================================
# 2) core.cpp —— 归一化 / 求值 / 预置词库 / kwHit 改表达式
# =====================================================================
c = load('core.cpp')

c = rep(c, '''bool AppCore::kwHit(const std::string& text, const std::string& type) {''',
'''// ---------------- 规则表达式（敏感词/过滤词通用） ----------------
static void KwTrim(std::string& s) {
    size_t a = s.find_first_not_of(" \\t\\r\\n");
    if (a == std::string::npos) { s.clear(); return; }
    size_t b = s.find_last_not_of(" \\t\\r\\n");
    s = s.substr(a, b - a + 1);
}
static void KwReplaceAll(std::string& s, const char* from, const char* to) {
    const size_t fl = strlen(from);
    size_t p = 0;
    while ((p = s.find(from, p)) != std::string::npos) { s.replace(p, fl, to); p += strlen(to); }
}
std::string KwRuleNormalize(const std::string& raw) {
    std::string s = raw;
    KwReplaceAll(s, "\\xEF\\xBC\\x9B", ";");   // ；
    KwReplaceAll(s, "\\xEF\\xBD\\x9C", "|");   // ｜
    KwReplaceAll(s, "\\xEF\\xBC\\x81", "!");   // ！
    KwReplaceAll(s, "\\xEF\\xBC\\x8C", "|");   // ，（中文逗号也当"或"）
    KwReplaceAll(s, "\\xE3\\x80\\x81", "|");   // 、
    return s;
}
// 规则求值：| 分或组，; 分与项，! 前缀取反。任一组（全部正项命中且负项未命中）即命中
bool KwRuleMatch(const std::string& rule, const std::string& text) {
    if (rule.empty() || text.empty()) return false;
    std::string r = KwRuleNormalize(rule);
    size_t gs = 0;
    while (gs <= r.size()) {
        size_t ge = r.find('|', gs);
        std::string group = r.substr(gs, ge == std::string::npos ? std::string::npos : ge - gs);
        bool all = true;
        int terms = 0;
        size_t ts = 0;
        while (ts <= group.size()) {
            size_t te = group.find(';', ts);
            std::string term = group.substr(ts, te == std::string::npos ? std::string::npos : te - ts);
            KwTrim(term);
            if (!term.empty()) {
                bool neg = (term[0] == '!');
                if (neg) { term = term.substr(1); KwTrim(term); }
                if (!term.empty()) {
                    terms++;
                    bool present = text.find(term) != std::string::npos;
                    if (neg ? present : !present) { all = false; break; }
                }
            }
            if (te == std::string::npos) break;
            ts = te + 1;
        }
        if (all && terms > 0) return true;
        if (ge == std::string::npos) break;
        gs = ge + 1;
    }
    return false;
}

bool AppCore::kwHit(const std::string& text, const std::string& type) {''', 'core.cpp 规则求值实现')

c = rep(c, '''        const char* w = (const char*)sqlite3_column_text(st, 0);
        if (w && text.find(w) != std::string::npos) hit = true;''',
'''        const char* w = (const char*)sqlite3_column_text(st, 0);
        if (w && KwRuleMatch(w, text)) hit = true;   // 支持 ; 与 | 或 ! 非 组合''',
        'core.cpp kwHit 走规则求值')

# 预置涉军敏感词库（一次性批量插入，幂等）
SEED = r'''
// ---------------- 预置涉军敏感词库（舆情专家整理：9 大类，含组合规则降噪） ----------------
// 说明：sev = 命中预警等级 1-5；en=1 默认启用、0 预置但默认关闭（强泛化词，避免刷屏噪声）
struct KwPreset { const char* w; int sev; int en; };
static const KwPreset kMilPresets[] = {
    // ── 1. 武装力量与编制
    {"中国人民解放军",4,1},{"解放军",3,1},{"人民解放军",4,1},{"军队",3,1},{"部队",3,1},
    {"陆军",3,1},{"海军",3,1},{"空军",3,1},{"火箭军",4,1},{"战略支援部队",4,1},{"武警",3,1},{"武警部队",3,1},
    {"军区",3,1},{"战区",3,1},{"东部战区",4,1},{"南部战区",4,1},{"西部战区",4,1},{"北部战区",4,1},{"中部战区",4,1},
    {"集团军",4,1},{"合成旅",4,1},{"空降兵",4,1},{"海军陆战队",4,1},{"特种兵",3,1},{"特战",3,1},
    {"边防",3,1},{"海防",3,1},{"驻军",3,1},{"守备",3,1},{"卫戍",3,1},{"预备役",3,1},{"民兵",3,1},
    {"军分区",3,1},{"人武部",3,1},{"武装部",3,1},{"军校",3,1},{"国防大学",3,1},{"国防科技大学",3,1},
    {"中央军委",4,1},{"军委",4,1},{"国防部长",4,1},{"国防部",3,1},{"总参谋部",4,1},{"联合作战指挥中心",5,1},
    // ── 2. 装备与武器型号
    {"歼-20",4,1},{"歼20",4,1},{"歼-35",4,1},{"歼-16",4,1},{"歼-10",4,1},{"歼-15",4,1},{"歼-11",4,1},
    {"运-20",4,1},{"运20",4,1},{"轰-6K",4,1},{"轰6K",4,1},{"轰-20",5,1},{"直-20",4,1},{"直-10",4,1},{"武直-10",4,1},
    {"055型",4,1},{"052D",4,1},{"054A",4,1},{"075型",4,1},{"076型",4,1},
    {"山东舰",4,1},{"福建舰",4,1},{"辽宁舰",4,1},{"航母",3,1},{"核潜艇",5,1},{"094型",5,1},{"096型",5,1},
    {"潜艇",3,1},{"驱逐舰",3,1},{"护卫舰",3,1},{"两栖攻击舰",4,1},
    {"东风-41",5,1},{"东风41",5,1},{"东风-17",5,1},{"巨浪-3",5,1},{"鹰击-21",4,1},
    {"红旗-9",4,1},{"红旗-19",4,1},{"霹雳-15",4,1},{"无侦-8",4,1},{"翼龙无人机",4,1},{"彩虹-4",4,1},{"攻击-11",4,1},
    {"高超声速",4,1},{"高超音速",4,1},{"隐身战机",4,1},{"五代机",3,1},{"六代机",4,1},{"激光武器",4,1},
    {"无人机蜂群",4,1},{"电磁炮",4,1},{"导弹",3,1},{"巡航导弹",4,1},{"弹道导弹",5,1},{"洲际导弹",5,1},{"反舰导弹",4,1},
    // ── 3. 演训与军事行动
    {"军演",3,1},{"军事演习",4,1},{"联合演习",4,1},{"实兵演练",4,1},{"实弹射击",4,1},{"战备",3,1},
    {"战备巡航",4,1},{"绕台",4,1},{"抵近侦察",5,1},{"战巡",4,1},{"增兵",3,1},{"调兵",3,1},{"兵力部署",4,1},
    {"试射",4,1},{"拉练",3,1},{"军事行动",3,1},{"动武",4,1},{"开战",4,1},{"交火",4,1},{"停火",3,1},
    {"撤军",3,1},{"增援",3,1},{"作战",3,1},{"空袭",4,1},{"轰炸",4,1},{"封锁",3,1},
    {"夺岛",5,1},{"登陆作战",5,1},{"实兵实弹",4,1},{"战备值班",3,1},
    // ── 4. 军事设施与地点
    {"军事基地",4,1},{"军港",4,1},{"军工厂",5,1},{"军工企业",3,1},{"靶场",3,1},{"试验场",3,1},
    {"导弹阵地",5,1},{"雷达站",3,1},{"洞库",4,1},{"军用机场",4,1},{"弹药库",5,1},{"军需仓库",4,1},
    {"地下指挥所",5,1},{"舰艇基地",4,1},{"核潜艇基地",5,1},{"军管区",4,1},
    // ── 5. 保密 · 情报 · 间谍
    {"泄密",5,1},{"泄露军事",5,1},{"涉密",5,1},{"绝密",5,1},{"机密文件",5,1},{"军事秘密",5,1},
    {"军事情报",5,1},{"间谍",5,1},{"策反",5,1},{"叛逃",5,1},{"出卖情报",5,1},{"侦察卫星",4,1},
    {"情报",3,1},{"渗透",3,1},{"监听",3,1},{"内部资料",3,0},{"保密协议",2,0},
    // ── 6. 涉军人员 · 权益 · 事件（组合规则降噪）
    {"退役军人",3,1},{"退伍军人",3,1},{"老兵",2,1},{"军属",3,1},{"烈属",3,1},{"军嫂",2,1},
    {"优抚",3,1},{"军转干部",3,1},{"征兵",3,1},{"应征入伍",3,1},{"退役军人事务部",2,1},
    {"军饷",3,1},{"军费",3,1},{"国防预算",3,1},{"国防开支",3,1},{"军民融合",3,1},
    {"军人维权",5,1},{"军人待遇",4,1},{"军属上访",5,1},{"军人上访",5,1},{"军转干部上访",5,1},
    {"伤亡;军",5,1},{"阵亡",5,1},{"牺牲;战士|军人|飞行员|官兵",5,1},{"坠机;军|战机|飞行员",5,1},
    {"演习;事故",5,1},{"训练;事故;军",5,1},{"弹药;爆炸",5,1},{"军车;事故",4,1},{"军机;坠毁",5,1},
    {"舰艇;沉没",5,1},{"军人;自杀",5,1},{"部队;腐败",4,1},{"军官;落马",4,1},
    // ── 7. 台海 · 南海 · 边境
    {"台海",4,1},{"台湾海峡",4,1},{"海峡中线",4,1},{"军机绕台",5,1},{"解放军绕台",5,1},
    {"南海诸岛",3,1},{"南沙",3,1},{"西沙",3,1},{"钓鱼岛",3,1},{"中印边境",4,1},{"加勒万河谷",4,1},
    {"边境冲突",4,1},{"领土争端",3,1},{"争议海域",4,1},{"东海防空识别区",4,1},{"仁爱礁",4,1},
    // ── 8. 国际军事
    {"美军",3,1},{"俄军",3,1},{"日本自卫队",3,1},{"北约",3,1},{"雇佣兵",4,1},{"瓦格纳",4,1},
    {"塔利班",3,1},{"军事援助",3,1},{"军售",3,1},{"军购",3,1},{"军事同盟",3,1},{"军贸",3,1},
    {"核武器",5,1},{"核试验",5,1},{"生化武器",5,1},{"化学武器",5,1},{"导弹防御系统",4,1},
    {"萨德",4,1},{"爱国者导弹",4,1},{"航母战斗群",4,1},
    // ── 9. 强泛化词（预置但默认关闭：开启后噪声较大，按需启用）
    {"军",1,0},{"军事",2,0},{"国防",2,0},{"军人",2,0},{"军工",2,0},{"军旅",1,0},
    {"军迷",1,0},{"军考",1,0},{"军恋",1,0},{"军人优先",1,0},{"集结",2,0},{"前线",2,0},{"拦截",2,0},
};

int AppCore::seedMilitaryKeywords() {
    if (!m) return 0;
    int added = 0;
    for (auto& p : kMilPresets) {
        sqlite3_stmt* q = nullptr;
        bool exists = false;
        if (sqlite3_prepare_v2(m->db, "SELECT 1 FROM keywords WHERE word=?1 AND type='sensitive' AND COALESCE(platform,'')='' LIMIT 1",
                               -1, &q, nullptr) == SQLITE_OK) {
            sqlite3_bind_text(q, 1, p.w, -1, SQLITE_TRANSIENT);
            exists = sqlite3_step(q) == SQLITE_ROW;
            sqlite3_finalize(q);
        }
        if (exists) continue;
        sqlite3_stmt* st = nullptr;
        if (sqlite3_prepare_v2(m->db, "INSERT INTO keywords(word,type,platform,sev,enabled,ctime) VALUES(?1,'sensitive','',?2,?3,?4)",
                               -1, &st, nullptr) != SQLITE_OK) continue;
        sqlite3_bind_text(st, 1, p.w, -1, SQLITE_TRANSIENT);
        sqlite3_bind_int(st, 2, p.sev);
        sqlite3_bind_int(st, 3, p.en);
        sqlite3_bind_text(st, 4, nowStr().c_str(), -1, SQLITE_TRANSIENT);
        if (sqlite3_step(st) == SQLITE_DONE) added++;
        sqlite3_finalize(st);
    }
    return added;
}

'''
c = rep(c, '''void AppCore::runTask(int id) {''', SEED + 'void AppCore::runTask(int id) {', 'core.cpp 预置涉军词库')
save('core.cpp', c)

# =====================================================================
# 3) main.cpp —— 匹配走表达式 / kw_seed 命令 / 启动自动预置 / --kw-test 自检
# =====================================================================
m = load('main.cpp')

m = rep(m, '''            if (text.find(k.word) == std::string::npos) continue;''',
        '''            if (!KwRuleMatch(k.word, text)) continue;   // 支持 ; 与 | 或 ! 非 组合规则''',
        'main.cpp kwHitMem 走规则求值')

# kw_list 抽成可复用函数（kw_seed 后也要推）
m = rep(m, '''static void PushIngestRates() {''',
'''static void PushKeywordList() {
    auto& C = AppCore::inst();
    Json all = Json::makeArr();
    for (auto& k : C.listKeywords()) {
        Json o = Json::makeObj();
        o.set("id", Json::makeNum(k.id));
        o.set("word", Json::makeStr(k.word));
        o.set("type", Json::makeStr(k.type));
        o.set("platform", Json::makeStr(k.platform));
        o.set("sev", Json::makeNum(k.sev));
        o.set("enabled", Json::makeBool(k.enabled));
        all.push(o);
    }
    SendPanel("kw", all);
}

static void PushIngestRates() {''', 'main.cpp PushKeywordList 抽出')

m = rep(m, '''    } else if (cmd == "kw_list") {
        // 词库全量 → 面板
        Json all = Json::makeArr();
        for (auto& k : C.listKeywords()) {
            Json o = Json::makeObj();
            o.set("id", Json::makeNum(k.id));
            o.set("word", Json::makeStr(k.word));
            o.set("type", Json::makeStr(k.type));
            o.set("platform", Json::makeStr(k.platform));
            o.set("sev", Json::makeNum(k.sev));
            o.set("enabled", Json::makeBool(k.enabled));
            all.push(o);
        }
        SendPanel("kw", all);''',
'''    } else if (cmd == "kw_list") {
        PushKeywordList();   // 词库全量 → 面板
    } else if (cmd == "kw_seed") {
        // 一键预置涉军敏感词库（幂等：已存在的词条不重复插入）
        int n = C.seedMilitaryKeywords();
        PushKeywordList();
        Json st = Json::makeObj();
        std::string msg = n > 0 ? ("已预置涉军敏感词 " + std::to_string(n) + " 条")
                                : std::string("涉军敏感词库已是最新（无新增）");
        st.set("msg", Json::makeStr(msg));
        SendPanel("browse", st);
        ToastMsg(msg);''', 'main.cpp kw_seed 命令')

# 启动自动预置（只跑一次，ini 标记）
m = rep(m, '''    AppCore::inst().loadRecentStream(200);   // 重启后右栏「实时信息」立即有内容（不用等新采集）''',
'''    AppCore::inst().loadRecentStream(200);   // 重启后右栏「实时信息」立即有内容（不用等新采集）

    // 规则表达式自检入口（无界面，供自动化验证）：
    //   MediaEyeBrowser.exe --kw-test  →  读 _dev\\kw_test_in.txt（每行一条待测文本，UTF-8）
    //                                  写 _dev\\kw_test_out.txt（每条一行：HIT/MISS + 命中规则）
    {
        int argc2 = 0;
        LPWSTR* argv2 = CommandLineToArgvW(GetCommandLineW(), &argc2);
        bool wantKwTest = false;
        for (int i = 1; i < argc2; i++) if (wcscmp(argv2[i], L"--kw-test") == 0) wantKwTest = true;
        if (argv2) LocalFree(argv2);
        if (wantKwTest) {
            std::string inPath = u16to8(dir + L"_dev\\\\kw_test_in.txt");
            std::string outPath = u16to8(dir + L"_dev\\\\kw_test_out.txt");
            FILE* fin = nullptr; fopen_s(&fin, inPath.c_str(), "rb");
            FILE* fout = nullptr; fopen_s(&fout, outPath.c_str(), "wb");
            if (fin && fout) {
                std::string all; char buf[8192]; size_t got = 0;
                while ((got = fread(buf, 1, sizeof(buf), fin)) > 0) all.append(buf, got);
                fclose(fin);
                auto kws = AppCore::inst().listKeywords();
                size_t ls = 0;
                while (ls <= all.size()) {
                    size_t le = all.find('\\n', ls);
                    std::string line = all.substr(ls, le == std::string::npos ? std::string::npos : le - ls);
                    if (!line.empty() && line.back() == '\\r') line.pop_back();
                    if (!line.empty()) {
                        std::string best; int bestSev = 0;
                        for (auto& k : kws) {
                            if (k.type != "sensitive" || !k.enabled || !k.platform.empty()) continue;
                            if (!KwRuleMatch(k.word, line)) continue;
                            if (k.sev > bestSev) { bestSev = k.sev; best = k.word; }
                        }
                        std::string out = (best.empty()
                            ? std::string("MISS")
                            : ("HIT sev=" + std::to_string(bestSev) + " rule=[" + best + "]")) + "  << " + line + "\\n";
                        fwrite(out.data(), 1, out.size(), fout);
                    }
                    if (le == std::string::npos) break;
                    ls = le + 1;
                }
            } else { if (fin) fclose(fin); }
            if (fout) fclose(fout);
            return 0;
        }
    }

    // 首次启动预置涉军敏感词库（ini 标记 kw_preset_v1；用户删掉的词条不会被反复塞回来）
    {
        std::string all;
        FILE* f = nullptr; fopen_s(&f, u16to8(IniPath()).c_str(), "rb");
        if (f) {
            char b[4096]; size_t n = 0;
            while ((n = fread(b, 1, sizeof(b), f)) > 0) all.append(b, n);
            fclose(f);
        }
        if (ReadIniInt(all, "kw_preset_v1", 0) < 1) {
            int seeded = AppCore::inst().seedMilitaryKeywords();
            IniSetLine("kw_preset_v1", "1");
            MobileDebug(("kw-seed: preset inserted=" + std::to_string(seeded)).c_str());
        }
    }''', 'main.cpp 启动预置 + --kw-test 入口')

# 面板缓存键 bump
m = rep(m, 'panel.html?v=20261127d', 'panel.html?v=20261127e', 'main.cpp 面板缓存键 bump')
save('main.cpp', m)

# =====================================================================
# 4) panel.html —— 输入提示 + 语法说明 + 一键预置按钮
# =====================================================================
p = load('panel/panel.html')
p = rep(p, '''        <input id="kwSInput" placeholder="输入敏感词（如：事故、暴雷、违规）" style="min-width:220px">''',
        '''        <input id="kwSInput" placeholder="敏感词或组合规则，多个用分号分隔（如：军演;演习）" style="min-width:260px">''',
        'panel 敏感词输入提示')
p = rep(p, '''        <button type="submit" class="ghost">＋ 添加</button>
      </form>
      <div class="dim" style="font-size:12px;margin-top:6px">💡 同词可为不同平台建多条规则''',
        '''        <button type="submit" class="ghost">＋ 添加</button>
        <button type="button" id="kwSeedBtn" class="ghost sm" title="一键预置涉军敏感词库（幂等，不覆盖已有词条）">🎖 预置涉军词库</button>
      </form>
      <div class="dim" style="font-size:12px;margin-top:6px;line-height:1.7">
        💡 <b>组合语法</b>：<code>;</code> = 与（全部命中）、<code>|</code> = 或（任一命中）、前缀 <code>!</code> = 非（不得出现）；
        全角 <code>；</code><code>｜</code><code>！</code> 自动识别。<br>
        例：<code>军演;!招聘</code> = 含「军演」且不含「招聘」；<code>演习|演练;伤亡</code> = （演习或演练）且含伤亡；
        <code>退役军人;优抚</code> = 两词同时出现才预警。
      </div>
      <div class="dim" style="font-size:12px;margin-top:6px">💡 同词可为不同平台建多条规则''',
        'panel 组合语法说明 + 预置按钮')
p = rep(p, '''        <input id="kwFInput" placeholder="输入过滤词或广告特征（如：广告、抽奖、加微信、union、返利）" style="min-width:300''',
        '''        <input id="kwFInput" placeholder="过滤词或广告特征，多个用分号分隔（与）；| 表示或；例：加微信;!官方" style="min-width:300''',
        'panel 过滤词输入提示')
p = rep(p, '''    setTimeout(() => call('kw_list'), 160);
  };
}
bindKwForm('#kwFForm', '#kwFInput', 'filter');''',
'''    setTimeout(() => call('kw_list'), 160);
  };
  const seedBtn = $('#kwSeedBtn');
  if (seedBtn && !seedBtn.dataset.b) {
    seedBtn.dataset.b = '1';
    seedBtn.onclick = () => { call('kw_seed'); setTimeout(() => call('kw_list'), 400); };
  }
}
bindKwForm('#kwFForm', '#kwFInput', 'filter');''', 'panel 预置按钮绑定')
save('panel/panel.html', p)

# 文档同步（C4 用例校验）
for doc in ('README.md', 'docs/06-研发交接-20261106.md'):
    try:
        s = load(doc)
        if 'v=20261127d' in s:
            save(doc, s.replace('v=20261127d', 'v=20261127e'))
            print('[ok] %s 缓存键同步' % doc)
    except Exception as e:
        print('[skip]', doc, e)

print('\n=== 失败项 ===' if fails else '\n=== 全部补丁已应用 ===')
for f in fails: print('  FAIL', f)
sys.exit(1 if fails else 0)
