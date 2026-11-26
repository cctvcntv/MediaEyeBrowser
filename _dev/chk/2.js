
(function(){
  var cur = '';
  function modal(show){
    var m = document.getElementById('fullModal');
    if (m) m.style.display = show ? 'block' : 'none';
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
      if (typeof d.content === 'string' && d.id !== undefined && d.alerts === undefined && d.stream === undefined) {
        cur = d.content || '';
        document.getElementById('fullBody').textContent = cur || '（暂无全文：该条目还没有累积正文，浏览页面或滚动评论区后会自动补齐）';
        document.getElementById('fullMeta').textContent += ' · ' + cur.length + ' 字';
      }
      if (d.sensWords !== undefined) {
        var ta = document.getElementById('sensWords');
        if (ta && document.activeElement !== ta) ta.value = d.sensWords;
      }
    });
  } catch(err){}
})();
