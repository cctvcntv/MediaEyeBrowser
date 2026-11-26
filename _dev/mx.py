# -*- coding: utf-8 -*-
# mobile crash matrix: 起 app → (可选 打开默认页→) 发 WM_COMMAND 新标签 → 轮询存活 25s
import ctypes, subprocess, sys, time
from ctypes import wintypes as wt

def set_ini_mobile(on):
    s = open('mediaeye.ini', encoding='utf-8').read()
    import re
    s = re.sub(r'mobile_emu=\d', 'mobile_emu=%d' % (1 if on else 0), s)
    open('mediaeye.ini', 'w', encoding='utf-8', newline='').write(s)

def run(mobile):
    set_ini_mobile(mobile)
    p = subprocess.Popen(['powershell', '-NoProfile', '-Command',
        "$p = Start-Process -FilePath 'D:\\AIbrower\\MediaEyeBrowser\\MediaEyeBrowser.exe' -WorkingDirectory 'D:\\AIbrower\\MediaEyeBrowser' -PassThru; Start-Sleep -Seconds 8; if ($p.HasExited) { 'DEAD' } else { 'UP'; $p.Id }"],
        stdout=subprocess.PIPE, text=True)
    out = p.communicate(timeout=40)[0].strip().split()
    if out[0] != 'UP':
        print('mobile=%d -> app failed to start' % mobile)
        return
    pid = int(out[1])
    time.sleep(1)
    # 定位主窗口
    u = ctypes.WinDLL('user32')
    u.EnumWindows.restype = ctypes.c_bool
    u.GetWindowThreadProcessId.restype = wt.DWORD
    u.IsWindowVisible.restype = ctypes.c_bool
    hw = []
    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def cb(h, l):
        pp = wt.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(pp))
        if pp.value == pid and u.IsWindowVisible(h): hw.append(h)
        return True
    u.EnumWindows(cb, 0)
    if not hw:
        print('mobile=%d -> window not found' % mobile)
        subprocess.run(['powershell', '-NoProfile', '-Command',
                        'Get-Process MediaEyeBrowser -ErrorAction SilentlyContinue | Stop-Process -Force'])
        return
    h = hw[0]
    u.PostMessageW(h, 0x0111, 1007, 0)  # 新标签页
    ok = True
    for i in range(5):
        time.sleep(5)
        alive = subprocess.run(['powershell', '-NoProfile', '-Command',
                                '[bool](Get-Process -Id %d -ErrorAction SilentlyContinue)' % pid],
                               capture_output=True, text=True).stdout.strip()
        if alive.lower() != 'true':
            ok = False
            print('mobile=%d -> DEAD at ~%ds after new-tab' % (mobile, (i + 1) * 5))
            break
    if ok:
        print('mobile=%d -> ALIVE 25s after new-tab' % mobile)
    subprocess.run(['powershell', '-NoProfile', '-Command',
                    'Get-Process MediaEyeBrowser -ErrorAction SilentlyContinue | Stop-Process -Force'])

run(0)
time.sleep(2)
run(1)
