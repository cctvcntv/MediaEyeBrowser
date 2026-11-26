# -*- coding: utf-8 -*-
"""探针2：用宿主尺寸判定模式（工作台 vs 浏览），分别测 新建标签 / 收藏项 命令"""
import time

import qa_lib as Q

WM_COMMAND = 0x0111


def hosts(app):
    out = []
    for c in app.children():
        if c['cls'] == 'Static' and c['size'][0] > 500:
            out.append((c['id'], c['size'], 'vis' if c['visible'] else 'hid'))
    return out


def snap(app, tag):
    print('[%s] 地址栏=%r' % (tag, (app.by_id(2010) or {}).get('text')))
    print('        大号 Static 宿主:', hosts(app))
    print('        顶层:', [(w['cls'], w['title'][:12]) for w in app.tops()])


Q.kill_all()
app = Q.App().start(wait=20)
snap(app, '启动')
print('\n>>> WM_COMMAND ID_TAB_NEW(4100)')
Q.u32.PostMessageW(app.hwnd, WM_COMMAND, 4100, 0)
time.sleep(9)
snap(app, '新建标签后')
print('\n>>> WM_COMMAND 5007(抖音收藏)')
Q.u32.PostMessageW(app.hwnd, WM_COMMAND, 5007, 0)
time.sleep(9)
snap(app, '收藏项后')
print('\n>>> 窗口按钮 ID_WIN_MAX(7002) 对照：命令链是否通')
Q.u32.PostMessageW(app.hwnd, WM_COMMAND, 7002, 0)
time.sleep(2)
print('    IsZoomed =', app.is_zoomed())
Q.u32.PostMessageW(app.hwnd, WM_COMMAND, 7002, 0)
time.sleep(2)
print('    还原后 IsZoomed =', app.is_zoomed())
app.stop()
