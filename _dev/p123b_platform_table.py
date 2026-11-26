# -*- coding: utf-8 -*-
"""p123b: 用统一平台表替换 PlatformFromUrl，并删除旧的 PlatGuess / PlatZh（避免重定义）"""
import io
import sys

MAIN = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(MAIN, 'r', encoding='utf-8', newline='').read()

NEW_BLOCK = open(r'D:\AIbrower\MediaEyeBrowser\_dev\platform_block.cpp', encoding='utf-8').read()

# 1) 替换 PlatformFromUrl
start = s.find('static std::string PlatformFromUrl(const std::string& url) {')
if start < 0:
    print('[FAIL] PlatformFromUrl not found'); sys.exit(1)
# 找到该函数结尾：从 start 起做花括号配平
i = s.find('{', start)
depth, j = 0, i
while j < len(s):
    if s[j] == '{':
        depth += 1
    elif s[j] == '}':
        depth -= 1
        if depth == 0:
            break
    j += 1
if depth != 0:
    print('[FAIL] brace balance'); sys.exit(1)
old_fn = s[start:j + 1]
assert 'PlatformFromUrl' in old_fn and len(old_fn) < 4000, len(old_fn)
s = s[:start] + NEW_BLOCK.rstrip('\n') + s[j + 1:]
io.open(MAIN, 'w', encoding='utf-8', newline='').write(s)
print('[ok] PlatformFromUrl replaced by unified block')

# 2) 删除旧的 PlatGuess
old_guess = """static std::string PlatGuess(const std::string& url) {
    struct HK { const char* k; const char* p; };
    static const HK h[] = {
        {"douyin.com","douyin"},{"xiaohongshu.com","xiaohongshu"},{"bilibili.com","bilibili"},
        {"weibo.com","weibo"},{"kuaishou.com","kuaishou"},{"zhihu.com","zhihu"},{"toutiao.com","toutiao"},
        {"baidu.com","baidu"},{"tieba.baidu.com","tieba"},{"163.com","netease"},{"qq.com","qq"},
        {"sina.com","sina"},{"sohu.com","sohu"},{"csdn.net","csdn"}
    };
    for (auto& x : h) if (url.find(x.k) != std::string::npos) return x.p;
    return "";
}
"""
if s.count(old_guess) != 1:
    print('[FAIL] old PlatGuess count=%d' % s.count(old_guess)); sys.exit(1)
s = s.replace(old_guess, "")
io.open(MAIN, 'w', encoding='utf-8', newline='').write(s)
print('[ok] old PlatGuess removed')

# 3) 删除旧的 PlatZh
old_zh_start = s.find('static std::wstring PlatZh(const std::string& p) {')
if old_zh_start < 0:
    print('[FAIL] old PlatZh not found'); sys.exit(1)
i = s.find('{', old_zh_start)
depth, j = 0, i
while j < len(s):
    if s[j] == '{':
        depth += 1
    elif s[j] == '}':
        depth -= 1
        if depth == 0:
            break
    j += 1
old_zh = s[old_zh_start:j + 1]
assert 'PlatZh' in old_zh and len(old_zh) < 3000, len(old_zh)
s = s[:old_zh_start] + s[j + 1:]
io.open(MAIN, 'w', encoding='utf-8', newline='').write(s)
print('[ok] old PlatZh removed (len=%d)' % len(old_zh))
print('PlatZh defs left:', s.count('static std::wstring PlatZh'))
print('PlatGuess defs left:', s.count('static std::string PlatGuess'))
