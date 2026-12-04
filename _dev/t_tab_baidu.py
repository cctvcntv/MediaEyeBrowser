# -*- coding: utf-8 -*-
"""复现「新开的标签（如百度）鼠标移上去闪动」
步骤：启动 → Ctrl+T 开新标签 → open_url 百度 → 鼠标依次悬停「非激活标签」「激活标签」
输出：每段的底色亮度序列、变化帧数、静止期稳定性、以及标签栏截图
用法：MEB_EXE=<exe> python _dev/t_tab_baidu.py
"""
import ctypes, ctypes.wintypes as wt, json, os, subprocess, time
from PIL import ImageGrab

ROOT = r"D:\AIbrower\MediaEyeBrowser"
u = ctypes.WinDLL("user32", use_last_error=True)
g = ctypes.WinDLL("gdi32", use_last_error=True)
u.SetProcessDPIAware()
u.GetDC.restype = wt.HDC; u.GetDC.argtypes = [wt.HWND]
u.ReleaseDC.argtypes = [wt.HWND, wt.HDC]
g.CreateCompatibleDC.restype = wt.HDC; g.CreateCompatibleDC.argtypes = [wt.HDC]
g.CreateCompatibleBitmap.restype = wt.HBITMAP; g.CreateCompatibleBitmap.argtypes = [wt.HDC, ctypes.c_int, ctypes.c_int]
g.SelectObject.restype = wt.HGDIOBJ; g.SelectObject.argtypes = [wt.HDC, wt.HGDIOBJ]
g.BitBlt.argtypes = [wt.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.HDC, ctypes.c_int, ctypes.c_int, wt.DWORD]
g.GetDIBits.argtypes = [wt.HDC, wt.HBITMAP, wt.UINT, wt.UINT, ctypes.c_void_p, ctypes.c_void_p, wt.UINT]
g.DeleteObject.argtypes = [wt.HGDIOBJ]; g.DeleteDC.argtypes = [wt.HDC]


class BIH(ctypes.Structure):
    _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG), ("biPlanes", wt.WORD),
                ("biBitCount", wt.WORD), ("biCompression", wt.DWORD), ("biSizeImage", wt.DWORD),
                ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG), ("biClrUsed", wt.DWORD),
                ("biClrImportant", wt.DWORD)]


class BI(ctypes.Structure):
    _fields_ = [("bmiHeader", BIH), ("bmiColors", wt.DWORD * 3)]


def grab(x, y, w, h):
    hdc = u.GetDC(0); mem = g.CreateCompatibleDC(hdc); bmp = g.CreateCompatibleBitmap(hdc, w, h)
    old = g.SelectObject(mem, bmp)
    g.BitBlt(mem, 0, 0, w, h, hdc, x, y, 0x00CC0020)
    g.SelectObject(mem, old)
    bi = BI(); bi.bmiHeader.biSize = ctypes.sizeof(BIH)
    bi.bmiHeader.biWidth = w; bi.bmiHeader.biHeight = -h
    bi.bmiHeader.biPlanes = 1; bi.bmiHeader.biBitCount = 32
    buf = ctypes.create_string_buffer(w * h * 4)
    g.GetDIBits(mem, bmp, 0, h, buf, ctypes.byref(bi), 0)
    g.DeleteObject(bmp); g.DeleteDC(mem); u.ReleaseDC(0, hdc)
    return buf.raw


class KBD(ctypes.Structure):
    _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD), ("time", wt.DWORD),
                ("dwExtraInfo", ctypes.c_ulonglong)]


class UN(ctypes.Union):
    _fields_ = [("ki", KBD)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wt.DWORD), ("u", UN)]


u.SendInput.argtypes = [wt.UINT, ctypes.POINTER(INPUT), ctypes.c_int]


def key(vk, up=False):
    i = INPUT(); i.type = 1; i.u.ki.wVk = vk; i.u.ki.dwFlags = 2 if up else 0
    u.SendInput(1, ctypes.byref(i), ctypes.sizeof(INPUT))


def ctrl_t():
    key(0x11); time.sleep(.04); key(0x54); time.sleep(.04)
    key(0x54, True); time.sleep(.04); key(0x11, True); time.sleep(1.2)


