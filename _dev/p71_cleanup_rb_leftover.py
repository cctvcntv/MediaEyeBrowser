# -*- coding: utf-8 -*-
"""p71: 清掉 p70 之后残留的 RbShowBox / g_rbSteps / g_rbDirty"""
import io, sys
P = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(P, 'r', encoding='utf-8').read()


def cut(start, end, tag):
    global s
    i = s.find(start)
    if i < 0 or s.count(start) != 1:
        print('[FAIL] %s count=%d' % (tag, s.count(start))); sys.exit(1)
    j = s.find(end, i + len(start))
    if j < 0:
        print('[FAIL] %s end missing' % tag); sys.exit(1)
    n = s[i:j].count('\n')
    s = s[:i] + s[j:]
    io.open(P, 'w', encoding='utf-8').write(s)
    print('[ok] %s: -%d lines' % (tag, n))


def rep(old, new, tag):
    global s
    if s.count(old) != 1:
        print('[FAIL] %s count=%d' % (tag, s.count(old))); sys.exit(1)
    s = s.replace(old, new)
    io.open(P, 'w', encoding='utf-8').write(s)
    print('[ok] %s' % tag)


cut("static void RbShowBox() {", "static void RbOnContent(const std::string& raw, bool snap) {", 'RbShowBox')
rep("static std::string g_rbSteps;        // 录制中的步骤\nstatic bool g_rbDirty = false;       // 有未保存录制\n", "", 'g_rb globals')
print('lines now:', s.count('\n'))
