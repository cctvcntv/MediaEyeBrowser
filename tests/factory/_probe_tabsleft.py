# -*- coding: utf-8 -*-
"""验证：标签多时压缩「前面（较早）」的标签，最新标签保持完整宽度。
   做法：连开 9 个标签，读每个标签按钮（id=3000+i）与关闭按钮（4000+i）的实际宽度。"""
import ctypes
import ctypes.wintypes as wt
import time

import qa_lib as Q

WM_COMMAND = 0x0111

Q.kill_all()
app = Q.App().start(wait=26)
u32 = ctypes.windll.user32
CB = ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)


def kids():
    f = {}
    u32.EnumChildWindows(app.hwnd, CB(lambda ch, l: (f.__setitem__(u32.GetDlgCtrlID(ch), ch), True)[1]), 0)
    return f


def wof(cid):
    h = kids().get(cid)
    if not h:
        return None
    rc = wt.RECT()
    u32.GetWindowRect(h, ctypes.byref(rc))
    return rc.right - rc.left


def tabs():
    return [(i, wof(3000 + i)) for i in range(20) if wof(3000 + i) is not None]


print('起始标签数:', len(tabs()), tabs()[:3])
for _ in range(8):                      # 连开 8 个 → 共 9 个
    u32.PostMessageW(app.hwnd, WM_COMMAND, 4100, 0)   # ID_TAB_NEW
    time.sleep(1.2)
time.sleep(2.0)

t = tabs()
print('开 9 个后的标签宽度（序号, 宽）:', t)
ws = [w for _, w in t]
print('宽度序列:', ws)
print('是否非递减（前短后长）:', all(ws[i] <= ws[i + 1] + 2 for i in range(len(ws) - 1)))
print('最早 vs 最新: %d vs %d  → 差值 %d' % (ws[0], ws[-1], ws[-1] - ws[0]))
# 标签总占用（含 ✕ 30 + 间距）
sp = [wof(4000 + i) for i, _ in t]
print('✕ 按钮宽度样本:', sp[:3], '共', len(sp))

# 再开一个，检查最新标签仍是完整宽度、且压缩量落在最前面
before = ws[:]
u32.PostMessageW(app.hwnd, WM_COMMAND, 4100, 0)
time.sleep(2.5)
t2 = tabs()
ws2 = [w for _, w in t2]
print('\n再开 1 个 →', ws2)
print('最新标签宽度 %d（上一轮最新 %d）' % (ws2[-1], ws[-1]))
print('前若干标签变化:', [(i, before[i], ws2[i]) for i in range(min(5, len(before)))])
print('非递减:', all(ws2[i] <= ws2[i + 1] + 2 for i in range(len(ws2) - 1)))
app.stop()
