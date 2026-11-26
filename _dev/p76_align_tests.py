# -*- coding: utf-8 -*-
"""p76: 用例对齐 —— 自动浏览/浏览方案/录制回放下线后的 S16 / F26 / F27 / C11"""
import io, sys

T1 = r'D:\AIbrower\MediaEyeBrowser\tests\factory\t1_static.py'
T2 = r'D:\AIbrower\MediaEyeBrowser\tests\factory\t2_func.py'
T4 = r'D:\AIbrower\MediaEyeBrowser\tests\factory\t4_integrity.py'


def rep(path, old, new, tag):
    s = io.open(path, 'r', encoding='utf-8').read()
    if s.count(old) != 1:
        print('[FAIL] %s count=%d' % (tag, s.count(old))); sys.exit(1)
    io.open(path, 'w', encoding='utf-8').write(s.replace(old, new))
    print('[ok] %s' % tag)


def cut(path, start, end, new, tag):
    s = io.open(path, 'r', encoding='utf-8').read()
    i = s.find(start)
    if i < 0 or s.count(start) != 1:
        print('[FAIL] %s count=%d' % (tag, s.count(start))); sys.exit(1)
    if end:
        j = s.find(end, i + len(start))
        if j < 0:
            print('[FAIL] %s end missing' % tag); sys.exit(1)
    else:
        j = len(s)
    io.open(path, 'w', encoding='utf-8').write(s[:i] + new + s[j:])
    print('[ok] %s' % tag)


# ---------------- S16 ----------------
OLD_S16 = """@case('S', 'S16', '自动浏览热键与中键拖拽：接线齐全')
def s16(ctx):
    src = open(os.path.join(Q.ROOT, 'main.cpp'), 'r', encoding='utf-8', errors='replace').read()
    assert 'kHotkeyBrowse' in src and "RegisterHotKey(hwnd, kHotkeyBrowse" in src, '未注册启停热键'
    assert 'MOD_CONTROL | MOD_ALT' in src, '热键应为 Ctrl+Alt（避免与网页全选冲突）'
    assert 'BrwMidDragScroll' in src and 'mousePressed' in src and '"middle"' in src or '\\\\"middle\\\\"' in src, '缺少中键拖拽实现'
    assert 'midDragPct' in src, '缺少中键概率参数'
    core = open(os.path.join(Q.ROOT, 'core.h'), 'r', encoding='utf-8', errors='replace').read()
    assert 'midDragPct' in core, 'core.h 缺少 midDragPct'
    corec = open(os.path.join(Q.ROOT, 'core.cpp'), 'r', encoding='utf-8', errors='replace').read()
    assert 'midDragPct' in corec, 'cfg 序列化缺 midDragPct'
    panel = open(os.path.join(Q.ROOT, 'panel', 'panel.html'), 'r', encoding='utf-8', errors='replace').read()
    assert 'peMidDragPct' in panel and 'Ctrl+Alt+A' in panel, '编辑器/提示缺中键或热键'
    return {'hotkey': 'Ctrl+Alt+A', 'mid_drag': True}"""

NEW_S16 = """@case('S', 'S16', '自动浏览 / 浏览方案 / 录制回放 已彻底下线（源码守卫 + 任务引擎仍在）')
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
    assert 'DROP TABLE IF EXISTS browse_plans' in core and 'DROP TABLE IF EXISTS action_plans' in core, \\
        '缺少遗留表清理迁移'
    panel = _txt('panel/panel.html')
    for dead in ('data-p="browse"', 'p-browse', 'p-plans', 'plan_save', 'action_play',
                 'renderPlans', 'bindBr', 'browseState'):
        assert dead not in panel, '面板仍残留 %s' % dead
    navs = panel.count('class="nav')
    assert navs == 10, '面板栏目数应为 10（实际 %d，自动浏览/浏览方案应已移除）' % navs
    return {'dead_symbols': len(dead_main), 'navs': navs, 'task_engine': True}"""

rep(T1, OLD_S16, NEW_S16, 'S16 rewrite')

