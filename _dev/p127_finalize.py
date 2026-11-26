# -*- coding: utf-8 -*-
"""p127: 收尾
1) 面板改了 PLATS → 缓存键 bump 到 20261106d（README / docs/06 同步）
2) 新增静态用例 S17：平台识别表守卫（域名数、最长后缀、未知→generic、PlatZh 覆盖、面板 PLATS 对齐）
"""
import io
import re

ROOT = r'D:\AIbrower\MediaEyeBrowser'
MAIN = ROOT + r'\main.cpp'
README = ROOT + r'\README.md'
DOC6 = ROOT + r'\docs\06-研发交接-20261106.md'
PANEL = ROOT + r'\panel\panel.html'

# 1) 缓存键
s = io.open(MAIN, 'r', encoding='utf-8', newline='').read()
if 'panel.html?v=20261106c' in s:
    s = s.replace('panel.html?v=20261106c', 'panel.html?v=20261106d')
    io.open(MAIN, 'w', encoding='utf-8', newline='').write(s)
    print('[ok] 缓存键 → 20261106d')
for P in (README, DOC6):
    t = io.open(P, 'r', encoding='utf-8', newline='').read()
    n = t.count('20261106c')
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('20261106c', '20261106d'))
    print('[ok] %s 缓存键替换 %d 处' % (P.rsplit('\\', 1)[-1], n))

# 2) 静态用例 S17
core = io.open(ROOT + r'\core.cpp', encoding='utf-8').read()
i = core.find('static const PlatformDef kPlatformDefs[]')
j = core.find('};', i)
rows = re.findall(r'\{\s*"([^"]+)",\s*"([^"]+)",\s*L"([^"]+)"', core[i:j])
panel = io.open(PANEL, encoding='utf-8').read()
pi = panel.find('const PLATS = [')
pj = panel.find('];', pi)
pids = set(re.findall(r"p:'([a-zA-Z0-9_]+)'", panel[pi:pj]))
tids = {r[1] for r in rows}

CASE = '''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S17 平台识别：一站式域名表（知名站点专名、未知回落通用、最长后缀优先）"""
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
core = open(os.path.join(ROOT, 'core.cpp'), encoding='utf-8').read()
panel = open(os.path.join(ROOT, 'panel', 'panel.html'), encoding='utf-8').read()

i = core.find('static const PlatformDef kPlatformDefs[]')
j = core.find('};', i)
rows = re.findall(r'\\{\\s*"([^"]+)",\\s*"([^"]+)",\\s*L"([^"]+)"', core[i:j])
assert rows, '平台表为空'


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


# 1) 表至少覆盖 60 个域名，且中文名非空
assert len(rows) >= 60, '域名表过小: %d' % len(rows)
assert all(zh.strip() for _, _, zh in rows), '存在空中文名'

# 2) 知名站点必须是专名（不能落通用）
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

# 3) 最长后缀优先：贴吧/百度、微信/腾讯 不能被子域父域抢走
assert plat('https://tieba.baidu.com/') == 'tieba', '贴吧被百度父域抢走'
assert plat('https://mp.weixin.qq.com/s/x') == 'weixin', '微信公众号被腾讯父域抢走'

# 4) 未知站点回落 general
assert plat('https://example.com/a') == 'generic', '未知站点未回落通用'
assert plat('http://127.0.0.1:8899/') == 'generic', '本地地址未回落通用'

# 5) 未知回落集中在 PlatformFromUrl 内部（不再把裸域名当平台名）
assert 'return bestId ? std::string(bestId) : "generic";' in core, 'PlatformFromUrl 未回落 generic'
assert 'bool looksLikeHost' in core, '缺少裸域名 → 通用 的规范化规则'
assert 'normalizePlatforms' in core and 'NormalizePlatformsDb(db)' in core, '启动时未做历史数据规范化'

# 6) PlatZh：未知/空 → 通用；面板 PLATS 覆盖表内所有平台 id
assert 'if (p.empty() || p == "generic") return L"通用";' in core, 'PlatZh 未回落通用'
pi = panel.find('const PLATS = [')
pj = panel.find('];', pi)
pids = set(re.findall(r"p:'([a-zA-Z0-9_]+)'", panel[pi:pj]))
tids = {r[1] for r in rows}
missing = sorted(tids - pids)
assert not missing, '面板 PLATS 缺少平台: %s' % missing
print('  平台表 %d 个域名 / %d 个平台 id；面板 PLATS %d 项；样例 头条=%s 贴吧=%s 军网=%s 未知=%s'
      % (len(rows), len(tids), len(pids), plat('https://www.toutiao.com/'),
         plat('https://tieba.baidu.com/'), plat('https://www.81.cn/'), plat('https://example.com/')))
'''

path = ROOT + r'\tests\factory\t1_static\s17_platform.py'
import os
os.makedirs(os.path.dirname(path), exist_ok=True)
io.open(path, 'w', encoding='utf-8', newline='\n').write(CASE)
print('[ok] 写入 %s' % path)
print('  表内域名 %d / 平台 id %d / 面板 PLATS %d / 缺失 %s'
      % (len(rows), len(tids), len(pids), sorted(tids - pids) or '无'))
