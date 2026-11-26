import ctypes, time, os
from ctypes import wintypes
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
kids = []
u.EnumChildWindows(hwnd, EnumProc(lambda h, l: (kids.append(h), True)[1]), 0)
class R(ctypes.Structure):
    _fields_ = [('l', ctypes.c_long), ('t', ctypes.c_long), ('r', ctypes.c_long), ('b', ctypes.c_long)]
def rect(cid):
    for h in kids:
        if u.GetDlgCtrlID(h) == cid:
            r = R(); u.GetWindowRect(h, ctypes.byref(r)); return r
    return None
def dlg():
    return u.FindWindowW('#32770', None)
u.ShowWindow(hwnd, 9)
u.SetForegroundWindow(hwnd)
time.sleep(0.8)
# 先开浏览标签（工作台 0 标签时保存/截图无对象）
def gettxt(h):
    b = ctypes.create_unicode_buffer(128)
    u.GetWindowTextW(h, b, 128)
    return b.value
for h in kids:
    t = gettxt(h)
    if 'B站' in t and 5000 <= u.GetDlgCtrlID(h) < 5100:
        u.SendMessageW(h, 0x00F5, 0, 0)
        print('已开 B站 标签'); break
time.sleep(10)
# 📷
r = rect(5110)
u.SetCursorPos((r.l+r.r)//2, (r.t+r.b)//2); time.sleep(0.4)
u.mouse_event(2,0,0,0,0); time.sleep(0.06); u.mouse_event(4,0,0,0,0)
t0 = time.time(); d = 0
while time.time()-t0 < 4:
    d = dlg()
    if d: break
    time.sleep(0.3)
print('📷 截图: 对话框', '出现 ✓' if d else '4秒内未出现 ✗')
if d:
    u.PostMessageW(d, 0x0111, 1, 0)  # IDCANCEL
    time.sleep(1.2)
    print('  已取消关闭，应用存活:', bool(u.IsWindow(hwnd)))
time.sleep(1)
# 💾
r = rect(5111)
u.SetCursorPos((r.l+r.r)//2, (r.t+r.b)//2); time.sleep(0.4)
u.mouse_event(2,0,0,0,0); time.sleep(0.06); u.mouse_event(4,0,0,0,0)
t0 = time.time(); d = 0
while time.time()-t0 < 4:
    d = dlg()
    if d: break
    time.sleep(0.3)
print('💾 保存: 对话框', '出现 ✓' if d else '4秒内未出现 ✗')
if d:
    u.PostMessageW(d, 0x0111, 1, 0)
    time.sleep(1.2)
    print('  已取消，应用存活:', bool(u.IsWindow(hwnd)))
