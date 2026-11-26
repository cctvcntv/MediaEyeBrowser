import ctypes, time, sqlite3, os, glob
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
    else:
        return False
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
    user32.SetForegroundWindow(hwnd); time.sleep(0.3)
    r = R(); user32.GetWindowRect(addr, ctypes.byref(r))
    cx, cy = (r.l+r.r)//2, (r.t+r.b)//2
    user32.SetCursorPos(cx, cy)
    user32.mouse_event(2,0,0,0,0); time.sleep(0.04); user32.mouse_event(4,0,0,0,0)
    user32.mouse_event(2,0,0,0,0); time.sleep(0.04); user32.mouse_event(4,0,0,0,0)
    time.sleep(0.3)
def paste_enter(url):
    set_clipboard(url)
    user32.keybd_event(0x11,0,0,0); user32.keybd_event(0x56,0,0,0)
    user32.keybd_event(0x56,0,2,0); user32.keybd_event(0x11,0,2,0)
    time.sleep(0.4)
    user32.keybd_event(0x0D,0,0,0); user32.keybd_event(0x0D,0,2,0)

# ---- A. 无效 URL（连接拒绝）+ 无法解析域名 容错 ----
focus_addr(); paste_enter('http://127.0.0.1:1/nope')
time.sleep(7)
print('A1 连接拒绝URL → 地址栏:', geturl()[:50], '| 窗口存活:', bool(user32.IsWindow(hwnd)), '| 标签数:', sum(1 for h in enum_child() if 3000<=user32.GetDlgCtrlID(h)<4000))
time.sleep(2)
focus_addr(); paste_enter('http://nonexistent-domain-xyz-98765.invalid/')
time.sleep(9)
print('A2 DNS失败URL → 地址栏:', geturl()[:50], '| 窗口存活:', bool(user32.IsWindow(hwnd)))
# 恢复 B站
for h in enum_child():
    t = gettxt(h)
    if 'B站' in t and user32.GetDlgCtrlID(h) >= 5000: user32.SendMessageW(h, 0x00F5, 0, 0); break
time.sleep(5)
print('A3 恢复后正常:', geturl()[:50])

# ---- B. 保存/截图对话框取消路径（Esc）→ 不产生新文件 ----
cap_dir = r'D:\AIbrower\MediaEyeBrowser\captures'
before = set(os.listdir(cap_dir))
def click_btn(cid):
    for h in enum_child():
        if user32.GetDlgCtrlID(h) == cid:
            user32.SendMessageW(h, 0x00F5, 0, 0); return True
    return False
click_btn(5110)  # 📷 截图 → 弹另存为
time.sleep(2.0)
# 找模态对话框（类 #32770）
dlg = None
def cb(h, l):
    global dlg
    if dlg is None and user32.GetClassNameW(h) == '#32770': dlg = h
    return True
user32.EnumWindows(P(cb), 0)
print('B1 截图对话框出现:', bool(dlg), '类名:', user32.GetClassNameW(dlg) if dlg else '')
if dlg:
    user32.keybd_event(0x1B,0,0,0); user32.keybd_event(0x1B,0,2,0)  # Esc
    time.sleep(1.5)
after = set(os.listdir(cap_dir))
print('B2 Esc 取消后 captures 新增:', list(after - before) or '无（正确）')
click_btn(5111)  # 💾 保存
time.sleep(2.0)
dlg2 = None
def cb2(h, l):
    global dlg2
    if dlg2 is None and user32.GetClassNameW(h) == '#32770': dlg2 = h
    return True
user32.EnumWindows(P(cb2), 0)
print('B3 保存对话框出现:', bool(dlg2))
if dlg2:
    user32.keybd_event(0x1B,0,0,0); user32.keybd_event(0x1B,0,2,0)
    time.sleep(1.5)
after2 = set(os.listdir(cap_dir))
print('B4 Esc 取消后新增:', list(after2 - before) or '无（正确）')
print('B5 应用仍正常:', bool(user32.IsWindow(hwnd)))
