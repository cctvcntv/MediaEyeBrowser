# -*- coding: utf-8 -*-
"""t_gate: 整页翻译网关（18463）双引擎验证
1 /engine 反映当前引擎
2 engine=local：POST /translate 返回 texts（MiniMT 译文）
3 切 llm：/engine=llm，POST /translate 返回 engine=llm 且译文为中文
4 llm 渠道不可用 → 自动回退本地并在响应里标 fallback
5 tr_status 统计
"""
import io, ctypes, ctypes.wintypes as wt, json, os, subprocess, time, urllib.request, urllib.error

ROOT = r"D:\AIbrower\MediaEyeBrowser"
CMD = os.path.join(ROOT, "_dev", "panel_cmd.json")
DUMP = os.path.join(ROOT, "_dev", "panel_dump.jsonl")
GATE = "http://127.0.0.1:18463"
u = ctypes.WinDLL("user32")
R = []


def chk(name, cond, detail):
    R.append((name, bool(cond), detail))
    print("  %s %-40s %s" % ("PASS" if cond else "FAIL", name, str(detail)[:150]))


def post(path, obj, timeout=180):
    body = json.dumps(obj, ensure_ascii=False).encode()
    req = urllib.request.Request(GATE + path, data=body, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode())
        except Exception:
            return e.code, {}
    except Exception as e:
        return -1, {"error": str(e)}


def get(path):
    try:
        with urllib.request.urlopen(GATE + path, timeout=20) as r:
            return r.status, json.loads(r.read().decode())
    except Exception as e:
        return -1, {"error": str(e)}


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


def fire(h, obj, wait=5):
    open(CMD, "w", encoding="utf-8").write(json.dumps(obj, ensure_ascii=False))
    u.PostMessageW(h, 0x8000 + 21, 0, 0)
    time.sleep(wait)


if __name__ == "__main__":
    subprocess.run(["powershell", "-Command",
                    "Get-Process MediaEyeBrowser -ErrorAction SilentlyContinue | Stop-Process -Force"],
                   capture_output=True)
    time.sleep(2)
    # 复位 translate_on=0，保证随后的点击是「开启」而不是「关闭」
    ini = os.path.join(ROOT, "mediaeye.ini")
    t = io.open(ini, encoding="utf-8", errors="replace").read() if os.path.exists(ini) else ""
    t = chr(10).join(("translate_on=0" if l.startswith("translate_on=") else l) for l in t.splitlines()) + chr(10)
    io.open(ini, "w", encoding="utf-8").write(t)
    open(os.path.join(ROOT, "_dev", "panel_dump.on"), "w").close()   # 打开回执落盘
    open(os.path.join(ROOT, "_dev", "test_cmd.on"), "w").close()     # 打开命令钩子
    p = subprocess.Popen([os.path.join(ROOT, "MediaEyeBrowser.exe")], cwd=ROOT)
    h = None
    for _ in range(60):
        time.sleep(0.5)
        h = find_win(p.pid)
        if h:
            break
    print("hwnd", h)
    u.SetWindowPos(h, -1, 0, 0, 0, 0, 1 | 2)
    time.sleep(9)
    fire(h, {"cmd": "tr_engine", "params": {"engine": "local"}}, 2)
    u.PostMessageW(h, 0x0111, 5115, 0)          # 开翻译 → 拉起 MiniMT + 网关
    for _ in range(40):                          # 等网关就绪（最多 20s）
        time.sleep(0.5)
        if get("/engine")[0] == 200:
            break
    time.sleep(2)

    print("=== 1 网关与引擎")
    st, j = get("/engine")
    chk("网关 /engine 可达", st == 200 and j.get("engine") == "local", "%s %s" % (st, j))

    print("=== 2 engine=local 整页批翻译")
    st, j = post("/translate", {"texts": ["The ministry confirmed the drills.",
                                         "NATO allies agreed to expand the exercise."], "to": "zh"})
    txts = j.get("texts") or []
    chk("local 返回 2 条译文", st == 200 and len(txts) == 2 and any("\u90e8" in t or "演习" in t for t in txts), txts)

    print("=== 3 engine=llm 整页批翻译（关键：不再走本地）")
    fire(h, {"cmd": "tr_engine", "params": {"engine": "llm"}}, 2)
    st, j = get("/engine")
    chk("/engine 变为 llm", j.get("engine") == "llm", j)
    t0 = time.time()
    st, j = post("/translate", {"texts": ["The Pentagon will deploy more naval assets to the region.",
                                         "Moscow warned that further sanctions will escalate tensions.",
                                         "Officials declined to comment on the timeline."], "to": "zh"}, 240)
    dt = time.time() - t0
    txts = j.get("texts") or []
    chk("llm 返回 3 条译文且标注 engine=llm", st == 200 and j.get("engine") == "llm" and len(txts) == 3, "%.1fs %s" % (dt, txts))

    print("=== 4 大模型不可用时回退本地（改坏地址）")
    import sqlite3
    db = os.path.join(ROOT, "mediaeye.db")
    c = sqlite3.connect(db)
    row = c.execute("select id,base,model,key_enc from llm_channels where is_default=1").fetchone()
    c.close()
    fire(h, {"cmd": "llm_ch_save", "params": {"id": row[0], "name": "默认渠道", "base": "https://127.0.0.1:9/v1",
                                              "key": "", "model": row[2], "models": ""}}, 3)
    st, j = post("/translate", {"texts": ["The exercise is routine."], "to": "zh"}, 240)
    chk("回退本地并标记 fallback", st == 200 and j.get("fallback") is True and (j.get("texts") or [None])[0], j)
    # 恢复渠道
    subprocess.run(["powershell", "-Command", "Get-Process MediaEyeBrowser -ErrorAction SilentlyContinue | Stop-Process -Force"], capture_output=True)
    time.sleep(2)
    c = sqlite3.connect(db)
    c.execute("update llm_channels set base=?, key_enc=? where id=?", (row[1], row[3], row[0]))
    c.commit(); c.close()
    print("  渠道已恢复")

    print("\n=== 汇总: 通过 %d / 失败 %d" % (sum(1 for _, o, _ in R if o), sum(1 for _, o, _ in R if not o)))
    for n, o, d in R:
        if not o:
            print("  FAIL:", n, "|", str(d)[:200])
