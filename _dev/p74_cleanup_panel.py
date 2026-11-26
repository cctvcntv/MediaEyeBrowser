# -*- coding: utf-8 -*-
"""p74: 面板清理 —— 删除「自动浏览」「浏览方案」两个栏目页与其 JS 绑定 / 录制方案 UI"""
import io, sys
P = r'D:\AIbrower\MediaEyeBrowser\panel\panel.html'
s = io.open(P, 'r', encoding='utf-8').read()


def rep(old, new, tag):
    global s
    if s.count(old) != 1:
        print('[FAIL] %s count=%d' % (tag, s.count(old))); sys.exit(1)
    s = s.replace(old, new)
    io.open(P, 'w', encoding='utf-8').write(s)
    print('[ok] %s' % tag)


def cut(start, end, tag):
    global s
    i = s.find(start)
    if i < 0 or s.count(start) != 1:
        print('[FAIL] %s count=%d' % (tag, s.count(start))); sys.exit(1)
    j = s.find(end, i + len(start))
    if j < 0:
        print('[FAIL] %s end missing' % tag); sys.exit(1)
    n = s[i:j].count('\n')
    s = s[:i] + s[j:]
    io.open(P, 'w', encoding='utf-8').write(s)
    print('[ok] %s: -%d lines' % (tag, n))


# ---------- CSS ----------
cut("/* ---------- 浏览方案（多方案） ---------- */", "</style>\n<style id=\"auto-browse-removed\">", 'css plan block')
rep("<style id=\"auto-browse-removed\">.nav[data-p=\"browse\"],.nav[data-p=\"plans\"]{display:none!important}</style>\n", "", 'css hide rule')
rep(""".browse-state{margin-top:8px;padding:7px 11px;border-radius:8px;background:var(--card2, rgba(128,128,128,.09));border:1px solid var(--line);font-size:13px;color:var(--text)}
.browse-state.run{border-color:#6aa84f;color:#6aa84f;background:rgba(106,168,79,.10)}
""", "", 'css browse-state')
rep(""".brsel{display:inline-flex;align-items:center;gap:5px;font-size:13px;white-space:nowrap}
.brsel select{font-size:13px;padding:2px 5px;border:1px solid var(--line);border-radius:6px;background:var(--bg);color:var(--text);min-width:0}
""", "", 'css brsel')

# ---------- 导航与页面 ----------
rep("""  <div class="nav" data-p="browse"><span class="ico">🤖</span>自动浏览</div>\n""", "", 'nav browse')
cut("  <!-- 自动浏览（独立栏目） -->", "  <!-- 平台首页 -->", 'pages browse+plans')

# ---------- TITLES / switchPage / refreshAll ----------
rep("""  browse:['自动浏览','拟人化浏览 · 方案选择 · 使用说明'],
  plans:['浏览方案','多套拟人节奏 · 站点专属'],
""", "", 'TITLES')
rep("""  if (name === 'plans') { renderPlans(); renderAssign(); }     // 浏览方案：刷新方案卡与站点绑定\n""", "", 'switchPage plans')
rep("""  updateBrState();
  const st = P.stats || {};""", """  const st = P.stats || {};""", 'refreshAll updateBrState')
rep("""  renderPlans(); renderAssign(); fillPlanSelect();
""", "", 'refreshAll plans')

# ---------- 消息分发 ----------
rep("if (d.type === 'init') { P = d.data; refreshAll(); bindBr(); }",
    "if (d.type === 'init') { P = d.data; refreshAll(); }", 'init bindBr')
cut("  if (d.type === 'browse') {", "  if (d.type === 'alert') {", 'msg browse')

# ---------- 拟人浏览 JS ----------
cut("/* ---------- 拟人化浏览（工作台设置卡） ---------- */", "const TITLES = {", 'js bindBr/updateBrState')

# ---------- 浏览方案 / 录制方案 JS ----------
cut("let peCur = 0;", "bindPushForm();", 'js plan engine')

# ---------- 录制方案脚本块 ----------
cut("<script>\n(function(){\n  var S = {actions: []};", "<div id=\"fullModal\"", 'js actions block')

# ---------- 平台首页文案 ----------
rep("""        <p><b>自动浏览</b>：浏览页右侧栏「▶ 自动浏览」一键开始；完整参数与说明见左侧<b>「自动浏览」栏目</b>。</p>\n""", "", 'work help browse')
rep("""        <p><b>账号中心 / 任务中心</b>：平台账号与 Chrome 登录态管理；定时采集任务到点自动执行一轮浏览。</p>""",
    """        <p><b>账号中心 / 任务中心</b>：平台账号与 Chrome 登录态管理；任务到点自动打开平台首页（或按关键词搜索），逐屏下滑采集并实时入库。</p>""", 'work help tasks')

io.open(P, 'w', encoding='utf-8').write(s)
print('lines now:', s.count('\n'))
