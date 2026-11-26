# -*- coding: utf-8 -*-
"""检查地址框 HWND 是否在启动过程中被重建（重建则子类化丢失 → 区域丢失 → 方形）"""
import ctypes, subprocess, time
from ctypes import wintypes as wt

u = ctypes.WinDLL('user32')
u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
u.IsWindowVisible.restype = ctypes.c_bool
u.GetWindowRect.restype = ctypes.c_bool

proc = subprocess.Popen([r'D:\AIbrower\MediaEyeBrowser\MediaEyeBrowser.exe'],
                        cwd=r'D:\AIbrower\MediaEyeBrowser')
pid = proc.pid
hw = []


def find_win():
    hw.clear()

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def cb(h, l):
        pp = wt.DWORD()
        u.GetWindowThreadProcessId(h, ctypes.byref(pp))
        if pp.value == pid and u.IsWindowVisible(h):
            r = wt.RECT()
            u.GetWindowRect(h, ctypes.byref(r))
            hw.append((h, (r.right - r.left) * (r.bottom - r.top)))
        return True

    u.EnumWindows(cb, 0)
    return max(hw, key=lambda x: x[1])[0] if hw else None


prev = 0
for t in (1.5, 2.5, 3.5, 4.5, 6, 9):
    time.sleep(t - prev)
    prev = t
    h = find_win()
    e = u.GetDlgItem(h, 2010)
    # 子类化检测：原过程被替换后，窗口的 WNDPROC 地址会不同——这里用 SetWindowText 是否触发 WM_SIZE 不好判，
    # 改为看 HWND 数值是否变化 + 是否有窗口区域（用 GetWindowRgn 的返回值判断：>0 表示存在区域）
    hrgn = ctypes.WinDLL('gdi32').CreateRectRgn(0, 0, 1, 1)
    res = u.GetWindowRgn(e, hrgn)
    print('t=%-4s 地址框 HWND=%s  GetWindowRgn 返回=%d (0=无区域/ERROR, 1=NULLREGION, 2=COMPLEXREGION, 3=RECTREGION)' % (t, e, res))
    ctypes.WinDLL('gdi32').DeleteObject(hrgn)
u.PostMessageW(find_win(), 0x0010, 0, 0)
print('已请求关闭')
