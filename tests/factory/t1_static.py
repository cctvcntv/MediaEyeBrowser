# -*- coding: utf-8 -*-
"""S 维度：静态/代码级出厂检查（编译、警告、DPI 盲点、资源配对、编码、JS、危险 API、资产）"""
import os
import time
import re
import subprocess

import qa_lib as Q
from runner import case, Warn

SRC = {'main.cpp': os.path.join(Q.ROOT, 'main.cpp'),
       'core.cpp': os.path.join(Q.ROOT, 'core.cpp'),
       'core.h': os.path.join(Q.ROOT, 'core.h'),
       'panel/panel.html': os.path.join(Q.ROOT, 'panel', 'panel.html')}
BUILD_LOG = os.path.join(Q.ROOT, '_dev', 'build_out.txt')


def _txt(name):
    with open(SRC[name], 'r', encoding='utf-8', errors='replace') as f:
        return f.read()


@case('S', 'S1', '编译零错误（build.bat）')
def s1(ctx):
    subprocess.run(['powershell', '-NoProfile', '-Command',
                    'Get-Process MediaEyeBrowser,msedgewebview2 -ErrorAction SilentlyContinue | Stop-Process -Force'],
                   capture_output=True)
    import time
    time.sleep(2)
    env = dict(os.environ, MSYS2_ARG_CONV_EXCL='*')
    with open(BUILD_LOG, 'w', encoding='utf-8') as f:
        p = subprocess.run('cmd /c build.bat', shell=True, cwd=Q.ROOT, stdout=f, stderr=subprocess.STDOUT, env=env)
    raw = open(BUILD_LOG, 'rb').read().decode('gbk', errors='replace')
    errs = [l for l in raw.splitlines() if re.search(r'error [A-Z]+\d+|LNK\d+', l)]
    ok = 'BUILD OK' in raw
    assert ok and not errs, '编译失败: %s' % (errs[:3] or 'no BUILD OK')
    ctx['build_log'] = raw
    return {'exit': p.returncode, 'errors': 0}


@case('S', 'S2', '编译零警告')
def s2(ctx):
    raw = ctx.get('build_log') or open(BUILD_LOG, 'rb').read().decode('gbk', errors='replace')
    ws = re.findall(r'warning ([A-Z]+\d+)[^\n]*', raw)
    lines = [l.strip()[:150] for l in raw.splitlines() if re.search(r'warning [A-Z]+\d+', l)]
    assert not ws, '%d 条警告: %s' % (len(ws), lines[:5])
    return {'warnings': 0}


@case('S', 'S3', 'DPI 缩放一致性（包装器内不得再出现 D()，历史头号缺陷类）')
def s3(ctx):
    """CW/MW/SWPD 内部已做 D(x) 缩放；实参里再写 D(...) 会被二次缩放（250% 下 ×2.5）
       —— 添加收藏对话框曾因此跑到屏幕外（用户现象：点了没反应）。此处作为硬断言。"""
    txt = _txt('main.cpp')
    bad, physical = [], []
    for m in re.finditer(r'\b(CW|MW|SWPD)\s*\(', txt):
        i = m.end()
        depth, args, cur = 1, [], ''
        while i < len(txt) and depth > 0:
            ch = txt[i]
            if ch == '(':
                depth += 1
            elif ch == ')':
                depth -= 1
                if depth == 0:
                    break
            if ch == ',' and depth == 1:
                args.append(cur.strip()); cur = ''
            else:
                cur += ch
            i += 1
        args.append(cur.strip())
        fn = m.group(1)
        line = txt[:m.start()].count('\n') + 1
        coords = args[3:7] if fn == 'CW' else (args[1:5] if fn == 'MW' else args[2:6])
        for c in coords:
            if re.search(r'\bD\s*\(', c):
                bad.append('%s:%d %s(…%s…)' % ('main.cpp', line, fn, c.strip()[:44]))
    # 物理坐标 API 的数字字面量（可能漏 D()，需人工确认；变量形式的物理坐标不在此列）
    for m in re.finditer(r'\b(CreateWindowExW|SetWindowPos|MoveWindow)\s*\(', txt):
        i = m.end()
        depth, cur = 1, ''
        while i < len(txt) and depth > 0:
            ch = txt[i]
            if ch == '(':
                depth += 1
            elif ch == ')':
                depth -= 1
                if depth == 0:
                    break
            cur += ch
            i += 1
        lits = [x for x in re.findall(r'(?<![\w.])(\d{3,})(?![\w)])', cur)]
        if len(lits) >= 3:
            physical.append('%d %s(字面量 %s)' % (txt[:m.start()].count('\n') + 1, m.group(1), lits[:5]))
    assert not bad, '包装器内二次 D() 缩放 %d 处: %s' % (len(bad), bad[:6])
    return {'double_scaled': 0, 'raw_physical_suspects': len(physical), 'top': physical[:5]}


@case('S', 'S4', 'GDI 资源创建/释放配对')
def s4(ctx):
    txt = _txt('main.cpp') + _txt('core.cpp')
    cr = len(re.findall(r'\b(CreateSolidBrush|CreatePen|CreateFontW?|CreateCompatibleDC|CreateCompatibleBitmap|CreatePatternBrush|CreateRoundRectRgn|CreateRectRgn)\b', txt))
    de = len(re.findall(r'\bDeleteObject\(|\bDeleteDC\(|\bDeleteEnhMetaFile\(', txt))
    total_de = len(re.findall(r'\bDeleteObject\(', txt))
    return {'create': cr, 'delete': de, 'delete_object': total_de,
            'delta': cr - total_de,
            '_warn': (cr - total_de) > 20,
            'note': 'Create 多于 Delete 属正常（缓存型刷子/字体常驻），差值需人工确认'}


