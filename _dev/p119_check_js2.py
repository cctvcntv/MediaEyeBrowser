# -*- coding: utf-8 -*-
"""提取注入脚本（支持被拆成多个相邻 LR"JS(...)JS" 字面量）并 node --check"""
import io
import re
import subprocess

MAIN = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(MAIN, encoding='utf-8').read()
i = s.find('static const wchar_t* kContentWatchJs')
j = s.find(')JS";', i)
j += len(')JS";')
decl = s[i:j]

parts = re.findall(r'LR"JS\((.*?)\)JS"', decl, re.S)
if not parts:
    raise SystemExit('no literal parts found')
body = ''.join(parts)
js = body.replace('\\\\', '\\')
p = r'D:\AIbrower\MediaEyeBrowser\_dev\chk\content_watch.js'
io.open(p, 'w', encoding='utf-8').write(js)
r = subprocess.run(['node', '--check', p], capture_output=True, text=True)
print('parts:', len(parts), '| chars:', len(body), '| node --check:', 'OK' if r.returncode == 0 else 'FAIL')
if r.returncode:
    print(r.stderr[:600])
