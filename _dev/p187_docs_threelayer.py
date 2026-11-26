# -*- coding: utf-8 -*-
"""p187: 文档 + 守卫 —— 借鉴 MediaCrawler 的三层采集架构"""
import io
import sys

ROOT = r'D:\AIbrower\MediaEyeBrowser'

# ---------------- 06 交接文档 ----------------
D = ROOT + r'\docs\06-研发交接-20261106.md'
s = io.open(D, encoding='utf-8', newline='').read().replace('\r\n', '\n')
SEC = """### 7.2.6 借鉴 MediaCrawler：三层采集架构（2026-11-10 定稿）

**调研结论（NanmiCoder/MediaCrawler）**：它的核心技术是「Playwright 保留登录态 + `page.evaluate` 借页面自身 JS
生成签名参数（`a_bogus` / `msToken` / `webid`）+ 自己按平台 API 发请求」，再配 `x-tt-argus` / `uifid` /
`s_v_web_id(verifyFp/fp)` 等反爬头、代理池、`crawl_interval` 限速、cursor 翻页。
优点是能脱离浏览器跑；代价是**必须自己签名、自己做代理与限速**，否则就是 403/"account blocked"。

**我们的处境不同**：我们本身就是浏览器 —— 页面已经把签名做好、把请求发出去了。
所以不自己发任何请求（零额外流量 = 反爬风险最低），只把"页面已经收到的数据"全部收下来：

| 层 | 实现 | 覆盖 | 反爬风险 |
|---|---|---|---|
| L1 视觉层 | 注入的内容观察器（MutationObserver + 捕获阶段 scroll + 1.5s 轮询）按卡片抓 | 肉眼可见卡片的标题/正文/评论 DOM 文本 | 0（不产生请求） |
| L2 接口层 | `panel/feed_sniff.js`（document-start 包裹 fetch/XHR，URL 含 `/aweme/` 且 body 有 `aweme_list`） | 抖音推荐/搜索/评论接口，带 aweme_id + 作者 + 点赞/评论数 | 0 |
| L3 响应层 | WebView2 `ICoreWebView2_2::add_WebResourceResponseReceived` + `ResponseView::GetContent()` → 通用 JSON 遍历器 `NetWalkItems()` | **平台无关**：任何 JSON 响应里的 `aweme_list / data / items / statuses / result` 等都能抽出条目 | 0 |

L3 是「每个平台都不漏」的关键：不认平台、不认字段名，只按 `id + 文本 + 作者` 三要素在 JSON 树里找
（`NetWalkItems`，深度 ≤6、单响应 ≤400 条），再按平台拼可点击链接（`NetUrlFor`：抖音 `/video/<id>`、
B站 `/video/<bvid>`、微博 `/detail/<id>`、小红书 `/explore/<id>`、快手 `/short-video/<id>`、头条 `/article/<id>`、知乎 `/question/<id>`），
找不到就留空（面板按标题搜索）。静态资源（`.jpeg/.css/.js/.mp4…`）与非 `{`/`[` 开头的 body 一律跳过。

**实测（2026-11-10）**：
- 抖音推荐流滚 4~6 屏：单轮新增 **88~89 条**，全部带 `/video/<id>` 直链；日志 `sniff: items=N stored=N`；
- B 站首页：`net-sniff: plat=bilibili items=4 stored=4` / `items=5 stored=5`，新增 89 条；
- 微博首页：`net-sniff: plat=weibo items=19 stored=19`，新增 23 条。

**已知边界**：抖音 `?recommend=1` 的部分 feed 请求在 WebView2 响应钩子里观察不到（页面走预加载/缓存路径），
但 L2 的 JS 嗅探能拿到；两层互补。L3 对"页面直连 API"的站点（B站/微博/小红书/知乎/头条/快手）命中率最高。

**排障开关**：`net-sniff: hooked tab N`（已挂接）、`net-sniff: ev#N uri=…`（响应事件）、
`net-sniff: hit <url>`（命中候选接口）、`net-sniff: body=N bytes`、`net-sniff: plat=<p> items=N stored=M`（已入库）。

"""
anchor = '### 7.2.5 网络层嗅探'
if '### 7.2.6' not in s:
    s = s.replace(anchor, SEC + anchor, 1)
    io.open(D, 'w', encoding='utf-8', newline='').write(s.replace('\n', '\r\n'))
    print('[ok] 交接文档 §7.2.6')
