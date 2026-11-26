# -*- coding: utf-8 -*-
"""出厂测试驱动库：进程生命周期 / 窗口激活 / 控件枚举 / 合成点击 / 像素 / DB / ini / 资源计数。

判定纪律（沉淀自本项目历史）：
  - 功能成败首选 **SQLite 状态断言**，截图/像素只用于"是否渲染/有无遮挡"的定性确认；
  - 合成点击前必须真正激活窗口（AttachThreadInput + SetForegroundWindow + 回读校验），否则点击落到别的窗口；
  - 主窗按「可见 + 面积最大」选取；坐标一律从最新 GetWindowRect 现取。
"""
import ctypes
import json
import os
import sqlite3
import subprocess
import time
from ctypes import wintypes as wt

ROOT = r'D:\AIbrower\MediaEyeBrowser'
EXE = os.path.join(ROOT, 'MediaEyeBrowser.exe')
DB = os.path.join(ROOT, 'mediaeye.db')
INI = os.path.join(ROOT, 'mediaeye.ini')
OUT = os.path.join(ROOT, 'tests', 'factory')
SHOTS = os.path.join(OUT, 'shots')
FAILS = os.path.join(OUT, 'failures')
for d in (SHOTS, FAILS):
    os.makedirs(d, exist_ok=True)

u32 = ctypes.WinDLL('user32', use_last_error=True)
k32 = ctypes.WinDLL('kernel32', use_last_error=True)
psapi = ctypes.WinDLL('psapi', use_last_error=True)
u32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
u32.GetWindowRect.restype = ctypes.c_bool
u32.IsWindowVisible.restype = ctypes.c_bool
u32.IsWindowEnabled.restype = ctypes.c_bool
u32.GetWindow.restype = wt.HWND
u32.WindowFromPoint.restype = wt.HWND
u32.GetForegroundWindow.restype = wt.HWND
u32.GetDlgItem.restype = wt.HWND
u32.GetParent.restype = wt.HWND

PS = ['powershell', '-NoProfile', '-Command']
KILL = ("Get-Process MediaEyeBrowser,msedgewebview2 -ErrorAction SilentlyContinue | Stop-Process -Force")


def kill_all(pause=2.0):
    subprocess.run(PS + [KILL], capture_output=True)
    time.sleep(pause)


def ini_read():
    d = {}
    if os.path.exists(INI):
        with open(INI, 'r', encoding='utf-8', errors='replace') as f:
            for line in f:
                line = line.strip()
                if '=' in line and not line.startswith('#'):
                    k, v = line.split('=', 1)
                    d[k.strip()] = v.strip()
    return d


def ini_write(pairs, remove=()):
    """就地改 ini（保留顺序与注释），返回原始内容以便还原。"""
    orig = open(INI, 'r', encoding='utf-8', errors='replace').read() if os.path.exists(INI) else ''
    lines = orig.splitlines()
    out, seen = [], set()
    for line in lines:
        s = line.strip()
        if '=' in s and not s.startswith('#'):
            k = s.split('=', 1)[0].strip()
            if k in remove:
                seen.add(k)
                continue
            if k in pairs:
                out.append('%s=%s' % (k, pairs.pop(k)))
                seen.add(k)
                continue
        out.append(line)
    for k, v in pairs.items():
        out.append('%s=%s' % (k, v))
    open(INI, 'w', encoding='utf-8', newline='').write('\r\n'.join(out) + '\r\n')
    return orig


def ini_restore(orig):
    open(INI, 'w', encoding='utf-8', newline='').write(orig)


def db(sql, args=()):
    """只读查询（WAL 下可与应用并发读）。写操作请用 db_write。"""
    for attempt in range(4):
        try:
            c = sqlite3.connect('file:%s?mode=ro' % DB.replace('\\', '/'), uri=True, timeout=5)
            c.text_factory = lambda b: b.decode('utf-8', 'replace')
            try:
                return c.execute(sql, args).fetchall()
            finally:
                c.close()
        except sqlite3.OperationalError as e:
            if attempt == 3:
                raise
            time.sleep(0.6 + attempt * 0.6)


