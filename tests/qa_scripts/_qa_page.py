import ctypes, time, sqlite3
from ctypes import wintypes
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
DB = r'D:\AIbrower\MediaEyeBrowser\mediaeye.db'
hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
def kids(h):
    out = []
    u.EnumChildWindows(h, EnumProc(lambda hh, l: (out.append(hh), True)[1]), 0)
    return out
def gettxt(h):
    b = ctypes.create_unicode_buffer(64)
    u.GetWindowTextW(h, b, 64)
    return b.value
# 注入 25 条测试预警（带 url 与不带混合）验证分页/链接
db = sqlite3.connect(DB)
base = db.execute('SELECT COUNT(*) FROM alerts').fetchone()[0]
for i in range(25):
    db.execute("INSERT INTO alerts(platform,title,author,sentiment,note,time,url) VALUES(?,?,?,?,?,?,?)",
               ('bilibili', '分页测试预警条目 %02d' % i, 'qa', '中性', 'QA分页验证', '2026-09-03 21:00',
                ('https://www.bilibili.com/video/qa%d' % i) if i % 2 == 0 else ''))
db.commit(); db.close()
print('注入 25 条测试预警，当前总数:', base + 25)
# 打开工作台 → 点预警信息栏目（面板 nav 第二项 alerts —— 需工作台模式）
def has_work():
    return any(5000 <= u.GetDlgCtrlID(h) < 5100 and '工作台' in gettxt(h) for h in kids(hwnd))
for h in kids(hwnd):
    t = gettxt(h)
    if '工作台' in t and 5000 <= u.GetDlgCtrlID(h) < 5100:
        u.SendMessageW(h, 0x00F5, 0, 0); break
time.sleep(3)
# 面板导航 alerts 在左侧 ~第二项（y≈150）：真实点击（nav 项坐标估算：左栏 x~90, 项高~38 从 ~120 起, 顺序 工作台/browse/预警）
u.SetForegroundWindow(hwnd)
u.SetCursorPos(95, 205); time.sleep(0.4)
u.mouse_event(2, 0, 0, 0, 0); time.sleep(0.05); u.mouse_event(4, 0, 0, 0, 0)
time.sleep(1.8)
# 截屏主体区判断表格渲染（有行白底 + 深色文字）
from PIL import ImageGrab
img = ImageGrab.grab((230, 120, 1380, 880))
img.save(r'D:\AIbrower\MediaEyeBrowser\tests\reports\qa_alerts_page.png')
px = img.load()
w, h = img.size
white = sum(1 for yy in range(0, h, 6) for xx in range(0, w, 6) if sum(px[xx, yy]) > 690)
dark = sum(1 for yy in range(0, h, 6) for xx in range(0, w, 6) if sum(px[xx, yy]) < 400)
print('面板区域白像素占比 %.0f%% 深色 %.0f%%（表格+文字渲染迹象）' % (100*white/(len(range(0,h,6))*len(range(0,w,6))), 100*dark/(len(range(0,h,6))*len(range(0,w,6)))))
# 清空测试数据
db = sqlite3.connect(DB)
db.execute("DELETE FROM alerts WHERE note='QA分页验证'")
db.commit()
print('测试预警已清理，剩余:', db.execute('SELECT COUNT(*) FROM alerts').fetchone()[0])
db.close()
