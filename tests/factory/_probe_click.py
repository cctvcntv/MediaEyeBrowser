# -*- coding: utf-8 -*-
"""对比：真实鼠标点击 vs WM_COMMAND 触发收藏项；并验证前台激活是否成功"""
import time

import qa_lib as Q

WM_COMMAND = 0x0111


def state(app, tag):
    c = app.by_id(2010)
    print('[%s] 地址栏=%r 工作台标签可见=%s 顶层=%s' %
          (tag, c['text'] if c else None, app.by_id(2990)['visible'] if app.by_id(2990) else None,
           [(w['cls'], w['title'][:12]) for w in app.tops()]))


Q.kill_all()
app = Q.App().start(wait=20)
print('前台 == 主窗 ?', Q.u32.GetForegroundWindow() == app.hwnd, '| activate() ->', app.activate())
print('激活后前台 == 主窗 ?', Q.u32.GetForegroundWindow() == app.hwnd)
state(app, '启动')

bar = [c for c in app.children(visible_only=True) if 5000 <= c['id'] < 5090 and '抖音' in (c['text'] or '')]
if bar:
    it = bar[0]
    print('\n>>> 真实点击 %r（id=%d）' % (it['text'], it['id']))
    print('   激活再尝试 ->', app.activate(), '前台==主窗', Q.u32.GetForegroundWindow() == app.hwnd)
    app.click(hwnd=it['hwnd'])
    for i in (3, 8):
        time.sleep(i if i == 3 else 5)
        state(app, '点击后%d s' % i)
else:
    print('未找到 抖音 收藏项')

print('\n>>> 直接 PostMessage WM_COMMAND 5007（抖音项）')
Q.u32.PostMessageW(app.hwnd, WM_COMMAND, 5007, 0)
for i in (3, 8):
    time.sleep(i if i == 3 else 5)
    state(app, 'WM_COMMAND 后%d s' % i)
app.stop()