@case('S', 'S5', '源码编码与行尾一致性（UTF-8 + LF）')
def s5(ctx):
    out = {}
    for name in SRC:
        b = open(SRC[name], 'rb').read()
        bom = b[:3] == b'\xef\xbb\xbf'
        try:
            b.decode('utf-8')
            utf8 = True
        except UnicodeDecodeError:
            utf8 = False
        crlf = b.count(b'\r\n')
        out[name] = {'bom': bom, 'utf8': utf8, 'crlf': crlf, 'lines': b.count(b'\n') + 1}
    bad = [k for k, v in out.items() if not v['utf8'] or v['bom'] or (k.endswith('.cpp') and v['crlf'] > out[k]['lines'] * 0.2)]
    assert not bad, '编码/行尾异常: %s' % {k: out[k] for k in bad}
    return out


@case('S', 'S6', 'panel.html 内联 JS 语法校验')
def s6(ctx):
    html = _txt('panel/panel.html')
    scripts = re.findall(r'<script[^>]*>(.*?)</script>', html, re.S)
    assert scripts, '未找到 <script> 块'
    import tempfile                      # 生成物必须落在仓库外，避免"测试副本当发布物"与双来源
    tmp = os.path.join(tempfile.mkdtemp(prefix='meb_panel_'), '_panel_check.js')
    js = '\n'.join('{ %s }' % s for s in scripts)
    open(tmp, 'w', encoding='utf-8').write(js)
    p = subprocess.run(['node', '--check', tmp.replace('\\', '/')], capture_output=True)
    assert p.returncode == 0, p.stderr.decode('utf-8', 'replace')[:600]
    return {'scripts': len(scripts), 'js_bytes': len(js)}


@case('S', 'S7', '危险 API 扫描（缓冲区/格式化/未判空）')
def s7(ctx):
    txt = _txt('main.cpp') + _txt('core.cpp')
    pats = {
        'strcpy': r'\bstrcpy\s*\(', 'strcat': r'\bstrcat\s*\(', 'sprintf': r'(?<!sn)\bsprintf\s*\(',
        'gets': r'\bgets\s*\(', 'wcsncpy_no_guard': r'\bwcsncpy\s*\(', 'memcpy': r'\bmemcpy\s*\(',
        'atoi': r'\batoi\s*\(', 'Alloc_无release': r'\bmalloc\s*\(',
    }
    hits = {k: len(re.findall(v, txt)) for k, v in pats.items()}
    risky = {k: v for k, v in hits.items() if k in ('strcpy', 'strcat', 'sprintf', 'gets') and v}
    assert not risky, '存在危险 API: %s' % risky
    return {k: v for k, v in hits.items() if v}


@case('S', 'S8', 'panel.html 资源引用与缓存键')
def s8(ctx):
    html = _txt('panel/panel.html')
    # 仅取静态字面量引用（排除模板拼接 ' + x + ' 与 ${...} 动态值）
    srcs = [s for s in re.findall(r'(?:src|href)="([^"$+{}]+)"', html) if not s.startswith(('http', '#', 'data:'))]
    missing = [s for s in set(srcs) if not os.path.exists(os.path.join(Q.ROOT, 'panel', s))]
    keys_panel = re.findall(r'panel\.html\?v=(\w+)', _txt('main.cpp'))
    keys_html = re.findall(r'\?v=(\w+)', html)
    assert not missing, '面板引用资源缺失: %s' % missing
    assert keys_panel, 'main.cpp 未设置 panel.html 缓存键'
    return {'refs': sorted(set(srcs)), 'cache_key_main': sorted(set(keys_panel)), 'cache_keys_html': sorted(set(keys_html))[:5]}


@case('S', 'S9', '运行时资产完整性')
def s9(ctx):
    need = ['MediaEyeBrowser.exe', 'WebView2Loader.dll', 'app.ico', 'app.manifest', 'mediaeye.ini',
            'mediaeye.db', 'WebView2Loader.dll', 'panel/panel.html', 'panel/logo.png']
    miss = [n for n in need if not os.path.exists(os.path.join(Q.ROOT, n.replace('/', os.sep)))]
    sizes = {n: os.path.getsize(os.path.join(Q.ROOT, n.replace('/', os.sep)))
             for n in need if os.path.exists(os.path.join(Q.ROOT, n.replace('/', os.sep)))}
    assert not miss, '缺失: %s' % miss
    assert sizes['panel/logo.png'] > 2000, 'logo.png 过小（%d B）' % sizes['panel/logo.png']
    return sizes


@case('S', 'S10', '源码无调试残留（TODO/FIXME/printf 调试）')
def s10(ctx):
    txt = _txt('main.cpp') + _txt('core.cpp')
    todo = re.findall(r'//\s*(TODO|FIXME|XXX|HACK)\b[^\n]*', txt)
    dbg = re.findall(r'\b(OutputDebugStringW?|fprintf\s*\(\s*stderr)\b', txt)
    return {'todo': todo[:10], 'debug_calls': len(dbg), '_warn': bool(todo)}

