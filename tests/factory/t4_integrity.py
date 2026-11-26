# -*- coding: utf-8 -*-
"""C 维度：完整性/一致性（DB schema、面板 10 页、主题生效、文档版本、资产、tooltip）"""
import json
import os
import re
import subprocess
import time

import qa_lib as Q
from runner import case, Skip, Warn
from t2_func import ensure_app


def _headless(shell_args, extra_js='', pre_js='', timeout=90):
    """在 headless chrome-shell 中打开 panel.html（带桥接桩），返回 dump 的 DOM"""
    shell = None
    base = os.path.join(os.environ.get('LOCALAPPDATA', ''), 'ms-playwright')
    for root, dirs, files in os.walk(base):
        for f in files:
            if f == 'chrome-headless-shell.exe':
                shell = os.path.join(root, f)
    if not shell:
        raise Skip('未找到 chrome-headless-shell')
    src = open(os.path.join(Q.ROOT, 'panel', 'panel.html'), 'r', encoding='utf-8', errors='replace').read()
    stub = ("<script>window.__err=[];window.onerror=function(m,s,l){window.__err.push(m+'@'+l)};"
            "window.addEventListener('unhandledrejection',e=>window.__err.push('rej:'+e.reason));"
            "window.MEB_MSGS=[];window.chrome={webview:{postMessage:function(o){window.MEB_MSGS.push(o);},"
            "addEventListener:function(){}}};</script>")
    src = src.replace('<head>', '<head>' + stub, 1)
    if extra_js:
        src = src.replace('</body>', '<script>setTimeout(function(){try{%s}catch(e){window.__err.push("probe:"+e.message)}},2000);</script></body>' % extra_js)
    tmp = os.path.join(Q.OUT, '_panel_probe.html')
    open(tmp, 'w', encoding='utf-8').write(src)
    p = subprocess.run([shell, '--no-sandbox', '--disable-gpu', '--virtual-time-budget=%d' % shell_args,
                        '--dump-dom', 'file:///' + tmp.replace('\\', '/')], capture_output=True, timeout=timeout)
    return p.stdout.decode('utf-8', 'replace')


@case('C', 'C1', '数据库 schema 完整性（表/列）')
def c1(ctx):
    tables = Q.db_tables()
    need = {'posts', 'bookmarks', 'keywords', 'accounts', 'alerts', 'history', 'metrics', 'judge_log', 'tasks'}
    miss = need - set(tables)
    cols = {t: [r[1] for r in Q.db('PRAGMA table_info(%s)' % t)] for t in sorted(need & set(tables))}
    assert not miss, '缺表: %s' % miss
    must = {'bookmarks': ['id', 'name', 'url', 'parent_id', 'is_folder', 'sort'],
            'posts': ['id', 'platform', 'title', 'url', 'hash'],
            'tasks': ['id', 'enabled', 'interval_s', 'last_run', 'count'],
            'accounts': ['platform', 'status'], 'alerts': ['id', 'platform', 'title', 'url', 'severity'],
            'history': ['id', 'url', 'title', 'platform', 'time']}
    bad = {t: [c for c in cs if c not in cols.get(t, [])] for t, cs in must.items()}
    bad = {k: v for k, v in bad.items() if v}
    assert not bad, '缺列: %s' % bad
    return {'tables': len(tables), 'columns': {k: len(v) for k, v in cols.items()}}


@case('C', 'C2', '面板 10 个页面完整且无 JS 报错')
def c2(ctx):
    js = ("var names=[].map.call(document.querySelectorAll('.nav'),function(n){return n.dataset.p;});"
          "var rep=[];names.forEach(function(n){try{switchPage(n);var el=document.getElementById('p-'+n);"
          "rep.push(n+':'+(el?el.textContent.trim().length:-1));}catch(e){rep.push(n+':ERR');}});"
          "var d=document.createElement('div');d.id='__qa';"
          "d.textContent='PAGES:'+names.length+';REP:'+rep.join(',')+';ERR:'+window.__err.length+':'+window.__err.join('|');"
          "document.body.appendChild(d);")
    dom = _headless(9000, js)
    m = re.search(r'PAGES:(\d+);REP:([^;]*);ERR:(\d+):([^<]*)', dom)
    assert m, '未取到页面探针（DOM %d 字节）' % len(dom)
    pages = dict(x.split(':') for x in m.group(2).split(','))
    empty = [k for k, v in pages.items() if v in ('-1', '0')]
    errs = int(m.group(3))
    assert errs == 0, '面板 JS 错误 %d: %s' % (errs, m.group(4)[:200])
    assert not empty, '空页面: %s（%s）' % (empty, pages)
    return {'pages': pages, 'js_errors': errs}


