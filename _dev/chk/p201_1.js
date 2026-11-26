
(function(){
  var cur = '';
  window.__fullOpen = false;
  function lockPageScroll(lock){
    // 弹层开着时锁死背景滚动：否则滚到底后滚轮冒泡，背后 .body 跟着滚，
    // 头部还有 backdrop-filter，每帧重绘整屏 → 看起来就是「全文窗口老闪」。
    try {
      if (lock) {
        if (window.__savedScroll === undefined) {
          window.__savedScroll = [];
          var targets = [document.body].concat([].slice.call(document.querySelectorAll('.body, .main, .side .bmtree')));
          targets.forEach(function(el){
            if (!el) return;
            window.__savedScroll.push([el, el.style.overflow]);
            el.style.overflow = 'hidden';
          });
        }
        document.documentElement.classList.add('modal-open');
      } else if (window.__savedScroll) {
        window.__savedScroll.forEach(function(p){ p[0].style.overflow = p[1] || ''; });
        window.__savedScroll = undefined;
        document.documentElement.classList.remove('modal-open');
      }
    } catch (e) {}
  }
  function modal(show){
    var m = document.getElementById('fullModal');
    if (m) m.style.display = show ? 'block' : 'none';
    window.__fullOpen = !!show;
    lockPageScroll(!!show);
    if (!show) {   // 关闭时补一次刷新（弹层期间跳过的列表渲染）
      try { if (typeof renderStreamPage === 'function') renderStreamPage(); } catch (e) {}
      try { if (typeof renderAlertManage === 'function') renderAlertManage(); } catch (e) {}
    }
  }
  window.showFull = function(kind, id){
    cur = '';
    document.getElementById('fullBody').textContent = '加载中…';
    document.getElementById('fullMeta').textContent = (kind === 'alert' ? '预警 ' : '实时信息 ') + '#' + id;
    modal(true);
    var params = kind === 'alert' ? {id:0, aid:id} : {id:id};
    if (typeof call === 'function') call('post_full', params);
  };
  document.addEventListener('click', function(e){
    var t = e.target;
    if (!t) return;
    if (t.id === 'fullClose' || t.id === 'fullModal') modal(false);
    if (t.id === 'fullCopy' && cur) {
      try { navigator.clipboard.writeText(cur); t.textContent = '已复制'; setTimeout(function(){ t.textContent='复制'; }, 1500); } catch(err){}
    }
    if (t.id === 'btnSensSave') {
      var v = (document.getElementById('sensWords').value || '');
      if (typeof call === 'function') call('sens_save', { text: v });
      var h = document.getElementById('sensHint');
      if (h) h.textContent = '已保存';
    }
  });
  try {
    chrome.webview.addEventListener('message', function(e){
      var d = null;
      try { d = typeof e.data === 'string' ? JSON.parse(e.data) : e.data; } catch(err){ return; }
      if (!d) return;
      // C++ 侧 SendPanel("post_full", {id, content}) 发的是 {type, data:{...}}；
      // 老代码读顶层 d.content → 永远对不上，弹层就停在「加载中」。
      var pl = (d && d.data && typeof d.data === 'object') ? d.data : d;
      if (typeof pl.content === 'string' && pl.id !== undefined && pl.alerts === undefined && pl.stream === undefined) {
        cur = pl.content || '';
        var body = document.getElementById('fullBody');
        if (body) body.textContent = cur || '（暂无全文：该条目还没有累积正文，浏览页面或滚动评论区后会自动补齐）';
        var meta = document.getElementById('fullMeta');
        if (meta) {
          var stamp = meta.textContent.replace(/ · \d+ 字$/, '');
          meta.textContent = stamp + ' · ' + cur.length + ' 字';
        }
      }
      if (d.sensWords !== undefined) {
        var ta = document.getElementById('sensWords');
        if (ta && document.activeElement !== ta) ta.value = d.sensWords;
      }
    });
  } catch(err){}
})();
