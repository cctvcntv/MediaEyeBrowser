# -*- coding: utf-8 -*-
"""p113: 以「链接」为主键建记录（标题只作标签）+ 卡片 key 用封面图指纹
根因：抖音卡片是 SPA 重建的，先渲染出的碎片（时长/作者行）会被当成标题 →
      以 (标题,url) 为主键就会把一条视频拆成十几条。
做法：
 1) core: appendContent 先按 url 找记录（url 非空即唯一），找不到再退回 (标题,url)；
    并把「更长的标题」回写（碎片标题会被后续完整标题覆盖）。
 2) JS: 卡片身份 = 封面图 URL 指纹（去掉签名参数），退化用描述行；不再依赖 innerText 全量。
"""
import io
import sys

MAIN = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
CORE = r'D:\AIbrower\MediaEyeBrowser\core.cpp'

# ---------- 1) core.cpp：url 优先 ----------
c = io.open(CORE, 'r', encoding='utf-8', newline='').read()
old = """    int id = 0;
    std::string old;
    {
        sqlite3_stmt* q = nullptr;
        const char* sql = url.empty()
            ? "SELECT id,COALESCE(content,'') FROM posts WHERE title=?1 LIMIT 1"
            : "SELECT id,COALESCE(content,'') FROM posts WHERE url=?1 AND title=?2 LIMIT 1";
        if (sqlite3_prepare_v2(m->db, sql, -1, &q, nullptr) == SQLITE_OK) {
            sqlite3_bind_text(q, 1, url.empty() ? title.c_str() : url.c_str(), -1, nullptr);
            if (!url.empty()) sqlite3_bind_text(q, 2, title.c_str(), -1, nullptr);
            if (sqlite3_step(q) == SQLITE_ROW) {
                id = sqlite3_column_int(q, 0);
                old = ColStr(q, 1);
            }
            sqlite3_finalize(q);
        }
    }"""
new = """    int id = 0;
    std::string old, oldTitle;
    {
        // ① 链接优先：同一链接只保留一条记录（页面是 SPA 时标题会在渲染过程中变化，
        //    把标题当主键会把一条视频拆成十几条）。
        sqlite3_stmt* q = nullptr;
        if (!url.empty() &&
            sqlite3_prepare_v2(m->db, "SELECT id,COALESCE(content,''),COALESCE(title,'') FROM posts WHERE url=?1 LIMIT 1",
                               -1, &q, nullptr) == SQLITE_OK) {
            sqlite3_bind_text(q, 1, url.c_str(), -1, nullptr);
            if (sqlite3_step(q) == SQLITE_ROW) {
                id = sqlite3_column_int(q, 0);
                old = ColStr(q, 1);
                oldTitle = ColStr(q, 2);
            }
            sqlite3_finalize(q);
        }
        // ② 兜底：链接为空（或历史记录无链接）时按标题找
        if (id == 0 &&
            sqlite3_prepare_v2(m->db, "SELECT id,COALESCE(content,'') FROM posts WHERE title=?1 ORDER BY id DESC LIMIT 1",
                               -1, &q, nullptr) == SQLITE_OK) {
            sqlite3_bind_text(q, 1, title.c_str(), -1, nullptr);
            if (sqlite3_step(q) == SQLITE_ROW) {
                id = sqlite3_column_int(q, 0);
                old = ColStr(q, 1);
            }
            sqlite3_finalize(q);
        }
    }
    // 标题回写：碎片阶段抓到的短标题（如「00:03」「@作者」）会被后续完整描述覆盖
    if (id > 0 && !title.empty() && title.size() > oldTitle.size() + 6) {
        sqlite3_stmt* t = nullptr;
        if (sqlite3_prepare_v2(m->db, "UPDATE posts SET title=?1 WHERE id=?2", -1, &t, nullptr) == SQLITE_OK) {
            sqlite3_bind_text(t, 1, title.c_str(), -1, SQLITE_TRANSIENT);
            sqlite3_bind_int(t, 2, id);
            sqlite3_step(t);
            sqlite3_finalize(t);
        }
    }"""
if c.count(old) != 1:
    print('[FAIL] core appendContent anchor count=%d' % c.count(old)); sys.exit(1)
io.open(CORE, 'w', encoding='utf-8', newline='').write(c.replace(old, new))
print('[ok] core: url-first record identity + title upgrade')

# ---------- 2) main.cpp：卡片 key 用封面图指纹 ----------
s = io.open(MAIN, 'r', encoding='utf-8', newline='').read()
old2 = """  // 卡片身份（首帧确定后缓存到 DOM 节点：卡片内容会随懒加载/评论变化，不能每次重算）
  function cardMeta(c){
    if(c.__mebMeta) return c.__mebMeta;
    var a=c.querySelector('a[href*="/video/"],a[href*="/note/"],a[href*="/short-video/"],a[href*="/explore/"]');
    var title=bestTitle(c) || document.title || '';
    var url = a ? abs(a.getAttribute('href'))
                : (location.href.split('#')[0] + '#v=' + hash(title));
    c.__mebMeta = {title:title, url:url};
    return c.__mebMeta;
  }"""
new2 = """  // 卡片身份：优先视频链接 → 其次封面图（去签名参数后很稳定）→ 最后描述行指纹
  function coverKey(c){
    var img=c.querySelector('img[src*="douyinpic"],img[src*="p3-"],img[src*="p9-"],img[src]');
    if(!img) return '';
    var src=img.getAttribute('src')||'';
    if(src.length<20) return '';
    return hash(src.split('?')[0]);
  }
  function cardMeta(c){
    if(c.__mebMeta) return c.__mebMeta;
    var a=c.querySelector('a[href*="/video/"],a[href*="/note/"],a[href*="/short-video/"],a[href*="/explore/"]');
    var title=bestTitle(c) || document.title || '';
    var url;
    if(a) url = abs(a.getAttribute('href'));
    else {
      var ck = coverKey(c);
      url = location.href.split('#')[0] + '#v=' + (ck ? ck : hash(title));
    }
    c.__mebMeta = {title:title, url:url};
    return c.__mebMeta;
  }"""
if s.count(old2) != 1:
    print('[FAIL] cardMeta anchor count=%d' % s.count(old2)); sys.exit(1)
s = s.replace(old2, new2)
io.open(MAIN, 'w', encoding='utf-8', newline='').write(s)
print('[ok] JS: cover-image based card key')