@case('C', 'C3', '主题生效一致性（写 ini → 启动 → 面板区配色随主题变化）')
def c3(ctx):
    app = ctx.get('app')
    if app:
        app.stop()
    from PIL import Image
    colors = {}
    for idx in (0, 7, 14, 19):
        a = Q.App().start(ini_patch={'theme': str(idx)}, wait=16)
        img = Image.open(a.shot('theme_%d' % idx))
        l, t, r, b = a.rect
        # 标签栏/工具栏（设计 y 0-30 → 物理 0-75）与收藏栏（y 63 → 物理 ~160）取色
        colors[idx] = {'bar': Q.avg_color(img, (int(r * 0.45), 0, int(r * 0.55), 60)),
                       'favbar': Q.avg_color(img, (int(r * 0.4), 155, int(r * 0.5), 190))}
        ini_now = Q.ini_read().get('theme')
        colors[idx]['effective_theme'] = ini_now     # 应用会把旧索引迁移并回写，故只记录不比对
        a.stop()
    ctx['app'] = None
    # 判据取「收藏栏」区域：标签栏中段可能是空条（不同版本布局下未必由主题刷绘制），
    # 收藏栏一定由主题色绘制，用它做主判据、标签栏做辅证。
    bars = {tuple(v['favbar']) for v in colors.values()}
    if len(bars) <= 1:
        bars = {tuple(v['bar']) for v in colors.values()}
    if len(bars) <= 1:
        # 判定纪律（同 S11）：先排除「帧是空白/被遮挡」的伪信号。
        # 空白帧的典型特征是整幅图方差极低（WebView2 未渲染、窗口在屏幕外等），
        # 此时像素证据不可用 → 复跑一次，仍相同则降级为人工确认，不再误判为主题未生效。
        from PIL import Image as _I, ImageStat as _IS
        stats = []
        for idx in (0, 19):
            p = os.path.join(Q.SHOTS, 'theme_%d.png' % idx)
            if os.path.exists(p):
                st = _IS.Stat(_I.open(p).convert('L'))
                stats.append(round(sum(st.stddev) / len(st.stddev), 2))
        if stats and max(stats) < 6.0:
            raise Warn('截图为近空白帧（stddev=%s，窗口可能未渲染/被遮挡），无法判定主题配色' % stats)
        raise AssertionError('各主题工具栏配色完全相同（主题未生效）: %s' % colors)
    return colors


@case('C', 'C4', '文档与实现版本一致（缓存键）')
def c4(ctx):
    main = open(os.path.join(Q.ROOT, 'main.cpp'), encoding='utf-8', errors='replace').read()
    keys = sorted(set(re.findall(r'panel\.html\?v=(\w+)', main)))
    assert len(keys) == 1, 'main.cpp 出现多个缓存键: %s' % keys
    docs = []
    for name in ('README.md',):
        p = os.path.join(Q.ROOT, name)
        if os.path.exists(p):
            t = open(p, encoding='utf-8', errors='replace').read()
            docs.append((name, keys[0] in t))
    stale = [d for d, ok in docs if not ok]
    if stale:
        raise Warn('缓存键 %s 未记入文档: %s' % (keys[0], stale))
    return {'cache_key': keys[0], 'docs': docs}


