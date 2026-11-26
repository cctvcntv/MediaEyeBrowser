import ctypes, time, sqlite3
from ctypes import wintypes
ctypes.WinDLL('shcore').SetProcessDpiAwareness(2)
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
ME = u.FindWindowW(None, 'MediaEye 全网媒体智能监测')

def front():
    for _ in range(4):
        u.keybd_event(0x12, 0, 0, 0); u.keybd_event(0x12, 0, 2, 0); time.sleep(0.1)
        u.SetForegroundWindow(ME); time.sleep(0.3)
        if u.GetForegroundWindow() == ME: return True
    return False

def mouse_down(x, y):
    u.SetCursorPos(x, y); time.sleep(0.25)
    u.mouse_event(0x0002, 0, 0, 0, 0)  # left down

def mouse_move(x, y, wait=0.06):
    u.SetCursorPos(x, y); time.sleep(wait)

def mouse_up(x, y):
    u.SetCursorPos(x, y); time.sleep(0.2)
    u.mouse_event(0x0004, 0, 0, 0, 0)  # left up
    time.sleep(1.0)

front()
db = sqlite3.connect('mediaeye.db')
before = db.execute('SELECT COUNT(*) FROM alerts').fetchone()[0]
last = db.execute('SELECT id FROM alerts ORDER BY id DESC LIMIT 1').fetchone()
db.close()
print('拖前总数:', before, '最后id:', last)

# 源：页面链接（物理像素；截图来自 PrintWindow 3840x2300）
# 百度热搜左侧榜单第一条文字链接 ≈ (150,150) 物理 —— 但为提升命中 <a> 概率，用页面顶部导航链接区域尝试多候选
cands = [(150, 150), (260, 150), (150, 290), (700, 300)]
# 目标：右栏预警列表（物理 x≈3560, y≈1700）
tx, ty = 3560, 1700

ok = False
for (sx, sy) in cands:
    mouse_down(sx, sy)
    # 先小幅移动触发 drag 识别，再分步移动
    for i in range(1, 41):
        x = sx + int((tx - sx) * i / 40)
        y = sy + int((ty - sy) * i / 40)
        mouse_move(x, y, 0.05)
    mouse_up(tx, ty)
    time.sleep(1.0)
    db = sqlite3.connect('mediaeye.db')
    n = db.execute('SELECT COUNT(*) FROM alerts').fetchone()[0]
    db.close()
    if n > before:
        print(f'候选 {(sx,sy)} 拖入成功! 总数 {before} -> {n}')
        ok = True
        break
    else:
        print(f'候选 {(sx,sy)} 无变化')
print('拖拽结果:', '成功' if ok else '失败')
