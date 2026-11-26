import ctypes, time, sqlite3
from ctypes import wintypes
from PIL import ImageGrab
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
# 切工作台模式（面板）看导航
u.ShowWindow(hwnd, 9)
u.SetForegroundWindow(hwnd)
time.sleep(1.2)
# 面板导航栏在窗口左 ~200px，高亮项（平台首页 第一项 y~120）
img = ImageGrab.grab((0, 0, 1440, 920))
img.save(r'D:\AIbrower\MediaEyeBrowser\tests\reports\qa_console_underline.png')
# 清理测试敏感词
db = sqlite3.connect(r'D:\AIbrower\MediaEyeBrowser\mediaeye.db')
r1 = db.execute("DELETE FROM keywords WHERE word IN ('AI全民制作人','蜜雪冰城','美妆穿搭')").rowcount
db.commit()
kw = db.execute('SELECT word,type FROM keywords').fetchall()
db.close()
print('清理测试词:', r1, '条 | 现存词库:', kw)
print('截图已存 qa_console_underline.png')
