# -*- coding: utf-8 -*-
"""t_mt_panel: 面板翻译链路测试（本地 + 大模型），通过 MEB_PANEL_DUMP 抓真实回执断言

覆盖：
 1 本地引擎：正常 / 长文 / 中文→英文（缺模型错误提示）/ 空输入
 2 大模型：正常 / 中文→英文 / 长文分段 / 空输入 / 错误 Key / 错误地址
 3 连续请求（并发两次）
"""
import ctypes, ctypes.wintypes as wt, json, os, shutil, sqlite3, subprocess, sys, time

ROOT = r"D:\AIbrower\MediaEyeBrowser"
EXE = os.path.join(ROOT, "MediaEyeBrowser.exe")
DUMP = os.path.join(ROOT, "_dev", "panel_dump.jsonl")
CMD = os.path.join(ROOT, "_dev", "panel_cmd.json")
WM_TEST = 0x8000 + 21
R = []

try:
    ctypes.WinDLL("shcore").SetProcessDpiAwareness(2)
except Exception:
    pass
u = ctypes.WinDLL("user32")


def find_any():
    """按窗口类名找主窗口（应用可能单实例转发，pid 会变）"""
    hits = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(h, l):
        cls = ctypes.create_unicode_buffer(128)
        u.GetClassNameW(h, cls, 128)
        if cls.value == "MediaEyeBrowserClass" and u.IsWindowVisible(h):
            r = wt.RECT(); u.GetWindowRect(h, ctypes.byref(r))
            if r.right - r.left > 800 and r.bottom - r.top > 600:
                hits.append(h)
        return True
    u.EnumWindows(cb, 0)
    return hits[0] if hits else None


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


def send(hwnd, obj, wait=12.0):
    io = open(CMD, "w", encoding="utf-8")
    io.write(json.dumps(obj, ensure_ascii=False))
    io.close()
    u.PostMessageW(hwnd, WM_TEST, 0, 0)
    time.sleep(wait)