def db_count(table, where='1=1', args=()):
    return db('SELECT COUNT(*) FROM %s WHERE %s' % (table, where), args)[0][0]


def db_tables():
    return [r[0] for r in db("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]


class App:
    """被测应用。start() 后可用 children()/ctl()/click() 驱动。"""

    def __init__(self):
        self.proc = None
        self.hwnd = None
        self.pid = None
        self.ini_backup = None
        self.startup_s = 0.0

    # ---------- 生命周期 ----------
    def start(self, wait=13.0, ini_patch=None, ini_remove=(), expect_alive=True, kill_first=True):
        self.ini_backup = None
        if ini_patch is not None or ini_remove:
            self.ini_backup = ini_write(dict(ini_patch or {}), ini_remove)
        if kill_first:
            kill_all(1.0)      # 清掉残留实例（单实例互斥会让新进程静默退出）
        self.pid = None
        self.proc = subprocess.Popen([EXE], cwd=ROOT)
        t0 = time.time()
        deadline = time.time() + wait
        while time.time() < deadline:
            time.sleep(0.7)
            self.hwnd = self._find_main()
            if self.hwnd:
                break
        self.startup_s = time.time() - t0
        if self.hwnd:
            self.pid = self._pid_of(self.hwnd)
        elif expect_alive:
            raise AssertionError('启动 %.1fs 内未出现主窗口' % wait)
        return self

    def start_second(self, wait=6.0):
        """再起一个实例（单实例测试）；返回该子进程。"""
        return subprocess.Popen([EXE], cwd=ROOT)

    def stop(self):
        kill_all(0.8)
        if self.ini_backup is not None:
            ini_restore(self.ini_backup)
            self.ini_backup = None

    def alive(self):
        if not self.hwnd:
            return False
        return bool(u32.IsWindow(self.hwnd)) and bool(u32.IsWindowVisible(self.hwnd))

    def window_count(self, visible_only=True):
        return len(self._top_windows(visible_only))

    # ---------- 窗口 ----------
    @staticmethod
    def _pid_of(h):
        p = wt.DWORD()
        u32.GetWindowThreadProcessId(h, ctypes.byref(p))
        return p.value

    def _top_windows(self, visible_only=True):
        res = []
        mypid = self.proc.pid if self.proc else None

        @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
        def cb(h, l):
            if visible_only and not u32.IsWindowVisible(h):
                return True
            pid = self._pid_of(h)
            if mypid is None or pid == mypid:
                r = wt.RECT()
                u32.GetWindowRect(h, ctypes.byref(r))
                cls = ctypes.create_unicode_buffer(80)
                u32.GetClassNameW(h, cls, 80)
                txt = ctypes.create_unicode_buffer(160)
                u32.GetWindowTextW(h, txt, 160)
                res.append({'hwnd': h, 'cls': cls.value, 'title': txt.value,
                            'rect': (r.left, r.top, r.right, r.bottom),
                            'area': (r.right - r.left) * (r.bottom - r.top), 'pid': pid})
            return True

        u32.EnumWindows(cb, 0)
        return res

    def _find_main(self):
        ws = [w for w in self._top_windows() if w['cls'] == 'MediaEyeBrowserClass']
        if not ws:
            return None
        return max(ws, key=lambda w: w['area'])['hwnd']

    def close_dialogs(self):
        """关闭本进程残留的模态框（如"保存网页"弹出的系统另存框 #32770）。
           模态框会让主窗 EnableWindow(FALSE)：此后一切合成点击静默无效 → 必须先清掉。"""
        closed = []
        for w in self._top_windows():
            if w['hwnd'] == self.hwnd:
                continue
            if w['cls'] in ('#32770', 'MEBmDlgClass') or w['cls'].startswith('#327'):
                u32.PostMessageW(w['hwnd'], 0x0010, 0, 0)   # WM_CLOSE
                closed.append((w['cls'], w['title'][:20]))
        if closed:
            time.sleep(1.0)
        return closed

    def tops(self):
        return self._top_windows()

    @property
    def rect(self):
        r = wt.RECT()
        u32.GetWindowRect(self.hwnd, ctypes.byref(r))
        return (r.left, r.top, r.right, r.bottom)

    @property
    def size(self):
        l, t, r, b = self.rect
        return (r - l, b - t)

    @property
    def client(self):
        r = wt.RECT()
        u32.GetClientRect(self.hwnd, ctypes.byref(r))
        return (r.right - r.left, r.bottom - r.top)

    def title(self):
        t = ctypes.create_unicode_buffer(200)
        u32.GetWindowTextW(self.hwnd, t, 200)
        return t.value

    def is_zoomed(self):
        return bool(u32.IsZoomed(self.hwnd))

    def is_iconic(self):
        return bool(u32.IsIconic(self.hwnd))

    def activate(self, tries=8):
        """真正置前：AttachThreadInput + SetForegroundWindow + 回读校验。"""
        for _ in range(tries):
            fg = u32.GetForegroundWindow()
            if fg == self.hwnd:
                return True
            t_target = u32.GetWindowThreadProcessId(self.hwnd, None)
            t_self = k32.GetCurrentThreadId()
            u32.AttachThreadInput(t_self, t_target, True)
            try:
                u32.ShowWindow(self.hwnd, 5) if self.is_iconic() else None
                u32.BringWindowToTop(self.hwnd)
                u32.SetForegroundWindow(self.hwnd)
                u32.SetActiveWindow(self.hwnd)
                u32.SetFocus(self.hwnd)
            finally:
                u32.AttachThreadInput(t_self, t_target, False)
            time.sleep(0.25)
        return u32.GetForegroundWindow() == self.hwnd

    # ---------- 控件 ----------
    def children(self, visible_only=False):
        out = []

        @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
        def cb(h, l):
            if visible_only and not u32.IsWindowVisible(h):
                return True
            r = wt.RECT()
            u32.GetWindowRect(h, ctypes.byref(r))
            cls = ctypes.create_unicode_buffer(80)
            u32.GetClassNameW(h, cls, 80)
            txt = ctypes.create_unicode_buffer(300)
            u32.GetWindowTextW(h, txt, 300)
            par = u32.GetParent(h)
            pr = wt.RECT()
            if par:
                u32.GetWindowRect(par, ctypes.byref(pr))
            out.append({'hwnd': h, 'id': u32.GetDlgCtrlID(h), 'cls': cls.value, 'text': txt.value,
                        'rect': (r.left, r.top, r.right, r.bottom),
                        'size': (r.right - r.left, r.bottom - r.top),
                        'visible': bool(u32.IsWindowVisible(h)), 'enabled': bool(u32.IsWindowEnabled(h)),
                        'parent': par,
                        'prect': (pr.left, pr.top, pr.right, pr.bottom)})
            return True

        u32.EnumChildWindows(self.hwnd, cb, 0)
        return out

    def by_id(self, cid, visible_only=False):
        for c in self.children(visible_only):
            if c['id'] == cid:
                return c
        return None

    def all_by_id(self, cid):
        return [c for c in self.children() if c['id'] == cid]

    def ids(self):
        return sorted({c['id'] for c in self.children()})

    def by_text(self, kw, visible_only=True):
        return [c for c in self.children(visible_only) if kw in c['text']]

    # ---------- 交互 ----------
    def click_pt(self, x, y, activate=True):
        if activate:
            self.activate()
        u32.SetCursorPos(int(x), int(y))
        time.sleep(0.25)
        u32.mouse_event(0x0002, 0, 0, 0, 0)
        time.sleep(0.07)
        u32.mouse_event(0x0004, 0, 0, 0, 0)
        return (int(x), int(y))

    def click(self, cid=None, hwnd=None, dx=None, dy=None, activate=True):
        if hwnd is None:
            c = self.by_id(cid, visible_only=True) if isinstance(cid, int) else None
            if c is None:
                raise AssertionError('控件 id=%s 不存在或不可见' % cid)
            hwnd = c['hwnd']
        r = wt.RECT()
        u32.GetWindowRect(hwnd, ctypes.byref(r))
        x = (r.left + r.right) // 2 if dx is None else r.left + dx
        y = (r.top + r.bottom) // 2 if dy is None else r.top + dy
        return self.click_pt(x, y, activate)

    def key(self, vk, ctrl=False, shift=False, alt=False):
        self.activate()
        mods = [(0x11, ctrl), (0x10, shift), (0x12, alt)]
        for k, on in mods:
            if on:
                u32.keybd_event(k, 0, 0, 0)
        u32.keybd_event(vk, 0, 0, 0)
        time.sleep(0.05)
        u32.keybd_event(vk, 0, 2, 0)
        for k, on in reversed(mods):
            if on:
                u32.keybd_event(k, 0, 2, 0)

    def send_text(self, text):
        """向当前焦点控件输入文本（剪贴板法，支持中文/emoji）。"""
        self.activate()
        subprocess.run(PS + ['Set-Clipboard -Value ([Console]::In.ReadToEnd())'], input=text.encode('utf-8'),
                       capture_output=True)
        self.key(0x56, ctrl=True)
        time.sleep(0.2)

    # ---------- 资源/性能 ----------
    def _handle(self):
        return k32.OpenProcess(0x0400 | 0x0010, False, self.proc.pid)

    def gdi(self):
        return u32.GetGuiResources(self._handle(), 0)

    def userobj(self):
        return u32.GetGuiResources(self._handle(), 1)

    def mem_mb(self):
        class PMC(ctypes.Structure):
            _fields_ = [('cb', wt.DWORD), ('PageFaultCount', wt.DWORD), ('PeakWorkingSetSize', ctypes.c_size_t),
                        ('WorkingSetSize', ctypes.c_size_t), ('QuotaPeakPagedPoolUsage', ctypes.c_size_t),
                        ('QuotaPagedPoolUsage', ctypes.c_size_t), ('QuotaPeakNonPagedPoolUsage', ctypes.c_size_t),
                        ('QuotaNonPagedPoolUsage', ctypes.c_size_t), ('PagefileUsage', ctypes.c_size_t),
                        ('PeakPagefileUsage', ctypes.c_size_t)]
        pmc = PMC()
        pmc.cb = ctypes.sizeof(PMC)
        if not psapi.GetProcessMemoryInfo(self._handle(), ctypes.byref(pmc), pmc.cb):
            return 0.0
        return pmc.WorkingSetSize / 1048576.0

    def threads(self):
        return self.proc.pid and len([1]) or 0

    # ---------- 取证 ----------
    def _printwindow(self):
        """用 PrintWindow(PW_RENDERFULLCONTENT) 直接抓本窗口内容：
        不受其它窗口遮挡影响（历史坑：抓到前台聊天窗口 → 各主题像素完全相同 → C3 误判）。"""
        from PIL import Image
        if not self.hwnd:
            return None
        g32 = ctypes.WinDLL('gdi32', use_last_error=True)
        l, t, r, b = self.rect
        W, H = r - l, b - t
        if W <= 0 or H <= 0:
            return None
        # 先置顶+激活：被遮挡/非前台的窗口 PrintWindow 会返回空白帧
        u32.SetWindowPos(self.hwnd, -1, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)   # TOPMOST|NOMOVE|NOSIZE|NOACTIVATE
        u32.SetForegroundWindow(self.hwnd)
        time.sleep(0.35)
        hdc = u32.GetWindowDC(self.hwnd)
        mdc = g32.CreateCompatibleDC(hdc)
        bmp = g32.CreateCompatibleBitmap(hdc, W, H)
        old = g32.SelectObject(mdc, bmp)
        ok = u32.PrintWindow(self.hwnd, mdc, 2)

        class BMI(ctypes.Structure):
            _fields_ = [('biSize', wt.DWORD), ('biWidth', wt.LONG), ('biHeight', wt.LONG),
                        ('biPlanes', wt.WORD), ('biBitCount', wt.WORD), ('biCompression', wt.DWORD),
                        ('biSizeImage', wt.DWORD), ('biXPelsPerMeter', wt.LONG), ('biYPelsPerMeter', wt.LONG),
                        ('biClrUsed', wt.DWORD), ('biClrImportant', wt.DWORD)]
        bi = BMI()
        bi.biSize = ctypes.sizeof(BMI)
        bi.biWidth, bi.biHeight = W, -H
        bi.biPlanes, bi.biBitCount = 1, 32
        buf = ctypes.create_string_buffer(W * H * 4)
        got = g32.GetDIBits(mdc, bmp, 0, H, buf, ctypes.byref(bi), 0)
        g32.SelectObject(mdc, old)
        g32.DeleteObject(bmp)
        g32.DeleteDC(mdc)
        u32.ReleaseDC(self.hwnd, hdc)
        if not ok or not got:
            return None
        img = Image.frombuffer('RGBA', (W, H), buf, 'raw', 'BGRA', 0, 1)
        bg = Image.new('RGB', (W, H), (255, 255, 255))
        bg.paste(img, (0, 0), img)
        u32.SetWindowPos(self.hwnd, -2, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)   # HWND_NOTOPMOST
        return bg

    def shot(self, name):
        from PIL import ImageGrab
        p = os.path.join(SHOTS, name + '.png')
        img = self._printwindow()
        if img is None:                     # 兜底：置顶 + 激活后屏幕抓取
            l, t, r, b = self.rect
            u32.SetWindowPos(self.hwnd, -1, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)
            u32.SetForegroundWindow(self.hwnd)
            time.sleep(0.5)
            img = ImageGrab.grab(bbox=(l, t, r, b), all_screens=True)
        img.save(p)
        self._last_shot = img
        return p

    def dump(self):
        return {'title': self.title(), 'rect': self.rect, 'client': self.client,
                'zoomed': self.is_zoomed(), 'iconic': self.is_iconic(),
                'controls': len(self.children()), 'gdi': self.gdi(), 'user': self.userobj(),
                'mem_mb': round(self.mem_mb(), 1),
                'tops': [(w['cls'], w['title'], w['rect']) for w in self.tops()]}


def d2p(v):
    """设计像素 → 物理（DPI=240 即 ×2.5）"""
    return int(round(v * 2.5))


def laplacian_variance(path, box=None):
    from PIL import Image
    import numpy as np
    img = Image.open(path).convert('L')
    if box:
        img = img.crop(box)
    a = np.asarray(img, dtype=float)
    k = np.array([[0, 1, 0], [1, -4, 1], [0, 1, 0]], dtype=float)
    out = np.zeros_like(a)
    for i in range(1, a.shape[0] - 1):
        out[i, 1:-1] = (a[i - 1, 1:-1] + a[i + 1, 1:-1] + a[i, 1:-2] + a[i, 1:2][:, :1].shape[0] * 0 + a[i, 2:] + a[i, :-2]) * 0
    # 简化：用 numpy 卷积
    from numpy.lib.stride_tricks import sliding_window_view
    w = sliding_window_view(a, (3, 3))
    lap = (w * k).sum(axis=(2, 3))
    return float(lap.var())


def pixel(img, x, y):
    return tuple(int(v) for v in img.convert('RGB').getpixel((x, y)))


def avg_color(img, box):
    import numpy as np
    a = np.asarray(img.convert('RGB').crop(box), dtype=float)
    return tuple(int(v) for v in a.reshape(-1, 3).mean(axis=0))


def ascii_map(img, box, step=4, dark=150, light=235):
    """把区域打成 ASCII 图（定性看边框/底色/图标）"""
    import numpy as np
    a = np.asarray(img.convert('L').crop(box), dtype=int)[::step, ::step]
    return '\n'.join(''.join('#' if v < dark else ('.' if v < light else ' ') for v in row) for row in a)
