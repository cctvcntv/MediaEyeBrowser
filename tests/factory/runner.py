# -*- coding: utf-8 -*-
"""出厂测试 runner：注册用例 → 执行 → 出报告（reports/）+ 失败上下文（failures/）。

状态：PASS 通过 / FAIL 未通过 / WARN 需人工确认 / SKIP 无法自动化（附原因）
"""
import json
import os
import time
import traceback

import qa_lib as Q

CASES = []          # (dim, cid, name, fn)
WARN = 'WARN'
SKIP = 'SKIP'
DIMS = {'F': '功能', 'E': '异常/边界', 'C': '完整性', 'P': '性能/幂等', 'S': '静态/代码'}


class Warn(Exception):
    """需要人工确认（不算失败）"""


class Skip(Exception):
    """无法自动化"""


def case(dim, cid, name):
    def deco(fn):
        CASES.append((dim, cid, name, fn))
        return fn
    return deco


def run(only_dims=None, ctx=None):
    ctx = ctx if ctx is not None else {}
    results = []
    for dim, cid, name, fn in CASES:
        if only_dims and dim not in only_dims:
            continue
        t0 = time.time()
        status, ev = 'PASS', {}
        try:
            ev = fn(ctx) or {}
            if isinstance(ev, dict) and ev.pop('_warn', None):
                status = WARN
        except Warn as e:
            status, ev = WARN, {'reason': str(e)}
        except Skip as e:
            status, ev = SKIP, {'reason': str(e)}
        except Exception as e:
            status, ev = 'FAIL', {'error': '%s: %s' % (type(e).__name__, e),
                                  'trace': traceback.format_exc()[-2000:]}
            app = ctx.get('app')
            if app and getattr(app, 'hwnd', None):
                try:
                    ev['screenshot'] = app.shot('fail_%s' % cid)
                    ev['dump'] = app.dump()
                except Exception as e2:
                    ev['capture_error'] = str(e2)
            with open(os.path.join(Q.FAILS, '%s_%s.json' % (cid, int(time.time()))), 'w', encoding='utf-8') as f:
                json.dump({'case': cid, 'name': name, 'dim': dim, **ev}, f, ensure_ascii=False, indent=1)
        dt = time.time() - t0
        results.append({'dim': dim, 'id': cid, 'name': name, 'status': status,
                        'seconds': round(dt, 2), 'evidence': ev})
        flag = {'PASS': 'ok ', 'FAIL': 'FAIL', 'WARN': 'warn', 'SKIP': 'skip'}[status]
        print('[%s] %-4s %s  (%.1fs) %s' % (flag, cid, name, dt,
                                            (ev.get('error') or ev.get('reason') or '')[:110]))
    return results


def report(results, title='MediaEyeBrowser 出厂测试报告'):
    n = len(results)
    cnt = {k: sum(1 for r in results if r['status'] == k) for k in ('PASS', 'FAIL', 'WARN', 'SKIP')}
    ts = time.strftime('%Y-%m-%d %H:%M:%S')
    stamp = time.strftime('%Y%m%d_%H%M')
    path_json = os.path.join(Q.OUT, 'reports', 'factory_%s.json' % stamp)
    os.makedirs(os.path.dirname(path_json), exist_ok=True)
    with open(path_json, 'w', encoding='utf-8') as f:
        json.dump({'title': title, 'time': ts, 'summary': cnt, 'results': results}, f,
                  ensure_ascii=False, indent=1)
    md = ['# %s' % title, '', '- 时间：%s' % ts, '- 用例：%d    通过 %d / 失败 %d / 人工确认 %d / 无法自动化 %d'
          % (n, cnt['PASS'], cnt['FAIL'], cnt['WARN'], cnt['SKIP']), '']
    for dim, dname in DIMS.items():
        rs = [r for r in results if r['dim'] == dim]
        if not rs:
            continue
        md += ['## %s（%s）' % (dname, dim), '', '| 用例 | 状态 | 耗时 | 关键证据 |', '|---|---|---|---|']
        for r in rs:
            ev = r['evidence']
            keep = {k: v for k, v in ev.items() if k not in ('trace', 'screenshot', 'dump', 'controls')}
            txt = json.dumps(keep, ensure_ascii=False)[:300].replace('|', '/')
            md.append('| %s %s | %s | %.1fs | %s |' % (r['id'], r['name'], r['status'], r['seconds'], txt))
        md.append('')
    fails = [r for r in results if r['status'] == 'FAIL']
    md += ['## 失败明细', '']
    if not fails:
        md.append('无失败用例。')
    for r in fails:
        md += ['### %s %s' % (r['id'], r['name']), '', '```', r['evidence'].get('trace', r['evidence'].get('error', '')), '```', '']
    path_md = os.path.join(Q.OUT, 'reports', 'factory_%s.md' % stamp)
    with open(path_md, 'w', encoding='utf-8') as f:
        f.write('\n'.join(md))
    print('\n=== 汇总: 通过 %d / 失败 %d / 人工确认 %d / 无法自动化 %d ===' % (cnt['PASS'], cnt['FAIL'], cnt['WARN'], cnt['SKIP']))
    print('报告:', path_md)
    return cnt, path_md, path_json
