/* 抖音数据接口嗅探器 —— document-start 注入（由主程序 AddScriptToExecuteOnDocumentCreated 加载）
 *
 * 目的：推荐流全屏播放器一次只有一张卡在视口里，DOM 抓取在快速滑动时会漏；
 * 而抖音网页端的 feed / 搜索接口返回的 JSON 里每条 aweme 都带 aweme_id + desc + author.nickname，
 * 只要客户端请求过就能采到 → 与滚动速度、DOM 复用、是否在视口内无关，做到「每条不漏」。
 *
 * 输出：chrome.webview.postMessage({cmd:'sniff_items', items:[{id,d,n}]})
 */
(function () {
  try {
    if (window.__mebSniff) return;
    window.__mebSniff = 1;

    function send(items) {
      try {
        if (items && items.length && window.chrome && chrome.webview) {
          chrome.webview.postMessage(JSON.stringify({ cmd: 'sniff_items', items: items }));
        }
      } catch (e) { }
    }

    function pushAweme(out, a) {
      if (!a || !a.aweme_id) return;
      var nick = (a.author && (a.author.nickname || a.author.unique_id)) || '';
      var st = a.statistics || {};
      out.push({
        id: String(a.aweme_id),
        d: String(a.desc || '').slice(0, 300),
        n: nick,
        dg: st.digg_count || 0,
        cm: st.comment_count || 0,
        sh: st.share_count || 0
      });
    }

    function take(txt) {
      try {
        if (!txt) return;
        if (txt.indexOf('aweme_id') < 0 && txt.indexOf('aweme_list') < 0) return;
        var j = JSON.parse(txt);
        var out = [];

        // ① feed 列表
        var list = (j && j.aweme_list) || (j && j.data && j.data.aweme_list) || [];
        for (var i = 0; i < list.length; i++) pushAweme(out, list[i]);

        // ② 搜索结果：data[].aweme_info / data[] 本身是 aweme / 合集混排
        var data = (j && j.data) || [];
        if (data && typeof data.length === 'number') {
          for (var k = 0; k < data.length; k++) {
            var d = data[k];
            if (!d) continue;
            if (d.aweme_info) pushAweme(out, d.aweme_info);
            else if (d.aweme_id) pushAweme(out, d);
            else if (d.aweme_mix_info && d.aweme_mix_info.mix_items) {
              for (var m = 0; m < d.aweme_mix_info.mix_items.length; m++) pushAweme(out, d.aweme_mix_info.mix_items[m]);
            }
          }
        }

        // ③ 详情
        if (j && j.aweme_detail) pushAweme(out, j.aweme_detail);

        var seen = {}, uniq = [];
        for (var u = 0; u < out.length; u++) {
          if (seen[out[u].id]) continue;
          seen[out[u].id] = 1;
          uniq.push(out[u]);
        }
        send(uniq);
      } catch (e) { }
    }

    // ① fetch
    var of = window.fetch;
    if (of) {
      window.fetch = function (input, init) {
        var u = (typeof input === 'string') ? input : ((input && input.url) || '');
        try { window.__mebLastUrl = String(u); } catch (e) { }
        var p = of.apply(this, arguments);
        try {
          if (String(u).indexOf('/aweme/') >= 0) {
            p.then(function (r) {
              try {
                r.clone().text().then(function (t) { take(t); takeComments(t, u); });
              } catch (e) { }
            });
          }
        } catch (e) { }
        return p;
      };
    }

    // ② XHR
    var oo = XMLHttpRequest.prototype.open;
    var osend = XMLHttpRequest.prototype.send;
    XMLHttpRequest.prototype.open = function (m, u) { this.__u = u; return oo.apply(this, arguments); };
    XMLHttpRequest.prototype.send = function () {
      var self = this;
      try {
        self.addEventListener('load', function () {
          try {
            if (String(self.__u).indexOf('/aweme/') >= 0) {
              window.__mebLastUrl = String(self.__u);
              take(self.responseText);
              takeComments(self.responseText, self.__u);
            }
          } catch (e) { }
        });
      } catch (e) { }
      return osend.apply(this, arguments);
    };

    // ②.5 评论接口：/aweme/v1/web/comment/list/ 的 comments[] 逐条回传，挂到对应视频上
    function takeComments(txt, reqUrl) {
      try {
        if (!txt || txt.indexOf('"comments"') < 0) return;
        var j = JSON.parse(txt);
        var list = j.comments || [];
        if (!list.length) return;
        var aweme = '';
        var m = /aweme_id=(\d{6,})/.exec(String(reqUrl || window.__mebLastUrl || ''));
        if (m) aweme = m[1];
        if (!aweme && j.aweme_id) aweme = String(j.aweme_id);
        var out = [];
        for (var i = 0; i < list.length; i++) {
          var c = list[i];
          if (!c || !c.text) continue;
          out.push({ u: (c.user && c.user.nickname) || '', t: String(c.text).slice(0, 400),
                     l: (c.digg_count || 0) });
        }
        if (out.length && aweme && window.chrome && chrome.webview) {
          chrome.webview.postMessage(JSON.stringify({ cmd: 'sniff_comments', id: aweme, items: out }));
        }
      } catch (e) { }
    }

    // ③ 首屏 SSR 内嵌数据（部分版本把 aweme_list 直接塞在 <script> 里）
    setTimeout(function () {
      try {
        var sc = document.querySelectorAll('script');
        for (var i = 0; i < sc.length; i++) {
          var t = sc[i].textContent || '';
          if (t.indexOf('aweme_list') >= 0 || t.indexOf('aweme_info') >= 0) take(t);
        }
      } catch (e) { }
    }, 1500);
  } catch (e) { }
})();
