# -*- coding: utf-8 -*-
"""t_cfgio: 完整配置备份/恢复端到端
1 基线快照（各表行数 + ini 关键项）
2 cfg_backup → 校验 .mebbak 结构/manifest/内部 SHA256
3 人为改动（主题 + 新增关键词）
4 cfg_restore(force=1) → 程序自动重启
5 复核：数据回到基线
"""
import ctypes, ctypes.wintypes as wt, hashlib, io, json, os, sqlite3, subprocess, time, zipfile

ROOT = r"D:\AIbrower\MediaEyeBrowser"
CMD = os.path.join(ROOT, "_dev", "panel_cmd.json")
DUMP = os.path.join(ROOT, "_dev", "panel_dump.jsonl")
BAK = os.path.join(ROOT, "_dev", "t_cfgio.mebbak")
DB = os.path.join(ROOT, "mediaeye.db")
INI = os.path.join(ROOT, "mediaeye.ini")
TABLES = ["bookmarks", "keywords", "accounts", "posts", "alerts", "llm_channels"]
u = ctypes.WinDLL("user32")
R = []


def chk(name, cond, detail=""):
    R.append((name, bool(cond), detail))
    print("  %s %-38s %s" % ("PASS" if cond else "FAIL", name, str(detail)[:180]))


def counts(path=DB):
    c = sqlite3.connect("file:%s?mode=ro" % path.replace("\\", "/"), uri=True)
    out = {}
    for t in TABLES:
        try:
            out[t] = c.execute("select count(*) from %s" % t).fetchone()[0]
        except Exception:
            out[t] = -1
    c.close()
    return out


def ini_get(k):
    t = io.open(INI, encoding="utf-8", errors="replace").read()
    for l in t.splitlines():
        if l.startswith(k + "="):
            return l.split("=", 1)[1]
    return ""


def find_win():
    hits = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(h, l):
        cls = ctypes.create_unicode_buffer(128); u.GetClassNameW(h, cls, 128)
        if cls.value == "MediaEyeBrowserClass" and u.IsWindowVisible(h):
            r = wt.RECT(); u.GetWindowRect(h, ctypes.byref(r))
            if r.right - r.left > 800:
                hits.append(h)
        return True
    u.EnumWindows(cb, 0)
    return hits[0] if hits else None


def fire(h, obj, wait=6):
    open(CMD, "w", encoding="utf-8").write(json.dumps(obj, ensure_ascii=False))
    u.PostMessageW(h, 0x8000 + 21, 0, 0)
    time.sleep(wait)


def dump_read():
    if not os.path.exists(DUMP):
        return []
    out = []
    for line in io.open(DUMP, encoding="utf-8", errors="replace"):
        line = line.strip()
        if not line:
            continue
        try:
            o = json.loads(line)
        except Exception:
            continue
        out.append(o)
    open(DUMP, "w", encoding="utf-8").close()
    return out


