# -*- coding: utf-8 -*-
# bisect_alerts: 二分定位毒行（每轮：取 mediaeye.db 备份 → 按半区保留 alerts → 跑 12s）
import sqlite3, subprocess, shutil, sys, os

BASE = r'D:\AIbrower\MediaEyeBrowser\mediaeye.db'
BAK = r'D:\AIbrower\MediaEyeBrowser\_dev\db_sanitized.db'

def run(tag, seconds=12):
    p = subprocess.Popen(['powershell', '-NoProfile', '-Command',
        "$p = Start-Process -FilePath 'D:\\AIbrower\\MediaEyeBrowser\\MediaEyeBrowser.exe' -WorkingDirectory 'D:\\AIbrower\\MediaEyeBrowser' -PassThru; Start-Sleep -Seconds %d; if ($p.HasExited) { 'DEAD' } else { 'ALIVE'; Stop-Process -Id $p.Id -Force }" % seconds],
        stdout=subprocess.PIPE, text=True)
    out = p.communicate(timeout=45)[0].strip()
    print(tag, '->', out)
    return out == 'ALIVE'

def set_alerts_keep(ids):
    shutil.copyfile(BAK, BASE)
    c = sqlite3.connect(BASE, timeout=8)
    c.execute('DELETE FROM alerts WHERE id NOT IN (%s)' % ','.join(str(i) for i in ids))
    c.commit(); c.close()

if not os.path.exists(BAK):
    shutil.copyfile(BASE, BAK)

c = sqlite3.connect(BAK, timeout=8)
ids = [r[0] for r in c.execute("SELECT id FROM alerts WHERE title NOT LIKE '【QA】%' ORDER BY id")]
c.close()
print('old alert ids:', len(ids), ids[:5], '...', ids[-3:])

lo, hi = 0, len(ids)
while lo < hi - 1:
    mid = (lo + hi) // 2
    keep = ids[:mid]
    set_alerts_keep(keep + [r[0] for r in sqlite3.connect(BAK, timeout=8).execute("SELECT id FROM alerts WHERE title LIKE '【QA】%'")])
    alive = run('keep first %d' % mid)
    if alive:
        lo = mid
    else:
        hi = mid
    print('  range now', lo, hi)
set_alerts_keep(ids[:hi] + [r[0] for r in sqlite3.connect(BAK, timeout=8).execute("SELECT id FROM alerts WHERE title LIKE '【QA】%'")])
print('suspected first poisoned idx:', lo)
