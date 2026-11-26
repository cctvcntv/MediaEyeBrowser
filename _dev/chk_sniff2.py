import io
import re
import subprocess

s = io.open('main.cpp', encoding='utf-8', newline='').read()
i = s.index('static const wchar_t* kFeedSniffJs =')
end = s.index('})();";', i) + len('})();";')
chunk = s[i:end]
parts = re.findall(r'L"((?:[^"\\]|\\.)*)"', chunk)
js = ''.join(parts)
js = js.replace('\\"', '"').replace('\\\\', '\\')
io.open('_dev/chk/sniff.js', 'w', encoding='utf-8').write(js)
print('片段数:', len(parts), '| JS 长度:', len(js))
r = subprocess.run(['node', '--check', '_dev/chk/sniff.js'], capture_output=True, text=True)
print('node --check:', 'OK' if r.returncode == 0 else 'FAIL')
if r.returncode:
    print(r.stderr[:600])
print('--- head 260 ---')
print(js[:260])
