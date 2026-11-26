# -*- coding: utf-8 -*-
"""抽取 AutoScrollJs 里拼接的 JS 源码 → _dev/chk/as.js（供 node --check / 试跑）"""
import io
import re

s = io.open(r'D:\AIbrower\MediaEyeBrowser\main.cpp', encoding='utf-8').read()
i = s.find('static std::wstring AutoScrollJs() {')
j = s.find('return buf;', i)
seg = s[i:j]
parts = re.findall(r'L"((?:[^"\\]|\\.)*)"', seg)
js = ''
for p in parts:
    js += p.replace('\\"', '"').replace('\\\\', '\\')
js = js.replace('%d', '750')
out = r'D:\AIbrower\MediaEyeBrowser\_dev\chk\as.js'
io.open(out, 'w', encoding='utf-8', newline='\n').write(js)
print('wrote', out, len(js), 'chars')
print(js[:400])
print('...')
print(js[-300:])