if __name__ == "__main__":
    subprocess.run(["powershell", "-Command",
                    "Get-Process MediaEyeBrowser -ErrorAction SilentlyContinue | Stop-Process -Force"],
                   capture_output=True)
    time.sleep(2)
    open(os.path.join(ROOT, "_dev", "panel_dump.on"), "w").close()
    open(os.path.join(ROOT, "_dev", "test_cmd.on"), "w").close()
    if os.path.exists(BAK):
        os.remove(BAK)
    open(DUMP, "w", encoding="utf-8").close()

    base = counts()
    base_theme = ini_get("theme")
    print("基线:", base, "theme=" + base_theme)

    p = subprocess.Popen([os.path.join(ROOT, "MediaEyeBrowser.exe")], cwd=ROOT)
    h = None
    for _ in range(60):
        time.sleep(0.5)
        h = p.pid and find_win()
        if h:
            break
    print("hwnd", h)
    u.SetWindowPos(h, -1, 0, 0, 0, 0, 1 | 2)
    time.sleep(9)

    print("=== 1 备份全部配置")
    fire(h, {"cmd": "cfg_backup", "params": {"path": BAK}}, 12)
    ds = [d for d in dump_read() if d.get("type") == "cfg_result"]
    chk("备份回执 ok", ds and ds[-1]["data"].get("ok"), ds[-1]["data"].get("msg") if ds else "无回执")
    chk("生成 .mebbak 文件", os.path.exists(BAK), "%.1f KB" % (os.path.getsize(BAK) / 1024) if os.path.exists(BAK) else "无")

    print("=== 2 校验备份内容")
    z = zipfile.ZipFile(BAK)
    names = z.namelist()
    chk("包含 manifest/db/ini", set(["manifest.json", "mediaeye.db", "mediaeye.ini"]).issubset(set(names)), names)
    man = json.loads(z.read("manifest.json").decode())
    db_in_zip = z.read("mediaeye.db")
    chk("内部 SHA256 一致", hashlib.sha256(db_in_zip).hexdigest() == man.get("dbSha256"),
        man.get("dbSha256", "")[:16])
    mc = man.get("counts", {})
    same = all(mc.get(k) == base[k] for k in TABLES)
    chk("manifest 行数与库一致", same, {k: (mc.get(k), base[k]) for k in TABLES})
    tmpdb = os.path.join(ROOT, "_dev", "t_cfgio_extract.db")
    open(tmpdb, "wb").write(db_in_zip)
    ext = counts(tmpdb)
    chk("解出的库可读且行数一致", ext == base, ext)
    os.remove(tmpdb)

    print("=== 3 人为改动")
    fire(h, {"cmd": "theme_set", "params": {"id": 3 if base_theme != "3" else 5}}, 3)
    TESTWORD = "备份恢复测试词%d" % int(time.time() % 100000)
    fire(h, {"cmd": "kw_add", "params": {"word": TESTWORD, "type": "filter"}}, 4)
    after = counts()
    chk("改动已生效（关键词 +1）", after["keywords"] == base["keywords"] + 1,
        "%s → %s" % (base["keywords"], after["keywords"]))
    chk("主题已改动", ini_get("theme") != base_theme, "%s → %s" % (base_theme, ini_get("theme")))

    print("=== 4 恢复（force=1，程序会自动重启）")
    fire(h, {"cmd": "cfg_restore", "params": {"path": BAK, "force": "1"}}, 6)
    ds = [d for d in dump_read() if d.get("type") == "cfg_result"]
    chk("恢复回执 ok", ds and ds[-1]["data"].get("ok"), ds[-1]["data"].get("msg") if ds else "无回执")
    # 等批处理替换 + 重启
    h2 = None
    for _ in range(60):
        time.sleep(1)
        h2 = find_win()
        if h2:
            break
    chk("程序已自动重启", h2 is not None, "hwnd %s" % h2 if h2 else "未检测到窗口")
    time.sleep(8)

    print("=== 5 恢复结果复核")
    # 库可能被新进程占用：只读连接仍可用
    restored = counts()
    chk("各表行数回到基线", restored == base, {k: (restored[k], base[k]) for k in TABLES})
    zz = zipfile.ZipFile(BAK)
    bak_ini = zz.read("mediaeye.ini").decode("utf-8", "replace")
    bak_theme = ""
    for l in bak_ini.splitlines():
        if l.startswith("theme="):
            bak_theme = l.split("=", 1)[1]
    chk("主题回到备份内取值", ini_get("theme") == bak_theme,
        "%s / 备份内 %s（测试前基线 %s）" % (ini_get("theme"), bak_theme, base_theme))
    safe_dir = os.path.join(ROOT, "backup")
    pres = [d for d in os.listdir(safe_dir) if d.startswith("pre_restore_")] if os.path.isdir(safe_dir) else []
    chk("恢复前已自动安全备份", bool(pres), pres[-1] if pres else "无")

    print("\n=== 汇总: 通过 %d / 失败 %d" % (sum(1 for _, o, _ in R if o), sum(1 for _, o, _ in R if not o)))
    for n, o, d in R:
        if not o:
            print("  FAIL:", n, "|", str(d)[:200])
    for mk in ("panel_dump.on", "test_cmd.on"):
        try:
            os.remove(os.path.join(ROOT, "_dev", mk))
        except Exception:
            pass
