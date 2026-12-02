# -*- coding: utf-8 -*-
"""p238: 收藏栏条目绘制双缓冲 —— 消除 hover 时「标签闪」。
原理：原实现直接在窗口 DC 上分步绘制（铺底 → 圆角 hover 底 → 图标 → 文字），
      250% DPI 下这几步总耗时较长，合成器会采到「底色已刷、图标文字未画」的中间帧 → 视觉上一闪。
      改为先在内存 DC 画完整块，再一次 BitBlt 到目标 DC，任何时刻看到的都是完整帧。"""
import io, sys
P = r'D:\AIbrower\MediaEyeBrowser\main.cpp'
s = io.open(P, encoding='utf-8', newline='').read()
n = 0

# 1) 双缓冲助手（放在 ChromeDrawItem 之前）
anchor = 'static bool ChromeDrawItem(int id, DRAWITEMSTRUCT* ds) {'
helper = '''// 自绘块的双缓冲：全部画进内存 DC，最后一次性 BitBlt（避免逐元素绘制被采到中间态 → 闪）
struct ChromeBuf {
    HDC target = nullptr, mem = nullptr;
    HBITMAP bmp = nullptr;
    HGDIOBJ oldBmp = nullptr;
    RECT r = {};
    void begin(HDC t, const RECT& rc) {
        target = t; r = rc;
        mem = CreateCompatibleDC(t);
        bmp = CreateCompatibleBitmap(t, rc.right - rc.left, rc.bottom - rc.top);
        oldBmp = SelectObject(mem, bmp);
        // 视口原点平移：让内部代码继续用「控件坐标」绘制
        SetViewportOrgEx(mem, -rc.left, -rc.top, nullptr);
    }
    void end() {
        if (!mem) return;
        SetViewportOrgEx(mem, 0, 0, nullptr);
        BitBlt(target, r.left, r.top, r.right - r.left, r.bottom - r.top, mem, 0, 0, SRCCOPY);
        SelectObject(mem, oldBmp);
        DeleteObject(bmp);
        DeleteDC(mem);
        mem = nullptr;
    }
};

'''
if s.count(anchor) == 1:
    s = s.replace(anchor, helper + anchor, 1); n += 1; print('[ok] 加入 ChromeBuf 双缓冲助手')
else:
    print('[FAIL] ChromeDrawItem 锚点 count=%d' % s.count(anchor))

# 2) 收藏项分支：整段双缓冲
old = '''    if (id >= ID_BM_BASE && id < ID_BM_MANAGE) {
        // 收藏项（Chrome 书签样式）：favicon/文件夹矢量图标 + 名称（紧凑 12px）
        int idx = id - ID_BM_BASE;'''
new = '''    if (id >= ID_BM_BASE && id < ID_BM_MANAGE) {
        // 收藏项（Chrome 书签样式）：favicon/文件夹矢量图标 + 名称（紧凑 12px）
        // 整块双缓冲：hover 渐变逐帧重绘时不会闪（内存 DC 画完再一次性 BitBlt）
        ChromeBuf cbuf;
        cbuf.begin(dc, r);
        HDC dcReal = dc;
        dc = cbuf.mem;
        struct BufFlush {   // 作用域退出时天然刷屏（含提前 return 的分支）
            ChromeBuf* b; HDC t; RECT r;
            ~BufFlush() { if (b->mem) { b->target = t; b->r = r; b->end(); } }
        } flush{ &cbuf, dcReal, r };
        int idx = id - ID_BM_BASE;'''
if s.count(old) == 1:
    s = s.replace(old, new, 1); n += 1; print('[ok] 收藏项分支接入双缓冲')
else:
    print('[FAIL] 收藏项分支锚点 count=%d' % s.count(old))

io.open(P, 'w', encoding='utf-8', newline='').write(s)
print('共 %d 处' % n)
sys.exit(0 if n == 2 else 1)
