# -*- coding: utf-8 -*-
"""verify_p254c: 面板翻译功能端到端（本地引擎 / 大模型引擎）"""
import ctypes, ctypes.wintypes as wt, io, json, os, subprocess, time
from PIL import Image

try:
    ctypes.WinDLL("shcore").SetProcessDpiAwareness(2)
except Exception:
    pass
u = ctypes.WinDLL("user32", use_last_error=True)
g = ctypes.WinDLL("gdi32", use_last_error=True)
ROOT = r"D:\AIbrower\MediaEyeBrowser"
OUT, CMD = os.path.join(ROOT, "_dev"), os.path.join(ROOT, "_dev", "panel_cmd.json")
WM_APP_TEST_CMD = 0x8000 + 21


class BIH(ctypes.Structure):
    _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
                ("biPlanes", wt.WORD), ("biBitCount", wt.WORD), ("biCompression", wt.DWORD),
                ("biSizeImage", wt.DWORD), ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG),
                ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD)]


def find(pid):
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


def cap(hwnd, name):
    r = wt.RECT(); u.GetWindowRect(hwnd, ctypes.byref(r))
    w, h = r.right - r.left, r.bottom - r.top
    hdc = u.GetWindowDC(hwnd); mdc = g.CreateCompatibleDC(hdc)
    bmp = g.CreateCompatibleBitmap(hdc, w, h); g.SelectObject(mdc, bmp)
    u.PrintWindow(hwnd, mdc, 2)
    bi = BIH(ctypes.sizeof(BIH), w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
    buf = ctypes.create_string_buffer(w * h * 4)
    g.GetDIBits(mdc, bmp, 0, h, buf, ctypes.byref(bi), 0)
    Image.frombuffer("RGBA", (w, h), buf, "raw", "BGRA", 0, 1).convert("RGB").save(os.path.join(OUT, name))
    g.DeleteObject(bmp); g.DeleteDC(mdc); u.ReleaseDC(hwnd, hdc)
    print("  截图", name)


def click(hwnd, x, y):
    r = wt.RECT(); u.GetWindowRect(hwnd, ctypes.byref(r))
    u.SetForegroundWindow(hwnd); time.sleep(0.3)
    u.SetCursorPos(r.left + x, r.top + y); time.sleep(0.15)
    u.mouse_event(2, 0, 0, 0, 0); u.mouse_event(4, 0, 0, 0, 0); time.sleep(1.5)


def send_cmd(hwnd, obj, wait=10):
    io.open(CMD, "w", encoding="utf-8").write(json.dumps(obj, ensure_ascii=False))
    u.PostMessageW(hwnd, WM_APP_TEST_CMD, 0, 0)
    time.sleep(wait)


if __name__ == "__main__":
    subprocess.run(["powershell", "-Command",
                    "Get-Process MediaEyeBrowser -ErrorAction SilentlyContinue | Stop-Process -Force"],
                   capture_output=True)
    time.sleep(1.6)
    env = dict(os.environ, MEB_TEST_PANEL_CMD="1")
    p = subprocess.Popen([os.path.join(ROOT, "MediaEyeBrowser.exe")], cwd=ROOT, env=env)
    h = None
    for _ in range(60):
        time.sleep(0.5)
        h = find(p.pid)
        if h:
            break
    print("hwnd", h)
    u.SetWindowPos(h, -1, 0, 0, 0, 0, 1 | 2)
    time.sleep(9)

    send_cmd(h, {"cmd": "panel_goto", "params": {"page": "translate"}}, wait=2)   # 面板切到翻译设置（确定性，不依赖坐标）
    cap(h, "p254_5_translate_empty.png")

    TEXT = "The defense ministry said the drills are routine and not aimed at any country."
    print("== 本地引擎翻译")
    send_cmd(h, {"cmd": "tr_local", "params": {"text": TEXT, "target": "zh"}}, wait=12)
    cap(h, "p254_6_translate_local.png")

    print("== 大模型引擎翻译（默认渠道）")
    send_cmd(h, {"cmd": "tr_llm", "params": {"text": TEXT, "target": "zh"}}, wait=25)
    cap(h, "p254_7_translate_llm.png")
    print("完成")