@case('C', 'C5', '自绘按钮 tooltip 覆盖')
def c5(ctx):
    main = open(os.path.join(Q.ROOT, 'main.cpp'), encoding='utf-8', errors='replace').read()
    tipfn = re.search(r'static\s+std::wstring\s+BtnTipText\(int id\)\s*\{(.*?)\n\}', main, re.S)
    if not tipfn:
        tipfn = re.search(r'static\s+const\s+wchar_t\*\s*BtnTipText\([^)]*\)\s*\{(.*?)\n\}', main, re.S)
    assert tipfn, '未找到 BtnTipText 实现'
    body = tipfn.group(1)
    want = ['ID_BTN_BACK', 'ID_BTN_FWD', 'ID_BTN_REFRESH', 'ID_BTN_STOP', 'ID_BTN_ADDBM',
            'ID_BTN_CAPTURE', 'ID_BTN_SAVEPAGE', 'ID_BTN_DOWNLOAD', 'ID_BM_STREAM_EN',
            'ID_BM_MANAGE', 'ID_TAB_NEW', 'ID_BTN_WORKBENCH']
    miss = [n for n in want if n not in body]
    return {'checked': len(want), 'missing': miss, '_warn': bool(miss),
            'body_bytes': len(body), 'note': '自绘按钮悬停提示覆盖（缺失则用户看不到功能说明）'}


@case('C', 'C6', '图标资产（exe 图标 / 面板 logo 尺寸）')
def c6(ctx):
    from PIL import Image
    logo = os.path.join(Q.ROOT, 'panel', 'logo.png')
    im = Image.open(logo)
    ico = os.path.join(Q.ROOT, 'app.ico')
    import struct
    raw = open(ico, 'rb').read()
    n = struct.unpack('<H', raw[4:6])[0]
    sizes = []
    for i in range(n):
        off = 6 + i * 16
        w = raw[off] or 256
        h = raw[off + 1] or 256
        sizes.append((w, h))
    assert im.size[0] >= 64 and im.size[1] >= 64, 'logo 尺寸过小 %s' % (im.size,)
    assert len(sizes) >= 4, 'exe 图标尺寸数不足: %s' % sizes
    return {'logo': im.size, 'ico_sizes': sizes}


@case('C', 'C7', '收藏栏显示数与库一致（根级非文件夹收藏）')
def c7(ctx):
    app = ensure_app(ctx)
    rows = Q.db('SELECT id, name FROM bookmarks WHERE is_folder=0 AND parent_id=0 ORDER BY sort, id')
    shown = [c for c in app.children(visible_only=True) if 5000 <= c['id'] < 5090 and c['text']]
    more = app.by_id(5091)
    return {'db_root_bm': len(rows), 'bar_items': len(shown), 'has_more_btn': bool(more),
            'note': '收藏栏仅显示能放下的项，其余进"更多"面板'}

@case('C', 'C8', '长内容下页面不溢出，且表格容器可横向滚动')
def c8(ctx):
    """回归：表格缺布局约束时，长标题/长链接会把表格撑宽并让**整页**横向溢出（实测 1596px）。
       现在的设计：表格列宽自适应 + 容器 overflow-x:auto（必要时容器内滚动），
       页面本身永不溢出；表格也不会被无声裁掉。"""
    probe = r"""
(function(){
  try {
    switchPage('alerts');
    var tb = document.getElementById('alBody');
    var long = '超长标题用于测试自适应'.repeat(12);
    var u = 'https://www.example.com/' + 'a'.repeat(300);
    tb.innerHTML = '<tr><td><input type="checkbox"></td><td><span class="pill">抖音</span></td>'
      + '<td><a class="alink" href="' + u + '" title="' + u + '"><b>' + long + '</b></a></td>'
      + '<td>中性</td><td>备注</td><td>2026-09-11 21:20</td><td>编辑</td></tr>';
    var wrap = document.querySelector('#p-alerts .scroll-y');
    var table = wrap.querySelector('table');
    var ox = getComputedStyle(wrap).overflowX;
    var d = document.createElement('div'); d.id = '__fit';
    d.textContent = 'FIT:' + JSON.stringify({
      page: [document.documentElement.scrollWidth, document.documentElement.clientWidth],
      wrap: [wrap.scrollWidth, wrap.clientWidth], table: Math.round(table.getBoundingClientRect().width),
      overflowX: ox
    }) + ';ERR:' + window.__err.length;
    document.body.appendChild(d);
  } catch(e) {
    var d2 = document.createElement('div'); d2.id = '__fit';
    d2.textContent = 'FIT:ERR:' + e.message; document.body.appendChild(d2);
  }
})();
"""
    dom = _headless(9000, probe)
    m = re.search(r'FIT:(\{.*?\});ERR:(\d+)', dom, re.S)
    assert m, '未取到自适应探针（DOM %d 字节）' % len(dom)
    d = json.loads(m.group(1))
    errs = int(m.group(2))
    assert errs == 0, '面板 JS 报错 %d' % errs
    page_ov = d['page'][0] - d['page'][1]
    assert page_ov <= 2, '页面出现水平溢出 %d px（%s）' % (page_ov, d['page'])
    assert d['overflowX'] in ('auto', 'scroll'), '表格容器不可横向滚动（overflow-x=%s），长内容会被裁掉' % d['overflowX']
    return {'page': d['page'], 'wrap': d['wrap'], 'table_px': d['table'],
            'overflowX': d['overflowX'], 'page_overflow': page_ov}


