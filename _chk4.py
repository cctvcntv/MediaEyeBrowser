import io
raw = io.open(r'D:\AIbrower\MediaEyeBrowser\main.cpp', 'rb').read()
lines = raw.split(b'\n')
for ln in lines:
    if b'const isTime' in ln:
        i0 = ln.find(b'/昨天')
        i1 = ln.find(b'月日/')
        seg = ln[i0:i1 + 4]
        # hex 显示 5C 位置
        hexs = seg.hex()
        print('len:', len(seg), 'hex:', hexs)
        print('反斜杠索引(hex 5C):', [x for x in range(0, len(hexs), 2) if hexs[x:x+2] == '5c'])
        break
