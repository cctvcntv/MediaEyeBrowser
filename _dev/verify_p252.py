# -*- coding: utf-8 -*-
"""verify_p252: 一键网页翻译真机验证

流程：备份 ini → 设置 default_tab=本地英文测试页 / translate_on=0 → 启动浏览器
      → 等页面加载 → 找到 ID_BTN_TRANS(5115) → 截图(关闭态) → BM_CLICK
      → 等翻译 → 截图(开启态) → 断言 ini translate_on=1 → 再点一次还原 → 截图
"""
import ctypes
import ctypes.wintypes as wt
import os, shutil, subprocess, sys, time, json

ROOT = r"D:\AIbrower\MediaEyeBrowser"
INI = os.path.join(ROOT, "mediaeye.ini")
INI_BAK = os.path.join(ROOT, "_dev", "ini_backup_p252.ini")
EXE = os.path.join(ROOT, "MediaEyeBrowser.exe")
OUT = os.path.join(ROOT, "_dev")
PAGE = "http://127.0.0.1:18461/mt_page.html"
ID_BTN_TRANS = 5115
BM_CLICK = 0x00F5

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)


def set_ini(updates):
    lines = []
    if os.path.exists(INI):
        lines = open(INI, "rb").read().decode("utf-8", "replace").splitlines()
    keys = set(updates)
    out, seen = [], set()
    for ln in lines:
        k = ln.split("=", 1)[0].strip() if "=" in ln else None
        if k in keys:
            out.append("%s=%s" % (k, updates[k]))
            seen.add(k)
        else:
            out.append(ln)
    for k in updates:
        if k not in seen:
            out.append("%s=%s" % (k, updates[k]))
    open(INI, "wb").write(("\r\n".join(out) + "\r\n").encode("utf-8"))


def get_ini(key):
    if not os.path.exists(INI):
        return None
    for ln in open(INI, "rb").read().decode("utf-8", "replace").splitlines():
        if ln.split("=", 1)[0].strip() == key:
            return ln.split("=", 1)[1].strip()
    return None


def find_main_window(pid):
    result = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(hwnd, lparam):
        p = wt.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value == pid and user32.IsWindowVisible(hwnd):
            cls = ctypes.create_unicode_buffer(256)
            user32.GetClassNameW(hwnd, cls, 256)
            rect = wt.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
            if rect.right - rect.left > 400 and rect.bottom - rect.top > 300:
                result.append((hwnd, cls.value, rect))
        return True

    user32.EnumWindows(cb, 0)
    return result


def shot(hwnd, name):
    from PIL import ImageGrab
    user32.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x0001 | 0x0002)  # TOPMOST, NOSIZE|NOMOVE
    user32.SetForegroundWindow(hwnd)
    time.sleep(0.6)
    rect = wt.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    p = os.path.join(OUT, name)
    ImageGrab.grab(bbox=(rect.left, rect.top, rect.right, rect.bottom)).save(p)
    print("截图:", p)
    return p


def main():
    if os.path.exists(INI):
        shutil.copy2(INI, INI_BAK)
        print("已备份 ini ->", INI_BAK)
    set_ini({"default_tab": PAGE, "translate_on": "0", "translate_auto": "0"})
    print("ini: default_tab=%s translate_on=%s" % (PAGE, get_ini("translate_on")))

    subprocess.run(["powershell", "-Command",
                    "Get-Process MediaEyeBrowser -ErrorAction SilentlyContinue | Stop-Process -Force"],
                   capture_output=True)
    time.sleep(1.5)
    proc = subprocess.Popen([EXE], cwd=ROOT)
    print("已启动 PID", proc.pid)

    hwnd = None
    for _ in range(60):
        time.sleep(0.5)
        ws = find_main_window(proc.pid)
        if ws:
            hwnd = ws[0][0]
            print("主窗口:", ws[0][1], ws[0][2].right - ws[0][2].left, "x", ws[0][2].bottom - ws[0][2].top)
            break
    if not hwnd:
        print("[FAIL] 未找到主窗口")
        return 2

    time.sleep(9)   # 等 WebView2 首屏
    btn = user32.GetDlgItem(hwnd, ID_BTN_TRANS)
    print("翻译按钮 hwnd:", btn, "(0 = 不存在)")
    if not btn:
        shot(hwnd, "p252_no_button.png")
        return 3
    r = wt.RECT()
    user32.GetWindowRect(btn, ctypes.byref(r))
    print("按钮位置:", (r.left, r.top, r.right, r.bottom), "尺寸", r.right - r.left, "x", r.bottom - r.top)

    shot(hwnd, "p252_off.png")

    t0 = time.time()
    user32.SendMessageW(btn, BM_CLICK, 0, 0)
    print("已点击翻译按钮（开启），等待翻译…")
    time.sleep(14)
    on = get_ini("translate_on")
    print("ini translate_on =", on, "| 耗时 %.1fs" % (time.time() - t0))
    shot(hwnd, "p252_on.png")

    # 再点一次 → 关闭并还原
    user32.SendMessageW(btn, BM_CLICK, 0, 0)
    time.sleep(3)
    off = get_ini("translate_on")
    print("二次点击后 translate_on =", off)
    shot(hwnd, "p252_restored.png")

    print("\n=== 断言")
    ok = True
    if on != "1":
        print("  [FAIL] 点击后 translate_on 应为 1，实际", on); ok = False
    else:
        print("  [OK] 点击后 ini 记录 translate_on=1（开关已持久化）")
    if off != "0":
        print("  [FAIL] 再次点击后应为 0，实际", off); ok = False
    else:
        print("  [OK] 再次点击后 translate_on=0（关闭生效）")
    return 0 if ok else 4


if __name__ == "__main__":
    sys.exit(main())
