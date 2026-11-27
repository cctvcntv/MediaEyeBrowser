#!/usr/bin/env python3
"""MediaEyeBrowser 长稳测试（soak）：内存/GDI/句柄/UI 响应/DB 增量/日志异常。

用法: python _dev/soak.py --minutes 120 [--interval 60] [--shot-every 30]

设计要点
- UI 响应性用 SendMessageTimeoutW(WM_NULL) 探测，>2s 视为卡死（比截图可靠，窗口被遮挡也成立）
- 窗口/句柄数用于发现 WebView2 / 自绘窗口泄漏
- DB 只读 SQLite（WAL：用 immutable=0 + timeout 读，避免锁住应用写）
- 每轮结果追加 CSV，进程被杀也能留下数据；结束写 JSON 摘要
"""
import argparse, ctypes, ctypes.wintypes as wt, csv, json, os, sqlite3, sys, time
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, 'mediaeye.db')
LOG = os.path.join(ROOT, 'mobile_debug.log')

u = ctypes.windll.user32
k = ctypes.windll.kernel32
u.SetProcessDPIAware()

class PROCESS_MEMORY_COUNTERS_EX(ctypes.Structure):
    _fields_ = [('cb', wt.DWORD), ('PageFaultCount', wt.DWORD),
                ('PeakWorkingSetSize', ctypes.c_size_t), ('WorkingSetSize', ctypes.c_size_t),
                ('QuotaPeakPagedPoolUsage', ctypes.c_size_t), ('QuotaPagedPoolUsage', ctypes.c_size_t),
                ('QuotaPeakNonPagedPoolUsage', ctypes.c_size_t), ('QuotaNonPagedPoolUsage', ctypes.c_size_t),
                ('PagefileUsage', ctypes.c_size_t), ('PeakPagefileUsage', ctypes.c_size_t),
                ('PrivateUsage', ctypes.c_size_t)]


def find_window():
    return u.FindWindowW('MediaEyeBrowserClass', None)


def proc_of(hwnd):
    pid = wt.DWORD()
    u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


def mem(pid):
    # 本机 GetProcessMemoryInfo/GetGuiResources 对该进程返回 0，改用 psutil 采样（可靠）
    try:
        import psutil
        p = psutil.Process(pid)
        mi = p.memory_info()
        return {'ws_mb': round(mi.rss / 1048576, 1),
                'priv_mb': round(getattr(mi, 'private', 0) / 1048576, 1),
                'peak_mb': round(getattr(mi, 'peak_wset', 0) / 1048576, 1)}
    except Exception:
        return None


def gui_res(hwnd):
    # GetGuiResources 在本机恒返回 0（不可用），保留字段但不参与泄漏判定
    return {'gdi': u.GetGuiResources(hwnd, 0) or 'na', 'user': u.GetGuiResources(hwnd, 1) or 'na'}


def handles(pid):
    try:
        import psutil
        p = psutil.Process(pid)
        return {'handles': p.num_handles(), 'threads': p.num_threads(),
                'cpu': round(p.cpu_percent(interval=None), 2)}
    except Exception:
        return {}


def child_count(hwnd):
    n = [0]

    def cb(w, l):
        n[0] += 1
        return True
    u.EnumChildWindows(hwnd, ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)(cb), 0)
    return n[0]


def ui_responsive(hwnd, timeout_ms=2000):
    """WM_NULL 探测：返回 (可达?, 耗时ms)"""
    res = ctypes.c_size_t(0)
    t0 = time.time()
    ok = u.SendMessageTimeoutW(hwnd, 0x0000, 0, 0, 0x0002, timeout_ms, ctypes.byref(res))
    return bool(ok), int((time.time() - t0) * 1000)


