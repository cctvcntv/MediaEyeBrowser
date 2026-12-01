# -*- coding: utf-8 -*-
"""修正 build_installer.iss：
   1) HasWebView2Under 里路径分隔符丢失
   2) WebView2 引导器改常驻 {app}\\_redist（可离线手动重跑）
   3) [Run] 引导器改为 nowait runhidden（避免联网安装把安装流程卡住数分钟）
"""
import io
import sys

P = r'D:\AIbrower\MediaEyeBrowser\_dist\build_installer.iss'
BS = chr(92)   # 反斜杠

data = io.open(P, 'rb').read().decode('utf-8')
crlf = '\r\n' in data
s = data.replace('\r\n', '\n')
n = 0

# ---- 1) 路径分隔符 ----
bad = "FileExists(Base + '' + FindRec.Name + '" + BS + "msedgewebview2.exe')"
good = "FileExists(Base + '" + BS + "' + FindRec.Name + '" + BS + "msedgewebview2.exe')"
if s.count(bad) == 1:
    s = s.replace(bad, good, 1)
    n += 1
    print('[ok] 1) 修好 msedgewebview2.exe 路径分隔符')
else:
    print('[skip] 1) 未找到目标行（可能已修）')

# ---- 2) 引导器常驻 _redist ----
bad2 = 'Source: "MicrosoftEdgeWebview2Setup.exe"; DestDir: "{tmp}"; Flags: deleteafterinstall'
good2 = ('Source: "MicrosoftEdgeWebview2Setup.exe"; DestDir: "{app}' + BS + '_redist"; '
         'Flags: ignoreversion uninsneveruninstall')
if s.count(bad2) == 1:
    s = s.replace(bad2, good2, 1)
    n += 1
    print('[ok] 2) 引导器改为常驻 {app}' + BS + '_redist')
else:
    print('[skip] 2) 未找到 [Files] 引导器行')

# ---- 3) [Run] 条目整体替换（行级定位） ----
lines = s.split('\n')
start = None
for i, ln in enumerate(lines):
    if 'MicrosoftEdgeWebview2Setup.exe' in ln and ln.strip().startswith('Filename:'):
        start = i
        break
if start is None:
    print('[FAIL] 3) 未找到 [Run] 引导器条目')
    sys.exit(1)
end = start
while end < len(lines) and 'waituntilterminated' not in lines[end]:
    end += 1
if end >= len(lines):
    print('[FAIL] 3) 未找到 Flags: waituntilterminated 结尾')
    sys.exit(1)

new_run = [
    'Filename: "{app}' + BS + '_redist' + BS + 'MicrosoftEdgeWebview2Setup.exe"; '
    'Parameters: "/silent /install"; ' + BS,
    '  StatusMsg: "正在后台安装 WebView2 运行库（约 1 分钟，装好即可正常使用）…"; ' + BS,
    '  Check: not IsWebView2Installed(); Flags: nowait runhidden',
]
lines[start:end + 1] = new_run
s = '\n'.join(lines)
n += 1
print('[ok] 3) [Run] 引导器改 nowait runhidden')

if crlf:
    s = s.replace('\n', '\r\n')
io.open(P, 'w', encoding='utf-8', newline='').write(s)
print('完成，共修改 %d 处' % n)