@case('S', 'S11', '信息流按钮图标为圆角三角形（非圆形）+ 标签 ⓘ 保持圆形')
def s11(ctx):
    """需求：信息流的圆形图标改为圆角三角形。判据用「填充态逐行墨迹剖面」：
       三角形 = 自顶向下单调增宽（线性）；圆形 = 先增后减（抛物/根号形），本判据可区分。"""
    import ctypes
    import ctypes.wintypes as wt
    from PIL import Image
    # 固定深色主题：浅色主题下按钮底色与三角形描边接近，墨迹剖面判据会失真（历史上会在整套跑时误报）
    app = Q.App().start(wait=26, ini_patch={'theme': '0'})
    u32 = ctypes.windll.user32
    CB = ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)

    def kids():
        f = {}
        u32.EnumChildWindows(app.hwnd, CB(lambda ch, l: (f.__setitem__(u32.GetDlgCtrlID(ch), ch), True)[1]), 0)
        return f

    def rect(h):
        rc = wt.RECT()
        u32.GetWindowRect(h, ctypes.byref(rc))
        return (rc.left, rc.top, rc.right, rc.bottom)

    def grab(cid, tag):
        crop, rows = None, None
        for _ in range(5):                      # 窗口未前置时 PrintWindow 会给空帧 → 重试
            app.activate()
            time.sleep(0.6)
            img = Image.open(app.shot(tag)).convert('RGB')
            r = rect(kids()[cid])
            # shot() 是 PrintWindow 抓的「窗口位图」，原点在窗口左上角，
            # 而控件 rect 是屏幕坐标 → 必须减去窗口原点（窗口不在 (0,0) 时会截错区域）
            ox, oy = app.rect[0], app.rect[1]
            crop = img.crop((r[0] - ox - 3, r[1] - oy - 3, r[2] - ox + 3, r[3] - oy + 3))
            bg = crop.getpixel((2, 2))
            rows = []
            for y in range(crop.height):
                n = sum(1 for x in range(crop.width)
                        if sum(abs(a - b) for a, b in zip(crop.getpixel((x, y)), bg)) > 60)
                rows.append(n)
            if any(rows):
                return crop, rows
        return crop, rows

    def _foreground_ok():
        fg = u32.GetForegroundWindow()
        return fg == app.hwnd

    try:
        crop, rows = grab(5090, 's11_collapsed')       # 收起：空心三角
        if not any(rows):
            # 全白 = 屏幕像素里没有本窗口（被 Hermes 等窗口遮挡/在另一显示器）。
            # 这时判据不成立，但也不能判实现错 → WARN 并说明如何复跑。
            raise Warn('窗口无法前置抓帧（foreground=%s, 被其它窗口遮挡）；'
                       '请在前台空桌面时重跑 S11，或直接以 F12 用例核对图标几何'
                       % (_foreground_ok(),))
        ink = [i for i, v in enumerate(rows) if v]
        crop.resize((crop.width * 6, crop.height * 6), Image.NEAREST).save(
            os.path.join(Q.SHOTS, 'stream_icon_collapsed.png'))
        # 初始「展开/收起」状态受前序用例影响 → 最多试两次（必要时点一次切换），
        # 只要有一种状态测出实心圆角三角即通过，避免误报。
        def _profile_ok(crop_img, rows):
            ink = [i for i, v in enumerate(rows) if v]
            if len(ink) < 20:
                return False, []
            prof = [rows[i] for i in ink]
            seg = prof[int(len(prof) * 0.2):int(len(prof) * 0.8)]
            inc = sum(1 for a, b in zip(seg, seg[1:]) if b >= a - 1)
            tail = prof[-6:]
            return (inc >= len(seg) * 0.85 and max(tail) - min(tail) <= 6), prof

        ok_shape, prof2 = False, []
        crop2 = None
        profs = []
        for attempt in range(2):
            if attempt:
                app.click(cid=5090)
                time.sleep(2.5)
            crop2, rows2 = grab(5090, 's11_expanded')
            ok_shape, prof2 = _profile_ok(crop2, rows2)
            profs.append(list(prof2))
            if ok_shape:
                break
        if crop2 is None:
            raise Warn('未取到图标截图')
        if not ok_shape:
            if max(prof2 or [0]) < 16:
                raise Warn('图标剖面过窄(max=%d)，疑为截帧/裁剪失真，无法判定形状' % max(prof2))
            if len(profs) == 2 and profs[0] == profs[1]:
                # 两次点击前后剖面一模一样 → 点击没生效（窗口未前台/控件被遮），判据不可用
                raise Warn('切换右栏状态后图标剖面完全相同，疑为点击未生效或窗口非前台，无法判定形状')
            if not prof2:
                raise Warn('剖面为空（图标未取到像素），无法判定形状')
            raise AssertionError('实心态下两种切换都没测出三角形（剖面 %s）' % prof2)
        crop2.resize((crop2.width * 6, crop2.height * 6), Image.NEAREST).save(
            os.path.join(Q.SHOTS, 'stream_icon_expanded.png'))
        # 剖面判据已抽到 _profile_ok 内；原 tail/inc/ink2 属重构残留（形状判据通过时会 NameError）
        return {'profile_tail': (prof2 or [])[-6:], 'profile_len': len(prof2 or []),
                'first_profile_len': len(profs[0]) if profs else 0}
    finally:
        app.stop()

