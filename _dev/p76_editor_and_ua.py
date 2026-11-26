# -*- coding: utf-8 -*-
"""编辑器数字输入改同行（回看幅度 / 详情深读）+ 缓存键 bump + 重编译 + 取证 UA 应用方式"""
import subprocess

P = r'D:\AIbrower\MediaEyeBrowser\panel\panel.html'
M = r'D:\AIbrower\MediaEyeBrowser\main.cpp'


def rep(path, old, new, tag):
    s = open(path, encoding='utf-8', errors='replace').read()
    n = s.count(old)
    assert n == 1, '%s: 命中 %d 次' % (tag, n)
    open(path, 'w', encoding='utf-8', newline='').write(s.replace(old, new, 1))
    print('ok:', tag)


rep(P, '''        <label>回看幅度 <input type="number" id="peBackMin" data-k="backMin" min="1" max="45">
          <input type="number" id="peBackMax" data-k="backMax" min="1" max="45"> %</label>
        <label>详情页深读 <input type="number" id="peDeepMin" data-k="deepMin" min="3" max="120">
          <input type="number" id="peDeepMax" data-k="deepMax" min="3" max="120"> 秒</label>''',
'''        <label>回看幅度
          <span class="pe-row"><input type="number" id="peBackMin" data-k="backMin" min="1" max="45">
          <em>–</em><input type="number" id="peBackMax" data-k="backMax" min="1" max="45"><em>%</em></span></label>
        <label>详情页深读
          <span class="pe-row"><input type="number" id="peDeepMin" data-k="deepMin" min="3" max="120">
          <em>–</em><input type="number" id="peDeepMax" data-k="deepMax" min="3" max="120"><em>秒</em></span></label>''',
    '编辑器数字输入同行')

rep(P, '''.pe-two{display:flex;flex-direction:column;gap:3px}''',
'''.pe-two{display:flex;flex-direction:column;gap:3px}
.pe-row{display:flex;align-items:center;gap:6px}
.pe-row input[type=number]{width:72px}
.pe-row em{font-style:normal;color:var(--dim);font-size:12px}''', 'CSS pe-row')

rep(M, 'panel/panel.html?v=20260924a', 'panel/panel.html?v=20260924b', '缓存键 → 20260924b')

print('\n--- UA 应用方式 ---')
s = open(M, encoding='utf-8', errors='replace').read()
for kw in ('put_UserAgent', 'setUserAgent', 'UserAgent', 'deviceMetrics', 'Emulation.setDeviceMetricsOverride', 'setDeviceMetricsOverride'):
    idx = [i for i in range(len(s)) if s.startswith(kw, i)]
    if idx:
        print('%s: %d 处，首个上下文 →' % (kw, len(idx)))
        print('   ', s[max(0, idx[0] - 180):idx[0] + 160].replace('\n', ' ')[-300:])
        break

print('\n--- 当前 ini ---')
import io
for line in io.open(r'D:\AIbrower\MediaEyeBrowser\mediaeye.ini', encoding='utf-8', errors='replace'):
    if any(k in line for k in ('ua_profile', 'mobile', 'spoof', 'stream_enabled', 'ai_judge')):
        print('  ', line.strip())

print('\n--- 重编译 ---')
subprocess.run('taskkill -F -IM MediaEyeBrowser.exe', shell=True, capture_output=True)
out = subprocess.run('MSYS2_ARG_CONV_EXCL=* cmd /c build.bat', shell=True, capture_output=True,
                     cwd=r'D:\AIbrower\MediaEyeBrowser')
t = out.stdout.decode('gbk', 'replace') + out.stderr.decode('gbk', 'replace')
import re
errs = [l.strip() for l in t.splitlines() if re.search(r'error [A-Z]+\d+|LNK\d+', l)]
print('错误:', errs[:3] or '无')
print([l.strip() for l in t.splitlines() if 'BUILD OK' in l][:1])
