# -*- coding: utf-8 -*-
p = 'panel/panel.html'
s = open(p, encoding='utf-8').read()

# 1) CSS：全局 toast 浮层（右上角，淡入淡出）
o1 = '</style>'
n1 = '''
#gToast{position:fixed;right:24px;top:14px;z-index:9999;background:var(--card);color:var(--txt);border:1px solid var(--line);
  border-radius:10px;padding:10px 16px;font-size:12.5px;line-height:1.6;box-shadow:0 8px 26px rgba(0,0,0,.22);
  opacity:0;transform:translateY(-8px);pointer-events:none;transition:all .25s ease;max-width:440px}
#gToast.show{opacity:1;transform:none}
#gToast.err{border-color:rgba(239,68,68,.55);color:var(--err)}
</style>'''
assert s.count(o1) == 1
s = s.replace(o1, n1, 1)

# 2) showToast 函数（通用工具区，放 renderKw 前）
o2 = '/* ---------- 词库管理（监控设置页） ---------- */\nlet KWS = [];'
n2 = '''/* ---------- 全局 Toast 浮层（任何页面可见的操作反馈） ---------- */
function showToast(t, err) {
  let el = $('#gToast');
  if (!el) { el = document.createElement('div'); el.id = 'gToast'; document.body.appendChild(el); }
  el.textContent = t; el.className = err ? 'show err' : 'show';
  clearTimeout(el._t);
  el._t = setTimeout(() => { el.className = ''; }, 3400);
}
/* ---------- 词库管理（监控设置页） ---------- */'''
assert s.count(o2) == 1
s = s.replace(o2, n2)

# 3) listener：toast 分支
o3 = "  if (d.type === 'kw') { KWS = (d.data && d.data.arr) ? d.data.arr : (d.data || []); renderKw(); }"
n3 = o3 + "\n  if (d.type === 'toast') { showToast(d.msg || '', d.err ? 1 : 0); }"
assert s.count(o3) == 1
s = s.replace(o3, n3)

open(p, 'w', encoding='utf-8').write(s)
print('toast panel ok')
