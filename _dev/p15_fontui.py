# -*- coding: utf-8 -*-
# p15: UI 字体整体大一号 + 两处工具行布局修复（3b 先于全文件 sweep 注入 min-width）
import re
p = r'D:\AIbrower\MediaEyeBrowser\panel\panel.html'
h = open(p, encoding='utf-8').read()
def rep(old, new, tag):
    global h
    assert h.count(old) == 1, 'anchor x%d: %s' % (h.count(old), tag)
    h = h.replace(old, new)
    print('ok:', tag)

# 0) brsel select：注入 min-width:0（全局 input/select 下限 120px 使整行过宽、停止被挤换行）
rep('.brsel select{font-size:12px;padding:2px 4px;border:1px solid var(--line);border-radius:6px;background:var(--bg);color:var(--text)}',
    '.brsel select{font-size:12px;padding:2px 5px;border:1px solid var(--line);border-radius:6px;background:var(--bg);color:var(--text);min-width:0}',
    '0 brsel select')

# 1) body 基础字号 13 → 14（shorthand font:）
rep('body{background:var(--bg0);color:var(--txt);font:13px/1.5 "Microsoft YaHei",system-ui,sans-serif;display:flex;overflow:hidden}',
    'body{background:var(--bg0);color:var(--txt);font:14px/1.55 "Microsoft YaHei",system-ui,sans-serif;display:flex;overflow:hidden}',
    '1 body')

# 2) 全文件 font-size 值（10~14 区间）统一 +1px
def bump(mm):
    v = float(mm.group(1))
    if 10 <= v <= 14:
        nv = v + 1
        ns = str(int(nv)) if nv == int(nv) else ('%.1f' % nv)
        return 'font-size:%spx' % ns
    return mm.group(0)
before = len(re.findall(r'font-size:(\d+(?:\.\d+)?)px', h))
h = re.sub(r'font-size:(\d+(?:\.\d+)?)px', bump, h)
after = len(re.findall(r'font-size:(\d+(?:\.\d+)?)px', h))
print('ok: 2 font bump (%d matches, 10-14 -> +1)' % before)

# 3) 自动浏览表单：控件收紧 + 换行行距
rep('''      <form id="brForm" style="display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin-top:9px">''',
    '''      <form id="brForm" style="display:flex;gap:7px;row-gap:9px;flex-wrap:wrap;align-items:center;margin-top:9px">''',
    '3a form')

# 4) 预警信息顶部工具行：nowrap → wrap（宽度不够自动换行）
rep('''      <form style="margin-bottom:8px;display:flex;flex-wrap:nowrap;gap:8px;align-items:center">''',
    '''      <form style="margin-bottom:8px;display:flex;flex-wrap:wrap;gap:8px;row-gap:7px;align-items:center">''',
    '4 alerts row')

open(p, 'w', encoding='utf-8', newline='').write(h)
print('p15 ALL OK')
