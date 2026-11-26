# -*- coding: utf-8 -*-
"""探针3：用 WebView2 子窗口(Chrome_*) 的尺寸判定 工作台/浏览 模式 + 调试日志旁证"""
import ctypes
import os
import time
from ctypes import wintypes as wt

import qa_lib as Q

WM_COMMAND = 0x0111
LOG = os.path.join(Q.ROOT, 'mobile_debug.log')


def webviews(app):
    out = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def cb(h, l):
        cls = ctypes.create_unicode_buffer(80)
        Q.u32.GetClassNameW(h, cls, 80)
        if cls.value.startswith('Chrome_'):
            r = wt.RECT()
            Q.u32.GetWindowRect(h, ctypes.byref(r))
            ov = wt.RECT()
            # 顶层(主窗)客户区起点，转成相对坐标
            Q.u32.GetWindowRect(app.hwnd, ctypes.byref(ov))
            out.append((cls.value, (r.left - ov.left, r.top - ov.top, r.right - r.left, r.bottom - r.top),
                        bool(Q.u32.IsWindowVisible(h))))
        return True

    Q.u32.EnumChildWindows(app.hwnd, cb, 0)
    return out


def logtail(n=12):
    if not os.path.exists(LOG):
        return []
    with open(LOG, 'rb') as f:
        data = f.read()[-6000:].decode('utf-8', 'replace')
    return [l for l in data.splitlines() if l.strip()][-n:]


def snap(app, tag):
    print('[%s]' % tag)
    print('   地址栏=%r' % (app.by_id(2010) or {}).get('text'))
    for v in webviews(app):
        print('   WebView2 %s rect=%s vis=%s' % v)
    print('   日志尾:', logtail(4))


Q.kill_all()
app = Q.App().start(wait=20)
snap(app, '启动(工作台)')
print('\n>>> ID_TAB_NEW(4100)')
Q.u32.PostMessageW(app.hwnd, WM_COMMAND, 4100, 0)
time.sleep(10)
snap(app, '新建标签后')
print('\n>>> 收藏项 5007(抖音)')
Q.u32.PostMessageW(app.hwnd, WM_COMMAND, 5007, 0)
time.sleep(12)
snap(app, '收藏项后')
app.stop()