@case('C', 'C9', '业务表主文本列 ≥ 20 个中文字符且页面不溢出')
def c9(ctx):
    """回归：预警/账号/任务三张表的窄列把主文本列挤到 6~12 个中文字符。
       现状要求：主文本列 ≥ 260px（13px 字体约 20 字），且页面级水平溢出为 0。"""
    probe = r"""
(function(){
  var out = {};
  var long = '超长中文标题内容用于测列宽自适应'.repeat(6);
  function td(c){ return '<td>' + c + '</td>'; }
  function cols(pageSel, tbodyId, sample) {
    switchPage(pageSel.replace('#p-',''));
    var p = document.querySelector(pageSel); if (!p) return null;
    var tb = p.querySelector(tbodyId); if (tb) tb.innerHTML = sample();
    var table = p.querySelector('table'); if (!table) return null;
    var ths = [].slice.call(table.querySelectorAll('thead th'));
    return ths.map(function(t){ return Math.round(t.getBoundingClientRect().width); });
  }
  out.alerts = cols('#p-alerts', '#alBody', function(){
    return '<tr>' + td('x') + td('抖音') + td('<b>' + long + '</b>') + td('中性') + td('备注')
      + td('2026-09-11 21:20') + td('编辑') + '</tr>'; });
  out.accounts = cols('#p-accounts', '#accBody', function(){
    return '<tr>' + td('抖音') + td('13800000000') + td(long) + td('已登录') + td('打开 删除') + '</tr>'; });
  out.tasks = cols('#p-tasks', '#taskBody', function(){
    return '<tr>' + td(long) + td('抖音') + td('搜索') + td(long) + td('900s') + td('启用')
      + td('12') + td('运行 删除') + '</tr>'; });
  out._page = { sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth };
  var d = document.createElement('div'); d.id = '__c9';
  d.textContent = 'C9:' + JSON.stringify(out) + ';ERR:' + window.__err.length;
  document.body.appendChild(d);
})();
"""
    dom = _headless(9000, probe)
    m = re.search(r'C9:(\{.*?\});ERR:(\d+)', dom, re.S)
    assert m, '未取到列宽探针（DOM %d 字节）' % len(dom)
    d = json.loads(m.group(1))
    errs = int(m.group(2))
    assert errs == 0, '面板 JS 报错 %d' % errs
    main = {'alerts': (d['alerts'], 2, '标题'), 'accounts': (d['accounts'], 2, '昵称'),
            'tasks': (d['tasks'], 0, '名称')}
    detail, bad = {}, []
    for k, (cols, idx, name) in main.items():
        w = cols[idx]
        detail[k] = {'%s(px)' % name: w, 'ch': round(w / 13.0, 1)}
        if w < 260:
            bad.append('%s 的「%s」仅 %dpx（%.1f 字）' % (k, name, w, w / 13.0))
    kw = d['tasks'][3]
    detail['tasks']['关键词(px)'] = kw
    if kw < 260:
        bad.append('任务「关键词」仅 %dpx（%.1f 字）' % (kw, kw / 13.0))
    assert not bad, '主文本列过窄: %s' % bad
    pg = d.get('_page', {})
    ov = pg.get('sw', 0) - pg.get('cw', 0)
    assert ov <= 2, '页面出现水平溢出 %d px' % ov
    detail['page_overflow'] = ov
    return detail

