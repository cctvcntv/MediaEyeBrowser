import ctypes, time, os
user32 = ctypes.windll.user32
P = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
hwnd = user32.FindWindowW('MediaEyeBrowserClass', None)
# 关闭全部遗留 另存为 对话框
def close_dlgs():
    n = 0
    dlgs = []
    def cb(h, l):
        t = ctypes.create_unicode_buffer(64)
        user32.GetWindowTextW(h, t, 64)
        if user32.GetClassNameW(h) == '#32770' or '另存为' in t.value:
            dlgs.append(h)
        return True
    user32.EnumWindows(P(cb), 0)
    for d in dlgs:
        user32.SendMessageW(d, 0x0010, 0, 0)  # WM_CLOSE
        n += 1
    return n
print('关闭遗留对话框:', close_dlgs())
time.sleep(1.5)
print('窗口存活:', bool(user32.IsWindow(hwnd)))

# 干净环境重测 📷 截图对话框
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
        if found: return found
        time.sleep(0.4)
    return []
user32.SetForegroundWindow(hwnd); time.sleep(0.6)
cap_dir = r'D:\AIbrower\MediaEyeBrowser\captures'
before = set(os.listdir(cap_dir))
r = btn_rect(5110)
user32.SetCursorPos((r.l+r.r)//2, (r.t+r.b)//2)
time.sleep(0.4)
user32.mouse_event(2,0,0,0,0); time.sleep(0.08); user32.mouse_event(4,0,0,0,0)
dlgs = find_dlg()
print('📷 点击后对话框:', '出现 ✓' if dlgs else '未出现 ✗')
if dlgs:
    user32.SetForegroundWindow(dlgs[0]); time.sleep(0.5)
    user32.keybd_event(0x1B,0,0,0); user32.keybd_event(0x1B,0,2,0)
    time.sleep(1.5)
after = set(os.listdir(cap_dir))
print('   Esc 取消新增文件:', list(after-before) or '无 ✓')
r = btn_rect(5111)
user32.SetCursorPos((r.l+r.r)//2, (r.t+r.b)//2)
time.sleep(0.4)
user32.mouse_event(2,0,0,0,0); time.sleep(0.08); user32.mouse_event(4,0,0,0,0)
dlgs = find_dlg()
print('💾 点击后对话框:', '出现 ✓' if dlgs else '未出现 ✗')
if dlgs:
    user32.SetForegroundWindow(dlgs[0]); time.sleep(0.5)
    user32.keybd_event(0x1B,0,0,0); user32.keybd_event(0x1B,0,2,0)
    time.sleep(1.5)
print('应用正常:', bool(user32.IsWindow(hwnd)))