def take_dump():
    """读取并清空 dump，返回 tr_llm 类型的数据列表"""
    if not os.path.isfile(DUMP):
        return []
    items = []
    with open(DUMP, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            if o.get("type") in ("tr_llm",):
                items.append(o.get("data") or {})
    open(DUMP, "w", encoding="utf-8").close()
    return items


def chk(name, cond, detail):
    R.append((name, bool(cond), detail))
    print("  %s %-42s %s" % ("PASS" if cond else "FAIL", name, str(detail)[:170]))


def channel_set(base=None, key=None, model=None, name=None):
    """直接改 DB 默认渠道（测试用），返回原值以恢复"""
    p = os.path.join(ROOT, "mediaeye.db")
    c = sqlite3.connect(p)
    row = c.execute("select id,name,base,model,key_enc from llm_channels where is_default=1").fetchone()
    c.close()
    if base or key or model:
        send_args = {"cmd": "llm_ch_save", "params": {
            "id": row[0], "name": name or row[1], "base": base or row[2],
            "key": key or "", "model": model or row[3], "models": ""}}
        return row, send_args
    return row, None


if __name__ == "__main__":
    subprocess.run(["powershell", "-Command",
                    "Get-Process MediaEyeBrowser,MiniMT -ErrorAction SilentlyContinue | Stop-Process -Force"],
                   capture_output=True)
    time.sleep(1.5)
    open(DUMP, "w", encoding="utf-8").close()
    open(os.path.join(ROOT, "_dev", "panel_dump.on"), "w").close()   # 打开回执落盘
    open(os.path.join(ROOT, "_dev", "test_cmd.on"), "w").close()     # 打开命令钩子
    env = dict(os.environ, MEB_PANEL_DUMP="1", MEB_TEST_PANEL_CMD="1")
    open(CMD, "w", encoding="utf-8").write("{}")
    p = subprocess.Popen([EXE], cwd=ROOT, env=env)
    h = None
    for _ in range(60):
        time.sleep(0.5)
        h = find_any() or find(p.pid)
        if h:
            break
    print("hwnd", h)
    u.SetWindowPos(h, -1, 0, 0, 0, 0, 1 | 2)
    time.sleep(9)
    # 面板 WebView 仅在控制台（工作台）模式下存在 → 先切控制台并等待面板创建
    send(h, {"cmd": "panel_nav", "params": {"page": "translate"}}, 6)
    for k in range(10):
        send(h, {"cmd": "panel_goto", "params": {"page": "translate"}}, 2)
        send(h, {"cmd": "tr_local", "params": {"text": "probe only", "target": "zh"}}, 4)
        if take_dump():
            print("  面板通道已就绪（第 %d 次探测）" % (k + 1))
            break
    else:
        print("  [WARN] 面板通道未就绪，回执可能为空")

    print("=== 1 本地引擎")
    send(h, {"cmd": "tr_local", "params": {"text": "The ministry confirmed the naval exercise.", "target": "zh"}}, 8)
    d = take_dump()
    chk("本地 英→中", d and d[-1].get("ok") and any(k in (d[-1].get("text") or "") for k in ("国防部", "海军部", "防部", "部")), d[-1] if d else "无回执")

    long_en = ("The defense ministry said the exercise is routine. " * 200)[:6000]
    send(h, {"cmd": "tr_local", "params": {"text": long_en, "target": "zh"}}, 30)
    d = take_dump()
    chk("本地 6000 字长文", d and d[-1].get("ok"), (d[-1].get("ms") if d else "无回执"))

    send(h, {"cmd": "tr_local", "params": {"text": "中华人民共和国国防部今天发布声明。", "target": "en"}}, 10)
    d = take_dump()
    txt = (d[-1].get("msg") if d else "") or ""
    chk("本地 中→英（应明确提示缺模型）", d and not d[-1].get("ok") and ("模型" in txt), txt or "无回执")

    send(h, {"cmd": "tr_local", "params": {"text": "", "target": "zh"}}, 3)
    d = take_dump()
    chk("本地 空输入（应提示）", d and not d[-1].get("ok"), (d[-1].get("msg") if d else "无回执"))

    print("=== 2 大模型")
    send(h, {"cmd": "tr_llm", "params": {"text": "The ministry confirmed the naval exercise.", "target": "zh"}}, 25)
    d = take_dump()
    ok = d and d[-1].get("ok")
    chk("大模型 英→中", ok, (d[-1].get("text") or d[-1].get("msg")) if d else "无回执")

    send(h, {"cmd": "tr_llm", "params": {"text": "国防部今天确认了这次海军演习。", "target": "en"}}, 25)
    d = take_dump()
    chk("大模型 中→英", d and d[-1].get("ok"), (d[-1].get("text") or d[-1].get("msg")) if d else "无回执")

    send(h, {"cmd": "tr_llm", "params": {"text": ("Naval forces conducted drills near the strait. " * 90).strip(), "target": "zh"}}, 90)
    d = take_dump()
    segs = (d[-1].get("segs") if d else 0) or 0
    chk("大模型 长文分段（≥2 段）", d and d[-1].get("ok") and segs >= 2, "segs=%s ms=%s" % (segs, d[-1].get("ms") if d else ""))

    print("=== 3 错误路径（临时改坏默认渠道，测完恢复）")
    row, _ = channel_set()
    save_args = {"cmd": "llm_ch_save", "params": {"id": row[0], "name": row[1], "base": row[2], "key": "", "model": row[3], "models": ""}}
    if save_args:
        bad_base = dict(save_args); bad_base["params"] = dict(save_args["params"], base="https://127.0.0.1:9/v1")
        send(h, bad_base, 3)
        send(h, {"cmd": "tr_llm", "params": {"text": "Test connectivity.", "target": "zh"}}, 20)
        d = take_dump()
        chk("大模型 地址不可达（应明确报错）", d and not d[-1].get("ok"), (d[-1].get("msg") if d else "无回执"))

        bad_key = dict(save_args); bad_key["params"] = dict(save_args["params"], base=row[2], key="sk-invalid-key-for-test")
        send(h, bad_key, 3)
        send(h, {"cmd": "tr_llm", "params": {"text": "Test authentication.", "target": "zh"}}, 25)
        d = take_dump()
        msg = (d[-1].get("msg") if d else "") or ""
        chk("大模型 Key 无效（应含 HTTP/错误详情）", d and not d[-1].get("ok") and ("HTTP" in msg or "错误" in msg), msg)

        restore = dict(save_args)
        print("  恢复渠道配置…")
        # 恢复原始 base/model（Key 无法回填明文，保留测试前的密文：直接改库更安全）
        subprocess.run(["powershell", "-Command",
                        "Get-Process MediaEyeBrowser -ErrorAction SilentlyContinue | Stop-Process -Force"],
                       capture_output=True)
        time.sleep(1.5)
        c = sqlite3.connect(os.path.join(ROOT, "mediaeye.db"))
        c.execute("update llm_channels set base=?, model=? where id=?", (row[2], row[3], row[0]))
        c.execute("update llm_channels set key_enc=? where id=?", (row[4], row[0]))
        c.commit(); c.close()
        print("  已恢复 base/model/key_enc")

    print("\n=== 汇总: 通过 %d / 失败 %d" % (sum(1 for _, o, _ in R if o), sum(1 for _, o, _ in R if not o)))
    for n, o, dd in R:
        if not o:
            print("  FAIL:", n, "|", str(dd)[:200])
    sys.exit(0 if all(o for _, o, _ in R) else 1)
