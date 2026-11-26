import ctypes, time, os
user32 = ctypes.windll.user32
P = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
hwnd = user32.FindWindowW('MediaEyeBrowserClass', None)
def enum_child():
    out = []
    user32.EnumChildWindows(hwnd, P(lambda h, l: (out.append(h), True)[1]), 0)
    return out
class R(ctypes.Structure):
    _fields_ = [('l', ctypes.c_long), ('t', ctypes.c_long), ('r', ctypes.c_long), ('b', ctypes.c_long)]
def btn_rect(cid):
    for h in enum_child():
        if user32.GetDlgCtrlID(h) == cid:
            r = R(); user32.GetWindowRect(h, ctypes.byref(r)); return r
    return None
def find_dlg(timeout=8):
    t0 = time.time()
    while time.time() - t0 < timeout:
        found = []
        def cb(h, l):
            if user32.GetClassNameW(h) == '#32770': found.append(h)
            return True
        user32.EnumWindows(P(cb), 0)
        if found: return found[0]
        time.sleep(0.4)
    return None
# 前置：确保窗口在最前 & 浏览模式激活
user32.ShowWindow(hwnd, 9)
user32.SetForegroundWindow(hwnd)
time.sleep(0.8)
# 真实鼠标点击 📷 截图按钮
r = btn_rect(5110)
print('📷按钮 rect:', (r.l, r.t, r.r, r.b) if r else None)
if r:
    user32.SetCursorPos((r.l+r.r)//2, (r.t+r.b)//2)
    time.sleep(0.5)
    user32.mouse_event(2,0,0,0,0); time.sleep(0.08); user32.mouse_event(4,0,0,0,0)
    dlg = find_dlg()
    print('真实点击后 另存为对话框:', '出现 ✓' if dlg else '未出现 ✗')
    if dlg:
        user32.SetForegroundWindow(dlg); time.sleep(0.5)
        user32.keybd_event(0x1B,0,0,0); user32.keybd_event(0x1B,0,2,0)
        time.sleep(1.2)
        print('Esc 已关')
time.sleep(1)
# 再验证 💾
r = btn_rect(5111)
if r:
    user32.SetCursorPos((r.l+r.r)//2, (r.t+r.b)//2)
    time.sleep(0.4)
    user32.mouse_event(2,0,0,0,0); time.sleep(0.08); user32.mouse_event(4,0,0,0,0)
    dlg = find_dlg()
    print('💾 另存为对话框:', '出现 ✓' if dlg else '未出现 ✗')
    if dlg:
        user32.SetForegroundWindow(dlg); time.sleep(0.5)
        user32.keybd_event(0x1B,0,0,0); user32.keybd_event(0x1B,0,2,0)
        time.sleep(1.2)
# 检查窗口状态
print('窗口存活:', bool(user32.IsWindow(hwnd)))
# 焦点/前台问题诊断：是否被什么窗口挡住（枚举顶层可见窗标题）
tops = []
def cb2(h, l):
    if user32.IsWindowVisible(h):
        t = ctypes.create_unicode_buffer(128)
        user32.GetWindowTextW(h, t, 128)
        if t.value: tops.append(t.value[:40])
    return True
user32.EnumWindows(P(cb2), 0)
print('顶层可见窗:', tops[:10])