else:
    print('[skip] 06 已含 7.2.6')

# ---------------- 03 开发者指南 ----------------
G = ROOT + r'\docs\03-开发者指南.md'
g = io.open(G, encoding='utf-8', newline='').read().replace('\r\n', '\n')
SEC2 = """### 2.11.6 三层采集（L1 视觉 / L2 接口 / L3 响应）

- **L1**：注入内容观察器（卡片级）—— 每卡片一条记录，含正文与评论 DOM 文本；
- **L2**：`panel/feed_sniff.js` document-start 包裹 fetch/XHR，读 `aweme_list` → `sniff_items`；
  `RbOnSniffItems()` 按 `/video/<id>` 入库；
- **L3**：`HookNetworkSniffer(wv, tabId)`（`ICoreWebView2_2::add_WebResourceResponseReceived`）→
  `ResponseView::GetContent()` 读 body → `NetOnJsonBody()` → `NetWalkItems()` 通用遍历
  （id 候选键：aweme_id/note_id/bvid/mid/item_id/content_id/group_id/doc_id/id；文本候选：desc/title/text_raw/
  text/display_title/content/excerpt/abstract；作者候选：nickname/screen_name/name 及 author/user/owner 子对象）。
  `IsApiJsonUrl()` 先按路径白名单+静态资源后缀黑名单过滤。

**为什么三层**：L1 保证"肉眼看到的文字一定在"；L2 拿到抖音这类强签名站点的结构化数据（含作者/统计）；
L3 保证跨平台通用（任何 JSON 响应都能拆），并且都是**复用页面自身请求**、不额外发请求，反爬风险为 0。

"""
anchor2 = '### 2.11.5 网络层嗅探'
if '### 2.11.6' not in g:
    g = g.replace(anchor2, SEC2 + anchor2, 1)
    io.open(G, 'w', encoding='utf-8', newline='').write(g.replace('\n', '\r\n'))
    print('[ok] 开发指南 §2.11.6')
else:
    print('[skip] 03 已含 2.11.6')

# ---------------- S 用例守卫 ----------------
T = ROOT + r'\tests\factory\t1_static.py'
t = io.open(T, encoding='utf-8').read()
anchor3 = "    assert 'panel/feed_sniff.js' in main, '嗅探脚本路径缺失（注意必须用正斜杠，反斜杠 f 会被当换页符）'"
add = anchor3 + """
    # S23 三层采集中的 L3（WebView2 响应层 + 通用 JSON 遍历，跨平台不漏）
    assert 'HookNetworkSniffer' in main and 'add_WebResourceResponseReceived' in main, '缺少 L3 响应层嗅探'
    assert 'NetWalkItems' in main and 'NetOnJsonBody' in main, '缺少通用 JSON 条目遍历'
    assert 'IsApiJsonUrl' in main and '.jpeg' in main, '缺少接口 URL 过滤/静态资源排除'
    assert 'NetUrlFor' in main, '缺少按平台生成可点击链接'
    assert 'HookNetworkSniffer(t.webview.Get(), tabId)' in main, '每标签未挂接响应层嗅探'"""
if t.count(anchor3) != 1:
    print('[FAIL] S23 anchor', t.count(anchor3)); sys.exit(1)
if 'S23 三层采集' not in t:
    io.open(T, 'w', encoding='utf-8').write(t.replace(anchor3, add))
    print('[ok] S23 守卫已加')
else:
    print('[skip] S23 已存在')
