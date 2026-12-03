# -*- coding: utf-8 -*-
"""上架 GitHub 前的清理：去掉凭据/运行数据/调试垃圾，加入出厂默认库。
   - 只动 git 索引（本地文件保留），不删除工作区文件
   - 凭据类文件改为「不入库」，另提供 _dist/mediaeye.default.ini 模板
"""
import io, os, shutil, sqlite3, subprocess, sys

REPO = r'D:\AIbrower\MediaEyeBrowser'
os.chdir(REPO)

def run(*args, check=True):
    r = subprocess.run(args, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if check and r.returncode != 0:
        print('  ! %s -> rc=%d %s' % (' '.join(args), r.returncode, (r.stderr or '').strip()[:200]))
    return r

def tracked():
    out = run('git', 'ls-files').stdout
    return [l for l in out.splitlines() if l.strip()]

# ---------- 1) 取消跟踪：凭据文件 / 崩溃转储 / 调试日志 / 旧二进制 ----------
untrack = []
for f in tracked():
    low = f.lower()
    if low == 'mediaeye.ini':
        untrack.append(f)                       # 含 llm_key / sync_token 真实值
    elif low == '_dev/ini_backup.ini':
        untrack.append(f)                       # 同上（历史备份）
    elif low.endswith('.dmp') or low.startswith('crash/'):
        untrack.append(f)
    elif low.startswith('mobile_debug.log') or low.endswith('.log') or '.log.' in low:
        untrack.append(f)
    elif low.endswith('.bak') and ('exe_new' in low or low.startswith('_dev/exe')):
        untrack.append(f)
if untrack:
    for i in range(0, len(untrack), 20):
        run('git', 'rm', '--cached', '--quiet', *untrack[i:i+20], check=False)
    print('[ok] 取消跟踪 %d 个文件：' % len(untrack))
    for f in untrack[:12]:
        print('     -', f)
    if len(untrack) > 12:
        print('     …')
else:
    print('[i] 无需取消跟踪')

# ---------- 2) .gitignore 补齐 ----------
gi = io.open('.gitignore', encoding='utf-8').read() if os.path.exists('.gitignore') else ''
adds = [
    '# ---- 运行期数据与凭据（不入库；仓库内用 _dist/mediaeye.default.* 模板）----',
    'mediaeye.ini',
    'mediaeye.db',
    'mediaeye.db-*',
    'logs/',
    'crash/',
    '*.dmp',
    '*.log',
    '*.log.*',
    '_dev/ini_backup.ini',
    '_dev/exe_*.bak',
    'backup/',
]
lines = set(l.strip() for l in gi.splitlines())
new = [a for a in adds if a.split('#')[0].strip() and a.strip() not in lines]
if new:
    if gi and not gi.endswith('\n'):
        gi += '\n'
    gi += '\n'.join(new) + '\n'
    io.open('.gitignore', 'w', encoding='utf-8', newline='').write(gi)
    print('[ok] .gitignore 新增 %d 条' % len(new))
else:
    print('[i] .gitignore 已覆盖')

# ---------- 3) 出厂默认库（10 收藏 / 248 关键词 / 账户中心 0 行）----------
src = os.path.expandvars(r'%LOCALAPPDATA%\Programs\MediaEyeBrowser\mediaeye.db')
dst = os.path.join(REPO, '_dist', 'mediaeye.default.db')
if os.path.exists(src):
    if os.path.exists(dst):
        os.remove(dst)
    shutil.copy2(src, dst)
    c = sqlite3.connect(dst, timeout=5)
    stats = {}
    for t in ('bookmarks', 'keywords', 'accounts', 'posts', 'alerts', 'tasks', 'ingest_stats'):
        try:
            stats[t] = c.execute('select count(*) from %s' % t).fetchone()[0]
        except Exception:
            stats[t] = '-'
    # 账户中心必须为空
    try:
        c.execute('delete from accounts'); c.commit()
        stats['accounts'] = c.execute('select count(*) from accounts').fetchone()[0]
    except Exception:
        pass
    try:
        c.execute('delete from posts'); c.execute('delete from alerts'); c.commit()
        stats['posts'] = c.execute('select count(*) from posts').fetchone()[0]
        stats['alerts'] = c.execute('select count(*) from alerts').fetchone()[0]
    except Exception:
        pass
    c.execute('vacuum'); c.close()
    print('[ok] 出厂默认库 -> _dist/mediaeye.default.db  %.2f MB  %s' % (
        os.path.getsize(dst) / 1048576, stats))
else:
    print('[!] 找不到安装目录里的出厂库：', src)

# ---------- 4) 复查：索引里还有没有凭据 ----------
out = run('git', 'ls-files').stdout
bad = []
for f in [l for l in out.splitlines() if l.strip()]:
    if not os.path.exists(f):
        continue
    try:
        txt = io.open(f, encoding='utf-8', errors='ignore').read()
    except Exception:
        continue
    lowtxt = txt.lower()
    if 'sync_token=' in lowtxt and 'inisetline' not in lowtxt and '//' not in lowtxt[:lowtxt.find('sync_token=')]:
        bad.append((f, 'sync_token 有值'))
    if 'llm_key=' in lowtxt and 'inisetline' not in lowtxt:
        # 允许 C++ 里 IniSetLine("llm_key", x) 这类代码
        for ln in txt.splitlines():
            s = ln.strip()
            if 'llm_key=' in s and not s.startswith('//') and 'IniSetLine' not in s and 'IniGetLine' not in s:
                bad.append((f, 'llm_key 有值'))
                break
print('[check] 索引内疑似凭据文件：', bad if bad else '无')
