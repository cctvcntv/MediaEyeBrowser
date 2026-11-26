# -*- coding: utf-8 -*-
p = 'main.cpp'
s = open(p, encoding='utf-8').read()

# ---- 1) 全局声明（AiCand 后）----
o1 = 'static AiCand g_aiCand;'
n1 = o1 + '''
// ---- AI 预警门卫队列：勾选 AI 过滤后，敏感命中/手工拖入先经 LLM 研判再入库 ----
struct AiGateItem { std::string pl, ti, au, ur; bool fromDrop; };
static std::vector<AiGateItem> g_aiGateQ;
static bool g_aiGateBusy = false;
static int g_aiGateSeq = 0;'''
assert s.count(o1) == 1
s = s.replace(o1, n1)

# ---- 2) 枚举 LLM_ALERTGATE=5 ----
o2 = 'enum { LLM_FILTER = 1, LLM_JUDGE = 2, LLM_ANALYZE = 3, LLM_TEST = 4 };'
n2 = 'enum { LLM_FILTER = 1, LLM_JUDGE = 2, LLM_ANALYZE = 3, LLM_TEST = 4, LLM_ALERTGATE = 5 };'
assert s.count(o2) == 1
s = s.replace(o2, n2)

# ---- 3) 前置声明（AiFlushFiltered 声明旁 620）----
o3 = 'static void AiFlushFiltered(int seq, bool ok, const std::string& text);'
n3 = o3 + '\nstatic void AiGatePush(const std::string& pl, const std::string& ti, const std::string& au,\n                         const std::string& ur, bool fromDrop);'
assert s.count(o3) == 1
s = s.replace(o3, n3)

# ---- 4) OnExtractResult addOne：敏感命中入库 → AiGatePush（内部判 g_aiFilter）----
o4 = '''            if (hit) {  // 敏感词命中 → 同步进敏感信息库（含来源链接；已存在则跳过不重复告警）
                if (C.addAlert(pl, t, a, "", "敏感词命中", u) > 0) warnedN++;
            }'''
n4 = '''            if (hit) {  // 敏感词命中 → 预警入库（AI 过滤勾选时先经 LLM 研判）
                AiGatePush(pl, t, a, u, false);
            }'''
assert s.count(o4) == 1
s = s.replace(o4, n4)

# ---- 5) AiFlushFiltered：hit → AiGatePush ----
o5 = '''            if (g_aiCand.hit[i]) {
                if (C.addAlert(g_aiCand.pl[i], g_aiCand.ti[i], g_aiCand.au[i], "", "敏感词命中", g_aiCand.ur[i]) > 0) warned++;
            }'''
n5 = '''            if (g_aiCand.hit[i]) {
                AiGatePush(g_aiCand.pl[i], g_aiCand.ti[i], g_aiCand.au[i], g_aiCand.ur[i], false);
            }'''
assert s.count(o5) == 1
s = s.replace(o5, n5)

# ---- 6) 拖入路径 addAlert → AiGatePush（读上下文后定锚）----
o6 = '''        C.addAlert(pl.empty() ? "generic" : pl, title, "", "", "拖入", url);'''
n6 = '''        AiGatePush(pl.empty() ? "generic" : pl, title, "", url, true);'''
assert s.count(o6) == 1
s = s.replace(o6, n6)

# ---- 7) WndProc 派发 LLM_ALERTGATE ----
o7 = '        else if (kind == LLM_TEST) {'
n7 = '        else if (kind == LLM_ALERTGATE) AiGateDone(rid, ok, out);\n        else if (kind == LLM_TEST) {'
assert s.count(o7) == 1
s = s.replace(o7, n7)

open(p, 'w', encoding='utf-8').write(s)
print('gate callers ok')
