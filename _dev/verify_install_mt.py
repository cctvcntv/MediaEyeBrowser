# -*- coding: utf-8 -*-
"""verify_install_mt: 安装包闭环验证（内置 en-zh 模型）
1 静默安装（/SILENT /SUPPRESSMSGBOXES /NORESTART）
2 比对已安装 exe 与开发产物 SHA256
3 检查已安装目录里 MiniMT.exe + models/en-zh/model/model.bin 是否存在
4 从安装目录启动 → 点「译」→ 校验本地服务可翻译（用它自己的 models 目录）
"""
import io, ctypes, ctypes.wintypes as wt, hashlib, json, os, subprocess, sys, time, urllib.request
from PIL import Image

ROOT = r"D:\AIbrower\MediaEyeBrowser"
SETUP = os.path.join(ROOT, "_dist", "out", "MediaEyeBrowser-Setup-1.1.0.exe")
INST = os.path.join(os.environ["LOCALAPPDATA"], "Programs", "MediaEyeBrowser")
DEV_EXE = os.path.join(ROOT, "MediaEyeBrowser.exe")

try:
    ctypes.WinDLL("shcore").SetProcessDpiAwareness(2)
except Exception:
    pass
u = ctypes.WinDLL("user32"); g = ctypes.WinDLL("gdi32")


class BIH(ctypes.Structure):
    _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG), ("biPlanes", wt.WORD),
                ("biBitCount", wt.WORD), ("biCompression", wt.DWORD), ("biSizeImage", wt.DWORD),
                ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG), ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD)]


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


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


def shot(h, name):
    """截图：窗口无效/尺寸为 0 时跳过（打印原因），绝不因截图失败中断验证"""
    if not h or not u.IsWindow(h):
        print("  截图跳过：窗口句柄无效")
        return
    if u.IsIconic(h):
        u.ShowWindow(h, 9)   # SW_RESTORE
        time.sleep(1)
    r = wt.RECT(); u.GetWindowRect(h, ctypes.byref(r)); W, H = r.right - r.left, r.bottom - r.top
    if W <= 0 or H <= 0:
        print("  截图跳过：窗口尺寸 %dx%d" % (W, H))
        return
    try:
        hdc = u.GetWindowDC(h); mdc = g.CreateCompatibleDC(hdc); bmp = g.CreateCompatibleBitmap(hdc, W, H); g.SelectObject(mdc, bmp)
        u.PrintWindow(h, mdc, 2)
        bi = BIH(ctypes.sizeof(BIH), W, -H, 1, 32, 0, 0, 0, 0, 0, 0); buf = ctypes.create_string_buffer(W * H * 4)
        g.GetDIBits(mdc, bmp, 0, H, buf, ctypes.byref(bi), 0)
        im = Image.frombuffer("RGBA", (W, H), buf, "raw", "BGRA", 0, 1).convert("RGB")
        g.DeleteObject(bmp); g.DeleteDC(mdc); u.ReleaseDC(h, hdc)
        if im.size == (0, 0) or not im.getbbox():
            print("  截图跳过：位图内容为空（窗口可能被遮挡）")
            return
        im.save(os.path.join(ROOT, "_dev", name))
        print("  截图", name)
    except Exception as e:
        print("  截图失败（非致命）:", type(e).__name__, e)


if __name__ == "__main__":
    print("== 1 静默安装")
    t0 = time.time()
    r = subprocess.run(["powershell", "-Command",
                        "Start-Process -FilePath '%s' -ArgumentList '/SILENT','/SUPPRESSMSGBOXES','/NORESTART' -Wait -PassThru | Select-Object -ExpandProperty ExitCode" % SETUP],
                       capture_output=True, text=True)
    print("  退出码:", r.stdout.strip(), " 耗时 %.1fs" % (time.time() - t0))

    print("== 2 文件校验")
    ie = os.path.join(INST, "MediaEyeBrowser.exe")
    mt = os.path.join(INST, "tools", "MiniMT", "MiniMT.exe")
    md = os.path.join(INST, "tools", "MiniMT", "models", "en-zh", "model", "model.bin")
    print("  已安装 exe:", os.path.isfile(ie), "| 与开发产物同一 hash:", sha(ie) == sha(DEV_EXE) if os.path.isfile(ie) else False)
    print("  MiniMT.exe:", os.path.isfile(mt), ("%.1f MB" % (os.path.getsize(mt) / 1048576)) if os.path.isfile(mt) else "")
    print("  内置模型 model.bin:", os.path.isfile(md), ("%.1f MB" % (os.path.getsize(md) / 1048576)) if os.path.isfile(md) else "")

    print("== 3 从安装目录启动并点「译」")
    subprocess.run(["powershell", "-Command",
                    "Get-Process MediaEyeBrowser,MiniMT -ErrorAction SilentlyContinue | Stop-Process -Force"],
                   capture_output=True)
    time.sleep(1.5)
    ini = os.path.join(INST, "mediaeye.ini")
    if os.path.exists(ini):
        t = io.open(ini, encoding="utf-8", errors="replace").read()
        t = chr(10).join(("translate_on=0" if l.startswith("translate_on=") else l) for l in t.splitlines()) + chr(10)
        io.open(ini, "w", encoding="utf-8").write(t)
        print("  已复位安装版 translate_on=0（保证单击=开启）")
    p = subprocess.Popen([ie], cwd=INST)
    h = None
    for _ in range(60):
        time.sleep(0.5)
        h = find(p.pid)
        if h:
            break
    print("  窗口:", h)
    u.SetWindowPos(h, -1, 0, 0, 0, 0, 1 | 2)
    time.sleep(9)
    btn = u.GetDlgItem(h, 5115)
    rr = wt.RECT(); u.GetWindowRect(btn, ctypes.byref(rr))
    u.SetForegroundWindow(h); time.sleep(0.3)
    u.SetCursorPos((rr.left + rr.right) // 2, (rr.top + rr.bottom) // 2); time.sleep(0.2)
    u.mouse_event(2, 0, 0, 0, 0); u.mouse_event(4, 0, 0, 0, 0)
    print("  已点击「译」，等待服务拉起…")
    ok_local, ok_gate = False, False
    for i in range(30):
        time.sleep(1)
        if not ok_local:
            try:
                body = json.dumps({"text": "The ministry confirmed the exercise.", "to": "zh"}).encode()
                req = urllib.request.Request("http://127.0.0.1:18460/translate_text", data=body,
                                             headers={"Content-Type": "application/json"})
                out = urllib.request.urlopen(req, timeout=5).read().decode("utf-8")
                print("  本地服务译文:", out, "(%.1fs 就绪)" % (i + 1)); ok_local = True
            except Exception:
                pass
        if not ok_gate:
            try:
                body = json.dumps({"texts": ["The ministry confirmed the exercise."], "to": "zh"}).encode()
                req = urllib.request.Request("http://127.0.0.1:18463/translate", data=body,
                                             headers={"Content-Type": "application/json"})
                j = json.loads(urllib.request.urlopen(req, timeout=15).read().decode("utf-8"))
                txts = j.get("texts") or []
                print("  网关译文:", txts, "engine=", j.get("engine")); ok_gate = bool(txts)
            except Exception:
                pass
        if ok_local and ok_gate:
            break
    ok = ok_local and ok_gate
    print("  本地服务:", ok_local, "| 翻译网关:", ok_gate)
    shot(h, "p256_install_check.png")
    print("== 结论:", "PASS" if ok else "FAIL（安装版本地翻译不可用）")