# ---------------- F26 + F27 ----------------
NEW_F = """@case('F', 'F26', '任务中心「立即执行」→ 打开平台并启动下滑采集引擎（task 观测行）')
def f26(ctx):
    \"\"\"端到端验证任务执行链路：原「自动浏览引擎」已下线，任务改由 TaskScrollTick 驱动。
       建任务 → run_task → 应用打开平台标签 → 6s 后启动下滑采集 → 日志出现 task 观测行。\"\"\"
    import json
    os.environ['MEB_TEST_PANEL_CMD'] = '1'      # 必须先于应用启动设置，钩子才生效
    Q.kill_all()                                # 强制新进程：否则会复用到未开钩子的实例
    time.sleep(1.5)
    app = ensure_app(ctx)
    cmd_file = os.path.join(Q.ROOT, '_dev', 'panel_cmd.json')

    def post(cmd, params):
        json.dump({'cmd': cmd, 'params': params}, open(cmd_file, 'w', encoding='utf-8'))
        Q.u32.PostMessageW(app.hwnd, 0x8000 + 21, 0, 0)

    log = os.path.join(Q.ROOT, 'mobile_debug.log')
    name = 'F26任务'
    tid = 0
    try:
        post('create_task', {'name': name, 'platform': 'baidu', 'mode': 'stream',
                             'keyword': '', 'interval': 900})
        time.sleep(1.8)
        rows = Q.db("SELECT id FROM tasks WHERE name=?", (name,))
        assert rows, '任务未创建（tasks 表无记录）'
        tid = rows[0][0]
        open(log, 'w').close()
        post('run_task', {'id': tid})
        time.sleep(11)                       # 6s 注入等待 + 若干拍下滑
        txt = open(log, encoding='utf-8', errors='replace').read()
        started = [l for l in txt.splitlines() if ('task: start id=%d' % tid) in l]
        assert started, 'run_task 未触发任务执行（无 task: start 观测行）'
        scrolls = [l for l in txt.splitlines() if 'task: scroll started' in l]
        assert scrolls, '任务未启动下滑采集引擎（无 task: scroll started 观测行）'
        lastrun = Q.db("SELECT last_run, count FROM tasks WHERE id=?", (tid,))[0]
        assert lastrun[0] > 0, '任务执行未记录 last_run'
        return {'task_id': tid, 'last_run': lastrun[0], 'count': lastrun[1], 'log': scrolls[-1][:90]}
    finally:
        try:
            if tid:
                post('del_task', {'id': tid})
        except Exception:
            pass


@case('F', 'F27', '已下线命令不再生效（browse / plan / action / rec 送达后无副作用，进程存活）')
def f27(ctx):
    \"\"\"摘下命令分支后，面板或脚本再发这些 cmd 必须被静默忽略：
       不写日志副作用、不建表、应用不崩。\"\"\"
    import json
    os.environ['MEB_TEST_PANEL_CMD'] = '1'
    app = ensure_app(ctx)
    cmd_file = os.path.join(Q.ROOT, '_dev', 'panel_cmd.json')

    def post(cmd, params=None):
        json.dump({'cmd': cmd, 'params': params or {}}, open(cmd_file, 'w', encoding='utf-8'))
        Q.u32.PostMessageW(app.hwnd, 0x8000 + 21, 0, 0)

    log = os.path.join(Q.ROOT, 'mobile_debug.log')
    open(log, 'w').close()
    dead = [('start_browse', {'platform': 'generic'}), ('stop_browse', {}),
            ('browse_set', {'store': '1', 'speed': '1'}),
            ('plan_save', {'name': 'F27方案'}), ('plan_new', {'name': 'x'}),
            ('plan_apply', {'id': 1}), ('plan_del', {'id': 1}), ('plan_default', {'id': 1}),
            ('action_play', {'id': 1}), ('action_save', {'name': 'x', 'steps': '{}'}),
            ('action_del', {'id': 1}), ('rec_start', {}), ('rec_stop', {}), ('rec_save', {'name': 'x'})]
    for c, p in dead:
        post(c, p)
        time.sleep(0.3)
    time.sleep(1.5)
    assert app.alive(), '发送已下线命令后应用退出（命令分支未彻底摘除）'
    txt = open(log, encoding='utf-8', errors='replace').read()
    bad = [l for l in txt.splitlines()
           if ('browse-plan' in l or 'rb-rec' in l or 'rb-play' in l or 'bp-source' in l)]
    assert not bad, '已下线命令仍产生副作用：%s' % bad[:3]
    tables = Q.db_tables()
    assert 'browse_plans' not in tables, 'browse_plans 表仍存在（迁移未执行）'
    assert 'action_plans' not in tables, 'action_plans 表仍存在（迁移未执行）'
    return {'inert_cmds': len(dead), 'tables': len(tables)}
"""

# 用新的两例替换 F26/F27（F27 是文件末尾，直接截断到文件尾）
s2 = io.open(T2, 'r', encoding='utf-8').read()
i = s2.find("@case('F', 'F26',")
assert i > 0, 'F26 anchor missing'
io.open(T2, 'w', encoding='utf-8').write(s2[:i] + NEW_F)
print('[ok] F26/F27 rewrite')

# ---------------- C11 ----------------
NEW_C11 = """@case('C', 'C11', '浏览方案 / 录制方案遗留资产已清理（表已删 / 命令与字段不再出现）')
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
    assert 'DROP TABLE IF EXISTS browse_plans' in core and 'DROP TABLE IF EXISTS action_plans' in core, \\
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
    return {'dead_assets': True, 'bookmarks': bms, 'tables': len(tables)}"""

s4 = io.open(T4, 'r', encoding='utf-8').read()
a = s4.find("@case('C', 'C11',")
b = s4.find("@case('C', 'C12',")
assert a > 0 and b > a, 'C11 anchors missing'
io.open(T4, 'w', encoding='utf-8').write(s4[:a] + NEW_C11 + "\n\n" + s4[b:])
print('[ok] C11 rewrite')
print('done')
