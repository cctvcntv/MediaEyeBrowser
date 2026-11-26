# -*- coding: utf-8 -*-
"""验证浏览器伪装：ua_profile=4（安卓）vs 0（还原）打开抖音，截屏对比是否呈现移动版
   不永久改用户配置：测前备份 ini 的 ua_profile，测后恢复原值。"""
import json
import os
import re
import time

import qa_lib as Q

ROOT = Q.ROOT
INI = os.path.join(ROOT, 'mediaeye.ini')
CMD = os.path.join(ROOT, '_dev', 'panel_cmd.json')


def read_ini():
    d = {}
    for line in open(INI, encoding='utf-8', errors='replace'):
        if '=' in line and not line.strip().startswith(';'):
            k, v = line.split('=', 1)
            d[k.strip()] = v.strip()
    return d


def set_ini(key, val):
    lines = open(INI, encoding='utf-8', errors='replace').read().split('\n')
    hit = False
    for i, l in enumerate(lines):
        if l.strip().startswith(key + '='):
            lines[i] = '%s=%s' % (key, val)
            hit = True
    if not hit:
        lines.append('%s=%s' % (key, val))
    open(INI, 'w', encoding='utf-8', newline='').write('\n'.join(lines))


orig_profile = read_ini().get('ua_profile', '0')
print('原始 ua_profile =', orig_profile)
print('exe 时间戳:', time.strftime('%H:%M:%S', time.localtime(os.path.getmtime(os.path.join(ROOT, 'MediaEyeBrowser.exe')))))

# 抓 hook 的 JSON 结构
src = open(os.path.join(ROOT, 'main.cpp'), encoding='utf-8', errors='replace').read()
i = src.find('MEB_TEST_PANEL_CMD')
print('hook 片段:', src[i - 120:i + 420].replace('\n', ' ')[:520])

os.makedirs(os.path.dirname(CMD), exist_ok=True)
json.dump({"cmd": "open_platform", "params": {"platform": "douyin"}}, open(CMD, 'w', encoding='utf-8'))

env = dict(os.environ, MEB_TEST_PANEL_CMD='1')
shots = {}
try:
    for prof, tag in (('4', 'android'), ('0', 'native')):
        set_ini('ua_profile', prof)
        Q.kill_all()
        time.sleep(1)
        app = Q.App().start(wait=22)
        time.sleep(3)
        Q.u32.PostMessageW(app.hwnd, 0x8000 + 21, 0, 0)      # WM_APP_TEST_CMD（待确认值）
        time.sleep(14)
        p = app.shot('spoof_%s' % tag)
        l, t, r, b = app.rect
        from PIL import Image
        img = Image.open(p).convert('RGB')
        img.crop((l, t, r, min(b, t + 1500))).resize(((r - l) // 2, min(b, t + 1500 - t) // 2)).save(
            os.path.join(Q.SHOTS, 'spoof_%s.png' % tag))
        shots[tag] = os.path.join(Q.SHOTS, 'spoof_%s.png' % tag)
        # 标题栏/地址栏取证
        print('%s: 窗口标题=%s' % (tag, app.title()[:80]))
        app.stop()
finally:
    set_ini('ua_profile', orig_profile)
    print('已恢复 ua_profile =', orig_profile)
print('截图:', shots)
