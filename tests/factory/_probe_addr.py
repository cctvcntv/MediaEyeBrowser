# -*- coding: utf-8 -*-
"""诊断地址栏：控件数量 / 焦点 / WM_APP_UAB 后是否有文本 / 直接写读回 / 点收藏后"""
import ctypes
import time
from ctypes import wintypes as wt

import qa_lib as Q

WM_SETTEXT = 0x000C
WM_APP_UAB = 0x8000 + 13


class GUITHREADINFO(ctypes.Structure):
    _fields_ = [('cbSize', wt.DWORD), ('flags', wt.DWORD), ('hwndActive', wt.HWND), ('hwndFocus', wt.HWND),
                ('hwndCapture', wt.HWND), ('hwndMenuOwner', wt.HWND), ('hwndMoveSize', wt.HWND),
                ('hwndCaret', wt.HWND), ('rcCaret', wt.RECT)]


Q.kill_all()
app = Q.App().start(wait=20)


def focus_of():
    tid = Q.u32.GetWindowThreadProcessId(app.hwnd, None)
    gi = GUITHREADINFO()
    gi.cbSize = ctypes.sizeof(GUITHREADINFO)
    if Q.u32.GetGUIThreadInfo(tid, ctypes.byref(gi)):
        return 'focus=%s active=%s' % (gi.hwndFocus, gi.hwndActive)
    return 'GetGUIThreadInfo 失败'


print('2010 控件数 =', len(app.all_by_id(2010)))
for c in app.all_by_id(2010):
    print('   ', c['cls'], c['rect'], 'vis', c['visible'], 'text=%r' % c['text'])
print('主窗前台 =', Q.u32.GetForegroundWindow() == app.hwnd, '|', focus_of())

Q.u32.PostMessageW(app.hwnd, WM_APP_UAB, 0, 0)
time.sleep(1.0)
print('WM_APP_UAB 后 text=%r' % app.by_id(2010)['text'])

ed = app.by_id(2010)
Q.u32.SendMessageW(ed['hwnd'], WM_SETTEXT, 0, Q.ctypes.c_wchar_p('手动写入测试'))
time.sleep(0.4)
print('WM_SETTEXT 后 text=%r  （读回为空则说明控件收不到/被清）' % app.by_id(2010)['text'])

print('\n>>> 点收藏项 抖音 → 等 15s')
it = next((c for c in app.children(visible_only=True) if 5000 <= c['id'] < 5090 and '抖音' in (c['text'] or '')), None)
app.click(hwnd=it['hwnd'])
time.sleep(15)
print('点击后 text=%r' % app.by_id(2010)['text'])
Q.u32.PostMessageW(app.hwnd, WM_APP_UAB, 0, 0)
time.sleep(1.2)
print('再 WM_APP_UAB 后 text=%r' % app.by_id(2010)['text'])
print('焦点:', focus_of())
print('history 末 2 条:', Q.db('SELECT url,title,platform FROM history ORDER BY id DESC LIMIT 2'))
app.stop()
