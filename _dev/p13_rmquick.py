# -*- coding: utf-8 -*-
# p13: 平台首页移除「快捷入口」版块（浏览器收藏栏已全覆盖）
p = r'D:\AIbrower\MediaEyeBrowser\panel\panel.html'
h = open(p, encoding='utf-8').read()
def rep(old, new, tag):
    global h
    assert h.count(old) == 1, 'anchor x%d: %s' % (h.count(old), tag)
    h = h.replace(old, new)
    print('ok:', tag)

# 1) 整卡移除（含空态/更多按钮）
rep('''    <div class="card"><h3><span class="dot"></span>快捷入口 · 我的收藏 <span class="dim" style="font-size:11px">点站点打开 · 点📁文件夹查看内部链接 · 「更多」进完整收藏夹</span></h3>
      <div id="pfCrumb" style="display:none;align-items:center;gap:8px;font-size:12px;margin:2px 0 10px"></div>
      <div class="pf-grid" id="pfGrid"></div>
      <div class="empty" id="pfEmpty" style="display:none">收藏夹为空，请先在收藏夹中添加网站</div>
      <button type="button" class="ghost" id="btnPfMore" style="margin-top:10px;font-size:12px">更多站点与文件夹 →</button>
    </div>
''', '', '1 rm card')

# 2) TITLES 与页头 sub 同步（去掉快捷入口字样）
rep('''  <div class="head"><h1 id="pgTitle">平台首页</h1><span class="sub" id="pgSub">快捷入口 · 使用说明 · 采集概览</span>''',
    '''  <div class="head"><h1 id="pgTitle">平台首页</h1><span class="sub" id="pgSub">使用说明 · 采集概览</span>''',
    '2 head sub')
rep('''const TITLES = {work:['平台首页','快捷入口 · 使用说明 · 采集概览'],''',
    '''const TITLES = {work:['平台首页','使用说明 · 采集概览'],''',
    '2b titles')

# 3) bm_icons 到达回调不再调 renderPf（图标仅收藏夹页使用）
rep('''  if (d.type === 'bm_icons') { P.bmIcons = P.bmIcons || {}; (d.data || []).forEach(x => { P.bmIcons[x.id] = x.icon; }); P.bmIconsReq = 1; renderPf(); }''',
    '''  if (d.type === 'bm_icons') { P.bmIcons = P.bmIcons || {}; (d.data || []).forEach(x => { P.bmIcons[x.id] = x.icon; }); P.bmIconsReq = 1; }''',
    '3 icons handler')

# 4) 移除 renderPf / pfDesc / pfFid 整块（含其前注释行与结尾空行）
a = h.find('let pfFid = 0;  // 快捷入口当前所在文件夹（0=根/我的收藏）')
b = h.find('/* ---------- 收藏夹（Chrome 书签管理器风格） ---------- */')
assert a != -1 and b > a, '4 slice'
# 块尾部向上修剪至 renderPf 结束的 '}' + 空行，保留收藏夹注释起点
seg = h[a:b]
i = seg.rfind('}')
assert i != -1
h = h[:a] + seg[i+1:].lstrip('\r\n') + h[b:]
print('ok: 4 rm fn block')

# 5) refreshAll 与 init 调用点移除
rep('''  renderAccounts(); renderTasks(); renderStream(); renderAlerts(); renderPf(); renderBookmarks(); renderHistory(); renderAlertManage();''',
    '''  renderAccounts(); renderTasks(); renderStream(); renderAlerts(); renderBookmarks(); renderHistory(); renderAlertManage();''',
    '5a refreshAll')
rep('''renderPf();
(function () {
  const m = $('#btnPfMore');
  if (!m || m.dataset.b) return;
  m.dataset.b = '1';
  m.onclick = () => { bmCurFolder = pfFid; renderBookmarks(); switchPage('bookmarks'); };
})();
bindPushForm();''',
    '''bindPushForm();''',
    '5b init bind')

# 6) 移除 pf 专用 CSS（含注释头；pf-ico 在 6b 一并移除）
rep('''/* 平台矩阵 */
.pf-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(110px,1fr));gap:9px}
.pf{display:flex;flex-direction:column;align-items:center;gap:7px;padding:13px 6px;background:var(--bg2);border:1px solid var(--line);border-radius:11px;cursor:pointer;transition:.16s;font-size:12px}
.pf:hover{border-color:var(--acc)}
.pf .pl{width:34px;height:34px;border-radius:9px;display:flex;align-items:center;justify-content:center;font-size:16px;color:#fff}
.pf .pl.fdir{background:linear-gradient(135deg,#f59e0b,#f97316);font-size:20px}
.pf .cnt{font-size:10px;color:var(--dim)}
.pf.busy{opacity:.45;pointer-events:none}
''', '', '6 css')
rep('''.pf .pl.pf-ico{background:#fff;border:1px solid var(--line)}
.pf .pl.pf-ico img{width:100%;height:100%;object-fit:contain;display:block}
''', '', '6b css pf-ico')

open(p, 'w', encoding='utf-8', newline='').write(h)
assert h.count('.pf-grid') == 0 and h.count('pf-ico') == 0 and h.count('.pl.fdir') == 0 and h.count('.pf ') == 0, 'css leftovers'
print('p13 ALL OK')
