import io
p = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(p, encoding='utf-8', newline='').read()

def rep(a, b, tag, cnt=1):
    global s
    if s.count(a) != cnt:
        print('[FAIL]', tag, 'count=%d' % s.count(a))
        return False
    s = s.replace(a, b, cnt)
    print('[ok]', tag)
    return True

# ---------------------------------------------------------------
# 数据质量 bug（长稳测试挖出）：标题按「字节」截断 → 汉字被切成半个
#   实测：最近 300 条里有 105 条非法 UTF-8，长度清一色 120 字节，
#         非法序列 100% 落在末尾 1~4 字节内（典型截断特征）
#   来源：① CollapseText(in, cap) 在 o.size() >= cap 时直接 break
#         ② 抖音提取 desc.substr(0, 120)
#   修法：统一走 UTF-8 安全截断（回退到字符起始字节）
# ---------------------------------------------------------------

rep('''static std::string CollapseText(const std::string& in, size_t cap) {''',
'''// UTF-8 安全截断：不切断多字节字符（否则库里会出现非法 UTF-8，前端/分析全乱）
static std::string Utf8TruncBytes(const std::string& s, size_t cap) {
    if (s.size() <= cap) return s;
    size_t n = cap;
    while (n > 0 && ((unsigned char)s[n] & 0xC0) == 0x80) --n;   // 回退到字符首字节
    return s.substr(0, n);
}
static std::string CollapseText(const std::string& in, size_t cap) {''',
    '新增 Utf8TruncBytes 工具')

rep('''        o += c;
        if (o.size() >= cap) break;
    }
    return o;
}''',
'''        o += c;
        if (o.size() >= cap) break;
    }
    return Utf8TruncBytes(o, cap);   // 截断点可能落在汉字中间，回退到字符边界
}''',
    'CollapseText 出口做字符边界保护')

rep('''            : desc.substr(0, 120);''',
'''            : Utf8TruncBytes(desc, 120);   // 按字符边界截断（原来 substr 会切半个汉字）''',
    '抖音 desc→标题 改 UTF-8 安全截断')

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('done')
