# -*- coding: utf-8 -*-
"""出厂测试入口：python run.py [维度字母 SEFCP]  例：python run.py S  /  python run.py FE"""
import importlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import runner  # noqa: E402

MODS = ['t1_static', 't2_func', 't3_robust', 't4_integrity', 't5_perf']
for m in MODS:
    try:
        importlib.import_module(m)
    except Exception as e:
        print('!! 载入 %s 失败: %s' % (m, e))

dims = set(sys.argv[1].upper()) if len(sys.argv) > 1 else None
only_ids = set(sys.argv[2].split(',')) if len(sys.argv) > 2 else None
ctx = {}
if only_ids:
    runner.CASES[:] = [c for c in runner.CASES if c[1] in only_ids]
res = runner.run(only_dims=dims, ctx=ctx)
runner.report(res)
