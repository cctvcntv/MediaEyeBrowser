# -*- coding: utf-8 -*-
"""实地测试：打开抖音 → 滚动 → 看采集链路追踪，定位"没进实时信息"的环节"""
import os
import time

import qa_lib as Q

os.environ['MEB_TRACE_EXTRACT'] = '1'          # 打开链路追踪（子进程继承）
LOG = os.path.join(Q.ROOT, 'mobile_debug.log')
Q.kill_all()
# 清空日志便于只看本轮
open(LOG, 'wb').close()

p0 = Q.db_count('posts')
a0 = Q.db_count('alerts')
h0 = Q.db_count('history')
print('基线 posts=%d alerts=%d history=%d | stream_enabled=%s | ai_filter=%s | ai_judge=%s'
      % (p0, a0, h0, Q.ini_read().get('stream_enabled'), Q.ini_read().get('ai_filter'), Q.ini_read().get('ai_judge')))

app = Q.App().start(wait=25)
stream_en = app.by_id(5092)
print('右栏「启用」勾选框:', '不存在' if not stream_en else
      ('可见' if stream_en['visible'] else '隐藏') + ' rect=%s' % (stream_en['rect'],))

# 打开抖音（收藏栏）
it = next((c for c in app.children(visible_only=True) if 5000 <= c['id'] < 5090 and '抖音' in (c['text'] or '')), None)
print('点击收藏项:', it['text'] if it else '未找到')
app.click(hwnd=it['hwnd'])
time.sleep(22)                                  # 等页面加载 + 3~4 个 6s 周期提取
print('--- 首次提取后 posts=%d' % Q.db_count('posts'))

# 真实滚动（滚轮）5 次，模拟"刷抖音"
l, t, r, b = app.rect
cx, cy = (l + r) // 2, (t + b) // 2
app.activate()
Q.u32.SetCursorPos(cx, cy)
time.sleep(0.5)
for i in range(5):
    Q.u32.mouse_event(0x0800, 0, 0, -360, 0)     # MOUSEEVENTF_WHEEL，向下滚 3 格
    time.sleep(1.5)
time.sleep(14)
print('--- 滚动后 posts=%d alerts=%d' % (Q.db_count('posts'), Q.db_count('alerts')))

lv = app.by_id(6101)
rows = Q.u32.SendMessageW(lv['hwnd'], 0x1004, 0, 0) if lv else -1
print('实时信息列表行数 =', rows)

data = open(LOG, 'rb').read().decode('utf-8', 'replace') if os.path.exists(LOG) else ''
xt = [x for x in data.splitlines() if x.startswith('xtrace|')]
print('\n=== 追踪行共 %d 条（去重统计） ===' % len(xt))
seen = {}
for line in xt:
    key = line.split('hr=')[0].split('head=')[0][:80]
    seen[key] = seen.get(key, 0) + 1
for k, v in list(seen.items())[:18]:
    print('  x%d  %s' % (v, k))
print('\n=== 最后 6 条原始追踪 ===')
for line in xt[-6:]:
    print(' ', line[:300])
app.stop()
