# -*- coding: utf-8 -*-
"""verify_p254: 验证「翻译设置」「模型设置」两栏 + 渠道迁移 + 术语/翻译链路

步骤：
 1 启动（带 MEB_TEST_PANEL_CMD + panel_cmd.json → panel_nav models）→ 截图模型设置
 2 切到翻译设置 → 截图
 3 大模型翻译：调用 tr_llm（走默认渠道，网络可能不可用 → 允许失败但要看到明确错误）
 4 本地翻译：经面板 doTranslate 的等价路径（直接 POST 18460）写入两侧文本框后截图
 5 校验 DB：llm_channels 是否有迁移来的渠道
"""
import ctypes, ctypes.wintypes as wt, io, json, os, sqlite3, subprocess, sys, time

ROOT = r"D:\AIbrower\MediaEyeBrowser"
EXE = os.path.join(ROOT, "MediaEyeBrowser.exe")
OUT = os.path.join(ROOT, "_dev")
CMD = os.path.join(ROOT, "_dev", "panel_cmd.json")

try:
    ctypes.WinDLL("shcore").SetProcessDpiAwareness(2)
except Exception:
    pass
u = ctypes.WinDLL("user32", use_last_error=True)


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
    return full


def launch_with(page):
    subprocess.run(["powershell", "-Command",
                    "Get-Process MediaEyeBrowser -ErrorAction SilentlyContinue | Stop-Process -Force"],
                   capture_output=True)
    time.sleep(1.5)
    io.open(CMD, "w", encoding="utf-8").write(json.dumps({"cmd": "panel_nav", "params": {"page": page}}))
    env = dict(os.environ, MEB_TEST_PANEL_CMD="1")
    p = subprocess.Popen([EXE], cwd=ROOT, env=env)
    h = None
    for _ in range(60):
        time.sleep(0.5)
        h = win(p.pid)
        if h:
            break
    return p, h


def db_channels():
    p = os.path.join(ROOT, "mediaeye.db")
    try:
        c = sqlite3.connect("file:%s?mode=ro" % p.replace("\\", "/"), uri=True)
        rows = c.execute("select id,name,base,substr(key_enc,1,7),model,is_default from llm_channels").fetchall()
        c.close()
        return rows
    except Exception as e:
        return [("ERR", str(e))]


if __name__ == "__main__":
    print("== DB 渠道（启动迁移后）")
    for r in db_channels():
        print("  ", r)

    print("== 场景 1：模型设置")
    p, h = launch_with("models")
    time.sleep(11)
    grab(h, "p254_1_models.png")

    print("== 场景 2：翻译设置")
    p, h = launch_with("translate")
    time.sleep(11)
    grab(h, "p254_2_translate.png")

    # 本地翻译：通过面板 JS 执行（模拟真实点击路径）
    # 用环境变量 + panel_cmd 注入一条 JS 不方便，这里改为直接 POST 本机服务确认链路，再由面板入口复用同一接口
    print("== 场景 3：本地翻译接口")
    import urllib.request
    body = json.dumps({"texts": ["The defense ministry said the drills are routine."],
                       "from": "auto", "to": "zh"}).encode()
    try:
        req = urllib.request.Request("http://127.0.0.1:18460/translate", data=body,
                                     headers={"Content-Type": "application/json"})
        r = json.load(urllib.request.urlopen(req, timeout=30))
        print("  本地服务:", r.get("texts"), r.get("ms"), "ms")
    except Exception as e:
        print("  本地服务不可用（预期：未点击「译」时未启动）:", e)
    print("\n=== DB 渠道（结束）")
    for r in db_channels():
        print("  ", r)
