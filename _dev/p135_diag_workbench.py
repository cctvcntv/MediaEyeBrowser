# -*- coding: utf-8 -*-
"""p135: 诊断「工作台」标签点击为何无效
1) 定位 ID_TAB_WORKBENCH(2990) / ID_TAB_WB_CLOSE(3999) 按钮的真实矩形与状态
2) 用 SendMessage(BN_CLICKED, lParam=按钮句柄) 精确触发，观察布局是否切到控制台
"""
import ctypes
import ctypes.wintypes as wt
import time

u = ctypes.windll.user32
u.SetProcessDPIAware()
h = u.FindWindowW('MediaEyeBrowserClass', None)
print('main hwnd =', h)
WM_COMMAND = 0x0111
BN_CLICKED = 0

btns = {}


def enum_btns(c, l):
    cid = u.GetDlgCtrlID(c)
    if cid in (2990, 3999):
        rr = wt.RECT()
        u.GetWindowRect(c, ctypes.byref(rr))
        cls = ctypes.create_unicode_buffer(64)
        u.GetClassNameW(c, cls, 64)
        txt = ctypes.create_unicode_buffer(64)
        u.GetWindowTextW(c, txt, 64)
        btns[cid] = dict(hwnd=c, cls=cls.value, text=txt.value,
                         rect=(rr.left, rr.top, rr.right - rr.left, rr.bottom - rr.top),
                         vis=bool(u.IsWindowVisible(c)), en=bool(u.IsWindowEnabled(c)))
    return True


u.EnumChildWindows(h, ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)(enum_btns), 0)
for k, v in btns.items():
    print('  按钮 %s: %s' % (k, v))


def state(tag):
    found = []

    def cb2(c, l):
        cls = ctypes.create_unicode_buffer(64)
        u.GetClassNameW(c, cls, 64)
        rr = wt.RECT()
        u.GetWindowRect(c, ctypes.byref(rr))
        if 'Chrome_WidgetWin_1' in cls.value:
            found.append((bool(u.IsWindowVisible(c)), (rr.left, rr.top, rr.right - rr.left, rr.bottom - rr.top)))
        return True

    u.EnumChildWindows(h, ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)(cb2), 0)
    print(tag, 'Chrome_WidgetWin_1 →', found)


state('初始')
if 2990 in btns:
    btn = btns[2990]['hwnd']
    print('发送 BN_CLICKED (lParam=按钮)…')
    u.SendMessageW(h, WM_COMMAND, 2990, btn)
    time.sleep(2.0)
    state('BN_CLICKED 后')
    print('再试 PostMessage(lParam=0)…')
    u.PostMessageW(h, WM_COMMAND, 2990, 0)
    time.sleep(2.0)
    state('PostMessage 后')
