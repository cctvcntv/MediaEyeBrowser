# -*- coding: utf-8 -*-
"""p233b: 修正组合语法优先级 —— 或(|) 比 与(;) 结合更紧，符合舆情从业者直觉
   规则 "A|B;C" 语义 = (A 或 B) 且 C（原实现为 A 或 (B 且 C)）"""
import io, sys
ROOT = r'D:\AIbrower\MediaEyeBrowser'
def load(p): return io.open(ROOT + '\\' + p, encoding='utf-8', newline='').read()
def save(p, s): io.open(ROOT + '\\' + p, 'w', encoding='utf-8', newline='').write(s)
fails = []
def rep(s, a, b, tag, cnt=1):
    if s.count(a) != cnt:
        fails.append('%s (count=%d)' % (tag, s.count(a))); return s
    print('[ok]', tag); return s.replace(a, b, cnt)

c = load('core.cpp')
OLD = c[c.index('// 规则求值：| 分或组，; 分与项，! 前缀取反。任一组（全部正项命中且负项未命中）即命中'):
        c.index('bool AppCore::kwHit(const std::string& text')]
NEW = r'''// 规则求值（优先级：或(|) 结合更紧，与(;) 更松）：
//   "A|B;C"  =  (A 或 B) 且 C          —— 与舆情从业者的直觉一致
//   "A;!X"   =  A 且 不含 X
//   组内 ! 取反；纯负项组 = 该词不得出现
bool KwRuleMatch(const std::string& rule, const std::string& text) {
    if (rule.empty() || text.empty()) return false;
    std::string r = KwRuleNormalize(rule);
    bool anyTerm = false;
    size_t ts = 0;
    while (ts <= r.size()) {
        size_t te = r.find(';', ts);
        std::string term = r.substr(ts, te == std::string::npos ? std::string::npos : te - ts);
        if (!term.empty()) {
            anyTerm = true;
            bool anyPos = false, posHit = false, negBad = false;
            size_t as = 0;
            while (as <= term.size()) {
                size_t ae = term.find('|', as);
                std::string alt = term.substr(as, ae == std::string::npos ? std::string::npos : ae - as);
                KwTrim(alt);
                if (!alt.empty()) {
                    bool neg = (alt[0] == '!');
                    if (neg) { alt = alt.substr(1); KwTrim(alt); }
                    if (!alt.empty()) {
                        bool present = text.find(alt) != std::string::npos;
                        if (neg) { if (present) negBad = true; }
                        else { anyPos = true; if (present) posHit = true; }
                    }
                }
                if (ae == std::string::npos) break;
                as = ae + 1;
            }
            bool termOk = negBad ? false : (anyPos ? posHit : true);
            if (!termOk) return false;     // 与：任一项不满足即整体不命中
        }
        if (te == std::string::npos) break;
        ts = te + 1;
    }
    return anyTerm;
}

'''
c = c.replace(OLD, NEW, 1)
print('[ok] core.cpp KwRuleMatch 优先级修正')

# 补充高价值组合规则（含非排除噪声）
c = rep(c, '''    {"演习;事故",5,1},''',
'''    {"演习;事故",5,1},{"军演|演习|演练;伤亡|事故",5,1},{"军演|演习;!招聘",4,1},''',
'core.cpp 增补组合规则')
save('core.cpp', c)

# 面板语法说明同步（优先级表述）
p = load('panel/panel.html')
p = rep(p, '''        💡 <b>组合语法</b>：<code>;</code> = 与（全部命中）、<code>|</code> = 或（任一命中）、前缀 <code>!</code> = 非（不得出现）；
        全角 <code>；</code><code>｜</code><code>！</code> 自动识别。<br>
        例：<code>军演;!招聘</code> = 含「军演」且不含「招聘」；<code>演习|演练;伤亡</code> = （演习或演练）且含伤亡；
        <code>退役军人;优抚</code> = 两词同时出现才预警。''',
'''        💡 <b>组合语法</b>：<code>;</code> = 与（每段都要满足）、<code>|</code> = 或（段内任一即可，优先级更紧）、
        前缀 <code>!</code> = 非（不得出现）；全角 <code>；</code><code>｜</code><code>！</code> 与中文逗号、顿号自动识别。<br>
        例：<code>军演;!招聘</code> = 含「军演」且不含「招聘」；<code>演习|演练;伤亡</code> = （演习或演练）且含「伤亡」；
        <code>退役军人;优抚</code> = 两词同时出现才预警。''',
'panel 语法说明优先级修正')
save('panel/panel.html', p)

print('\n=== 失败项 ===' if fails else '\n=== OK ===')
for f in fails: print('  FAIL', f)
sys.exit(1 if fails else 0)
