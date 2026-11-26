# -*- coding: utf-8 -*-
p = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = open(p, encoding='utf-8').read()
start = s.find('static std::string RbUnesc(const std::string& in) {')
assert start > 0, '找不到 RbUnesc'
end = s.find('\n}\n', start) + 3
BS = chr(92)
new = (
    'static std::string RbUnesc(const std::string& in) {\n'
    '    std::string o; o.reserve(in.size());\n'
    '    for (size_t i = 0; i < in.size(); i++) {\n'
    '        if ((unsigned char)in[i] == 92 && i + 1 < in.size()) {\n'
    '            char c = in[i + 1];\n'
    '            if (c == 34 || c == 92 || c == 47) { o += c; i++; continue; }\n'
    '            if (c == 110 || c == 114 || c == 116) { o += 32; i++; continue; }\n'
    '            if (c == 117 && i + 5 < in.size()) { i += 5; continue; }\n'
    '            i++; continue;\n'
    '        }\n'
    '        o += in[i];\n'
    '    }\n'
    '    return o;\n'
    '}\n'
)
s = s[:start] + new + s[end:]
open(p, 'w', encoding='utf-8', newline='').write(s)
print('ok: RbUnesc 重写（纯字符码，无转义）')
