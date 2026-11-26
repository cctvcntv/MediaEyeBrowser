import ctypes, time
from ctypes import wintypes
from PIL import ImageGrab
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
def kids(h):
    out = []
    u.EnumChildWindows(h, EnumProc(lambda hh, l: (out.append(hh), True)[1]), 0)
    return out
def gettxt(h):
    b = ctypes.create_unicode_buffer(128)
    u.GetWindowTextW(h, b, 128)
    return b.value
class R(ctypes.Structure):
    _fields_ = [('l', ctypes.c_long), ('t', ctypes.c_long), ('r', ctypes.c_long), ('b', ctypes.c_long)]
def rect(h):
    r = R(); u.GetWindowRect(h, ctypes.byref(r)); return r
print('hwnd:', hwnd)
found = {}
for h in kids(hwnd):
    cid = u.GetDlgCtrlID(h)
    found.setdefault(cid, []).append((h, gettxt(h)))
print('5090 按钮:', [(hex(h), t) for h, t in found.get(5090, [])][:2])
print('6101 存在:', bool(found.get(6101)), '可见:', u.IsWindowVisible(found[6101][0][0]) if found.get(6101) else '-')
print('6091:', [(hex(h), t) for h, t in found.get(6091, [])][:2])
# 打开B站 → 浏览模式 → 截屏
for h, t in found.get(5100, []) + [(h, t) for h, t in [] ]:
    pass
# 收藏栏找 B站
for cid, arr in found.items():
    for h, t in arr:
        if 'B站' in t and 5000 <= cid < 5100:
            u.SendMessageW(h, 0x00F5, 0, 0); break
time.sleep(11)
u.SetForegroundWindow(hwnd); time.sleep(0.6)
img = ImageGrab.grab((0, 0, 1440, 920))
img.save(r'D:\AIbrower\MediaEyeBrowser\tests\reports\qa_new_ui.png')
print('截图已存 qa_new_ui.png')
