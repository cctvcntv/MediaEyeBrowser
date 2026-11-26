# -*- coding: utf-8 -*-
f = r'D:\AIbrower\MediaEyeBrowser\panel\panel.html'
h = open(f, encoding='utf-8').read()
def rep(old, new, tag):
    global h
    assert h.count(old) == 1, 'anchor x%d: %s' % (h.count(old), tag)
    h = h.replace(old, new)
    print('ok:', tag)

# ① 状态徽章：已登录=绿 / 未登录=红 / 限流=黄 / 其余(旧「正常」)=灰「未检测」
rep('''function accBadge(s) {
  if (s === '已登录' || s === '正常') return 'ok';
  if (s === '限流') return 'warn';
  if (s === '未登录') return 'err';
  return 'dim';
}''',
    '''function accBadge(s) {
  if (s === '已登录') return 'ok';
  if (s === '限流') return 'warn';
  if (s === '未登录') return 'err';
  return 'dim';   // 旧值「正常」/未知 → 未检测（灰色，避免误导为已登录）
}
function accLabel(s) {
  if (s === '已登录') return '已登录';
  if (s === '未登录') return '未登录';
  if (s === '限流') return '限流';
  return '未检测';   // 启动 5 秒内自动刷新会写入真实状态
}''',
    '1 badge')

# ② 行内加「打开」按钮（去平台登录）+ 使用 accLabel
rep('''    const bd = a.status === '未登录'
      ? '<span class="badge bd-err" title="未检测到登录态：打开平台登录后自动更新">未登录</span>'
      : `<span class="badge bd-${accBadge(a.status)}">${a.status||'未知'}</span>`;''',
    '''    const bd = a.status === '未登录'
      ? '<span class="badge bd-err" title="未检测到登录 Cookie：点「打开」去平台登录，登录后自动更新">未登录</span>'
      : `<span class="badge bd-${accBadge(a.status)}" title="${a.status === '已登录' ? '检测到平台登录 Cookie' : '启动后自动检测；点右上「🔄 刷新状态」立即检测'}">${accLabel(a.status)}</span>`;''',
    '2 row badge')
rep('''      <td><button class="sm ghost" onclick="call('del_account',{id:${a.id}})">删除</button></td>`;''',
    '''      <td><button class="sm ghost" onclick="call('acc_open',{platform:'${a.platform}'})" title="打开平台首页去登录（登录后状态自动更新）">打开</button>
          <button class="sm ghost" onclick="call('del_account',{id:${a.id}})">删除</button></td>`;''',
    '3 open button')

# ③ 提示条文案：未登录时引导点「打开」登录
rep('''    tip.innerHTML = '部分平台未检测到登录态（标记为「未登录」）：打开平台页面登录后会自动检测更新，也可点右上「🔄 刷新状态」手动刷新';''',
    '''    tip.innerHTML = '部分平台未检测到登录态（标记为「未登录」）：点该行「打开」进入平台登录，登录后状态自动更新；也可点右上「🔄 刷新状态」立即重检';''',
    '4 tip text')

open(f, 'w', encoding='utf-8', newline='').write(h)
print('p22 panel OK')
