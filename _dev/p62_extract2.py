# -*- coding: utf-8 -*-
"""F6b：进一步清除"作者昵称"噪音（昵称与头像不同锚点，正文遍历会漏进来）
   ① 先收集头像 alt / 个人页链接文本 → NAMES 集合，正文命中即跳过
   ② 抖音标题形态判定：短且无标点/无话题的文本不像内容标题 → 跳过"""
f = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = open(f, encoding='utf-8').read()


def rep(old, new, tag, cnt=1):
    global s
    n = s.count(old)
    assert n == cnt, '%s: %d' % (tag, n)
    s = s.replace(old, new)
    open(f, 'w', encoding='utf-8', newline='').write(s)
    print('ok:', tag)


# ① 昵称集合 + 标题形态判定（插在 badUrl/inProfile 之后）
rep('''    L" const inProfile = e => { try { return !!(e.closest && e.closest('a[href*=\\"/user/\\"]')); } catch (x) { return false; } };"''',
    '''    L" const inProfile = e => { try { return !!(e.closest && e.closest('a[href*=\\"/user/\\"]')); } catch (x) { return false; } };"
    L" const NAMES = new Set();"
    L" document.querySelectorAll('a[href*=\\"/user/\\"]').forEach(a => { const s=(a.innerText||'').replace(/\\\\s+/g,' ').trim(); if (s && s.length<=20) NAMES.add(s); });"
    L" document.querySelectorAll('img[alt]').forEach(e => { const s=(e.getAttribute('alt')||'').trim(); if (s && s.length<=20) NAMES.add(s); });"
    L" const likelyTitle = t => PL !== 'douyin' || t.length >= 14 || /[#\\uff0c\\u3002\\uff01\\uff1f,.!?]/.test(t);"''',
    '昵称集合 + 标题形态判定')

# ② 锚点遍历：命中昵称集合则跳过
rep('''    L"   if (!isBad(t) && !seen.has(t)) { seen.add(t); out.push({t, u:a.href, a:''}); }"''',
    '''    L"   if (NAMES.has(t)) return;"
    L"   if (!isBad(t) && !seen.has(t)) { seen.add(t); out.push({t, u:a.href, a:''}); }"''',
    '锚点排除昵称')

# ③ img[alt]：命中昵称集合则跳过
rep('''    L"   const gm = t.match(/^(.*?)[-—–_ ]*图\\\\d*$/);"''',
    '''    L"   if (NAMES.has(t)) return;"
    L"   const gm = t.match(/^(.*?)[-—–_ ]*图\\\\d*$/);"''',
    'img[alt] 排除昵称')

# ④ 正文遍历：命中昵称或形态不像标题则跳过
rep('''    L"     if (s.length >= 4 && s.length <= 300 && !isBad(s) && !isFooter(e) && !seen.has(s))"''',
    '''    L"     if (NAMES.has(s)) return;"
    L"     if (s.length >= 4 && s.length <= 300 && !isBad(s) && likelyTitle(s) && !isFooter(e) && !seen.has(s))"''',
    '正文排除昵称 + 形态判定')
print('F6b 完成')
