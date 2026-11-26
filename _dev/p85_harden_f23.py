# -*- coding: utf-8 -*-
"""p85: F23 去脆弱化
1) AI 研判开关（ai_judge）若被前序用例留成 1，post_to_alert 会走「先研判后入库」→ 2.5s 内查不到预警。
   → 用例开始时把 ai_judge 钉为 0、结束时还原。
2) 预警查证改为 url 优先 / 标题前缀兜底（长标题会被 CollapseText 截断，精确匹配会误判）。
"""
import io
import sys

P = r'D:\AIbrower\MediaEyeBrowser\tests\factory\t2_func.py'
s = io.open(P, 'r', encoding='utf-8', newline='').read()

old_head = """    import json
    import sqlite3
    os.environ['MEB_TEST_PANEL_CMD'] = '1'
    cmd_file = os.path.join(Q.ROOT, '_dev', 'panel_cmd.json')
    # 钩子只在进程启动时读取环境变量：先杀掉可能由前序用例起（未开钩子）的实例，再新起
    Q.kill_all()
    time.sleep(1.5)
    app = ensure_app(ctx)"""

new_head = """    import json
    import sqlite3
    os.environ['MEB_TEST_PANEL_CMD'] = '1'
    cmd_file = os.path.join(Q.ROOT, '_dev', 'panel_cmd.json')
    # 确定性：AI 研判开关若被前序用例留成 1，post_to_alert 会走「先研判后入库」，
    # 预警要等 LLM 回包（或无 key 时根本不落库）→ 本用例先把 ai_judge 钉为 0，结束还原。
    ini_p = os.path.join(Q.ROOT, 'mediaeye.ini')
    ini_txt = open(ini_p, encoding='utf-8', errors='replace').read() if os.path.exists(ini_p) else ''
    ini_bak = ini_txt

    def _set_ai_judge0(txt):
        lines = txt.splitlines()
        hit = False
        for i, ln in enumerate(lines):
            if ln.startswith('ai_judge='):
                lines[i] = 'ai_judge=0'
                hit = True
        if not hit:
            lines.append('ai_judge=0')
        return '\\n'.join(lines) + ('\\n' if txt.endswith('\\n') or not txt else '')

    if ini_txt:
        with open(ini_p, 'w', encoding='utf-8', newline='') as f:
            f.write(_set_ai_judge0(ini_txt))
    # 钩子只在进程启动时读取环境变量：先杀掉可能由前序用例起（未开钩子）的实例，再新起
    Q.kill_all()
    time.sleep(1.5)
    app = ensure_app(ctx)"""

if s.count(old_head) != 1:
    print('[FAIL] head count=%d' % s.count(old_head)); sys.exit(1)
s = s.replace(old_head, new_head)

old_a = """        # ② 加入预警
        row2 = Q.db('SELECT id,title FROM posts ORDER BY id DESC LIMIT 1')[0]
        a0 = Q.db_count('alerts')
        json.dump({'cmd': 'post_to_alert', 'params': {'id': row2[0]}}, open(cmd_file, 'w', encoding='utf-8'))
        Q.u32.PostMessageW(app.hwnd, 0x8000 + 21, 0, 0)
        time.sleep(2.5)
        found = Q.db('SELECT id FROM alerts WHERE title=? LIMIT 1', (row2[1],))
        assert found and Q.db_count('alerts') >= a0, 'post_to_alert 未加入预警'
        c = sqlite3.connect(Q.DB, timeout=8)
        c.execute('DELETE FROM alerts WHERE title=?', (row2[1],)); c.commit(); c.close()"""

new_a = """        # ② 加入预警（url 优先、标题前缀兜底：长标题会被 CollapseText 截断）
        row2 = Q.db('SELECT id,title,url FROM posts ORDER BY id DESC LIMIT 1')[0]
        pid2, ptitle2, purl2 = row2
        a0 = Q.db_count('alerts')
        json.dump({'cmd': 'post_to_alert', 'params': {'id': pid2}}, open(cmd_file, 'w', encoding='utf-8'))
        Q.u32.PostMessageW(app.hwnd, 0x8000 + 21, 0, 0)
        time.sleep(3.0)
        found = []
        pref = (ptitle2 or '')[:24]
        if pref:
            found = Q.db('SELECT id FROM alerts WHERE title LIKE ? LIMIT 1', (pref + '%',))
        if not found and purl2:
            found = Q.db('SELECT id FROM alerts WHERE url=? LIMIT 1', (purl2,))
        assert found, 'post_to_alert 未加入预警（title=%.20s url=%.40s alerts %d→%d）' % (
            ptitle2 or '', purl2 or '', a0, Q.db_count('alerts'))
        c = sqlite3.connect(Q.DB, timeout=8)
        c.execute('DELETE FROM alerts WHERE id=?', (found[0][0],)); c.commit(); c.close()"""

if s.count(old_a) != 1:
    print('[FAIL] body anchor count=%d' % s.count(old_a)); sys.exit(1)
s = s.replace(old_a, new_a)

old_tail = """    assert restored == n0, 'posts 还原异常 %d → %d' % (n0, restored)
    return {'posts': n0, 'deleted_ok': True, 'to_alert_ok': True, 'clear_ok': True, 'restored': restored}"""

new_tail = """    if ini_bak:
        with open(ini_p, 'w', encoding='utf-8', newline='') as f:
            f.write(ini_bak)          # 还原 ai_judge 等 ini 内容
    assert restored == n0, 'posts 还原异常 %d → %d' % (n0, restored)
    return {'posts': n0, 'deleted_ok': True, 'to_alert_ok': True, 'clear_ok': True, 'restored': restored}"""

if s.count(old_tail) != 1:
    print('[FAIL] tail anchor count=%d' % s.count(old_tail)); sys.exit(1)
s = s.replace(old_tail, new_tail)

io.open(P, 'w', encoding='utf-8', newline='').write(s)
print('[ok] F23 hardened (ai_judge pin + tolerant alert lookup + ini restore)')
