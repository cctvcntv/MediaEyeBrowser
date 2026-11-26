# -*- coding: utf-8 -*-
"""验证预警气泡的图标行为：对照 NIIF_WARNING（系统画黄三角）与 NIIF_NONE（不画图标）。
   做法：用同一个 Shell_NotifyIconW API 起一个托盘图标 + 气泡，各截一次屏幕右下角。"""
import ctypes
import ctypes.wintypes as wt
import os
import time

from PIL import ImageGrab

NIM_ADD, NIM_MODIFY, NIM_DELETE = 0, 1, 2
NIF_ICON, NIF_TIP, NIF_INFO = 0x02, 0x04, 0x10
NIIF_NONE, NIIF_INFO, NIIF_WARNING = 0x00, 0x01, 0x02
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'shots')
os.makedirs(OUT, exist_ok=True)


class GUID(ctypes.Structure):
    _fields_ = [('Data1', ctypes.c_ulong), ('Data2', ctypes.c_ushort), ('Data3', ctypes.c_ushort),
                ('Data4', ctypes.c_ubyte * 8)]


class NID(ctypes.Structure):
    _fields_ = [('cbSize', ctypes.c_uint), ('hWnd', wt.HWND), ('uID', ctypes.c_uint),
                ('uFlags', ctypes.c_uint), ('uCallbackMessage', ctypes.c_uint),
                ('hIcon', wt.HICON), ('szTip', ctypes.c_wchar * 128),
                ('dwState', ctypes.c_uint), ('dwStateMask', ctypes.c_uint),
                ('szInfo', ctypes.c_wchar * 256), ('uTimeout', ctypes.c_uint),
                ('szInfoTitle', ctypes.c_wchar * 64), ('dwInfoFlags', ctypes.c_uint),
                ('guidItem', GUID), ('hBalloonIcon', wt.HICON)]


u32 = ctypes.windll.user32
shell = ctypes.windll.shell32
hinst = ctypes.windll.kernel32.GetModuleHandleW(None)
PROC = ctypes.WINFUNCTYPE(ctypes.c_long, wt.HWND, ctypes.c_uint, wt.WPARAM, wt.LPARAM)
class WNDCLASSW(ctypes.Structure):
    _fields_ = [('style', ctypes.c_uint), ('lpfnWndProc', PROC), ('cbClsExtra', ctypes.c_int),
                ('cbWndExtra', ctypes.c_int), ('hInstance', ctypes.c_void_p), ('hIcon', ctypes.c_void_p),
                ('hCursor', ctypes.c_void_p), ('hbrBackground', ctypes.c_void_p),
                ('lpszMenuName', wt.LPCWSTR), ('lpszClassName', wt.LPCWSTR)]


wc = WNDCLASSW()
wc.lpfnWndProc = PROC(lambda h, m, w, l: u32.DefWindowProcW(h, m, w, l))
wc.hInstance = hinst
clsname = 'MEB_balloon_probe'          # 需保持引用
wc.lpszClassName = clsname
u32.RegisterClassW(ctypes.byref(wc))
hwnd = u32.CreateWindowExW(0, clsname, 'probe', 0, 0, 0, 0, 0, None, None, hinst, None)
assert hwnd, '创建隐藏窗口失败'

nid = NID()
nid.cbSize = ctypes.sizeof(NID)
nid.hWnd = hwnd
nid.uID = 77
nid.hIcon = u32.LoadIconW(None, ctypes.cast(32515, wt.LPCWSTR))   # IDI_WARNING 系统图标
nid.szTip = 'MediaEyeBrowser 气泡验证'
nid.uFlags = NIF_ICON | NIF_TIP
added = shell.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid))
print('NIM_ADD ->', bool(added), '| cbSize =', ctypes.sizeof(NID))


def shot(name):
    im = ImageGrab.grab(all_screens=True)                        # 物理像素整块虚拟屏
    W, H = im.size
    p = os.path.join(OUT, name)                                  # 主屏(物理 3840x2400)右下角
    im.crop((3840 - 1700, 2400 - 700, 3840, 2400)).save(p)
    im.resize((W // 4, H // 4)).save(p.replace('.png', '_full.png'))   # 全局缩略，便于定位
    print('    虚拟屏 %dx%d → 主屏右下角 %s' % (W, H, os.path.basename(p)))
    return p


def balloon(flags, tag):
    nid.uFlags = NIF_INFO
    nid.dwInfoFlags = flags
    nid.szInfoTitle = '⚠ 新预警（Lv4） · 抖音'
    nid.szInfo = '验证气泡图标行为：标题里的 ⚠ 是否保留、系统是否再画大黄三角'
    nid.uTimeout = 8000
    ok = shell.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(nid))
    time.sleep(1.2)
    p = shot('balloon_%s.png' % tag)
    time.sleep(1.6)
    shot('balloon_%s_b.png' % tag)
    print('%-8s NIM_MODIFY -> %s  截图 %s' % (tag, bool(ok), os.path.basename(p)))
    time.sleep(6.5)
    return p


balloon(NIIF_WARNING, 'warn')      # 对照：旧行为
balloon(NIIF_NONE, 'none')         # 新行为
shell.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(nid))
print('已对比完成')
