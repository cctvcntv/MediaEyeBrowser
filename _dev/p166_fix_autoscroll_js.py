# -*- coding: utf-8 -*-
"""p166: 用干净可校验的 JS 替换 AutoScrollJs（原实现拼字符串时括号不配对 → ExecuteScript 返回 null，
        页面根本没滚动）"""
import io
import re
import sys

MAIN = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
JSF = r'D:\AIbrower\MediaEyeBrowser\_dev\chk\as_clean.js'

js = io.open(JSF, encoding='utf-8').read().replace('STEPPX', '%d').rstrip('\n')
if ')AS"' in js:
    print('[FAIL] JS 里含定界符'); sys.exit(1)

NEW = '''static std::wstring AutoScrollJs() {
    static const wchar_t* kAsJs = LR"AS(''' + js + ''')AS";
    wchar_t buf[2600];
    _snwprintf_s(buf, _TRUNCATE, kAsJs, g_asStep);
    return buf;
}
'''

s = io.open(MAIN, 'r', encoding='utf-8', newline='').read()
i = s.find('static std::wstring AutoScrollJs() {')
if i < 0:
    print('[FAIL] 找不到 AutoScrollJs'); sys.exit(1)
# 找到该函数结尾（配平花括号）
b = s.find('{', i)
d = 0
j = b
while j < len(s):
    if s[j] == '{':
        d += 1
    elif s[j] == '}':
        d -= 1
        if d == 0:
            break
    j += 1
old = s[i:j + 1]
if 'kAsJs' in old:
    print('[skip] 已是新实现')
else:
    s = s[:i] + NEW + s[j + 1:]
    io.open(MAIN, 'w', encoding='utf-8', newline='').write(s)
    print('[ok] AutoScrollJs 替换为干净实现（含 %d 步长）')
