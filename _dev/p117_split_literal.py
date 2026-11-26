# -*- coding: utf-8 -*-
"""p117: 拆成两个相邻的宽字符串字面量，绕开 MSVC C2026（单字面量 >16380 字符）"""
import io
import subprocess
import sys

MAIN = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(MAIN, 'r', encoding='utf-8', newline='').read()

HEAD = 'static const wchar_t* kContentWatchJs = '
i = s.find(HEAD)
if i < 0:
    print('[FAIL] decl not found'); sys.exit(1)
j = s.find('LR"JS(', i)
k = s.find(')JS";', j)
if j < 0 or k < 0:
    print('[FAIL] raw literal bounds'); sys.exit(1)
body = s[j + len('LR"JS('):k]          # JS 源码（C++ 转义形态）

# 在中间附近的函数边界处切开
mid = len(body) // 2
cut = body.rfind('\n  function ', 0, mid + 1200)
if cut < 0:
    cut = body.rfind('\n', 0, mid)
if cut < 0:
    print('[FAIL] no split point'); sys.exit(1)

part1, part2 = body[:cut + 1], body[cut + 1:]
new_decl = HEAD + 'LR"JS(' + part1 + ')JS"\n    LR"JS(' + part2 + ')JS";'
s = s[:i] + new_decl + s[k + len(')JS";'):]
io.open(MAIN, 'w', encoding='utf-8', newline='').write(s)
print('[ok] split into 2 literals: %d + %d chars' % (len(part1), len(part2)))

# 校验拼接后的 JS 语法
js = (part1 + part2).replace('\\\\', '\\')
p = r'D:\AIbrower\MediaEyeBrowser\_dev\chk\content_watch.js'
io.open(p, 'w', encoding='utf-8').write(js)
r = subprocess.run(['node', '--check', p], capture_output=True, text=True)
print('joined JS node --check:', 'OK' if r.returncode == 0 else 'FAIL')
if r.returncode:
    print(r.stderr[:600])
