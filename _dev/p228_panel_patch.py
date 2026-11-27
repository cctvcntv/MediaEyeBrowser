import io, re
p = r'D:\AIbrower\MediaEyeBrowser\panel\panel.html'
s = io.open(p, encoding='utf-8', newline='').read()

def rep(a, b, tag, cnt=1):
    global s
    if s.count(a) != cnt:
        print('[FAIL]', tag, s.count(a))
        return False
    s = s.replace(a, b, cnt)
    print('[ok]', tag)
    return True

# ① 覆盖率：负数钳到 0、分母为 0 显示 —、色阶改用令牌（黄档也走令牌）
old = """    const rate = a.seen ? ((a.seen - a.rejected) * 100 / a.seen) : 0;   // 覆盖率：重复不算失败
    const gap = Math.max(0, a.seen - a.stored - a.dupe - a.rejected);
    const color = rate >= 95 ? 'var(--ok)' : rate >= 80 ? '#eab308' : 'var(--err)';
    return '<tr><td>' + esc(ING_PLAT[p] || p) + '</td><td class="dim" style="font-size:12px">' + esc(a.src.join(' / ')) + '</td>'
      + '<td>' + a.seen + '</td><td>' + a.stored + '</td><td>' + (a.rejected || '') + '</td>'
      + '<td style="color:' + color + ';font-weight:600">' + rate.toFixed(1) + '%'"""
new = """    // 覆盖率 =（收到 − 拒收）÷ 收到；拒收可能因重复计数大于收到，必须钳到 0 并显示 — 而不是负数
    const hasDenom = a.seen > 0;
    const raw = hasDenom ? ((a.seen - a.rejected) * 100 / a.seen) : 0;
    const rate = Math.max(0, Math.min(100, raw));
    const gap = Math.max(0, a.seen - a.stored - a.dupe - a.rejected);
    const color = !hasDenom ? 'var(--dim)' : rate >= 95 ? 'var(--ok)' : rate >= 80 ? 'var(--warn)' : 'var(--err)';
    const rateText = hasDenom ? rate.toFixed(1) + '%' : '—';
    return '<tr><td>' + esc(ING_PLAT[p] || p) + '</td><td class="dim" style="font-size:12px">' + esc(a.src.join(' / ')) + '</td>'
      + '<td>' + a.seen + '</td><td>' + a.stored + '</td><td>' + (a.rejected || '') + '</td>'
      + '<td style="color:' + color + ';font-weight:600">' + rateText"""
rep(old, new, '覆盖率：钳 0-100 + 无分母显示 — + 色阶走令牌')

# ② 表格：数值列右对齐 + 等宽数字（扫视更整齐）
if '.num{' not in s:
    rep('.card h3{',
        """.num{font-variant-numeric:tabular-nums;text-align:right}
.card h3{""",
        '新增 .num 样式（等宽数字 + 右对齐）')
    # 给收到的/入库/拒收/覆盖率单元格加 class
    rep("""      + '<td>' + a.seen + '</td><td>' + a.stored + '</td><td>' + (a.rejected || '') + '</td>'""",
        """      + '<td class="num">' + a.seen + '</td><td class="num">' + a.stored + '</td><td class="num">' + (a.rejected || '') + '</td>'""",
        '数值列右对齐')
    rep("""      + '<td style="color:' + color + ';font-weight:600">' + rateText""",
        """      + '<td class="num" style="color:' + color + ';font-weight:600">' + rateText""",
        '覆盖率列右对齐')

io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('done')
