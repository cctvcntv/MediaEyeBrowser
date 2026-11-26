# -*- coding: utf-8 -*-
f = r'D:\AIbrower\MediaEyeBrowser\panel\panel.html'
h = open(f, encoding='utf-8').read()
def rep(old, new, tag):
    global h
    assert h.count(old) == 1, 'anchor x%d: %s' % (h.count(old), tag)
    h = h.replace(old, new)
    print('ok:', tag)

# 1) 收藏夹头部：两个导入按钮（btnBmAdd 左侧）
rep('''          <span class="sp"></span>
          <button class="sm" id="btnBmAdd">＋ 添加收藏</button>''',
    '''          <span class="sp"></span>
          <button class="sm ghost" id="btnImpChrome" title="导入谷歌浏览器（Chrome）收藏夹，含文件夹层级，自动去重">⇪ 导入Chrome收藏夹</button>
          <button class="sm ghost" id="btnImpYandex" title="导入 Yandex 浏览器收藏夹，含文件夹层级，自动去重">⇪ 导入Yandex收藏夹</button>
          <button class="sm" id="btnBmAdd">＋ 添加收藏</button>''',
    '1 import buttons')

# 2) 同步按钮：置灰 + 超时看门狗
rep('''$('#btnChromeSync').onclick = () => { call('sync_chrome', {}); $('#accMsg').textContent = '正在同步 Chrome 登录态（需先关闭 Chrome）…'; };''',
    '''$('#btnChromeSync').onclick = () => {
  const b = $('#btnChromeSync');
  b.disabled = true;
  $('#accMsg').textContent = '正在同步 Chrome 登录态（如 Chrome 未关闭会失败，请先关闭后重试）…';
  if (window._syncWdt) clearTimeout(window._syncWdt);
  window._syncWdt = setTimeout(() => {
    b.disabled = false;
    $('#accMsg').textContent = '同步超时：请确认 Chrome 已关闭后再次点击「⇄ 同步 Chrome 登录态」';
  }, 12000);
  call('sync_chrome', {});
};''',
    '2 sync bind')

# 3) acc_sync 结果回显
rep('''  if (d.type === 'bm_prefill') { bmPrefill(d.data.name || '', d.data.url || ''); }  // Ctrl+D 收藏预填''',
    '''  if (d.type === 'acc_sync') {  // Chrome 登录态同步结果回显（清「正在同步…」态）
    const mm = d.data && d.data.msg ? d.data.msg : '';
    const bb = $('#btnChromeSync');
    if (bb) bb.disabled = false;
    if (window._syncWdt) { clearTimeout(window._syncWdt); window._syncWdt = null; }
    const am = $('#accMsg');
    if (am) { am.textContent = mm; am.style.color = mm.indexOf('完成') >= 0 ? 'var(--ok)' : 'var(--err)'; }
  }
  if (d.type === 'bm_prefill') { bmPrefill(d.data.name || '', d.data.url || ''); }  // Ctrl+D 收藏预填''',
    '3 acc_sync msg')

open(f, 'w', encoding='utf-8', newline='').write(h)
print('p20 saved')
