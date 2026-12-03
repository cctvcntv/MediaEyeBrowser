# -*- coding: utf-8 -*-
"""t_tr_page2: 整页翻译端到端（本地模型）
用命令通道 open_url 打开英文测试页 → 点工具栏「译」(ID 5115) → 截图 → 再点关闭 → 截图
"""
import ctypes, ctypes.wintypes as wt, json, os, struct, subprocess, time, zlib

ROOT = r"D:\AIbrower\MediaEyeBrowser"
CMD = os.path.join(ROOT, "_dev", "panel_cmd.json")
PAGE = "file:///D:/AIbrower/MediaEyeBrowser/_dev/tr_page.html"
u = ctypes.WinDLL("user32"); gdi = ctypes.WinDLL("gdi32")
try:
    ctypes.WinDLL("shcore").SetProcessDpiAwareness(2)
except Exception:
    pass


class BIH(ctypes.Structure):
    _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG), ("biPlanes", wt.WORD),
                ("biBitCount", wt.WORD), ("biCompression", wt.DWORD), ("biSizeImage", wt.DWORD),
                ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG), ("biClrUsed", wt.DWORD),
                ("biClrImportant", wt.DWORD)]


def shot(hwnd, path):
    r = wt.RECT(); u.GetWindowRect(hwnd, ctypes.byref(r))
    w, h = r.right - r.left, r.bottom - r.top
    hdc = u.GetWindowDC(hwnd); mdc = gdi.CreateCompatibleDC(hdc)
    bmp = gdi.CreateCompatibleBitmap(hdc, w, h); gdi.SelectObject(mdc, bmp)
    u.PrintWindow(hwnd, mdc, 2)
    bi = BIH(); bi.biSize = 40; bi.biWidth = w; bi.biHeight = -h; bi.biPlanes = 1; bi.biBitCount = 32
    buf = ctypes.create_string_buffer(w * h * 4)
    gdi.GetDIBits(mdc, bmp, 0, h, buf, ctypes.byref(bi), 0)
    gdi.DeleteObject(bmp); gdi.DeleteDC(mdc); u.ReleaseDC(hwnd, hdc)
    raw = b"".join(b"\x00" + buf[i * w * 4:(i + 1) * w * 4] for i in range(h))

    def chunk(t, d):
        c = t + d
        return struct.pack(">I", len(d)) + c + struct.pack(">I", zlib.crc32(c) & 0xffffffff)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))
    open(path, "wb").write(png)
    return path


def find_win(pid):
    hits = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(h, l):
        p = wt.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value == pid:
            cls = ctypes.create_unicode_buffer(128); u.GetClassNameW(h, cls, 128)
            if cls.value == "MediaEyeBrowserClass":
                hits.append(h)
        return True
    u.EnumWindows(cb, 0)
    return hits[0] if hits else None


if __name__ == "__main__":
    out = []
    pid_ps = subprocess.run(["powershell", "-Command",
                             "(Get-Process MediaEyeBrowser -ErrorAction SilentlyContinue | Select-Object -First 1).Id"],
                            capture_output=True, text=True).stdout.strip()
    if not pid_ps:
        subprocess.run(["powershell", "-Command", "Start-Process -FilePath 'D:\\AIbrower\\MediaEyeBrowser\\MediaEyeBrowser.exe' -WorkingDirectory 'D:\\AIbrower\\MediaEyeBrowser'"], capture_output=True)
        time.sleep(9)
        pid_ps = subprocess.run(["powershell", "-Command",
                                 "(Get-Process MediaEyeBrowser -ErrorAction SilentlyContinue | Select-Object -First 1).Id"],
                                capture_output=True, text=True).stdout.strip()
    pid = int(pid_ps)
    h = find_win(pid)
    print("pid", pid, "hwnd", h)
    u.SetWindowPos(h, -1, 0, 0, 0, 0, 1 | 2)
    # 打开测试页
    open(CMD, "w", encoding="utf-8").write(json.dumps({"cmd": "open_url", "params": {"url": PAGE}}, ensure_ascii=False))
    u.PostMessageW(h, 0x8000 + 21, 0, 0)
    time.sleep(10)
    shot(h, os.path.join(ROOT, "_dev", "p267_1_en.png"))
    print("已截图：翻译前")
    u.PostMessageW(h, 0x0111, 5115, 0)      # 点「译」
    time.sleep(15)
    shot(h, os.path.join(ROOT, "_dev", "p267_2_zh.png"))
    print("已截图：翻译后")
    ini = open(os.path.join(ROOT, "mediaeye.ini"), encoding="utf-8", errors="replace").read()
    print([l for l in ini.splitlines() if l.startswith("translate_on")])
