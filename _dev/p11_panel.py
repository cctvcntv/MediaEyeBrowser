# -*- coding: utf-8 -*-
# p11: panel 重构 — 移除两处仿移动端控件；系统设置新增「浏览器伪装」卡
p = r'D:\AIbrower\MediaEyeBrowser\panel\panel.html'
h = open(p, encoding='utf-8').read()
def rep(old, new, tag):
    global h
    assert h.count(old) == 1, 'anchor x%d: %s' % (h.count(old), tag)
    h = h.replace(old, new)
    print('ok:', tag)

# 1) 移除工作台自动浏览卡的仿移动端 label
rep('''        <label class="brchk" style="font-size:12px" title="以 iPhone Safari 指纹访问网页（UA + platform/vendor/触摸/WebGL/ApplePay 伪装；页面视口仍为桌面尺寸——WebView2 CDP 时序限制）"><input type="checkbox" id="brMobile"> 📱 仿移动端</label>
''', '', '1 rm label')

# 2) 移除 bindBr 内绑定
rep('''  const bmEl = $('#brMobile');
  if (bmEl && !bmEl.dataset.b) {
    bmEl.dataset.b = '1';
    bmEl.onchange = () => {
      bmEl.disabled = true;
      call('mobile_set', {on: bmEl.checked ? '1' : '0'});
      setTimeout(() => { bmEl.disabled = false; }, 600);
    };
  }
''', '', '2 rm bind')

# 3) 移除 updateBrState 同步
rep('''  const bm2 = $('#brMobile');
  if (bm2) bm2.checked = !!bp.mobile;
''', '', '3 rm sync')

# 4) 系统设置：默认标签页卡后插入「浏览器伪装」卡（defTabNow 唯一锚）
rep('''      <div class="dim" style="font-size:11px;margin-top:8px">当前默认：<span id="defTabNow" style="color:var(--acc)">空白页（about:blank）</span></div>
    </div>''',
    '''      <div class="dim" style="font-size:11px;margin-top:8px">当前默认：<span id="defTabNow" style="color:var(--acc)">空白页（about:blank）</span></div>
    </div>
    <div class="card"><h3><span class="dot" style="background:linear-gradient(135deg,#f97316,#ef4444)"></span>浏览器伪装 <span class="dim" style="font-size:11px">— 以指定浏览器/手机指纹访问网页（UA 原生改写 + platform/vendor/触摸/ApplePay/WebGL 指纹伪装；页面视口仍为桌面尺寸）。对全部标签与采集链路生效，确定后当前页面自动刷新</span></h3>
      <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-top:4px">
        <select id="spoofSel" style="min-width:240px;font-size:12px">
          <option value="0">还原（真实浏览器）</option>
          <option value="1">谷歌浏览器（Windows Chrome）</option>
          <option value="2">Yandex 浏览器</option>
          <option value="3">IE 浏览器（IE11）</option>
          <option value="4">安卓手机（Android Chrome）</option>
          <option value="5">鸿蒙手机（华为浏览器）</option>
          <option value="6">苹果手机（iPhone Safari）</option>
        </select>
        <button type="button" id="btnSpoof" class="ghost">✔ 确定并应用</button>
        <span class="dim" style="font-size:11.5px">当前：<span id="spoofNow" style="color:var(--acc)">还原（真实浏览器）</span></span>
      </div>
    </div>''',
    '4 spoof card')

# 5) JS：renderSpoof + bindSpoof（bindPushForm 定义前插入）
rep('''function bindPushForm() {''',
    '''const SPOOF_NAMES = ['还原（真实浏览器）', '谷歌浏览器（Windows Chrome）', 'Yandex 浏览器', 'IE 浏览器（IE11）', '安卓手机（Android Chrome）', '鸿蒙手机（华为浏览器）', '苹果手机（iPhone Safari）'];
function renderSpoof() {
  const sel = $('#spoofSel'), now = $('#spoofNow');
  if (!sel || !now) return;
  const p = parseInt(P.spoof) || 0;
  sel.value = String(p);
  now.textContent = SPOOF_NAMES[p] || SPOOF_NAMES[0];
}
function bindSpoof() {
  const b = $('#btnSpoof');
  if (!b || b.dataset.b) return;
  b.dataset.b = '1';
  b.onclick = () => {
    const p = parseInt($('#spoofSel').value) || 0;
    b.disabled = true; b.textContent = '应用中…';
    call('spoof_set', {p});
    setTimeout(() => { b.disabled = false; b.textContent = '✔ 确定并应用'; }, 900);
  };
}
function bindPushForm() {''',
    '5 js funcs')

# 6) refreshAll 挂载
rep('''  renderDefTab();
  if (!P._defTabBound) { P._defTabBound = 1; bindDefTab(); }''',
    '''  renderDefTab();
  renderSpoof(); bindSpoof();
  if (!P._defTabBound) { P._defTabBound = 1; bindDefTab(); }''',
    '6 refreshAll')

open(p, 'w', encoding='utf-8', newline='').write(h)
print('p11 ALL OK')
