import ctypes, time, sqlite3, subprocess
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
# 真实键盘输入（SendInput unicode）
def send_keys(s):
    for ch in s:
        if ch == ':': user32.keybd_event(0xBA, 0, 0, 0); user32.keybd_event(0xBA, 0, 2, 0); continue
        if ch == '/': user32.keybd_event(0xBF, 0, 0, 0); user32.keybd_event(0xBF, 0, 2, 0); continue
        if ch == '.': user32.keybd_event(0xBE, 0, 0, 0); user32.keybd_event(0xBE, 0, 2, 0); continue
        u = ctypes.create_unicode_buffer(ch)
        class KI(ctypes.Structure):
            _fields_ = [('type', ctypes.c_ulong), ('wVk', ctypes.c_ushort), ('wScan', ctypes.c_ushort),
                        ('dwFlags', ctypes.c_ulong), ('time', ctypes.c_ulong), ('dwExtraInfo', ctypes.POINTER(ctypes.c_ulong))]
        arr = (KI * 2)()
        arr[0].type = 1; arr[0].wScan = ord(ch); arr[0].dwFlags = 4   # KEYEVENTF_UNICODE
        arr[1].type = 1; arr[1].wScan = ord(ch); arr[1].dwFlags = 4 | 2
        user32.SendInput(2, arr, ctypes.sizeof(KI))
        time.sleep(0.02)
# 点地址栏（双击全选）
addr = None
for h in enum_child():
    if user32.GetDlgCtrlID(h) == 2010: addr = h; break
class R(ctypes.Structure):
    _fields_ = [('l', ctypes.c_long), ('t', ctypes.c_long), ('r', ctypes.c_long), ('b', ctypes.c_long)]
user32.SetForegroundWindow(hwnd); time.sleep(0.3)
r = R(); user32.GetWindowRect(addr, ctypes.byref(r))
cx, cy = (r.l + r.r)//2, (r.t + r.b)//2
user32.SetCursorPos(cx, cy)
user32.mouse_event(2,0,0,0,0); time.sleep(0.03); user32.mouse_event(4,0,0,0,0)
user32.mouse_event(2,0,0,0,0); time.sleep(0.03); user32.mouse_event(4,0,0,0,0)  # 双击全选
time.sleep(0.3)
# 全选后直接输新地址
send_keys('http://127.0.0.1:1/')
time.sleep(0.3)
user32.keybd_event(0x0D,0,0,0); user32.keybd_event(0x0D,0,2,0)  # Enter
time.sleep(8)
u1 = geturl()
print('无效URL导航后:', u1[:60], '| 窗口存活:', bool(user32.IsWindow(hwnd)), '| 标签数:', sum(1 for h in enum_child() if 3000<=user32.GetDlgCtrlID(h)<4000))
# 用收藏 B站 恢复
for h in enum_child():
    t = gettxt(h)
    if 'B站' in t and user32.GetDlgCtrlID(h) >= 5000: user32.SendMessageW(h, 0x00F5, 0, 0); break
time.sleep(6)
print('恢复后:', geturl()[:50])

# ---- 性能采样：运行中 CPU/内存/句柄（60s 浏览+采集） ----
import psutil
proc = None
for p in psutil.process_iter(['name']):
    if p.info['name'] == 'MediaEyeBrowser.exe': proc = p
if not proc:
    print('psutil 找不到进程，用 tasklist'); 
else:
    proc.cpu_percent(None)
    samples = []
    for i in range(6):
        time.sleep(10)
        try:
            samples.append((proc.memory_info().rss/1048576, proc.cpu_percent(None), proc.num_handles()))
        except Exception as e:
            print('采样失败', e)
    print('60s 采样(内存MB, CPU%, 句柄):')
    for s in samples: print('  ', '%.0f' % s[0], '%.1f' % s[1], s[2])
    if len(samples) >= 2:
        print('内存增量: %+.1f MB' % (samples[-1][0]-samples[0][0]))
