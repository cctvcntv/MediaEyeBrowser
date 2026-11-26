# -*- coding: utf-8 -*-
"""F6 修复：抖音"实时信息"里全是作者昵称而非视频文案。
   原因：提取脚本把「作者个人页链接(/user/xxx)的锚文本」和「头像 img[alt]」当成标题收录，
   而真正的视频文案来自正文节点。修法：① 屏蔽个人页/搜索页/登录/下载等 URL
   ② 正文节点若位于个人页链接内则跳过 ③ 头像/图标类 alt 加入噪音词表。"""
f = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = open(f, encoding='utf-8').read()


def rep(old, new, tag, cnt=1):
    global s
    n = s.count(old)
    assert n == cnt, '%s: %d' % (tag, n)
    s = s.replace(old, new)
    open(f, 'w', encoding='utf-8', newline='').write(s)
    print('ok:', tag)


# ① 噪音词表：补头像/图标类（img[alt] 会把 'icon'、头像 alt 收进来）
rep("'读屏','AI抖音','充钻石','小游戏','放映厅'];",
    "'读屏','AI抖音','充钻石','小游戏','放映厅','icon','avatar','logo','头像','昵称','抖音号','二维码','扫描'];",
    '噪音词表补全')

# ② 新增 URL 级过滤（个人页/搜索页/登录/下载 等非内容链接）
rep('''    L" const isTime = t => /昨天|前天|\\\\d+小时前|\\\\d+分钟前|\\\\d{2}:\\\\d{2}|^\\\\d{2}-\\\\d{2}$|[·•]? *[0-9]+月[0-9]+日/.test(t);"''',
    '''    L" const isTime = t => /昨天|前天|\\\\d+小时前|\\\\d+分钟前|\\\\d{2}:\\\\d{2}|^\\\\d{2}-\\\\d{2}$|[·•]? *[0-9]+月[0-9]+日/.test(t);"
    L" const badUrl = u => { if (!u) return false; return /\\\\/user\\\\/|\\\\/search\\\\/|\\\\/login|\\\\/download|\\\\/semi\\\\/|javascript:/i.test(u); };"
    L" const inProfile = e => { try { return !!(e.closest && e.closest('a[href*=\\"/user/\\"]')); } catch (x) { return false; } };"''',
    'URL 过滤 + 个人页判定')

# ③ 锚点遍历：跳过非内容链接
rep('''    L" document.querySelectorAll('a[href]').forEach(a => { if (isFooter(a) || isTop(a)) return;"
    L"   let t = (a.innerText || '').replace(/\\\\s+/g,' ').trim();"''',
    '''    L" document.querySelectorAll('a[href]').forEach(a => { if (isFooter(a) || isTop(a)) return; if (badUrl(a.href)) return;"
    L"   let t = (a.innerText || '').replace(/\\\\s+/g,' ').trim();"''',
    '锚点遍历跳过个人页')

# ④ img[alt]：跳过头像/个人页内的图
rep('''    L" document.querySelectorAll('img[alt]').forEach(e => {"
    L"   let t = (e.getAttribute('alt')||'').replace(/\\\\s+/g,' ').trim();"
    L"   if (!t) return;"''',
    '''    L" document.querySelectorAll('img[alt]').forEach(e => {"
    L"   const pa0 = e.closest ? e.closest('a') : null; if (pa0 && badUrl(pa0.href)) return; if (inProfile(e)) return;"
    L"   let t = (e.getAttribute('alt')||'').replace(/\\\\s+/g,' ').trim();"
    L"   if (!t) return;"''',
    'img[alt] 跳过头像')

# ⑤ 正文文本遍历：跳过个人页链接内的节点（作者昵称的主要来源）
rep('''    L" (document.querySelectorAll('div,span,p,h1,h2,h3') || []).forEach(e => {"
    L"   const r0 = e.getBoundingClientRect(); if (r0.top >= 0 && r0.top < 130) return;"''',
    '''    L" (document.querySelectorAll('div,span,p,h1,h2,h3') || []).forEach(e => {"
    L"   if (inProfile(e)) return;"
    L"   const r0 = e.getBoundingClientRect(); if (r0.top >= 0 && r0.top < 130) return;"''',
    '正文遍历跳过个人页内节点')
print('提取脚本已修正')
