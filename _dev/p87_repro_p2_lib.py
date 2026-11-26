# -*- coding: utf-8 -*-
"""用 qa_lib 复现 P2：逐步打印窗口可见性，定位「进程异常」是崩溃还是被隐藏"""
import os
import sys
import time

sys.path.insert(0, os.path.join(r'D:\AIbrower\MediaEyeBrowser', 'tests', 'factory'))
import qa_lib as Q  # noqa: E402

Q.kill_all()
time.sleep(1.5)
app = Q.App().start(wait=30)
print('started hwnd=%s startup=%.2fs' % (app.hwnd, app.startup_s))
c = app.by_id(5090)
print('control 5090 =', c)
for i in range(30):
    app.click(hwnd=c['hwnd'])
    time.sleep(0.18)
    if i % 5 == 4 or not app.alive():
        print('iter %2d alive=%s visible=%s proc=%s' % (
            i + 1, app.alive(), Q.u32.IsWindowVisible(app.hwnd),
            (app.proc.poll() is None) if app.proc else 'n/a'))
    if not app.alive():
        print('STOP at iter', i + 1)
        break
else:
    time.sleep(2)
    print('final alive=%s visible=%s' % (app.alive(), Q.u32.IsWindowVisible(app.hwnd)))
print('gdi=%s user=%s mem=%.1f' % (app.gdi(), app.userobj(), app.mem_mb()))
