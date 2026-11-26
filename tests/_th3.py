import ctypes, time
from ctypes import wintypes
ctypes.WinDLL('shcore').SetProcessDpiAwareness(2)
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
ME = u.FindWindowW(None, 'MediaEye 全网媒体智能监测')

def front():
    for _ in range(3):
        u.keybd_event(0x12, 0, 0, 0)   # ALT down
        u.keybd_event(0x12, 0, 2, 0)   # ALT up (解锁前台切换限制)
        time.sleep(0.1)
        u.ShowWindow(ME, 5)
        u.SetForegroundWindow(ME)
        time.sleep(0.4)
        if u.GetForegroundWindow() == ME:
            print('前台 OK'); return True
    print('前台失败, fg=', u.GetForegroundWindow()); return False

def click(cx, cy):
    u.SetCursorPos(cx, cy); time.sleep(0.12)
    u.mouse_event(0x0002,0,0,0,0); time.sleep(0.04)
    u.mouse_event(0x0004,0,0,0,0); time.sleep(1.0)

if not front():
    raise SystemExit
# 系统设置：窗口全屏(逻辑1536x920)，侧边栏导航项约从 120 到 860 逻辑均分 10 项
# 项目列表：平台首页/自动浏览/预警信息/账号中心/任务中心/智能分析/监控设置/我的收藏/浏览历史/系统设置
# 系统设置 = 第 10 项 → y ≈ 120 + 9*(860-120)/9.4 均分估算
# 实际导航区可能不满整高。扫多点：从 y=700 到 830
for yy_log in (760, 790, 820, 845):
    if u.GetForegroundWindow() != ME: front()
    click(int(150*2.5), int(yy_log*2.5))
    time.sleep(0.5)
print('done')
