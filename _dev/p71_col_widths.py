# -*- coding: utf-8 -*-
"""需求：工作台 预警信息/账号中心/任务中心 三张业务表，主文本列宽度不小于 20 个中文字符
   （实测：预警标题仅 6.2 字、任务名称/关键词 12.5 字、平台/状态/操作仅 2.5–3.6 字被压扁）。
   做法：table-layout:fixed + 显式列宽（窄列定宽、主文本列吃剩余空间）+ 表格 min-width 保底
        + 卡片内 overflow-x:auto（页面本身不溢出）。"""
p = r'D:\AIbrower\MediaEyeBrowser\panel\panel.html'
s = open(p, encoding='utf-8', errors='replace').read()

old = '''    #p-alerts table,#p-stream table{table-layout:fixed}
    #p-alerts td,#p-alerts th,#p-stream td,#p-stream th{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}'''
new = '''    #p-alerts table,#p-stream table,#p-accounts table,#p-tasks table{table-layout:fixed}
    #p-alerts td,#p-alerts th,#p-stream td,#p-stream th,
    #p-accounts td,#p-accounts th,#p-tasks td,#p-tasks th{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
    /* 业务表列宽：窄列定宽，主文本列（标题/昵称/名称/关键词）吃掉剩余空间，
       表格 min-width 保证主文本列 ≥ 20 个中文字符（13px 字体约 260px）；
       空间不足时在卡片内横向滚动，页面本身不溢出 */
    #p-alerts .scroll-y,#p-accounts .card,#p-tasks .card{overflow-x:auto}
    #p-alerts table{min-width:790px}
    #p-alerts table th:nth-child(1),#p-alerts table td:nth-child(1){width:34px}
    #p-alerts table th:nth-child(2),#p-alerts table td:nth-child(2){width:56px}
    #p-alerts table th:nth-child(3),#p-alerts table td:nth-child(3){width:auto}
    #p-alerts table th:nth-child(4),#p-alerts table td:nth-child(4){width:60px}
    #p-alerts table th:nth-child(5),#p-alerts table td:nth-child(5){width:120px}
    #p-alerts table th:nth-child(6),#p-alerts table td:nth-child(6){width:120px}
    #p-alerts table th:nth-child(7),#p-alerts table td:nth-child(7){width:110px}
    #p-accounts table{min-width:750px}
    #p-accounts table th:nth-child(1),#p-accounts table td:nth-child(1){width:80px}
    #p-accounts table th:nth-child(2),#p-accounts table td:nth-child(2){width:130px}
    #p-accounts table th:nth-child(3),#p-accounts table td:nth-child(3){width:auto}
    #p-accounts table th:nth-child(4),#p-accounts table td:nth-child(4){width:96px}
    #p-accounts table th:nth-child(5),#p-accounts table td:nth-child(5){width:150px}
    #p-tasks table{min-width:1080px}
    #p-tasks table th:nth-child(1),#p-tasks table td:nth-child(1){width:auto}
    #p-tasks table th:nth-child(2),#p-tasks table td:nth-child(2){width:84px}
    #p-tasks table th:nth-child(3),#p-tasks table td:nth-child(3){width:76px}
    #p-tasks table th:nth-child(4),#p-tasks table td:nth-child(4){width:220px}
    #p-tasks table th:nth-child(5),#p-tasks table td:nth-child(5){width:92px}
    #p-tasks table th:nth-child(6),#p-tasks table td:nth-child(6){width:84px}
    #p-tasks table th:nth-child(7),#p-tasks table td:nth-child(7){width:76px}
    #p-tasks table th:nth-child(8),#p-tasks table td:nth-child(8){width:160px}'''
assert s.count(old) == 1, s.count(old)
open(p, 'w', encoding='utf-8', newline='').write(s.replace(old, new, 1))
print('ok: 三张业务表列宽策略')
