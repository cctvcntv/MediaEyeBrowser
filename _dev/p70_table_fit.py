# -*- coding: utf-8 -*-
"""需求：工作台「预警信息」栏目的收藏网站列表宽度不自适应、超出页面。
   根因：表格是 table{width:100%} 但无 table-layout:fixed，长标题/长链接会把表格撑宽。
   修法：表格固定布局 + 单元格省略号裁切（完整内容仍在 title 提示里）。"""
p = r'D:\AIbrower\MediaEyeBrowser\panel\panel.html'
s = open(p, encoding='utf-8', errors='replace').read()


def rep(old, new, tag, cnt=1):
    global s
    n = s.count(old)
    assert n == cnt, '%s: %d' % (tag, n)
    s = s.replace(old, new)
    open(p, 'w', encoding='utf-8', newline='').write(s)
    print('ok:', tag)


# ① 表格固定布局 + 裁切（作用域：预警信息页 / 实时信息页，避免影响其它表格）
rep('''table{width:100%;border-collapse:collapse;font-size:13px}''',
    '''    table{width:100%;border-collapse:collapse;font-size:13px}
    /* 长标题/长链接不得把表格撑出容器（用户现象：预警信息栏目列表超出页面） */
    #p-alerts table,#p-stream table{table-layout:fixed}
    #p-alerts td,#p-alerts th,#p-stream td,#p-stream th{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}''',
    '表格固定布局 + 裁切')

# ② 标题单元格补 title 提示（裁切后仍可看到完整标题）
rep('''    const linkPart = a.url
      ? `<a class="alink" data-alid="${a.id}" href="${(a.url || '')}" title="${(a.url || '')}" style="color:inherit;text-decoration:none"><b>${a.title || ''}</b></a>`
      : `<b>${a.title || ''}</b>`;''',
    '''    const linkPart = a.url
      ? `<a class="alink" data-alid="${a.id}" href="${(a.url || '')}" title="${(a.url || '')}" style="color:inherit;text-decoration:none"><b title="${(a.title || '').replace(/"/g, '&quot;')}">${a.title || ''}</b></a>`
      : `<b title="${(a.title || '').replace(/"/g, '&quot;')}">${a.title || ''}</b>`;''',
    '标题补 title 提示')
print('面板表格自适应修复完成')
