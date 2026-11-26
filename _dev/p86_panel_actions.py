# -*- coding: utf-8 -*-
"""工作台：删绑定卡/默认方案，增加录制方案列表 + 手工步骤编辑器"""
p = r'D:\AIbrower\MediaEyeBrowser\panel\panel.html'
s = open(p, encoding='utf-8').read()

# ---- 1) 删除「收藏网站 → 专属方案」整卡（div 配平扫描） ----
key = '收藏网站 → 专属方案'
i = s.find(key)
assert i > 0, '找不到绑定卡'
start = s.rfind('<div class="card">', 0, i)
assert start > 0
depth = 0
j = start
while j < len(s):
    if s.startswith('<div', j):
        depth += 1
        j += 4
        continue
    if s.startswith('</div>', j):
        depth -= 1
        j += 6
        if depth == 0:
            break
        continue
    j += 1
block = s[start:j]
assert '收藏网站' in block and len(block) < 20000, ('块异常', len(block))
s = s[:start] + s[j:]
print('ok: 删除绑定卡 %d 字符' % len(block))

# ---- 2) 去掉「设为默认」按钮 ----
old_def = '<button class="sm ghost" data-pa="def" data-id="${pl.id}">设为默认</button>'
if old_def in s:
    s = s.replace(old_def, '', 1)
    print('ok: 去掉设为默认')

# ---- 3) 插入录制方案卡 ----
CARD = '''    <div class="card" id="actCard">
      <h3><span class="dot" style="background:#e24a4a"></span>录制方案（鼠标 / 键盘动作）
        <span class="dim" style="font-size:12px">地址栏右侧 ● 录制后在此命名保存；也可手工编排每一步</span></h3>
      <div id="actList" style="display:flex;flex-direction:column;gap:8px;max-height:200px;overflow:auto"></div>
      <div style="margin-top:12px;border-top:1px solid var(--line);padding-top:12px">
        <div class="dim" style="font-size:12.5px;margin-bottom:8px">新增步骤（坐标以网页可视区左上角为原点）</div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
          <select id="stType" style="width:112px">
            <option value="click">点击</option><option value="move">鼠标移动</option>
            <option value="key">按键</option><option value="input">输入文字</option>
            <option value="scroll">滚动</option><option value="wait">等待</option>
          </select>
          <input id="stX" type="number" placeholder="X" style="width:76px">
          <input id="stY" type="number" placeholder="Y" style="width:76px">
          <input id="stText" placeholder="按键(如 Enter) 或 输入内容" style="flex:1;min-width:170px">
          <input id="stDelay" type="number" placeholder="时长(ms)" value="700" style="width:104px">
          <button type="button" class="ghost sm" id="stAdd">＋ 添加步骤</button>
        </div>
        <div style="display:flex;gap:8px;margin-top:10px;align-items:center;flex-wrap:wrap">
          <input id="actName" placeholder="录制方案名称" style="width:220px">
          <button type="button" class="sm" id="actSave">保存为新方案</button>
          <button type="button" class="ghost sm" id="actClear">清空步骤</button>
          <span class="dim" id="actHint" style="font-size:12.5px"></span>
        </div>
        <textarea id="actSteps" spellcheck="false" style="margin-top:10px;width:100%;height:132px;font-family:ui-monospace,Consolas,monospace;font-size:12px"></textarea>
      </div>
    </div>
'''
anchor = '  <div class="body" id="p-plans">\n'
assert s.count(anchor) == 1
s = s.replace(anchor, anchor + CARD, 1)
print('ok: 插入录制方案卡')

