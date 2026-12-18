# -*- coding: utf-8 -*-
"""t_ckexport: 账号中心导出 Cookie 到桌面 cookie 目录
1 启动浏览器 → 进工作台（控制台模式，面板 webview 存在）
2 下发 acc_export_cookies
3 校验 桌面\\cookie 下各平台文件与 _index.json（不打印 cookie 值）
"""
import ctypes, ctypes.wintypes as wt, io, json, os, subprocess, time

ROOT = r"D:\AIbrower\MediaEyeBrowser"
DESK = os.path.join(os.path.expanduser("~"), "Desktop")
OUT = os.path.join(DESK, "cookie")
CMD = os.path.join(ROOT, "_dev", "panel_cmd.json")
u = ctypes.WinDLL("user32", use_last_error=True)
u.SetProcessDPIAware()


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


subprocess.run(["powershell", "-Command",
                "Get-Process MediaEyeBrowser -ErrorAction SilentlyContinue | Stop-Process -Force"],
               capture_output=True)
time.sleep(2)
open(os.path.join(ROOT, "_dev", "test_cmd.on"), "w").close()
if os.path.isdir(OUT):
    for f in os.listdir(OUT):
        os.remove(os.path.join(OUT, f))
subprocess.Popen([os.path.join(ROOT, "MediaEyeBrowser.exe")], cwd=ROOT)
h = r = None
for _ in range(80):
    time.sleep(0.5)
    h, r = find()
    if h:
        break
u.SetWindowPos(h, -1, 0, 0, 0, 0, 1 | 2); u.SetForegroundWindow(h)
time.sleep(9)

# 点「工作台」标签（id 2990 → x 15..190, y 0..75）进入控制台模式（创建面板 webview）
u.SetCursorPos(r.left + 100, r.top + 37); time.sleep(0.3)
u.mouse_event(2, 0, 0, 0, 0); u.mouse_event(4, 0, 0, 0, 0)
time.sleep(6)

open(CMD, "w", encoding="utf-8").write(json.dumps({"cmd": "acc_export_cookies", "params": {}}, ensure_ascii=False))
u.PostMessageW(h, 0x8000 + 21, 0, 0)
time.sleep(6)

print("目标目录:", OUT, "存在" if os.path.isdir(OUT) else "不存在")
if os.path.isdir(OUT):
    files = sorted(os.listdir(OUT))
    print("文件数:", len(files))
    idx = os.path.join(OUT, "_index.json")
    if os.path.exists(idx):
        d = json.loads(io.open(idx, encoding="utf-8").read())
        tot = 0
        for p in d["platforms"]:
            tot += p["count"]
            f = os.path.join(OUT, p["file"])
            print("  %-14s count=%-4d txt=%s" % (p["platform"], p["count"], os.path.getsize(f) if os.path.exists(f) else "缺失"))
        print("合计 cookie 条数:", tot)
        print("有无 0 条平台:", [p["platform"] for p in d["platforms"] if p["count"] == 0])
    else:
        print("  _index.json 缺失；文件:", files)
    # 抽一行 Netscape 结构校验（只看列数与前 3 列，不打印值）
    p0 = os.path.join(OUT, [f for f in files if f.endswith(".txt")][0]) if any(f.endswith(".txt") for f in files) else None
    if p0:
        for line in io.open(p0, encoding="utf-8", errors="replace"):
            if line.startswith("#") or not line.strip():
                continue
            cols = line.rstrip("\n").split("\t")
            print("  结构样例(%s): 列数=%d 域=%s 路径=%s secure=%s name=%s" % (os.path.basename(p0), len(cols), cols[0], cols[2], cols[3], cols[5]))
            break