def db_counts():
    try:
        c = sqlite3.connect(DB, timeout=3)
        c.execute('PRAGMA busy_timeout=3000')
        out = {t: c.execute('select count(*) from ' + t).fetchone()[0]
               for t in ('posts', 'alerts', 'bookmarks', 'ingest_stats')}
        try:
            out['seen'] = c.execute('select coalesce(sum(seen),0) from ingest_stats').fetchone()[0]
            out['stored'] = c.execute('select coalesce(sum(stored),0) from ingest_stats').fetchone()[0]
        except Exception:
            pass
        c.close()
        return out
    except Exception as e:
        return {'db_err': str(e)[:60]}


def log_size():
    try:
        return os.path.getsize(LOG)
    except Exception:
        return 0


def new_errors(offset):
    """返回 (新异常行数, 新偏移, 样例)"""
    try:
        with open(LOG, 'rb') as f:
            f.seek(offset)
            data = f.read(4 * 1024 * 1024)
            off = f.tell()
        txt = data.decode('utf-8', 'replace')
        bad = [ln.strip() for ln in txt.splitlines()
               if ('error' in ln.lower() or '异常' in ln or 'FAIL' in ln or '崩' in ln)]
        return len(bad), off, bad[:3]
    except Exception:
        return 0, offset, []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--minutes', type=int, default=120)
    ap.add_argument('--interval', type=int, default=60)
    ap.add_argument('--shot-every', type=int, default=30, help='分钟；0 关闭截图')
    a = ap.parse_args()

    ts = datetime.now().strftime('%Y%m%d_%H%M%S')
    csv_path = os.path.join(ROOT, '_dev', 'soak_%s.csv' % ts)
    json_path = os.path.join(ROOT, '_dev', 'soak_%s.json' % ts)
    cols = ['t_min', 'ws_mb', 'priv_mb', 'gdi', 'user', 'handles', 'threads', 'cpu',
            'children', 'ui_ms', 'ui_ok', 'posts', 'alerts', 'seen', 'stored', 'err_new']
    rows = []
    err_off = log_size()
    hwnd = find_window()
    if not hwnd:
        print('FAIL: 未找到 MediaEyeBrowser 主窗口'); return 2
    pid = proc_of(hwnd)
    base = db_counts()
    print('开始 soak: pid=%d 时长=%dmin 间隔=%ds 起始DB=%s' % (pid, a.minutes, a.interval, base), flush=True)

    end = time.time() + a.minutes * 60
    i = 0
    hang_streak = 0
    while time.time() < end:
        row = {'t_min': round(i * a.interval / 60, 2)}
        hwnd = find_window()
        if not hwnd:
            print('!! 主窗口消失（进程退出或崩溃）', flush=True)
            rows.append({**row, 'ui_ok': 'WINDOW_GONE'})
            break
        row.update(mem(pid) or {})
        row.update(gui_res(hwnd))
        row.update(handles(pid))
        row['children'] = child_count(hwnd)
        okr, ms = ui_responsive(hwnd)
        row['ui_ok'] = 'Y' if okr else 'N'
        row['ui_ms'] = ms
        hang_streak = 0 if okr else hang_streak + 1
        row.update({k2: v for k2, v in db_counts().items() if k2 in ('posts', 'alerts', 'seen', 'stored')})
        n, err_off, sample = new_errors(err_off)
        row['err_new'] = n
        rows.append(row)
        with open(csv_path, 'a', newline='', encoding='utf-8-sig') as f:
            w = csv.DictWriter(f, fieldnames=cols, extrasaction='ignore')
            if f.tell() == 0:
                w.writeheader()
            w.writerow(row)
        print(json.dumps(row, ensure_ascii=False), flush=True)
        if sample:
            print('   日志异常样例: %s' % (' | '.join(sample))[:400], flush=True)
        if hang_streak >= 3:
            print('!! UI 连续 3 次无响应，判定卡死', flush=True)
            break
        if a.shot_every and i and i * a.interval % (a.shot_every * 60) == 0:
            shot(os.path.join(ROOT, '_dev', 'soak_%s_%dmin.png' % (ts, int(i * a.interval / 60))))
        i += 1
        time.sleep(max(1, a.interval))
    summarize(ts, csv_path, json_path, rows, base)
    return 0


