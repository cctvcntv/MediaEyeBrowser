# -*- coding: utf-8 -*-
"""提取注入脚本并做 node --check（C++ 源码里的反斜杠是双写，需还原）"""
import io
import subprocess

s = io.open(r'D:\AIbrower\MediaEyeBrowser\main.cpp', encoding='utf-8').read()
MARK = 'static const wchar_t* kContentWatchJs = LR"JS('
i = s.find(MARK)
j = s.find('})())JS";', i)
if i < 0 or j < 0:
    raise SystemExit('anchors not found')
js = s[i + len(MARK):j + len('})()')]
js = js.replace('\\\\', '\\')          # C++ 转义还原
out = r'D:\AIbrower\MediaEyeBrowser\_dev\chk\content_watch.js'
io.open(out, 'w', encoding='utf-8').write(js)
r = subprocess.run(['node', '--check', out], capture_output=True, text=True)
print('bytes:', len(js), '| node --check:', 'OK' if r.returncode == 0 else 'FAIL')
if r.returncode:
    print(r.stderr[:800])
