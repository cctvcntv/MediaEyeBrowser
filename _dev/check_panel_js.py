# -*- coding: utf-8 -*-
"""校验 panel.html 内联 JS 语法 + 关键元素/函数是否就位"""
import os
import re
import subprocess

ROOT = r'D:\AIbrower\MediaEyeBrowser'
h = open(os.path.join(ROOT, 'panel', 'panel.html'), encoding='utf-8', errors='replace').read()
blocks = re.findall(r'<script[^>]*>(.*?)</script>', h, re.S)
print('script 块数:', len(blocks))
ok_all = True
for i, b in enumerate(blocks):
    p = os.path.join(os.environ.get('TMPDIR', '.'), 'chk%d.js' % i)
    open(p, 'w', encoding='utf-8').write(b)
    r = subprocess.run(['node', '--check', p.replace(os.sep, '/')], capture_output=True, text=True)
    ok_all = ok_all and r.returncode == 0
    print('  块%d (%d 行): %s' % (i, b.count('\n'), 'OK' if r.returncode == 0 else r.stderr.strip()[:400]))

need = ['data-p="plans"', 'id="p-plans"', 'id="planList"', 'id="planEditor"', 'id="assignBody"',
        'function renderPlans', 'function renderAssign', 'function openPlanEditor', 'function savePlanForm',
        'function fillPlanSelect', 'function peSync', 'plan_save', 'plan_assign', 'plan_apply',
        "plans:['浏览方案'"]
missing = [n for n in need if n not in h]
print('\n关键片段缺失:', missing or '无')
# 旧设置是否彻底移除
print('旧设置残留 setInterval/setExtract/setStore/btnSaveBehavior:',
      [k for k in ('setInterval', 'setExtract', 'setStore', 'btnSaveBehavior') if k in h] or '无')
raise SystemExit(0 if (ok_all and not missing) else 1)