# ---- 4) 追加自包含 JS ----
JS = r'''
<script>
(function(){
  var S = {actions: []};
  try { chrome.webview.addEventListener('message', function(e){
    try { var d = typeof e.data === 'string' ? JSON.parse(e.data) : e.data;
          if (d && d.actions) { S.actions = d.actions; render(); } } catch(err){}
  }); } catch(err){}
  function send(cmd, params){ try{ chrome.webview.postMessage(JSON.stringify({cmd:cmd, params:params||{}})); }catch(e){} }
  function $(id){ return document.getElementById(id); }
  function row(a){
    return '<div style="display:flex;gap:9px;align-items:center;padding:8px 11px;border:1px solid var(--line);border-radius:10px">'
      + '<b style="flex:0 0 auto">' + esc(a.name) + '</b>'
      + '<span class="dim" style="font-size:12px">' + (a.count||0) + ' 步' + (a.created ? ' · ' + esc(a.created) : '') + '</span>'
      + '<span style="margin-left:auto;display:flex;gap:6px">'
      + '<button class="sm ghost" data-a="play" data-id="' + a.id + '">▶ 播放</button>'
      + '<button class="sm ghost" data-a="load" data-id="' + a.id + '">编辑</button>'
      + '<button class="sm ghost" data-a="loop" data-id="' + a.id + '">↻ 循环</button>'
      + '<button class="sm ghost" data-a="del" data-id="' + a.id + '">删除</button></span></div>';
  }
  function render(){
    var box = $('actList'); if(!box) return;
    var arr = S.actions || [];
    box.innerHTML = arr.length ? arr.map(row).join('')
      : '<div class="dim" style="font-size:12.5px">还没有录制方案：在网页里点 ● 录制，或手工添加步骤后保存</div>';
    box.querySelectorAll('button[data-a]').forEach(function(b){
      b.onclick = function(){
        var id = +b.dataset.id, act = b.dataset.a;
        var a = (S.actions||[]).filter(function(x){ return x.id === id; })[0];
        if(!a) return;
        if(act === 'play') send('action_play', {id:id});
        else if(act === 'loop') send('action_play', {id:id, loop:1});
        else if(act === 'del'){ if(confirm('删除录制方案「' + a.name + '」？')) send('action_del', {id:id}); }
        else { $('actSteps').value = a.steps || ''; $('actName').value = a.name || '';
               $('actHint').textContent = '已载入「' + a.name + '」，修改后点保存'; }
      };
    });
  }
  function addStep(){
    var t = $('stType').value;
    var x = +($('stX').value || 0), y = +($('stY').value || 0);
    var tx = $('stText').value || '', d = +($('stDelay').value || 700);
    var o = {t:t};
    if(t === 'click' || t === 'move' || t === 'scroll'){ o.x = x; o.y = y; }
    if(t === 'key' || t === 'input'){ o.text = tx; }
    o.d = d;
    var ta = $('actSteps');
    ta.value = (ta.value ? ta.value.replace(/\s*$/, '') + '\n' : '') + JSON.stringify(o);
    $('actHint').textContent = '已添加 1 个步骤（时长 ' + d + 'ms）';
  }
  document.addEventListener('click', function(e){
    var id = e.target && e.target.id;
    if(id === 'stAdd') addStep();
    else if(id === 'actClear'){ $('actSteps').value = ''; $('actHint').textContent = '已清空'; }
    else if(id === 'actSave'){
      var nm = ($('actName').value || '').trim(), st = ($('actSteps').value || '').trim();
      if(!nm){ $('actHint').textContent = '请先填写方案名称'; return; }
      if(!st){ $('actHint').textContent = '还没有步骤'; return; }
      send('action_save', {name:nm, steps:st});
      $('actHint').textContent = '已提交保存：' + nm;
    }
  });
  setInterval(render, 2000);
})();
</script>
'''
k = s.rfind('</body>')
assert k > 0
s = s[:k] + JS + s[k:]
open(p, 'w', encoding='utf-8', newline='').write(s)
print('ok: 追加方案管理 JS')

m = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
t = open(m, encoding='utf-8').read()
a = 'panel/panel.html?v=20260924e'
assert t.count(a) == 1
open(m, 'w', encoding='utf-8', newline='').write(t.replace(a, 'panel/panel.html?v=20260924f'))
print('ok: 缓存键 20260924f')
