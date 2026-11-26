# -*- coding: utf-8 -*-
"""p150: 修「全文弹层滚动时老闪」

原因（WebView2 常见三连）：
1) 弹层遮罩用了 backdrop-filter:blur(2px) —— 固定层叠加实时模糊，滚动时每帧重算，必闪；
2) 弹层正文滚到底后，滚轮继续冒泡给背后的 .body 滚动容器 → 背后页面跟着滚，
   头部 .head 还有 backdrop-filter:blur(10px)，等于每帧重绘整屏；
3) 右侧实时列表 1s 节流刷新，弹层开着时仍在重建表格 DOM，引起底层重排。

修法：
- 遮罩去掉 backdrop-filter（改半透明纯色），弹层卡片/正文加 overscroll-behavior:contain + contain:paint；
- 打开弹层时锁死背景滚动（body 与各 .body 容器 overflow:hidden），关闭时还原；
- 弹层开着期间跳过列表重渲染（关闭后再补一次），避免底层重排干扰。
"""
import io
import sys

P = r'D:\AIbrower\MediaEyeBrowser\panel\panel.html'
s = io.open(P, 'r', encoding='utf-8', newline='').read()


def step(old, new, tag, cnt=1):
    global s
    if s.count(old) != cnt:
        print('[FAIL] %s count=%d' % (tag, s.count(old)))
        sys.exit(1)
    s = s.replace(old, new, cnt)
    io.open(P, 'w', encoding='utf-8', newline='').write(s)
    print('[ok] %s' % tag)


# 1) 遮罩去模糊 + 卡片/正文的滚动隔离与渲染隔离
step("""#fullModal{display:none;position:fixed;inset:0;z-index:9999;background:rgba(10,14,26,.55);backdrop-filter:blur(2px)}""",
     """/* 注意：这里绝不能加 backdrop-filter —— 固定层实时模糊 + 滚动 = WebView2 每帧重算，肉眼可见闪烁 */
#fullModal{display:none;position:fixed;inset:0;z-index:9999;background:rgba(8,12,22,.62);overscroll-behavior:contain}""",
     '遮罩去 backdrop-filter')

step("""#fullModal .fm-card{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);
  width:min(920px,92vw);max-height:82vh;display:flex;flex-direction:column;overflow:hidden;""",
     """#fullModal .fm-card{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);
  width:min(920px,92vw);max-height:82vh;display:flex;flex-direction:column;overflow:hidden;
  overscroll-behavior:contain;contain:layout style paint;will-change:transform;""",
     '卡片滚动隔离')

step("""#fullModal #fullBody{padding:16px 20px;overflow:auto;white-space:pre-wrap;
  line-height:1.75;font-size:13.5px;color:var(--txt);background:var(--bg1)}""",
     """#fullModal #fullBody{padding:16px 20px;overflow:auto;white-space:pre-wrap;
  line-height:1.75;font-size:13.5px;color:var(--txt);background:var(--bg1);
  overscroll-behavior:contain;           /* 滚到底不再把滚动传给背后页面（闪烁主因之一） */
  contain:content;-webkit-overflow-scrolling:touch}""",
     '正文滚动隔离')

# 2) 打开弹层锁背景滚动
step("""  function modal(show){
    var m = document.getElementById('fullModal');
    if (m) m.style.display = show ? 'block' : 'none';
  }""",
     """  window.__fullOpen = false;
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
  }""",
     '弹层锁背景滚动')

# 3) 弹层开着时跳过列表重渲染
step("""function renderStreamPage() {
  const body = $('#stBody');""",
     """function renderStreamPage() {
  const body = $('#stBody');
  if (window.__fullOpen) return;   // 弹层打开时不重建底层表格（避免重排导致弹层闪烁）""",
     '实时信息渲染跳过')
step("""function renderAlertManage() {""",
     """function renderAlertManage() {
  if (window.__fullOpen) return;   // 同上""",
     '预警列表渲染跳过')

print('done')
