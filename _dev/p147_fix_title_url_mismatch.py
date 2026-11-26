# -*- coding: utf-8 -*-
"""p147: 「点开的网页和标题对不上」收口

数据侧发现（douyin 1194 条）：
  /video/<id>  184  ← 正确直达
  /             85  ← 首页（点开是推荐流，与标题无关）
  empty         16
  /user/…       12  ← 作者页
  /search/…     16
  /undefined     4  ← data-aweme-id 属性值是字符串 "undefined"

改动：
1) 采集 JS：data-aweme-id 必须全是数字才当作视频 id（避免 /video/undefined）；
2) 面板：标题是否可点按「内容型链接」判断 —— 只有 /video/、/article/、/note/、/p/、/question/ 等
   才直接打开；没有直达链接的记录，点标题改为**按标题搜索**该平台（抖音/头条/百度各有搜索入口），
   并在 toast 里说明，避免打开一个首页却和标题对不上；
3) 库里 douyin 的无效链接（首页/undefined/作者页/搜索页）统一置空，交给上面的搜索兜底。
"""
import io
import re
import sqlite3
import sys

MAIN = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
PANEL = r'D:\AIbrower\MediaEyeBrowser\panel\panel.html'
DB = r'D:\AIbrower\MediaEyeBrowser\mediaeye.db'

# ---------------- 1) 采集 JS：aweme id 数字校验 ----------------
s = io.open(MAIN, 'r', encoding='utf-8', newline='').read()
old = """    var aweme0 = c.getAttribute('data-aweme-id') || '';"""
new = """    var aweme0 = c.getAttribute('data-aweme-id') || '';
    // 有些卡片属性值是字符串 "undefined" / 空 / 非数字 → 不能当视频 id（否则拼出 /video/undefined）
    if(!/^\\d{6,}$/.test(aweme0)) aweme0 = '';"""
if s.count(old) != 1:
    print('[FAIL] aweme 校验锚点', s.count(old)); sys.exit(1)
s = s.replace(old, new)
io.open(MAIN, 'w', encoding='utf-8', newline='').write(s)
print('[ok] aweme id 数字校验')

# ---------------- 2) 面板：可点判断 + 搜索兜底 ----------------
p = io.open(PANEL, 'r', encoding='utf-8', newline='').read()
old_js = """  // 实时信息采集列表：标题链接 / 整行（关键：这里必须 preventDefault，
  // 否则 WebView2 会把「面板自己」导航到该网址，工作台页面就被顶掉了，点标签也回不来）
  const stEl = ev.target.closest && ev.target.closest('a[data-postid], tr[data-postid]');
  if (stEl) {
    ev.preventDefault();
    const pid = stEl.dataset.postid || (stEl.closest('tr[data-postid]') || {}).dataset?.postid;
    const x = (stItems || []).find(y => String(y.id) === String(pid));
    if (x && x.url && /^https?:\\/\\//.test(x.url)) call('open_url', {url: x.url, platform: x.platform || ''});
  }
});"""
new_js = """  // 实时信息采集列表：标题链接 / 整行（关键：这里必须 preventDefault，
  // 否则 WebView2 会把「面板自己」导航到该网址，工作台页面就被顶掉了，点标签也回不来）
  const stEl = ev.target.closest && ev.target.closest('a[data-postid], tr[data-postid]');
  if (stEl) {
    ev.preventDefault();
    const pid = stEl.dataset.postid || (stEl.closest('tr[data-postid]') || {}).dataset?.postid;
    const x = (stItems || []).find(y => String(y.id) === String(pid));
    if (x) openPostBest(x);
  }
});
// 内容型链接判定：只有这些路径才是「这条内容自己的页面」；
// 首页/作者页/搜索页/空链接点开必然和标题对不上 → 改为按标题搜索
function isContentUrl(u) {
  return /^https?:\\/\\/\\S+\\/(video|note|article|explore|p|question|answer|status|watch|short-video|detail)\\b/i.test(u || '');
}
function searchUrlFor(platform, kw) {
  const q = encodeURIComponent((kw || '').slice(0, 80));
  if (!q) return '';
  switch (platform) {
    case 'douyin': return 'https://www.douyin.com/search/' + q;
    case 'toutiao': return 'https://so.toutiao.com/search?keyword=' + q;
    case 'kuaishou': return 'https://www.kuaishou.com/search/video?searchKey=' + q;
    case 'xiaohongshu': return 'https://www.xiaohongshu.com/search_result?keyword=' + q;
    case 'bilibili': return 'https://search.bilibili.com/all?keyword=' + q;
    case 'weibo': return 'https://s.weibo.com/weibo?q=' + q;
    case 'zhihu': return 'https://www.zhihu.com/search?type=content&q=' + q;
    case 'tieba': return 'https://tieba.baidu.com/f/search/res?qw=' + q;
    default: return 'https://www.baidu.com/s?wd=' + q;
  }
}
function openPostBest(x) {
  const url = (x && x.url) || '';
  if (isContentUrl(url)) { call('open_url', {url: url, platform: x.platform || ''}); return; }
  const s2 = searchUrlFor(x && x.platform, x && x.title);
  if (s2) { call('open_url', {url: s2, platform: x.platform || ''}); showToast('该条无直达链接，已按标题搜索'); }
  else showToast('该条没有可打开的链接');
}"""
if p.count(old_js) != 1:
    print('[FAIL] 面板点击锚点', p.count(old_js)); sys.exit(1)