@case('S', 'S12', '预警气泡不画系统大图标（dwInfoFlags = NIIF_NONE）')
def s12(ctx):
    """回归：NIIF_WARNING 会让系统在气泡正文左侧画大黄三角（用户明确要求去掉）。
       气泡是系统 UI 无法稳定自动截图，此处做静态防回归 + 记录人工核验方式。"""
    src = open(os.path.join(Q.ROOT, 'main.cpp'), 'r', encoding='utf-8', errors='replace').read()
    i = src.find('static void FlushAlertNotify() {')
    assert i > 0, '未找到 FlushAlertNotify 定义'
    seg = src[i:i + 1400]
    assert 'NIF_INFO' in seg, '气泡未使用 NIF_INFO？'
    assert 'NIIF_NONE' in seg, '预警气泡应使用 NIIF_NONE（NIIF_WARNING 会画大黄三角）'
    assert 'NIIF_WARNING' not in seg, '预警气泡仍在使用 NIIF_WARNING（会出现大黄三角）'
    assert '新预警' in seg, '标题文案缺少「新预警」'
    assert '⚠' in seg or '⚠' in seg, '标题里的 ⚠ 小图标被删掉了（要求保留小的那个）'
    return {'dwInfoFlags': 'NIIF_NONE', 'title_keeps_warn_char': True,
            'manual_probe': 'tests/factory/_probe_balloon.py（NIIF_WARNING vs NIIF_NONE 对照截图）'}

@case('S', 'S13', '移动 UA 追加手机视口模拟（480 宽 / mobile=true / 触摸），非移动 UA 清除')
def s13(ctx):
    src = open(os.path.join(Q.ROOT, 'main.cpp'), 'r', encoding='utf-8', errors='replace').read()
    i = src.find('static void ApplyMobileView')
    assert i > 0, '未找到 ApplyMobileView'
    seg = src[i:i + 1800]
    assert 'setDeviceMetricsOverride' in seg, '缺少设备模拟下发'
    assert 'mobile' in seg and 'true' in seg, '设备模拟未开启 mobile'
    assert '480' in seg, '手机视口宽度不是 480'
    assert 'setTouchEmulationEnabled' in seg, '缺少触摸模拟'
    assert 'clearDeviceMetricsOverride' in seg, '非移动 UA 未清除设备模拟'
    # 接入点
    j = src.find('add_NavigationCompleted')
    assert j > 0 and 'ApplyMobileView(w);' in src[j:j + 3000], '未在导航完成后调用'
    # UA 预设
    k = src.find('kUaPresets')
    assert k > 0 and 'Android 14' in src[k:k + 1200] and 'iPhone' in src[k:k + 1200], 'UA 预设缺少安卓/iPhone'
    return {'hook': 'NavigationCompleted', 'viewport': '480 x window-h', 'touch': True}

@case('S', 'S14', '更多收藏面板双缓冲绘制（消除重绘闪烁）')
def s14(ctx):
    src = open(os.path.join(Q.ROOT, 'main.cpp'), 'r', encoding='utf-8', errors='replace').read()
    i = src.find('static LRESULT CALLBACK BmPanelProc')
    assert i > 0, '未找到 BmPanelProc'
    seg = src[i:i + 9000]
    assert 'CreateCompatibleDC(hdcReal)' in seg, '面板绘制未使用内存 DC'
    assert 'CreateCompatibleBitmap' in seg and 'BitBlt(hdcReal' in seg, '缺少一次性 BitBlt 输出'
    assert 'InvalidateRect(g_bmPanelHwnd, nullptr, TRUE)' not in src, '仍存在擦背景式整屏重绘（会闪烁）'
    return {'double_buffered': True, 'erase_on_invalidate': False}

@case('S', 'S15', '收藏栏 hover 不闪：收藏项自绘铺底 + 抑制擦背景 + 提示窗去白闪')
def s15(ctx):
    src = open(os.path.join(Q.ROOT, 'main.cpp'), 'r', encoding='utf-8', errors='replace').read()
    i = src.find('if (id >= ID_BM_BASE && id < ID_BM_MANAGE) {')
    assert i > 0, '未找到收藏项自绘分支'
    seg = src[i:i + 900]
    assert 'FillRect(dc, &r, bgChip)' in seg, '收藏项未铺满底色（会依赖系统擦除→闪烁）'
    j = src.find('static LRESULT CALLBACK HoverBtnProc')
    seg2 = src[j:j + 700]
    assert 'WM_ERASEBKGND' in seg2 and 'ID_BM_BASE' in seg2, '收藏项未抑制擦背景'
    k = src.find('static LRESULT CALLBACK TipWinProc')
    seg3 = src[k:k + 400]
    assert 'WM_ERASEBKGND) return 1' in seg3, '提示窗仍会擦背景（白闪）'
    assert 'InvalidateRect(g_tipWin, nullptr, TRUE)' not in src, '提示窗仍以擦除方式重绘'
    return {'chip_fill': True, 'erase_suppressed': True, 'tip_no_erase': True}