def find():
    out = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(h, l):
        c = ctypes.create_unicode_buffer(128); u.GetClassNameW(h, c, 128)
        if c.value == "MediaEyeBrowserClass" and u.IsWindowVisible(h):
            r = wt.RECT(); u.GetWindowRect(h, ctypes.byref(r))
            if r.right - r.left > 800:
                out.append((h, r))
        return True
    u.EnumWindows(cb, 0)
    return out[0] if out else (None, None)


EXE = os.environ.get("MEB_EXE", os.path.join(ROOT, "MediaEyeBrowser.exe"))
subprocess.run(["powershell", "-Command",
                "Get-Process MediaEyeBrowser -ErrorAction SilentlyContinue | Stop-Process -Force"],
               capture_output=True)
time.sleep(2)
subprocess.Popen([EXE], cwd=os.path.dirname(EXE))
h = None
for _ in range(60):
    time.sleep(0.5)
    h, r = find()
    if h:
        break
u.SetWindowPos(h, -1, 0, 0, 0, 0, 1 | 2); u.SetForegroundWindow(h); time.sleep(9)

ctl = os.path.join(os.path.dirname(EXE), "_dev", "panel_cmd.json")
ctrl_t()                                     # 新标签（百度）
try:
    open(ctl, "w", encoding="utf-8").write(json.dumps(
        {"cmd": "open_url", "params": {"url": "https://www.baidu.com/"}}, ensure_ascii=False))
    u.PostMessageW(h, 0x8000 + 21, 0, 0)
except Exception as e:
    print("命令通道不可用:", e)
time.sleep(7)                                # 等加载完（去掉 loading 动画干扰）

W, H = 700, 80
tag = os.environ.get("TAG", "x")
ImageGrab.grab(bbox=(r.left, r.top, r.left + W, r.top + H), all_screens=True).save(
    os.path.join(ROOT, "_dev", "baidu_%s_bar.png" % tag))


def lum_region(raw, reg, w=W):
    x0, y0, x1, y1 = reg; s = n = 0
    for y in range(y0, y1, 2):
        for x in range(x0, x1, 2):
            o = (y * w + x) * 4
            s += 0.299 * raw[o + 2] + 0.587 * raw[o + 1] + 0.114 * raw[o]; n += 1
    return s / max(1, n)


def unstable(frames, reg, w=W):
    """帧序列相对最后一帧的差异像素数（越大越闪）"""
    final = frames[-1]
    out = []
    for f in frames:
        n = 0
        for y in range(reg[1], reg[3]):
            for x in range(reg[0], reg[2]):
                o = (y * w + x) * 4
                if abs(f[o] - final[o]) > 10 or abs(f[o + 1] - final[o + 1]) > 10:
                    n += 1
        out.append(n)
    return out


def probe(label, hx, region):
    u.SetCursorPos(r.left + 1500, r.top + 700); time.sleep(0.7)
    idle = grab(r.left, r.top, W, H)
    u.SetCursorPos(r.left + hx, r.top + 32)
    frames = []
    t0 = time.time()
    while time.time() - t0 < 0.5:
        frames.append(grab(r.left, r.top, W, H))
    time.sleep(0.5)
    tail = [grab(r.left, r.top, W, H) for _ in range(6)]
    seq = [lum_region(f, region) for f in frames]
    st = max(sum(1 for i in range(0, len(tail[k]), 4)) if False else 0 for k in range(1))  # 占位
    still = 0
    for i in range(1, len(tail)):
        still = max(still, sum(1 for k in range(0, len(tail[i]), 4)
                               if abs(tail[i][k] - tail[i - 1][k]) > 10))
    print("\n[%s] 悬停 x=%d" % (label, hx))
    print("  idle=%.1f hot=%.1f 差=%+.1f" % (lum_region(idle, region), seq[-1], seq[-1] - lum_region(idle, region)))
    print("  亮度序列: " + " ".join("%.0f" % v for v in seq))
    print("  静止期变化像素: %d" % still)
    print("  帧间不稳定度(相对末帧): " + " ".join(str(v) for v in unstable(frames, region)))
    ImageGrab.grab(bbox=(r.left, r.top, r.left + 520, r.top + 70), all_screens=True).save(
        os.path.join(ROOT, "_dev", "baidu_%s_%s.png" % (tag, label)))


probe("tab1_workbench", 120, (30, 20, 150, 55))
probe("tab2_baidu", 330, (250, 20, 360, 55))
print("\n截图已存 _dev/baidu_%s_*.png" % tag)