p = p.replace(old_js, new_js)

# 标题链接：无直达链接时不要伪装成链接（去掉 href，仅保留文字 + title 提示）
old_ttl = """    const titleCell = x.url
      ? `<a class="alink" data-postid="${x.id}" href="${esc(x.url)}" title="${esc(x.url)}" style="color:inherit;text-decoration:none"><b title="${ttl}">${ttl}</b></a>`
      : `<b title="${ttl}">${ttl}</b>`;"""
new_ttl = """    const linkable = isContentUrl(x.url);
    const titleCell = linkable
      ? `<a class="alink" data-postid="${x.id}" href="${esc(x.url)}" title="${esc(x.url)}" style="color:inherit;text-decoration:none"><b title="${ttl}">${ttl}</b></a>`
      : `<b title="${ttl}（无直达链接：点击按标题搜索）">${ttl}</b>`;"""
if p.count(old_ttl) != 1:
    print('[FAIL] 标题链接锚点', p.count(old_ttl)); sys.exit(1)
p = p.replace(old_ttl, new_ttl)

# 行是否可点：只要这行有标题就允许点（无直达链接 → 搜索），不再依赖 url
p = p.replace("""    if (x.url) { tr.className = 'strow'; tr.dataset.postid = x.id; tr.style.cursor = 'pointer'; }""",
              """    tr.className = 'strow'; tr.dataset.postid = x.id; tr.style.cursor = 'pointer';""")
io.open(PANEL, 'w', encoding='utf-8', newline='').write(p)
print('[ok] 面板：内容型链接判断 + 按标题搜索兜底')

# ---------------- 3) 库内无效链接置空 ----------------
c = sqlite3.connect(DB)
n = c.execute("""UPDATE posts SET url=''
                 WHERE platform='douyin' AND COALESCE(url,'')<>''
                   AND url NOT GLOB '*douyin.com/video/*'""").rowcount
c.commit()
tot = c.execute("SELECT COUNT(*) FROM posts WHERE platform='douyin'").fetchone()[0]
vid = c.execute("SELECT COUNT(*) FROM posts WHERE platform='douyin' AND url GLOB '*douyin.com/video/*'").fetchone()[0]
c.close()
print('[ok] douyin 无效链接置空 %d 条；现有 %d 条，其中直达视频 %d 条' % (n, tot, vid))