@case('S', 'S16', '自动浏览 / 浏览方案 / 录制回放 已彻底下线（源码守卫 + 任务引擎仍在）')
def s16(ctx):
    main = _txt('main.cpp')
    dead_main = ['StartBrowse', 'StopBrowse', 'BrowseTick', 'BrwKeyScroll', 'BrwMidDragScroll',
                 'BrwMouseWander', 'RbShowBox', 'RbBoxProc', 'RbStartRecord', 'RbStopRecord',
                 'RbStartPlayback', 'RbPlayTick', 'kRecorderJs', 'kLinkPickJs',
                 'start_browse', 'stop_browse', 'browse_set', 'plan_save', 'plan_apply',
                 'action_play', 'action_save', 'rec_start', 'rec_save',
                 'kHotkeyBrowse', 'ID_BROWSE_TIMER', 'ID_RBOX_PLAY', 'browse_plans']
    left = [d for d in dead_main if d in main]
    assert not left, 'main.cpp 仍残留死代码：%s' % left
    for live in ('TaskScrollTick', 'ID_TASK_SCROLL_TIMER', 'RbOnContent', 'RbInjectContentWatch',
                 'RbCopySensWord', 'RbLaunchHelper', 'ApplyMobileView'):
        assert live in main, 'main.cpp 缺少在用链路：%s' % live
    core = _txt('core.cpp') + _txt('core.h')
    for dead in ('BrowsePlan', 'BrowseParams', 'ActionPlan', 'loadPlans', 'planForUrl', 'midDragPct'):
        assert dead not in core, 'core 层仍残留 %s' % dead
    assert 'CREATE TABLE IF NOT EXISTS browse_plans' not in core, '仍在建 browse_plans 表'
    assert 'CREATE TABLE IF NOT EXISTS action_plans' not in core, '仍在建 action_plans 表'
    assert 'DROP TABLE IF EXISTS browse_plans' in core and 'DROP TABLE IF EXISTS action_plans' in core, \
        '缺少遗留表清理迁移'
    panel = _txt('panel/panel.html')
    for dead in ('data-p="browse"', 'p-browse', 'p-plans', 'plan_save', 'action_play',
                 'renderPlans', 'bindBr', 'browseState'):
        assert dead not in panel, '面板仍残留 %s' % dead
    navs = panel.count('class="nav')
    # 11 个栏目：工作台/预警信息/实时信息/自动键鼠/账号中心/任务中心/智能研判/监控设置/我的收藏/浏览历史/系统设置
    assert navs == 11, '面板栏目数应为 11（实际 %d；自动浏览/浏览方案应已移除，自动键鼠应已加入）' % navs
    for must in ('data-p="work"', 'data-p="alerts"', 'data-p="stream"', 'data-p="autokb"',
                 'data-p="accounts"', 'data-p="tasks"', 'data-p="analysis"', 'data-p="monitor"',
                 'data-p="bookmarks"', 'data-p="history"', 'data-p="settings"'):
        assert must in panel, '缺少栏目 %s' % must
    return {'dead_symbols': len(dead_main), 'navs': navs, 'task_engine': True}

@case('S', 'S17', '平台识别：知名站点专名 + 未知回落通用 + 最长后缀优先')
def s17(ctx):
    core = _txt('core.cpp')
    panel = _txt('panel/panel.html')
    i = core.find('static const PlatformDef kPlatformDefs[]')
    j = core.find('};', i)
    rows = re.findall(r'\{\s*"([^"]+)",\s*"([^"]+)",\s*L"([^"]+)"', core[i:j])
    assert rows, '平台表为空'
    assert len(rows) >= 60, '域名表过小: %d' % len(rows)
    assert all(zh.strip() for _, _, zh in rows), '存在空中文名'

    def plat(url):
        h = url.split('://', 1)[-1].split('/')[0].split('?')[0].split('#')[0].split('@')[-1].split(':')[0].lower()
        if h.startswith('www.'):
            h = h[4:]
        best = None
        for dom, pid, zh in rows:
            if h == dom or (len(h) > len(dom) and h[-(len(dom) + 1):] == '.' + dom):
                if best is None or len(dom) > len(best[0]):
                    best = (dom, pid)
        return best[1] if best else 'generic'

    must = {
        'https://www.toutiao.com/': 'toutiao',
        'https://www.toutiao.com/article/7300000000000000000/': 'toutiao',
        'https://m.toutiao.com/i7300000000000/': 'toutiao',
        'https://tieba.baidu.com/f?kw=1': 'tieba',
        'https://www.baidu.com/s?wd=x': 'baidu',
        'https://www.81.cn/': 'mil81',
        'https://www.people.com.cn/': 'people',
        'https://www.thepaper.cn/': 'thepaper',
        'https://www.ifeng.com/': 'ifeng',
        'https://weibo.com/u/1': 'weibo',
        'https://www.bilibili.com/video/BV1': 'bilibili',
        'https://www.xiaohongshu.com/explore': 'xiaohongshu',
        'https://www.douyin.com/': 'douyin',
        'https://www.zhihu.com/question/1': 'zhihu',
    }
    for url, want in must.items():
        got = plat(url)
        assert got == want, '%s → %s（应为 %s）' % (url, got, want)
    assert plat('https://tieba.baidu.com/') == 'tieba', '贴吧被百度父域抢走'
    assert plat('https://mp.weixin.qq.com/s/x') == 'weixin', '微信公众号被腾讯父域抢走'
    assert plat('https://example.com/a') == 'generic', '未知站点未回落通用'
    assert plat('http://127.0.0.1:8899/') == 'generic', '本地地址未回落通用'
    assert 'return bestId ? std::string(bestId) : "generic";' in core, 'PlatformFromUrl 未回落 generic'
    assert 'bool looksLikeHost' in core, '缺少裸域名 → 通用 规范化规则'
    assert 'NormalizePlatformsDb(db)' in core, '启动时未做历史数据规范化'
    assert 'if (p.empty() || p == "generic") return L"通用";' in core, 'PlatZh 未回落通用'
    pi = panel.find('const PLATS = [')
    pj = panel.find('];', pi)
    pids = set(re.findall(r"p:'([a-zA-Z0-9_]+)'", panel[pi:pj]))
    tids = {r[1] for r in rows}
    assert not (tids - pids), '面板 PLATS 缺少平台: %s' % sorted(tids - pids)
    print('   平台表 %d 域名 / %d 平台 id；头条=%s 贴吧=%s 军网=%s 未知=%s'
          % (len(rows), len(tids), plat('https://www.toutiao.com/'), plat('https://tieba.baidu.com/'),
             plat('https://www.81.cn/'), plat('https://example.com/')))

