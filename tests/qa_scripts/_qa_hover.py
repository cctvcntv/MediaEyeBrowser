import ctypes, time
from PIL import ImageGrab
user32 = ctypes.windll.user32
P = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
hwnd = user32.FindWindowW('MediaEyeBrowserClass', None)
# 切工作台（若在浏览）→ 直接截当前整窗
user32.ShowWindow(hwnd, 9)
user32.SetForegroundWindow(hwnd)
time.sleep(1.2)
img = ImageGrab.grab((0, 0, 1440, 920))
img.save(r'D:\AIbrower\MediaEyeBrowser\tests\reports\qa_ui_full.png')
print('整窗截图保存 qa_ui_full.png')

# hover 验证：收藏栏 B站按钮（5000+ 含 B站）
def enum_child():
    out = []
    user32.EnumChildWindows(hwnd, P(lambda h, l: (out.append(h), True)[1]), 0)
    return out
def gettxt(h):
    t = ctypes.create_unicode_buffer(128)
    user32.GetWindowTextW(h, t, 128)
    return t.value
target = None
for h in enum_child():
    cid = user32.GetDlgCtrlID(h)
    t = gettxt(h)
    if cid >= 5000 and cid < 5100 and t.strip():
        target = (h, t); break
print('收藏项样本:', target[1] if target else None)
if target:
    h, t = target
    rc = ctypes.wintypes.RECT if hasattr(ctypes, 'wintypes') else None
    class R(ctypes.Structure):
        _fields_ = [('l', ctypes.c_long), ('t', ctypes.c_long), ('r', ctypes.c_long), ('b', ctypes.c_long)]
    r = R(); user32.GetWindowRect(h, ctypes.byref(r))
    # 鼠标移入中心
    cx, cy = (r.l + r.r)//2, (r.t + r.b)//2
    user32.SetCursorPos(cx, cy)
    time.sleep(0.6)
    img2 = ImageGrab.grab((r.l-2, r.t-2, r.r+2, r.b+2))
    img2.save(r'D:\AIbrower\MediaEyeBrowser\tests\reports\qa_hover_item.png')
    # 采样中心 vs 角落颜色（hover 底色应比普通浅/带主色混染）
    px = img2.load()
    c_center = px[img2.width//2, img2.height//2]
    c_corner = px[2, 2]
    print('收藏项 hover 中心色:', c_center, '角部色:', c_corner, '→ 有差=%s' % (c_center != c_corner))
    user32.SetCursorPos(600, 500)  # 移开
    time.sleep(0.3)

# 工具栏图标按钮文字核查（💾/📷 应为纯图标 1 字符）
for h in enum_child():
    cid = user32.GetDlgCtrlID(h)
    if cid in (5110, 5111):
        t = gettxt(h)
        print('按钮 %d 文本: [%s] 长度=%d' % (cid, t, len(t)))
