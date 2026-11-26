# -*- coding: utf-8 -*-
"""p129: 验证「实时信息列表」与「预警信息列表」样式一致
判据（真实控件查询，不靠肉眼）：
  1) 三列列宽完全相同（LVM_GETCOLUMNWIDTH）
  2) 扩展样式相同（LVS_EX_FULLROWSELECT|GRIDLINES|DOUBLEBUFFER）
  3) 字体相同（WM_GETFONT → LOGFONT 高度）
  4) 两列表高度/宽度布局由同一套 SetLayout 计算（仅高度不同，属版面分工）
"""
import ctypes
import ctypes.wintypes as wt
import json
import os
import subprocess
import time

u32 = ctypes.windll.user32
g32 = ctypes.windll.gdi32
u32.SetProcessDPIAware()
ROOT = r'D:\AIbrower\MediaEyeBrowser'
CMD = os.path.join(ROOT, '_dev', 'panel_cmd.json')

LVM_FIRST = 0x1000
LVM_GETCOLUMNWIDTH = LVM_FIRST + 29
LVM_GETEXTENDEDLISTVIEWSTYLE = LVM_FIRST + 54

subprocess.run(['powershell', '-NoProfile', '-Command',
                'Get-Process MediaEyeBrowser -ErrorAction SilentlyContinue | Stop-Process -Force'],
               capture_output=True)
time.sleep(2)
env = dict(os.environ, MEB_TEST_PANEL_CMD='1')
subprocess.Popen([os.path.join(ROOT, 'MediaEyeBrowser.exe')], cwd=ROOT, env=env)
t0 = time.time()
hwnd = 0
while time.time() - t0 < 25:
    hwnd = u32.FindWindowW('MediaEyeBrowserClass', None)
    if hwnd:
        break
    time.sleep(0.2)
print('window', hwnd, '%.1fs' % (time.time() - t0))
time.sleep(6)

# 展开右栏（信息流开关）
u32.SendMessageW(hwnd, 0x0111, (5090 & 0xFFFF) | (0 << 16), 0)   # WM_COMMAND, ID_BM_MANAGE, BN_CLICKED
time.sleep(3.0)

found = {}


def enum(h, _):
    cid = u32.GetDlgCtrlID(h)
    if cid in (6101, 6102):
        found[cid] = h
    return True


WNDENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
child = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)(enum)
u32.EnumChildWindows(hwnd, child, 0)
print('找到列表控件:', sorted(found.keys()) or '无')
if 6101 not in found or 6102 not in found:
    raise SystemExit('列表控件未找到（右栏可能未展开）')

# 字体
class LOGFONTW(ctypes.Structure):
    _fields_ = [('lfHeight', wt.LONG), ('lfWidth', wt.LONG), ('lfEscapement', wt.LONG),
                ('lfOrientation', wt.LONG), ('lfWeight', wt.LONG), ('lfItalic', ctypes.c_byte),
                ('lfUnderline', ctypes.c_byte), ('lfStrikeOut', ctypes.c_byte),
                ('lfCharSet', ctypes.c_byte), ('lfOutPrecision', ctypes.c_byte),
                ('lfClipPrecision', ctypes.c_byte), ('lfQuality', ctypes.c_byte),
                ('lfPitchAndFamily', ctypes.c_byte), ('lfFaceName', ctypes.c_wchar * 32)]

info = {}
for cid, name in ((6101, '实时信息'), (6102, '预警信息')):
    h = found[cid]
    cols = [u32.SendMessageW(h, LVM_GETCOLUMNWIDTH, i, 0) for i in range(3)]
    ex = u32.SendMessageW(h, LVM_GETEXTENDEDLISTVIEWSTYLE, 0, 0)
    hf = u32.SendMessageW(h, 0x0031, 0, 0)          # WM_GETFONT
    lf = LOGFONTW()
    g32.GetObjectW(hf, ctypes.sizeof(lf), ctypes.byref(lf))
    r = wt.RECT()
    u32.GetWindowRect(h, ctypes.byref(r))
    info[cid] = {'name': name, 'cols': cols, 'ex': ex, 'font_h': lf.lfHeight,
                 'face': lf.lfFaceName, 'w': r.right - r.left, 'h': r.bottom - r.top}
    print('%s: 列宽=%s 扩展样式=0x%X 字体=%s/%d 尺寸=%dx%d'
          % (name, cols, ex, lf.lfFaceName, lf.lfHeight, r.right - r.left, r.bottom - r.top))

a, b = info[6101], info[6102]
ok = True
if a['cols'] != b['cols']:
    ok = False
    print('FAIL 列宽不一致: %s vs %s' % (a['cols'], b['cols']))
if a['ex'] != b['ex']:
    ok = False
    print('FAIL 扩展样式不一致: 0x%X vs 0x%X' % (a['ex'], b['ex']))
if (a['font_h'], a['face']) != (b['font_h'], b['face']):
    ok = False
    print('FAIL 字体不一致: %s/%d vs %s/%d' % (a['face'], a['font_h'], b['face'], b['font_h']))
if a['w'] != b['w']:
    ok = False
    print('FAIL 宽度不一致: %d vs %d' % (a['w'], b['w']))
print('RESULT:', 'PASS 实时信息列表样式与预警列表一致' if ok else 'FAIL')
