# -*- coding: utf-8 -*-
"""p77: 消除 C4129 —— 提示文案不再含 Windows 路径反斜杠（改用“目录”表述）"""
import sys
P = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
b = open(P, 'rb').read()
old = 'L"智能操作助手启动失败：请检查 tools\\MouseDash"'.encode('utf-8')
new = 'L"智能操作助手启动失败：请检查 tools/MouseDash 目录"'.encode('utf-8')
if b.count(old) != 1:
    print('[FAIL] anchor count=%d' % b.count(old)); sys.exit(1)
b = b.replace(old, new)
open(P, 'wb').write(b)
print('[ok] C4129 line rewritten')
