# -*- coding: utf-8 -*-
p = 'main.cpp'
s = open(p, encoding='utf-8').read()

# ===== A) SetLayout：judge 用全局句柄（rightHost 子，GetDlgItem 主窗找不到） =====
oA = '''        // 预警区标题行（单行 24）：左=AI 研判过程状态行；右=「AI研判」勾选框
        HWND jgB = GetDlgItem(g_hwnd, ID_ALERT_JUDGE);
        if (jgB) {
            ShowWindow(jgB, SW_SHOW);
            MoveWindow(jgB, rightW - 108, alertCapY, 104, 24, TRUE);
        }'''
nA = '''        // 预警区标题行（单行 24）：左=AI 研判过程状态行；右=「AI研判」勾选框
        if (g_alertJudge) {
            ShowWindow(g_alertJudge, SW_SHOW);
            MoveWindow(g_alertJudge, rightW - 108, alertCapY, 104, 24, TRUE);
        }'''
assert s.count(oA) == 1
s = s.replace(oA, nA)

oB = '''        HWND jgB = GetDlgItem(g_hwnd, ID_ALERT_JUDGE);
        if (jgB) ShowWindow(jgB, SW_HIDE);
        if (tog) ShowWindow(tog, SW_HIDE);
    }
}'''
nB = '''        if (g_alertJudge) ShowWindow(g_alertJudge, SW_HIDE);
        if (tog) ShowWindow(tog, SW_HIDE);
    }
}'''
assert s.count(oB) == 1
s = s.replace(oB, nB)

# ===== B) WM_COMMAND：拆两个独立开关 =====
oC = '''        if (id == ID_STREAM_AIFILTER || id == ID_ALERT_JUDGE) {
            // 「AI过滤」/「AI研判」复选框（同一开关）：采集去广告 + 入库预警先经大模型研判
            g_aiFilter = !g_aiFilter;
            IniSetLine("stream_aifilter", g_aiFilter ? "1" : "0");
            HWND aifB = GetDlgItem(hwnd, ID_STREAM_AIFILTER);
            if (aifB) InvalidateRect(aifB, nullptr, TRUE);
            HWND jgB = GetDlgItem(hwnd, ID_ALERT_JUDGE);
            if (jgB) InvalidateRect(jgB, nullptr, TRUE);
            ToastMsg(g_aiFilter ? "AI 研判已开启：敏感命中/手工拖入的预警先经大模型研判再入库" : "AI 研判已关闭：预警直接入库");
            return 0;
        }'''
nC = '''        if (id == ID_STREAM_AIFILTER) {
            // 「AI过滤」：勾选后采集内容经大模型剔除广告等无效信息再入流
            g_aiFilter = !g_aiFilter;
            IniSetLine("stream_aifilter", g_aiFilter ? "1" : "0");
            HWND aifB = GetDlgItem(hwnd, id);
            if (aifB) InvalidateRect(aifB, nullptr, TRUE);
            ToastMsg(g_aiFilter ? "AI 过滤已开启：采集内容先剔除广告等无效信息再入流"
                                : "AI 过滤已关闭：采集内容直接入流");
            return 0;
        }
        if (id == ID_ALERT_JUDGE) {
            // 「AI研判」：勾选后敏感命中/手工拖入的预警先经大模型研判（情感/等级/备注）再入库
            g_aiJudge = !g_aiJudge;
            IniSetLine("ai_judge", g_aiJudge ? "1" : "0");
            if (g_alertJudge) InvalidateRect(g_alertJudge, nullptr, TRUE);
            ToastMsg(g_aiJudge ? "AI 研判已开启：敏感命中/手工拖入的预警先研判再入库"
                               : "AI 研判已关闭：预警直接入库");
            return 0;
        }'''
assert s.count(oC) == 1
s = s.replace(oC, nC)

open(p, 'w', encoding='utf-8').write(s)
print('split part2 ok')
