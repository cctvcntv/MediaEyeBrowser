import ctypes, time, subprocess
from ctypes import wintypes
u = ctypes.WinDLL('user32')
u.FindWindowW.restype = wintypes.HWND
u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
hwnd = u.FindWindowW('MediaEyeBrowserClass', None)
def click(cid):
    u.SendMessageW(u.GetDlgItem(hwnd, cid), 0x00F5, 0, 0)
# 开 3 个空白标签
for _ in range(3):
    click(4100)  # ID_TAB_NEW
    time.sleep(1.2)
time.sleep(3.0)
# 统计 msedgewebview2 进程与 browser 进程数（命令行无 --type 的为 browser）
out = subprocess.run(['powershell', '-NoProfile', '-Command',
    'Get-CimInstance Win32_Process -Filter "Name=\'msedgewebview2.exe\'" | '
    'Select-Object -ExpandProperty CommandLine'], capture_output=True, text=True, timeout=30)
lines = [l for l in out.stdout.splitlines() if l.strip()]
browser = [l for l in lines if '--type=' not in l]
renderer = [l for l in lines if '--type=renderer' in l]
gpu = [l for l in lines if '--type=gpu' in l]
print('msedgewebview2 总进程:', len(lines))
print('  browser 进程:', len(browser), '（共享环境应为 1）')
print('  renderer 进程:', len(renderer))
print('  gpu 进程:', len(gpu))
