# -*- coding: utf-8 -*-
"""探针：点一个 http 收藏 → 观察 地址栏文本 / 控件可见性 / 模式 变化"""
import time

import qa_lib as Q

Q.kill_all()
app = Q.App().start(wait=20)
print('主窗', app.rect, '标题', app.title())
bar = [c for c in app.children(visible_only=True) if 5000 <= c['id'] < 5090 and c['text']]
print('收藏栏项:', [(c['id'], c['text']) for c in bar][:10])


def state(tag):
    ids = {2010: '地址栏', 2990: '工作台标签', 5092: '启用', 6091: '实时标签', 6093: 'AI过滤', 6094: 'AI研判',
           6101: '实时列表', 6102: '预警列表', 6001: '开始浏览', 6002: '停止浏览', 6003: '浏览模式',
           5110: '截图', 5111: '保存', 5112: '下载'}
    print('--- %s ---' % tag)
    for cid, nm in ids.items():
        c = app.by_id(cid)
        print('   %-6s id=%d %s' % (nm, cid, '不存在' if not c else
                                    ('可见' if c['visible'] else '隐藏') + ' rect=%s' % (c['rect'],)))
    print('   地址栏文本 = %r' % (app.by_id(2010)['text'] if app.by_id(2010) else None))
    print('   顶层窗口:', [(w['cls'], w['title'][:14], w['rect'][2] - w['rect'][0]) for w in app.tops()])


state('启动后（工作台）')
tgt = next((c for c in bar if '抖音' in c['text']), bar[0])
print('\n>>> 点击收藏项 %r' % tgt['text'])
app.click(hwnd=tgt['hwnd'])
for i in (3, 6, 10, 16):
    time.sleep(i if i == 3 else i - 3)
    state('点击后 %ds' % i)
print('\nWebView2 内容宿主:', [(c['id'], c['cls'], c['size'], c['visible']) for c in app.children()
                              if c['cls'] in ('Chrome_WidgetWin_0', 'Chrome_WidgetWin_1', 'Static')
                              and c['size'][0] > 1000])
app.stop()