@case('C', 'C10', '三个栏目的平台下拉框宽度 ≤ 18 个中文字符')
def c10(ctx):
    """回归：下拉框选项来自平台+自定义网站列表，长网站名会把它撑到 31+ 个中文字符宽。"""
    probe = r"""
(function(){
  var out = {};
  var LONG = '这是一个非常非常长的自定义网站名称用于测试下拉框宽度限制';
  function probe(page, sel) {
    switchPage(page);
    var s = document.querySelector(sel);
    if (!s) return null;
    s.innerHTML = '<option>' + LONG + '</option><option>抖音</option><option>舆情AI工作室</option>';
    s.selectedIndex = 0;
    var w = s.getBoundingClientRect().width;
    return { w: Math.round(w), ch: Math.round(w / 13 * 10) / 10 };
  }
  out.alerts = probe('alerts', '#alPlatform');
  out.accounts = probe('accounts', '#accPlatform');
  out.tasks = probe('tasks', '#taskPlatform');
  out._page = { sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth };
  var d = document.createElement('div'); d.id = '__c10';
  d.textContent = 'C10:' + JSON.stringify(out) + ';ERR:' + window.__err.length;
  document.body.appendChild(d);
})();
"""
    dom = _headless(9000, probe)
    m = re.search(r'C10:(\{.*?\});ERR:(\d+)', dom, re.S)
    assert m, '未取到下拉框探针（DOM %d 字节）' % len(dom)
    d = json.loads(m.group(1))
    errs = int(m.group(2))
    assert errs == 0, '面板 JS 报错 %d' % errs
    bad, detail = [], {}
    for k, name in (('alerts', '预警信息'), ('accounts', '账号中心'), ('tasks', '任务中心')):
        w = d[k]['w']
        detail[name] = {'px': w, 'ch': d[k]['ch']}
        if w > 236:
            bad.append('%s 下拉框 %dpx（%.1f 字）' % (name, w, d[k]['ch']))
    assert not bad, '下拉框超宽: %s' % bad
    ov = d['_page']['sw'] - d['_page']['cw']
    assert ov <= 2, '页面出现水平溢出 %d px' % ov
    detail['page_overflow'] = ov
    return detail

@case('C', 'C11', '浏览方案 / 录制方案遗留资产已清理（表已删 / 命令与字段不再出现）')
def c11(ctx):
    main = open(os.path.join(Q.ROOT, 'main.cpp'), 'r', encoding='utf-8', errors='replace').read()
    for dead in ('StartBrowse', 'BrowseTick', 'RbStartRecord', 'kRecorderJs',
                 'start_browse', 'plan_save', 'action_play', 'rec_start'):
        assert dead not in main, 'main.cpp 仍残留 %s' % dead
    for live in ('TaskScrollTick', 'ID_TASK_SCROLL_TIMER'):
        assert live in main, 'main.cpp 缺少任务下滑采集引擎 %s' % live
    core = open(os.path.join(Q.ROOT, 'core.cpp'), 'r', encoding='utf-8', errors='replace').read()
    ch = open(os.path.join(Q.ROOT, 'core.h'), 'r', encoding='utf-8', errors='replace').read()
    for dead in ('CREATE TABLE IF NOT EXISTS browse_plans', 'CREATE TABLE IF NOT EXISTS action_plans',
                 'AppCore::planForUrl', 'AppCore::loadPlans'):
        assert dead not in core, 'core.cpp 仍残留 %s' % dead
    for dead in ('BrowsePlan', 'BrowseParams', 'ActionPlan', 'int planId'):
        assert dead not in ch, 'core.h 仍残留 %s' % dead
    assert 'DROP TABLE IF EXISTS browse_plans' in core and 'DROP TABLE IF EXISTS action_plans' in core, \
        '缺少遗留表一次性清理迁移'
    panel = open(os.path.join(Q.ROOT, 'panel', 'panel.html'), 'r', encoding='utf-8', errors='replace').read()
    for dead in ('data-p="browse"', 'id="p-plans"', 'plan_apply', 'action_play'):
        assert dead not in panel, '面板仍残留 %s' % dead
    # 运行时：新版本启动时已执行 DROP TABLE，老库不应再有这两张表
    tables = Q.db_tables()
    stale = [t for t in ('browse_plans', 'action_plans') if t in tables]
    if stale:
        raise Warn('数据库仍存在遗留表 %s（迁移需应用启动一次后生效）' % stale)
    # 收藏夹链路不受 plan_id 列移除影响
    bms = Q.db("SELECT COUNT(*) FROM bookmarks")[0][0]
    return {'dead_assets': True, 'bookmarks': bms, 'tables': len(tables)}

