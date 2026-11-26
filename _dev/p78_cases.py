# -*- coding: utf-8 -*-
"""新增出厂用例：S13 移动视图模拟、C11 浏览方案数据完整性；随后跑 S/C 两维"""
import re

ROOT = r'D:\AIbrower\MediaEyeBrowser'

S13 = '''

@case('S', 'S13', '移动 UA 追加手机视口模拟（480 宽 / mobile=true / 触摸），非移动 UA 清除')
def s13(ctx):
    src = open(os.path.join(Q.ROOT, 'main.cpp'), 'r', encoding='utf-8', errors='replace').read()
    i = src.find('static void ApplyMobileView')
    assert i > 0, '未找到 ApplyMobileView'
    seg = src[i:i + 1800]
    assert 'setDeviceMetricsOverride' in seg, '缺少设备模拟下发'
    assert '"mobile":true' in seg.replace('\\\\', '\\\\'), '设备模拟未开启 mobile'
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
'''

C11 = '''

@case('C', 'C11', '浏览方案数据完整性（内置 4 套 / 唯一默认 / 收藏可绑定 / 命令齐备）')
def c11(ctx):
    import sqlite3
    db = os.path.join(Q.ROOT, 'mediaeye.db')
    c = sqlite3.connect(db)
    try:
        cols = [r[1] for r in c.execute('PRAGMA table_info(browse_plans)')]
        for need in ('id', 'name', 'site', 'cfg', 'builtin', 'is_default'):
            assert need in cols, 'browse_plans 缺列 %s' % need
        rows = c.execute('SELECT id,name,builtin,is_default,cfg FROM browse_plans').fetchall()
        assert len(rows) >= 4, '内置方案不足 4 套（%d）' % len(rows)
        assert sum(1 for r in rows if r[2]) >= 4, '内置标记缺失'
        assert sum(1 for r in rows if r[3]) == 1, '默认方案必须且只能有一个'
        for r in rows:
            assert r[4] and 'readSec=' in r[4] and 'keyPct=' in r[4], '方案 %s 的 cfg 不完整' % r[1]
        bcols = [r[1] for r in c.execute('PRAGMA table_info(bookmarks)')]
        assert 'plan_id' in bcols, 'bookmarks 缺 plan_id'
    finally:
        c.close()
    src = open(os.path.join(Q.ROOT, 'main.cpp'), 'r', encoding='utf-8', errors='replace').read()
    for cmd in ('plan_save', 'plan_new', 'plan_del', 'plan_default', 'plan_assign', 'plan_apply'):
        assert cmd in src, '缺少命令 %s' % cmd
    # 解析优先级：方案自带域名 → 收藏绑定 → 默认
    i = src.find('AppCore::planForUrl')
    seg = src[i:i + 1200]
    assert seg.find('UrlHostOf(p.site)') < seg.find('b.planId'), '站点专属优先级顺序不对'
    assert 'defaultPlan()' in seg, '缺少默认方案兜底'
    return {'plans': len(rows), 'default': [r[1] for r in rows if r[3]][0]}
'''


def add(path, text, tag):
    s = open(path, encoding='utf-8', errors='replace').read()
    if text.strip().split("'")[3] in s:
        print('skip:', tag)
        return
    open(path, 'w', encoding='utf-8', newline='').write(s.rstrip() + text)
    print('ok:', tag)


add(ROOT + r'\tests\factory\t1_static.py', S13, 'S13')
add(ROOT + r'\tests\factory\t4_integrity.py', C11, 'C11')