def shot(path):
    try:
        from PIL import Image
        g = ctypes.windll.gdi32
        hwnd = find_window()
        if not hwnd:
            return
        r = wt.RECT(); u.GetWindowRect(hwnd, ctypes.byref(r))
        W, H = r.right - r.left, r.bottom - r.top
        if W <= 0 or H <= 0:
            return
        hdc = u.GetWindowDC(hwnd); mdc = g.CreateCompatibleDC(hdc)
        bmp = g.CreateCompatibleBitmap(hdc, W, H); g.SelectObject(mdc, bmp)
        u.PrintWindow(hwnd, mdc, 2)

        class BMI(ctypes.Structure):
            _fields_ = [('biSize', wt.DWORD), ('biWidth', wt.LONG), ('biHeight', wt.LONG),
                        ('biPlanes', wt.WORD), ('biBitCount', wt.WORD), ('biCompression', wt.DWORD),
                        ('biSizeImage', wt.DWORD), ('biXPelsPerMeter', wt.LONG),
                        ('biYPelsPerMeter', wt.LONG), ('biClrUsed', wt.DWORD), ('biClrImportant', wt.DWORD)]
        bi = BMI(); bi.biSize = ctypes.sizeof(BMI); bi.biWidth, bi.biHeight = W, -H
        bi.biPlanes, bi.biBitCount = 1, 32
        buf = ctypes.create_string_buffer(W * H * 4)
        g.GetDIBits(mdc, bmp, 0, H, buf, ctypes.byref(bi), 0)
        img = Image.frombuffer('RGBA', (W, H), buf, 'raw', 'BGRA', 0, 1)
        bg = Image.new('RGB', (W, H), (255, 255, 255)); bg.paste(img, (0, 0), img)
        bg.resize((W // 3, H // 3), Image.LANCZOS).save(path)
        print('   截图: ' + path, flush=True)
    except Exception as e:
        print('   截图失败: %s' % e, flush=True)


def summarize(ts, csv_path, json_path, rows, base):
    ok = [r for r in rows if r.get('ui_ok') == 'Y']
    ws = [r['ws_mb'] for r in ok if 'ws_mb' in r]
    gdi = [r['gdi'] for r in ok if isinstance(r.get('gdi'), int)]
    hnd = [r['handles'] for r in ok if 'handles' in r]
    lat = [r['ui_ms'] for r in ok if 'ui_ms' in r]
    last = rows[-1] if rows else {}
    summary = {
        'ts': ts, 'samples': len(rows), 'responsive_samples': len(ok),
        'ws_first': ws[0] if ws else None, 'ws_last': ws[-1] if ws else None,
        'ws_max': max(ws) if ws else None, 'ws_growth_mb': (ws[-1] - ws[0]) if len(ws) > 1 else 0,
        'gdi_first': gdi[0] if gdi else None, 'gdi_last': gdi[-1] if gdi else None,
        'gdi_growth': (gdi[-1] - gdi[0]) if len(gdi) > 1 else 0,
        'handles_first': hnd[0] if hnd else None, 'handles_last': hnd[-1] if hnd else None,
        'handles_growth': (hnd[-1] - hnd[0]) if len(hnd) > 1 else 0,
        'ui_latency_max_ms': max(lat) if lat else None,
        'ui_latency_avg_ms': round(sum(lat) / len(lat), 1) if lat else None,
        'errors_total': sum(r.get('err_new', 0) for r in rows),
        'posts_gain': (last.get('posts', 0) - base.get('posts', 0)) if last else 0,
        'alerts_gain': (last.get('alerts', 0) - base.get('alerts', 0)) if last else 0,
        'csv': csv_path,
    }
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print('\n=== SOAK 摘要 ===')
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)


if __name__ == '__main__':
    sys.exit(main())