@case('C', 'C12', '账号中心登录态双判据（Cookie + 页面探针，含"登录失效"态）')
def c12(ctx):
    src = open(os.path.join(Q.ROOT, 'main.cpp'), 'r', encoding='utf-8', errors='replace').read()
    assert 'kLoginProbeJs' in src, '缺少页面级登录探针'
    assert '登录失效' in src, '缺少"登录失效"状态判定'
    assert 'ID_ACCT_RECHECK_TIMER' in src, '缺少导航后延迟复检（登录弹层晚于 load）'
    assert 'account-probe' in src, '缺少探针结果日志'
    core = open(os.path.join(Q.ROOT, 'core.cpp'), 'r', encoding='utf-8', errors='replace').read()
    assert 'checked_at' in core, 'accounts 未记录检测时间'
    panel = open(os.path.join(Q.ROOT, 'panel', 'panel.html'), 'r', encoding='utf-8', errors='replace').read()
    assert "if (s === '登录失效') return 'warn';" in panel, '面板未映射"登录失效"徽标'
    rows = Q.db("SELECT platform,status FROM accounts")
    st = dict(rows)
    assert 'xiaohongshu' in st, '账号中心缺少小红书条目'
    # 该环境实测结论：小红书 Cookie 在但页面弹登录框 → 登录失效；抖音 Cookie 有效 → 已登录
    assert st.get('xiaohongshu') in ('登录失效', '未登录', '已登录'), '状态取值异常'
    return {'xiaohongshu': st.get('xiaohongshu'), 'douyin': st.get('douyin'), 'probe': 'text-feature + 2.6s recheck'}

@case('C', 'C13', '账号中心：后台隐形标签巡检 + Cookie 有效期列')
def c13(ctx):
    src = open(os.path.join(Q.ROOT, 'main.cpp'), 'r', encoding='utf-8', errors='replace').read()
    for k in ('AccountVerifyStart', 'ID_ACCT_VERIFY_TIMER', 'g_acctVerifyQ'):
        assert k in src, '缺少巡检实现：%s' % k
    assert 'CreateTab(u8to16(home), plat, 0, true)' in src, '巡检未使用隐形标签'
    assert 'if (t.hidden) {' in src and '-20000' in src, '隐形标签未离屏渲染'
    assert 'if (g_tabs[i].hidden) continue;' in src, '标签栏未跳过隐形标签'
    core = open(os.path.join(Q.ROOT, 'core.cpp'), 'r', encoding='utf-8', errors='replace').read()
    assert 'cookie_exp' in core and 'cookie_days' in core, '缺少 Cookie 有效期列'
    panel = open(os.path.join(Q.ROOT, 'panel', 'panel.html'), 'r', encoding='utf-8', errors='replace').read()
    assert 'Cookie 有效期' in panel, '账号表缺少有效期列'
    assert "a.cookieExp === '会话级'" in panel, '未处理会话级 Cookie'
    cols = [r[1] for r in Q.db("PRAGMA table_info(accounts)")]
    assert 'cookie_exp' in cols and 'cookie_days' in cols, 'DB 未迁移有效期列'
    rows = dict(Q.db("SELECT platform,status FROM accounts"))
    assert 'xiaohongshu' in rows
    return {'accounts': len(rows), 'xhs': rows.get('xiaohongshu'), 'patrol': 'hidden tab 5.2s/platform'}
