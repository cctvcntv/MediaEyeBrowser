# -*- coding: utf-8 -*-
# QA drive helpers: bring window front, click client coords, wheel scroll, capture
import ctypes, sys, time
from ctypes import wintypes as wt
import cap  # sibling module: cap.cap(hwnd, path)

u = ctypes.WinDLL('user32', use_last_error=True)
u.FindWindowW.restype = wt.HWND
u.FindWindowW.argtypes = [wt.LPCWSTR, wt.LPCWSTR]
u.SetForegroundWindow.argtypes = [wt.HWND]
u.ShowWindow.argtypes = [wt.HWND, ctypes.c_int]
u.ClientToScreen.argtypes = [wt.HWND, ctypes.POINTER(wt.POINT)]
u.GetClientRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]

TITLE = 'MediaEye 全网媒体智能监测'

def fw():
    h = u.FindWindowW(None, TITLE)
    if h:
        return h
    # fallback: 按进程名枚举可见顶层窗口，取面积最大者
    u2 = ctypes.WinDLL('user32')
    u2.EnumWindows.restype = ctypes.c_bool
    u2.GetWindowThreadProcessId.restype = wt.DWORD
    u2.IsWindowVisible.restype = ctypes.c_bool
    u2.GetWindowRect.restype = ctypes.c_bool
    import subprocess
    pid = None
    try:
        pid = int(subprocess.check_output(
            ['powershell', '-NoProfile', '-Command',
             '(Get-Process MediaEyeBrowser -ErrorAction SilentlyContinue).Id'],
            text=True).strip().split()[-1])
    except Exception:
        pass
    best = [None]
    best_area = [0]

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def cb(w, l):
        p = wt.DWORD()
        u2.GetWindowThreadProcessId(w, ctypes.byref(p))
        if pid and p.value == pid and u2.IsWindowVisible(w):
            r = wt.RECT(); u2.GetWindowRect(w, ctypes.byref(r))
            area = (r.right - r.left) * (r.bottom - r.top)
            if area > best_area[0]:
                best_area[0] = area
                best[0] = w
        return True
    u2.EnumWindows(cb, 0)
    if best[0] is None:
        raise SystemExit('main window not found')
    return best[0]

def front(h):
    u.ShowWindow(h, 9)  # SW_RESTORE
    u.SetForegroundWindow(h)
    time.sleep(0.4)

def client_to_screen(h, x, y):
    pt = wt.POINT(x, y)
    u.ClientToScreen(h, ctypes.byref(pt))
    return pt.x, pt.y

def click(h, x, y, wait=0.6):
    sx, sy = client_to_screen(h, x, y)
    u.SetCursorPos(sx, sy); time.sleep(0.12)
    u.mouse_event(0x0002, 0, 0, 0, 0); time.sleep(0.06)
    u.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(wait)

def wheel(h, x, y, delta=-400, wait=0.5):
    sx, sy = client_to_screen(h, x, y)
    u.SetCursorPos(sx, sy); time.sleep(0.1)
    u.mouse_event(0x0800, 0, 0, delta, 0)  # MOUSEEVENTF_WHEEL
    time.sleep(wait)

def shot(name):
    h = fw()
    p = 'shots/_qa_%s.png' % name
    cap.cap(h, p)
    return p, h

def main():
    if len(sys.argv) < 3:
        print('usage: _drive.py <action> <x,y>')
        return
    act = sys.argv[1]
    h = fw(); front(h)
    if act == 'click':
        x, y = [int(v) for v in sys.argv[2].split(',')]
        click(h, x, y)
    elif act == 'wheel':
        x, y = [int(v) for v in sys.argv[2].split(',')]
        wheel(h, x, y)
    elif act == 'shot':
        shot(sys.argv[2])
    print('ok', act)

if __name__ == '__main__':
    main()
