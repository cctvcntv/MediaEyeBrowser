# -*- coding: utf-8 -*-
"""p75: 面板残留 —— 系统设置里的「浏览行为」卡 / 注释 / 文案"""
import io, sys
P = r'D:\AIbrower\MediaEyeBrowser\panel\panel.html'
s = io.open(P, 'r', encoding='utf-8').read()


def rep(old, new, tag):
    global s
    if s.count(old) != 1:
        print('[FAIL] %s count=%d' % (tag, s.count(old))); sys.exit(1)
    s = s.replace(old, new)
    io.open(P, 'w', encoding='utf-8').write(s)
    print('[ok] %s' % tag)


rep("""      <div class="card"><h3><span class="dot"></span>浏览行为</h3>
        <div class="dim" style="font-size:13px;line-height:1.8;margin-bottom:9px">
          滚动幅度、停读与停留、点击/回看/回顶概率、鼠标移动速度、键盘翻页、采集间隔与入库——
          这些参数已全部迁移到 <b>「浏览方案」</b>，并支持保存多套、按网站绑定专属方案。
        </div>
        <button class="ghost sm" type="button" onclick="switchPage('plans')">前往「浏览方案」</button>
      </div>
""", "", 'settings browse card')

rep("""fillPlatSelect($('#accPlatform')); fillPlatSelect($('#taskPlatform')); fillPlatSelect($('#alPlatform'));
/* ---------- 浏览方案（多方案 + 站点专属） ---------- */
bindPushForm();""",
    """fillPlatSelect($('#accPlatform')); fillPlatSelect($('#taskPlatform')); fillPlatSelect($('#alPlatform'));
bindPushForm();""", 'stray plan comment')

rep("""浏览网页/自动浏览时自动采集；可单条删除、AI研判加入预警，或一键清空""",
    """浏览网页时自动采集；可单条删除、AI研判加入预警，或一键清空""", 'stream card hint')
rep("""暂无实时信息（浏览网页或开启自动浏览后自动采集）""",
    """暂无实时信息（浏览网页或执行采集任务后自动采集）""", 'empty hint')

io.open(P, 'w', encoding='utf-8').write(s)
print('lines now:', s.count('\n'))
