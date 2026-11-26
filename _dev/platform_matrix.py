# -*- coding: utf-8 -*-
"""平台采集矩阵验证：逐平台开页 → 滚动 → 统计新增记录/链接 → 抽一条 URL 打开检查

用法： python _dev/platform_matrix.py douyin_search xhs bilibili
结果： _dev/platform_matrix.json（累积）
"""
import ctypes
import json
import os
import sqlite3
import sys
import time
import urllib.parse

u = ctypes.windll.user32
u.SetProcessDPIAware()
ROOT = r'D:\AIbrower\MediaEyeBrowser'
CMD = os.path.join(ROOT, '_dev', 'panel_cmd.json')
LOG = os.path.join(ROOT, 'mobile_debug.log')
DB = os.path.join(ROOT, 'mediaeye.db')
OUT = os.path.join(ROOT, '_dev', 'platform_matrix.json')
HWND = u.FindWindowW('MediaEyeBrowserClass', None)


def post(cmd, p, w=1.2):
    json.dump({'cmd': cmd, 'params': p}, open(CMD, 'w', encoding='utf-8'), ensure_ascii=False)
    u.PostMessageW(HWND, 0x8000 + 21, 0, 0)
    time.sleep(w)


def ev(js, w=2.6):
    n0 = len([l for l in open(LOG, encoding='utf-8', errors='replace') if l.startswith('eval:')])
    post('eval_active', {'js': "(function(){try{return %s}catch(e){return 'ERR:'+e.message}})()" % js}, 0.9)
    for _ in range(int(w * 5)):
        time.sleep(0.2)
        ls = [l for l in open(LOG, encoding='utf-8', errors='replace') if l.startswith('eval:')]
        if len(ls) > n0:
            raw = ls[-1].strip()[5:]
            try:
                return json.loads(raw)
            except Exception:
                return raw
    return 'STALE'


def q(sql, args=()):
    c = sqlite3.connect('file:%s?mode=ro' % DB, uri=True)
    c.text_factory = lambda b: b.decode('utf-8', 'replace')
    r = c.execute(sql, args).fetchall()
    c.close()
    return r


def maxid():
    return q('SELECT COALESCE(MAX(id),0) FROM posts')[0][0]


def scroll(n=3, dy=900):
    post('md_play', {'content': json.dumps([{'type': 'move', 'x': 700, 'y': 600, 'time': 0.2}])}, 1.0)
    for _ in range(n):
        post('md_play', {'content': json.dumps([{'type': 'scroll', 'dx': 0, 'dy': dy, 'time': 0.3}])}, 2.4)


def new_rows(cut, plat):
    return q("SELECT id,substr(coalesce(title,''),1,40),coalesce(url,''),platform FROM posts WHERE id>? ORDER BY id", (cut,))


def open_and_check(url, want_kw=''):
    """打开链接，检查页面里是否有内容（不是「不存在/无法浏览」）"""
    post('open_url', {'url': url, 'platform': 'generic'}, 2.0)
    time.sleep(9)
    info = ev("JSON.stringify({t:document.title,u:location.href.slice(0,90),n:document.body.innerText.length,"
              "bad:/不存在|无法浏览|页面找不到|页面不见了|登录后查看|笔记暂时|你访问的/.test(document.body.innerText.slice(0,600))})", 3.0)
    try:
        return json.loads(info) if isinstance(info, str) else info
    except Exception:
        return {'bad': True, 'raw': str(info)[:120]}


def do_search(kw):
    post('open_url', {'url': 'https://www.douyin.com/', 'platform': 'douyin'}, 2.0)
    time.sleep(10)
    ev("""(function(){var el=document.querySelector('input[data-e2e=searchbar-input]');if(!el)return 'no';el.focus();var st=Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype,'value').set;st.call(el,%s);el.dispatchEvent(new Event('input',{bubbles:true}));return el.value;})()"""
       % json.dumps(kw, ensure_ascii=False), 2.0)
    post('md_play', {'content': json.dumps([{'type': 'key', 'key': 'enter', 'time': 0.4}])}, 2.0)
    time.sleep(9)


TASKS = {
    'douyin_feed':   ('https://www.douyin.com/?recommend=1', 'douyin', 4),
    'douyin_search': ('SEARCH:军事', 'douyin', 4),
    'xhs':           ('https://www.xiaohongshu.com/explore', 'xiaohongshu', 3),
    'bilibili':      ('https://www.bilibili.com/', 'bilibili', 3),
    'weibo':         ('https://weibo.com/', 'weibo', 3),
    'zhihu':         ('https://www.zhihu.com/', 'zhihu', 3),
    'toutiao':       ('https://www.toutiao.com/', 'toutiao', 3),
    'kuaishou':      ('https://www.kuaishou.com/', 'kuaishou', 3),
}


def main():
    names = sys.argv[1:] or list(TASKS.keys())
    rows = json.load(open(OUT, encoding='utf-8')) if os.path.exists(OUT) else []
    for name in names:
        if name not in TASKS:
            print('未知任务', name)
            continue
        url, plat, sc = TASKS[name]
        cut = maxid()
        t0 = time.time()
        if url.startswith('SEARCH:'):
            do_search(url.split(':', 1)[1])
        else:
            post('open_url', {'url': url, 'platform': plat}, 2.0)
            time.sleep(12)
        scroll(sc)
        time.sleep(3)
        got = new_rows(cut, plat)
        with_url = [r for r in got if (r[2] or '').startswith('http')]
        rec = {
            'task': name, 'plat': plat, 'new': len(got), 'with_url': len(with_url),
            'sample': [[r[1][:34], (r[2] or '')[:80]] for r in got[:3]],
            'secs': round(time.time() - t0, 1), 'openok': None,
        }
        # 抽一条链接验证能否打开（只对非抖音搜索任务做）
        if with_url and name != 'douyin_feed':
            chk = open_and_check(with_url[0][2])
            rec['openok'] = {'url': with_url[0][2][:90], 'title': str(chk.get('t'))[:40],
                             'bad': bool(chk.get('bad')), 'len': chk.get('n')}
        rows.append(rec)
        json.dump(rows, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('[%s] 平台=%s 新增=%d 带链接=%d 用时=%.0fs 打开验证=%s' % (
            name, plat, len(got), len(with_url), rec['secs'],
            json.dumps(rec['openok'], ensure_ascii=False)[:150] if rec['openok'] else '—'))
        for s in rec['sample']:
            print('     ', s[0], '|', s[1])


if __name__ == '__main__':
    main()