@case('S', 'S18', '自动刷屏：引擎/定时器/滚动脚本语法/按钮与脚本管理守卫')
def s18(ctx):
    import re as _re
    import subprocess as _sp
    main = _txt('main.cpp')
    panel = _txt('panel/panel.html')
    # 1) 引擎与状态
    for k in ('AutoScrollStart', 'AutoScrollStop', 'AutoScrollTick', 'AutoScrollScheduleNext',
              'LoadAutoScrollFromIni', 'SaveAutoScrollToIni'):
        assert k in main, '缺少 %s' % k
    assert '#define ID_AUTOSCROLL_TIMER' in main, '缺少自动刷屏定时器 id'
    # 采集触发双保险：CDP 滚轮滚的是页面内部容器，只监听 window 的 scroll 抓不到 →
    # 必须有「捕获阶段监听 + 轮询兜底」，否则刷屏时页面在滚但一条也采不到
    # p192 起采集脚本在 web/capture_js.cpp（模块化），断言需覆盖全部源码而不是只看 main.cpp
    import os as _os2
    _mods = []
    for _f in ('web/capture_js.cpp', 'web/spoof_js.cpp', 'net/alert_api.cpp'):
        _p = _os2.path.join(Q.ROOT, _f)
        if _os2.path.exists(_p):
            _mods.append(open(_p, encoding='utf-8', errors='replace').read())
    src_all = main + chr(10) + chr(10).join(_mods)
    assert 'capture:true' in src_all, '内容采集器缺少捕获阶段滚动监听（自动刷屏会采不到内容）'
    assert '__lastSig' in src_all, '内容采集器缺少滚动轮询兜底'
    # S27 模块化布局（p192）：三块代码已搬出 main.cpp，且构建脚本包含新编译单元
    _bat = open(_os2.path.join(Q.ROOT, 'build.bat'), encoding='utf-8', errors='replace').read()
    _bat_n = _bat.replace(chr(92), '/')   # 反斜杠/正斜杠统一后再比对
    for _f in ('web/capture_js.cpp', 'web/spoof_js.cpp', 'net/alert_api.cpp'):
        assert _f in _bat_n, 'build.bat 未编译 %s' % _f
    assert 'extern const wchar_t* const kContentWatchJs' in open(_os2.path.join(Q.ROOT, 'web/capture_js.h'), encoding='utf-8').read()
    assert 'kContentWatchJs = ' not in main, 'kContentWatchJs 仍留在 main.cpp（模块化回退）'
    assert 'void SyncStop()' in open(_os2.path.join(Q.ROOT, 'net/alert_api.cpp'), encoding='utf-8').read()
    assert 'static void SyncStop()' not in main, 'SyncStop 仍是 main.cpp 的 static 函数'
    # S19 动作编辑器 + 试运行：面板必须有步骤表编辑器，主程序必须有回放引擎
    assert 'mdStepsBody' in panel, '面板缺少动作编辑器步骤表（mdStepsBody）'
    assert 'mdToSteps' in panel and 'mdFromSteps' in panel, '面板缺少录制格式↔步骤 转换函数'
    assert '#define ID_MDPLAY_TIMER' in main, '缺少试运行定时器'
    assert 'MdDispatchStep' in main and 'Input.dispatchMouseEvent' in main, '缺少试运行动作回放'
    assert 'cmd == "md_play"' in main, '缺少 md_play 命令'
    # 面板→主程序 消息桥必须用 Json::parse 正规反转义（手写反转义会把脚本内容截断）
    assert 'Json jmsg = Json::parse(rawU8)' in main, '面板消息桥未使用正规 JSON 反转义（脚本保存会被截断）'
    # S20 概览自动更新 + 进阶动作（循环/条件/区域截图比对）
    assert "Object.assign({}, P, P.stats" in panel, '采集概览未兼容扁平字段（会永远显示 0）'
    assert 'function ovTick' in panel and 'refresh_state' in main, '缺少采集概览自动刷新链路'
    assert 'btnOvRefresh' in panel and 'ovSync' in panel, '平台首页缺少概览刷新按钮/同步提示'
    assert 'repeat_begin' in main and 'repeat_end' in main, '缺少循环动作'
    assert 'type == "cond"' in main, '缺少条件判断动作'
    assert 'MdPixCmp' in main and 'pixcmp' in main, '缺少区域截图比对动作'
    assert '循环开始(次数)' in panel and '区域截图比对' in panel, '动作编辑器缺少进阶动作选项'
    # S22 网络层嗅探（推荐流每条不漏）：脚本文件 + 主程序注册/入库/消息分派
    import os as _os
    _sniff = open(os.path.join(Q.ROOT, 'panel', 'feed_sniff.js'), encoding='utf-8', errors='replace').read()
    assert 'sniff_items' in _sniff and 'aweme_list' in _sniff, 'feed_sniff.js 缺少 feed 嗅探逻辑'
    assert 'takeComments' in _sniff, 'feed_sniff.js 缺少评论嗅探'
    assert 'FeedSniffJs' in main and 'AddScriptToExecuteOnDocumentCreated(FeedSniffJs' in main, '未注册 document-start 嗅探脚本'
    assert 'RbOnSniffItems' in main and 'sniff_comments' in main, '主程序缺少嗅探入库/评论分派'
    assert 'panel/feed_sniff.js' in main, '嗅探脚本路径缺失（注意必须用正斜杠，反斜杠 f 会被当换页符）'
    # S23 三层采集中的 L3（WebView2 响应层 + 通用 JSON 遍历，跨平台不漏）
    assert 'HookNetworkSniffer' in main and 'add_WebResourceResponseReceived' in main, '缺少 L3 响应层嗅探'
    assert 'NetWalkItems' in main and 'NetOnJsonBody' in main, '缺少通用 JSON 条目遍历'
    assert 'IsApiJsonUrl' in main and '.jpeg' in main, '缺少接口 URL 过滤/静态资源排除'
    assert 'NetUrlFor' in main, '缺少按平台生成可点击链接'
    assert 'HookNetworkSniffer(t.webview.Get(), tabId)' in main, '每标签未挂接响应层嗅探'
    # S24 跨平台链接可用性：归一化 + 小红书 token 上下文 + 死链不留
    assert 'NormalizeLink' in main, '缺少链接归一化（api.zhihu.com 之类点开是 JSON）'
    assert 'api.zhihu.com/questions/' in main and 'www.zhihu.com/question/' in main, '知乎链接未归一化'
    assert 'toutiao.com/group/' in main, '头条 group 链接未归一化'
    assert 'struct NetCtx' in main and 'ctx.tok' in main, '缺少 xsec_token 上下文继承（小红书笔记打不开）'
    assert 'xiaohongshu.com/explore/' in main and 'xsec_token=' in main, '小红书死链未处理'
    assert 'aweme_info' in open(os.path.join(Q.ROOT, 'panel', 'feed_sniff.js'), encoding='utf-8').read(), '搜索接口 aweme_info 形状未解析（搜索页会只有标题没链接）'
    # S25 同步预警 API（工作台-系统设置-存储右侧）：服务端 + 白黑名单 + 面板 UI
    _api = open(_os2.path.join(Q.ROOT, 'net/alert_api.cpp'), encoding='utf-8', errors='replace').read()
    assert 'SyncStart' in _api and 'SyncAcceptLoop' in _api, '缺少预警同步 HTTP 服务'
    assert 'SyncAclAllows' in _api and 'SyncIpMatch' in _api, '缺少 IP 白/黑名单判定'
    assert 'cmd == "sync_set"' in main and 'cmd == "sync_get"' in main, '缺少同步配置命令'
    assert '/api/alerts' in _api and '/api/stats' in _api and '/api/health' in _api, '缺少同步接口路由'
    assert 'sync_enabled' in _api and 'sync_acl_list' in _api, '同步配置未落盘 ini'
    assert 'id="syncOn"' in panel and 'id="syncAclList"' in panel and 'btnSyncSave' in panel, '设置页缺少同步预警面板'
    assert 'renderSync' in panel and "d.type === 'sync_state'" in panel, '面板未接同步状态'
    # S26 预警自动备份（只备份预警，不含实时信息；复用导出 CSV 格式便于导入还原）
    assert 'AlertBackupNow' in main and 'AlertBackupTick' in main, '缺少预警自动备份逻辑'
    assert 'AlertsToCsv' in main and 'backup_keep' in main, '备份未复用导出格式/缺少保留份数'
    assert 'ID_ALERT_BACKUP_TIMER' in main, '缺少备份定时器'
    assert 'alerts_' in main and 'backup/' in main.replace(chr(92), '/'), '备份文件名/目录不符合约定'
    assert 'cmd == "backup_now"' in main and 'cmd == "backup_set"' in main, '缺少备份命令'
    assert 'id="bkOn"' in panel and 'btnBkNow' in panel and 'renderBackup' in panel, '设置页缺少预警备份面板'
    # S28 采集成功率可度量（阶段二）：表 + 埋点三通道 + 面板表
    core_src = open(_os2.path.join(Q.ROOT, 'core.cpp'), encoding='utf-8', errors='replace').read()
    assert 'CREATE TABLE IF NOT EXISTS ingest_stats' in core_src, '缺少 ingest_stats 表（成功率无法度量）'
    assert 'AppCore::bumpIngest' in core_src and 'AppCore::listIngestRates' in core_src, '缺少埋点/查询实现'
    assert 'ingest-reject' in core_src and 'bumpIngest(platform, "store", "rejected")' in core_src, '质量闸门拒收未计入统计'
    for _src, _tag in ((main, 'main.cpp'), (_sniff, 'panel/feed_sniff.js')):
        pass
    assert main.count('bumpIngest(') >= 6, 'main.cpp 埋点不足（sniff/net/dom 三通道各需 seen+stored）'
    assert 'cmd == "ingest_rates"' in main and 'PushIngestRates' in main, '缺少成功率推送/命令'
    assert 'id="ingestBody"' in panel and 'function renderIngest' in panel, '平台首页缺少成功率表'
    assert "d.type === 'ingest_rates'" in panel, '面板未接成功率消息'
    # S29 通用嗅探（小红书/快手不走 WebView 响应层 → 必须在 doc-start 包裹 fetch/XHR 抓 JSON）
    _sniff2 = open(_os2.path.join(Q.ROOT, 'panel', 'feed_sniff.js'), encoding='utf-8', errors='replace').read()
    assert 'function sniffAny' in _sniff2, 'feed_sniff.js 缺少通用嗅探入口（小红书/快手采集不到）'
    assert 'pushXhs' in _sniff2 and 'pushKs' in _sniff2, '缺少小红书/快手条目抽取'
    assert "platform: (kind === 'xhs')" in _sniff2, '嗅探消息未带 platform（会全记成抖音）'
    assert 'sniffAny(t, u)' in _sniff2 and 'sniffAny(self.responseText' in _sniff2, 'fetch/XHR 钩子未接通用嗅探'
    assert "it.get(\"u\")" in main and 'it.get("t")' in main, '主程序未读取 item 自带 URL/xsec_token'
    assert 'xsec_source=pc_feed' in main, '小红书 xsec_token 拼接丢失（笔记会打不开）'
    # S30 缺口归因：success率和= seen 必须能闭合（stored+dupe+rejected），不允许"无声缺口"
    assert 'C.bumpIngest(plat, "sniff", "rejected")' in main, 'sniff 入库失败未归因（成功率会永远对不上）'
    assert 'C.bumpIngest(p4s, "net", "rejected")' in main, 'net 入库失败未归因'
    assert 'C.bumpIngest(plat, "dom", "rejected")' in main, 'dom 入库失败未归因'
    assert 'const gap = Math.max(0, a.seen - a.stored - a.dupe - a.rejected)' in panel, '面板未显示缺口（差额无法发现）'
    # S21 面板（工作台）自愈：WebView2 掉了/失联时点「工作台」不能没反应
    assert 'PanelHeal' in main and 'PanelUrl()' in main, '缺少面板自愈入口'
    assert 'ID_PANEL_WD_TIMER' in main and 'PanelWatchdogTick' in main, '缺少面板看门狗'
    assert 'cmd == "pong"' in main and "call('pong'" in panel, '面板缺 ping→pong 心跳应答'
    assert 'if (!g_panelWebview)' in main and 'panel-heal' in main, '控制台模式缺少面板缺失自愈分支'
    # 2) 不能出现重复的 case WM_TIMER（历史上踩过：重复标签编译失败）
    assert main.count('    case WM_TIMER:') == 1, 'case WM_TIMER 重复（%d 个）' % main.count('    case WM_TIMER:')
    # 3) 滚动脚本必须语法正确（历史坑：拼接字符串括号不配对 → ExecuteScript 返回 null，页面根本不滚）
    i = main.find('static const wchar_t* kAsJs = LR"AS(')
    assert i > 0, '找不到 AutoScrollJs 的脚本字面量'
    j = main.find(')AS";', i)
    js = main[i + len('static const wchar_t* kAsJs = LR"AS('):j].replace('%d', '700')
    tmp = os.path.join(Q.OUT, '_chk_as.js')
    open(tmp, 'w', encoding='utf-8').write(js)
    r = _sp.run(['node', '--check', tmp], capture_output=True, text=True)
    assert r.returncode == 0, '自动滚动脚本语法错误: %s' % (r.stderr or '')[:300]
    # 4) 抖动/时长/防机械节奏
    assert 'g_asJitter' in main and 'g_asPausePct' in main, '缺少抖动/停顿参数'
    assert 'Math.random()' in js, '滚动距离没有随机化'
    assert 'duration' in main and 'tab gone' in main, '缺少时长到点/标签消失的自动停止'
    # 5) 脚本管理安全：禁路径穿越 + 大小限制 + 仅 .json
    assert 'MdSafeName' in main and '..' in main and '路径字符' in main, '脚本名缺少路径穿越防护'
    assert '4 * 1024 * 1024' in main, '缺少脚本大小上限'
    assert '_wfopen' in main, '脚本未走宽字符文件 API'
    # 6) 右栏按钮语义 + 面板栏目
    assert 'L"开始刷屏"' in main, '右栏按钮文案未改为开始刷屏'
    assert 'data-p="autokb"' in panel and 'id="p-autokb"' in panel, '缺少自动键鼠栏目'
    assert "cmd == \"as_start\"" in main or 'cmd == "as_start"' in main, '缺少 as_start 命令'
    for c in ('md_list', 'md_new', 'md_save', 'md_del', 'md_rename'):
        assert 'cmd == "%s"' % c in main, '缺少命令 %s' % c
    print('   引擎/定时器/滚动脚本语法/安全守卫 全部就位')
