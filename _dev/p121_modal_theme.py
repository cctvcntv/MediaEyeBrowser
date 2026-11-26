# -*- coding: utf-8 -*-
"""p121: 全文弹层（以及 Toast）跟随主题
根因：弹层内联样式写的是 var(--card, #171a21)，而主题只定义了 --bg0/--bg1/--bg2/--line/--txt…
      → --card 不存在，永远落回深色 #171a21，且正文没有 color → 浅色主题下变成"黑底黑字/整片暗色"。
做法：
 1) 为主题变量补 --card/--card2 别名（=bg1/bg2），所有用到 --card 的地方自动跟随主题；
 2) 全文弹层改成独立类名 + 主题 token（bg1/line/bg2/txt/dim），不再写死颜色；
 3) 顺带把 header/正文/滚动条细节统一。
"""
import io
import sys

P = r'D:\AIbrower\MediaEyeBrowser\panel\panel.html'
s = io.open(P, 'r', encoding='utf-8', newline='').read()


def rep(old, new, tag):
    global s
    if s.count(old) != 1:
        print('[FAIL] %s count=%d' % (tag, s.count(old)))
        sys.exit(1)
    s = s.replace(old, new)
    io.open(P, 'w', encoding='utf-8', newline='').write(s)
    print('[ok] %s' % tag)


# 1) 变量别名：放在主题块之前，任何主题下 --card 都等于该主题的 --bg1
rep(""":root, [data-theme="d0"]{""",
    """/* 兼容别名：历史样式中用到的 --card / --card2 统一指向主题底色（否则会落回写死的深色） */
:root, [data-theme] { --card: var(--bg1); --card2: var(--bg2); }

:root, [data-theme="d0"]{""", 'theme alias vars')

# 2) 全文弹层：改为类名 + 主题 token
rep("""<div id="fullModal" style="display:none;position:fixed;inset:0;z-index:9999;background:rgba(0,0,0,.55);backdrop-filter:blur(2px)">
  <div style="position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:min(920px,92vw);max-height:82vh;display:flex;flex-direction:column;
              background:var(--card,#171a21);border:1px solid var(--line,#2a2f3a);border-radius:16px;box-shadow:0 24px 70px rgba(0,0,0,.5);overflow:hidden">
    <div style="display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid var(--line,#2a2f3a)">
      <b style="font-size:15px">全文</b>
      <span class="dim" id="fullMeta" style="font-size:12.5px"></span>
      <span style="margin-left:auto;display:flex;gap:8px">
        <button class="ghost sm" id="fullCopy">复制</button>
        <button class="ghost sm" id="fullClose">关闭</button>
      </span>
    </div>
    <div id="fullBody" style="padding:16px 20px;overflow:auto;white-space:pre-wrap;line-height:1.75;font-size:13.5px"></div>
  </div>
</div>""",
    """<div id="fullModal">
  <div class="fm-card">
    <div class="fm-head">
      <b class="fm-title">全文</b>
      <span class="dim" id="fullMeta"></span>
      <span class="fm-ops">
        <button class="ghost sm" id="fullCopy">复制</button>
        <button class="ghost sm" id="fullClose">关闭</button>
      </span>
    </div>
    <div id="fullBody"></div>
  </div>
</div>""", 'modal markup')

# 3) 弹层样式（追加到样式表末尾前）
rep("""<style id="auto-browse-removed">""",
    """<style id="auto-browse-removed">""", 'noop-guard') if False else None

rep("""</style>
</head>""",
    """/* ---------- 全文弹层（跟随主题） ---------- */
#fullModal{display:none;position:fixed;inset:0;z-index:9999;background:rgba(10,14,26,.55);backdrop-filter:blur(2px)}
#fullModal .fm-card{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);
  width:min(920px,92vw);max-height:82vh;display:flex;flex-direction:column;overflow:hidden;
  background:var(--bg1);color:var(--txt);border:1px solid var(--line);border-radius:16px;
  box-shadow:0 24px 70px rgba(0,0,0,.42)}
#fullModal .fm-head{display:flex;align-items:center;gap:10px;padding:14px 18px;
  background:var(--bg2);border-bottom:1px solid var(--line)}
#fullModal .fm-title{font-size:15px;color:var(--txt)}
#fullModal #fullMeta{font-size:12.5px;color:var(--dim)}
#fullModal .fm-ops{margin-left:auto;display:flex;gap:8px}
#fullModal #fullBody{padding:16px 20px;overflow:auto;white-space:pre-wrap;
  line-height:1.75;font-size:13.5px;color:var(--txt);background:var(--bg1)}
#fullModal #fullBody::-webkit-scrollbar{width:10px}
#fullModal #fullBody::-webkit-scrollbar-thumb{background:var(--line);border-radius:5px}
</style>
</head>""", 'modal styles')

io.open(P, 'w', encoding='utf-8', newline='').write(s)
print('done')
