# -*- coding: utf-8 -*-
"""p80: C9 回归修复 —— 账号表「昵称」主文本列被「操作」列挤到 138px
原因：操作列未定宽（auto），与昵称列平分剩余空间；min-width 也不足。
修法：操作列定宽 110px，表格 min-width 750→840，保证昵称列 ≥ 20 个中文字符（260px）。
"""
import io, sys
P = r'D:\AIbrower\MediaEyeBrowser\panel\panel.html'
s = io.open(P, 'r', encoding='utf-8', newline='').read()
old = """    #p-accounts table{min-width:750px}
    #p-accounts table th:nth-child(1),#p-accounts table td:nth-child(1){width:80px}
    #p-accounts table th:nth-child(2),#p-accounts table td:nth-child(2){width:130px}
    #p-accounts table th:nth-child(3),#p-accounts table td:nth-child(3){width:auto}
    #p-accounts table th:nth-child(4),#p-accounts table td:nth-child(4){width:96px}
    #p-accounts table th:nth-child(5),#p-accounts table td:nth-child(5){width:150px}
"""
new = """    #p-accounts table{min-width:840px}
    #p-accounts table th:nth-child(1),#p-accounts table td:nth-child(1){width:80px}
    #p-accounts table th:nth-child(2),#p-accounts table td:nth-child(2){width:130px}
    #p-accounts table th:nth-child(3),#p-accounts table td:nth-child(3){width:auto}
    #p-accounts table th:nth-child(4),#p-accounts table td:nth-child(4){width:96px}
    #p-accounts table th:nth-child(5),#p-accounts table td:nth-child(5){width:150px}
    #p-accounts table th:nth-child(6),#p-accounts table td:nth-child(6){width:110px}
"""
if s.count(old) != 1:
    print('[FAIL] anchor count=%d' % s.count(old)); sys.exit(1)
io.open(P, 'w', encoding='utf-8', newline='').write(s.replace(old, new))
print('[ok] accounts table columns')
