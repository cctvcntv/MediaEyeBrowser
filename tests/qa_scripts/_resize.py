import ctypes, time
from ctypes import wintypes as wt
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wt.HWND
u.FindWindowW.argtypes = [wt.LPCWSTR, wt.LPCWSTR]
class R(ctypes.Structure):
    _fields_ = [('l', ctypes.c_long), ('t', ctypes.c_long), ('r', ctypes.c_long), ('b', ctypes.c_long)]
hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
wr = R(); u.GetWindowRect(hwnd, ctypes.byref(wr))
w0 = wr.r - wr.l
u.SetForegroundWindow(hwnd); time.sleep(0.5)
# 右缘中点按下拖 +180px
u.SetCursorPos(wr.r - 1, (wr.t + wr.b) // 2)
time.sleep(0.4)
u.mouse_event(2, 0, 0, 0, 0)
time.sleep(0.2)
# 平滑拖
for i in range(9):
    u.SetCursorPos(wr.r - 1 + 20 * (i + 1), (wr.t + wr.b) // 2)
    time.sleep(0.05)
u.mouse_event(4, 0, 0, 0, 0)
time.sleep(1.0)
wr2 = R(); u.GetWindowRect(hwnd, ctypes.byref(wr2))
w1 = wr2.r - wr2.l
print('拖拽缩放: 宽 %d → %d (+%d) %s' % (w0, w1, w1 - w0, '✓ 边缘拖拽缩放可用' if w1 > w0 + 100 else '✗ 失效!'))
# 还原宽度
u.SetCursorPos(wr2.r - 1, (wr2.t + wr2.b) // 2)
time.sleep(0.3)
u.mouse_event(2, 0, 0, 0, 0)
time.sleep(0.15)
for i in range(10):
    u.SetCursorPos(wr2.r - 1 - 20 * (i + 1), (wr2.t + wr2.b) // 2)
    time.sleep(0.05)
u.mouse_event(4, 0, 0, 0, 0)
time.sleep(0.8)
wr3 = R(); u.GetWindowRect(hwnd, ctypes.byref(wr3))
print('还原后宽:', wr3.r - wr3.l)
# 最大化/还原（WM_GETMINMAXINFO 工作区逻辑）
u.ShowWindow(hwnd, 3); time.sleep(1.0)
wr4 = R(); u.GetWindowRect(hwnd, ctypes.byref(wr4))
print('最大化:', wr4.r - wr4.l, 'x', wr4.b - wr4.t, '(期望 1536x920 工作区)')
u.ShowWindow(hwnd, 9); time.sleep(0.8)
print('窗口存活:', bool(u.IsWindow(hwnd)))
