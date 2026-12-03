# -*- coding: utf-8 -*-
"""verify_p252e: 打包后闭环验证 —— 浏览器自动拉起冻结版 MiniMT.exe 并翻译"""
import ctypes, ctypes.wintypes as wt, os, subprocess, sys, time

ROOT = r"D:\AIbrower\MediaEyeBrowser"
INI, EXE = os.path.join(ROOT, "mediaeye.ini"), os.path.join(ROOT, "MediaEyeBrowser.exe")
OUT = os.path.join(ROOT, "_dev")
PAGE = "http://127.0.0.1:18461/mt_page.html"
ID_ADDR_EDIT, ID_BTN_TRANS = 2010, 5115

try:
    ctypes.WinDLL("shcore").SetProcessDpiAwareness(2)
except Exception:
    pass
u = ctypes.WinDLL("user32", use_last_error=True)


def ini_set(d):
    lines = open(INI, "rb").read().decode("utf-8", "replace").splitlines()
    seen, out = set(), []
    for ln in lines:
        k = ln.split("=", 1)[0].strip() if "=" in ln else None
        if k in d:
            out.append("%s=%s" % (k, d[k])); seen.add(k)
        else:
            out.append(ln)
    for k, v in d.items():
        if k not in seen:
            out.append("%s=%s" % (k, v))
    open(INI, "wb").write(("\r\n".join(out) + "\r\n").encode("utf-8"))


def win(pid):
    hits = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(h, l):
        p = wt.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value == pid and u.IsWindowVisible(h):
            r = wt.RECT(); u.GetWindowRect(h, ctypes.byref(r))
            if r.right - r.left > 800 and r.bottom - r.top > 600:
                hits.append(h)
        return True
    u.EnumWindows(cb, 0)
    return hits[0] if hits else None


def grab(h, name):
    from PIL import ImageGrab
    u.SetWindowPos(h, -1, 0, 0, 0, 0, 1 | 2); u.SetForegroundWindow(h); time.sleep(0.9)
    r = wt.RECT(); u.GetWindowRect(h, ctypes.byref(r))
    img = ImageGrab.grab()
    full = img.crop((max(0, r.left), max(0, r.top), min(img.width, r.right), min(img.height, r.bottom)))
    full.save(os.path.join(OUT, name))
    print("  截图", name, full.size)


def nav(h):
    e = u.GetDlgItem(h, ID_ADDR_EDIT); r = wt.RECT(); u.GetWindowRect(e, ctypes.byref(r))
    u.SetForegroundWindow(h); time.sleep(0.3)
    u.SetCursorPos((r.left + r.right) // 2, (r.top + r.bottom) // 2); time.sleep(0.15)
    u.mouse_event(2, 0, 0, 0, 0); u.mouse_event(4, 0, 0, 0, 0); time.sleep(0.35)
    u.keybd_event(0x11, 0, 0, 0); u.keybd_event(0x41, 0, 0, 0)
    u.keybd_event(0x41, 0, 2, 0); u.keybd_event(0x11, 0, 2, 0); time.sleep(0.2)
    for ch in PAGE:
        u.PostMessageW(e, 0x0102, ord(ch), 0); time.sleep(0.012)
    time.sleep(0.3)
    u.PostMessageW(e, 0x0100, 0x0D, 0); u.PostMessageW(e, 0x0101, 0x0D, 0)


def click(h, t):
    r = wt.RECT(); u.GetWindowRect(t, ctypes.byref(r))
    u.SetForegroundWindow(h); time.sleep(0.3)
    u.SetCursorPos((r.left + r.right) // 2, (r.top + r.bottom) // 2); time.sleep(0.15)
    u.mouse_event(2, 0, 0, 0, 0); u.mouse_event(4, 0, 0, 0, 0); time.sleep(0.3)


def procs(name):
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq %s" % name, "/FO", "CSV", "/NH"],
                         capture_output=True, text=True, errors="replace").stdout
    return [l for l in out.splitlines() if name.lower() in l.lower()]


def port_listening(port):
    out = subprocess.run(["powershell", "-Command",
                          "(Get-NetTCPConnection -LocalPort %d -State Listen -ErrorAction SilentlyContinue | Measure-Object).Count" % port],
                         capture_output=True, text=True).stdout.strip()
    return out not in ("", "0")


# 清理
subprocess.run(["powershell", "-Command",
                "Get-Process MediaEyeBrowser,MiniMT -ErrorAction SilentlyContinue | Stop-Process -Force"],
               capture_output=True)
time.sleep(2)
print("清理后 18460 监听:", port_listening(18460), "| MiniMT 进程:", procs("MiniMT.exe"))

ini_set({"default_tab": PAGE, "translate_on": "0", "translate_auto": "0"})
p = subprocess.Popen([EXE], cwd=ROOT)
h = None
for _ in range(60):
    time.sleep(0.5)
    h = win(p.pid)
    if h:
        break
print("浏览器 hwnd", h)
time.sleep(7)
nav(h)
time.sleep(8)

print("点击前 → 18460 监听:", port_listening(18460), "| MiniMT 进程:", len(procs("MiniMT.exe")))
grab(h, "p252e_1_before.png")

btn = u.GetDlgItem(h, ID_BTN_TRANS)
click(h, btn)
print("→ 已点击翻译图标，等待服务拉起与翻译…")
for i in range(20):
    time.sleep(1.5)
    if port_listening(18460):
        print("  服务已就绪（%.1fs）" % ((i + 1) * 1.5))
        break
time.sleep(13)
grab(h, "p252e_2_after.png")
pl = procs("MiniMT.exe")
print("\n=== 结果")
print("  18460 监听:", port_listening(18460))
print("  MiniMT 进程:", len(pl), pl[0].strip() if pl else "(无)")
print("  ini translate_on:", [l for l in open(INI, encoding="utf-8", errors="replace").read().splitlines() if l.startswith("translate_on")])
