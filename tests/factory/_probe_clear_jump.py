# -*- coding: utf-8 -*-
"""验收：① 点「预警信息」标签 → 工作台预警信息栏目 ② 「清空列表」按钮清空实时信息"""
import ctypes
import time
from ctypes import wintypes as wt

from PIL import Image

import qa_lib as Q


def webviews(app):
    out = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def cb(h, l):
        cls = ctypes.create_unicode_buffer(80)
        Q.u32.GetClassNameW(h, cls, 80)
        if cls.value.startswith('Chrome_'):
            r = wt.RECT(); Q.u32.GetWindowRect(h, ctypes.byref(r))
            out.append((cls.value, r.right - r.left, bool(Q.u32.IsWindowVisible(h))))
        return True
    Q.u32.EnumChildWindows(app.hwnd, cb, 0)
    return out


Q.kill_all()
app = Q.App().start(wait=25)
l, t, r, b = app.rect

# ---- 进入浏览模式（打开抖音）+ 展开右栏 ----
it = next((c for c in app.children(visible_only=True) if 5000 <= c['id'] < 5090 and '抖音' in (c['text'] or '')), None)
app.click(hwnd=it['hwnd'])
time.sleep(18)
app.click(cid=5090)
time.sleep(2)
lv = app.by_id(6101)
rows_before = Q.u32.SendMessageW(lv['hwnd'], 0x1004, 0, 0) if lv else -1
print('① 采集后 实时信息列表行数 =', rows_before)
print('   WebView 窗口(类,宽,可见):', webviews(app)[:4])

# ---- 需求 2：点「清空列表」 ----
clr = app.by_id(6096)
print('② 清空列表按钮:', '不存在' if not clr else '可见' if clr['visible'] else '隐藏', clr['rect'] if clr else '')
app.click(hwnd=clr['hwnd'])
time.sleep(1.2)
rows_after = Q.u32.SendMessageW(lv['hwnd'], 0x1004, 0, 0) if lv else -1
print('   点击后列表行数 =', rows_after)
Image.open(app.shot('clear_after')).crop((l + 3080, t + 300, l + 3840, t + 900)).save('shots/stream_cleared.png')
assert rows_after == 0, '清空未生效（%d → %d）' % (rows_before, rows_after)
assert rows_before > 0, '清空前列表本就为空，用例无效'

# ---- 需求 1：点「预警信息」标签 → 工作台预警信息栏目 ----
before = webviews(app)
lab = app.by_id(6095)
print('③ 预警信息标签:', '可见' if lab and lab['visible'] else '不可见', lab['rect'] if lab else '')
app.click(hwnd=lab['hwnd'])
time.sleep(3.5)
after = webviews(app)
img = Image.open(app.shot('alerts_page'))
img.crop((0, t + 60, l + 1400, t + 1400)).save('shots/workbench_alerts.png')
print('   点击后 WebView 窗口:', after[:4])
print('   主窗仍可见:', app.alive(), '| 标题:', app.title())
app.stop()
print('\n截图: shots/stream_cleared.png（清空后） / shots/workbench_alerts.png（工作台预警栏目）')
