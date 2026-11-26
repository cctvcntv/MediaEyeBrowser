import ctypes, time
user32 = ctypes.windll.user32
P = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
class RECT(ctypes.Structure):
    _fields_ = [('l', ctypes.c_long), ('t', ctypes.c_long), ('r', ctypes.c_long), ('b', ctypes.c_long)]
class POINT(ctypes.Structure):
    _fields_ = [('x', ctypes.c_long), ('y', ctypes.c_long)]

hwnd = user32.FindWindowW('MediaEyeBrowserClass', None)
print('hwnd:', hwnd)
rc = RECT(); user32.GetWindowRect(hwnd, ctypes.byref(rc))
print('当前窗口 rect: %d,%d %dx%d (物理屏 1536x960)' % (rc.l, rc.t, rc.r-rc.l, rc.b-rc.t))
scrW, scrH = 1536, 960
# 物理/逻辑判定：unaware(虚拟化)时 rect 会按 DPI 缩放(250% → 1/2.5)
# 940x600 最小窗口若显示为 376x240 附近 → 虚拟化；若 940x600 → DPI aware
print('若为 unaware 虚拟化：最小窗口应为 ~%.0fx%.0f' % (940/2.5, 600/2.5))

def enum_child(hwnd):
    out = []
    user32.EnumChildWindows(hwnd, P(lambda h, l: (out.append(h), True)[1]), 0)
    return out
def gettxt(h):
    t = ctypes.create_unicode_buffer(128)
    user32.GetWindowTextW(h, t, 128)
    return t.value

# 键盘：Tab 焦点测试
user32.SetForegroundWindow(hwnd)
time.sleep(0.4)
f0 = user32.GetFocus()
print('初始焦点(0=无):', f0)
# 模拟 Tab ×5
for i in range(5):
    user32.keybd_event(0x09, 0, 0, 0); user32.keybd_event(0x09, 0, 2, 0)
    time.sleep(0.15)
    f = user32.GetFocus()
    cid = user32.GetDlgCtrlID(f) if f else -1
    print('Tab%d 焦点 cid=%d txt=%s' % (i+1, cid, gettxt(f) if f else ''))

# Ctrl+D 快捷键（注册热键，全局）→ 面板应弹出收藏预填
user32.keybd_event(0x11, 0, 0, 0)
user32.keybd_event(0x44, 0, 0, 0)
user32.keybd_event(0x44, 0, 2, 0)
user32.keybd_event(0x11, 0, 2, 0)
time.sleep(1.2)
print('Ctrl+D 已发送（面板应显示收藏预填）')

# 窗口缩放：改大 200px 看控件跟随（截屏前记录 5111 位置变化）
def btn_rect(cid):
    for h in enum_child(hwnd):
        if user32.GetDlgCtrlID(h) == cid:
            r = RECT(); user32.GetWindowRect(h, ctypes.byref(r))
            return r
    return None
r0 = btn_rect(5111)  # 保存按钮
print('缩放前 保存按钮 屏幕 rect:', (r0.l, r0.r) if r0 else None)
# 窗口加宽 200（用 MoveWindow 模拟边缘拖拽）
rc2 = RECT(); user32.GetWindowRect(hwnd, ctypes.byref(rc2))
user32.MoveWindow(hwnd, rc2.l, rc2.t, rc2.r-rc2.l+200, rc2.b-rc2.t, True)
time.sleep(0.8)
r1 = btn_rect(5111)
print('加宽200后 保存按钮 rect:', (r1.l, r1.r) if r1 else None)
print('按钮右移量: %d px (期望≈200，贴右缘)' % ((r1.l - r0.l) if r0 and r1 else -1))
rc3 = RECT(); user32.GetWindowRect(hwnd, ctypes.byref(rc3))
print('窗口现宽:', rc3.r-rc3.l)
# 缩回原尺寸
user32.MoveWindow(hwnd, rc3.l, rc3.t, rc3.r-rc3.l-200, rc3.b-rc3.t, True)
time.sleep(0.8)

# 最大化几何与任务栏
user32.ShowWindow(hwnd, 3)  # SW_MAXIMIZE
time.sleep(1.2)
rcm = RECT(); user32.GetWindowRect(hwnd, ctypes.byref(rcm))
print('最大化 rect: %d,%d %dx%d 底=%d (工作区底应≤屏高-任务栏高)' % (rcm.l, rcm.t, rcm.r-rcm.l, rcm.b-rcm.t, rcm.b))
user32.ShowWindow(hwnd, 9)  # 还原
time.sleep(1.0)

# 最小尺寸约束：尝试缩到 500x400
rc4 = RECT(); user32.GetWindowRect(hwnd, ctypes.byref(rc4))
user32.MoveWindow(hwnd, rc4.l, rc4.t, 500, 400, True)
time.sleep(0.6)
rc5 = RECT(); user32.GetWindowRect(hwnd, ctypes.byref(rc5))
print('尝试缩到500x400 → 实际 %dx%d（期望被钳到≥940x600）' % (rc5.r-rc5.l, rc5.b-rc5.t))
