import ctypes, time, os
user32 = ctypes.windll.user32
P = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
hwnd = user32.FindWindowW('MediaEyeBrowserClass', None)
def enum_child():
    out = []
    user32.EnumChildWindows(hwnd, P(lambda h, l: (out.append(h), True)[1]), 0)
    return out
def gettxt(h):
    t = ctypes.create_unicode_buffer(128)
    user32.GetWindowTextW(h, t, 128)
    return t.value
def geturl():
    for h in enum_child():
        if user32.GetDlgCtrlID(h) == 2010:
            t = ctypes.create_unicode_buffer(1024)
            user32.SendMessageW(h, 0x000D, 1024, t)
            return t.value
    return ''
def getaddr():
    for h in enum_child():
        if user32.GetDlgCtrlID(h) == 2010: return h
    return None
class R(ctypes.Structure):
    _fields_ = [('l', ctypes.c_long), ('t', ctypes.c_long), ('r', ctypes.c_long), ('b', ctypes.c_long)]
def set_clipboard(text):
    for _ in range(5):
        if user32.OpenClipboard(0): break
        time.sleep(0.2)
    else: return False
    user32.EmptyClipboard()
    s = ctypes.create_unicode_buffer(text)
    h = ctypes.windll.kernel32.GlobalAlloc(0x0042, (len(text)+1)*2)
    if not h: user32.CloseClipboard(); return False
    p = ctypes.windll.kernel32.GlobalLock(h)
    if not p: user32.CloseClipboard(); return False
    ctypes.memmove(p, s, (len(text)+1)*2)
    ctypes.windll.kernel32.GlobalUnlock(h)
    user32.SetClipboardData(13, h); user32.CloseClipboard()
    return True
def focus_addr():
    addr = getaddr()
    if not addr: return
    user32.SetForegroundWindow(hwnd); time.sleep(0.3)
    r = R(); user32.GetWindowRect(addr, ctypes.byref(r))
    user32.SetCursorPos((r.l+r.r)//2, (r.t+r.b)//2)
    user32.mouse_event(2,0,0,0,0); time.sleep(0.04); user32.mouse_event(4,0,0,0,0)
    user32.mouse_event(2,0,0,0,0); time.sleep(0.04); user32.mouse_event(4,0,0,0,0)
    time.sleep(0.3)
def paste_enter(url):
    if not set_clipboard(url): return False
    user32.keybd_event(0x11,0,0,0); user32.keybd_event(0x56,0,0,0)
    user32.keybd_event(0x56,0,2,0); user32.keybd_event(0x11,0,2,0)
    time.sleep(0.4)
    user32.keybd_event(0x0D,0,0,0); user32.keybd_event(0x0D,0,2,0)
    return True

print('测试开始 当前URL:', geturl()[:50])
focus_addr(); paste_enter('http://127.0.0.1:1/nope')
time.sleep(6)
print('A 连接拒绝URL后 窗口存活:', bool(user32.IsWindow(hwnd)), '| 标签数:', sum(1 for h in enum_child() if 3000<=user32.GetDlgCtrlID(h)<4000), '| 还能导航(去B站):')
for h in enum_child():
    t = gettxt(h)
    if 'B站' in t and user32.GetDlgCtrlID(h) >= 5000: user32.SendMessageW(h, 0x00F5, 0, 0); break
time.sleep(5)
print('   恢复URL:', geturl()[:45])

# B 对话框取消
cap_dir = r'D:\AIbrower\MediaEyeBrowser\captures'
before = set(os.listdir(cap_dir))
def find_dlg(timeout=6):
    t0 = time.time()
    while time.time() - t0 < timeout:
        found = []
        def cb(h, l):
            if user32.GetClassNameW(h) == '#32770': found.append(h)
            return True
        user32.EnumWindows(P(cb), 0)
        if found: return found[0]
        time.sleep(0.5)
    return None
def click_btn(cid):
    for h in enum_child():
        if user32.GetDlgCtrlID(h) == cid: user32.SendMessageW(h, 0x00F5, 0, 0); return True
    return False
print('B1 点📷截图...')
click_btn(5110)
dlg = find_dlg()
print('   对话框出现:', bool(dlg))
if dlg:
    user32.SetForegroundWindow(dlg); time.sleep(0.4)
    user32.keybd_event(0x1B,0,0,0); user32.keybd_event(0x1B,0,2,0)
    time.sleep(1.5)
after = set(os.listdir(cap_dir))
print('   Esc 取消后新增文件:', list(after-before) or '无 ✓')
print('B2 点💾保存...')
click_btn(5111)
dlg = find_dlg()
print('   对话框出现:', bool(dlg))
if dlg:
    user32.SetForegroundWindow(dlg); time.sleep(0.4)
    user32.keybd_event(0x1B,0,0,0); user32.keybd_event(0x1B,0,2,0)
    time.sleep(1.5)
print('   Esc 取消后新增文件:', list(set(os.listdir(cap_dir))-before) or '无 ✓')
print('B3 应用正常:', bool(user32.IsWindow(hwnd)), '| URL:', geturl()[:45])
