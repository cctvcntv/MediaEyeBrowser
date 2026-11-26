# -*- coding: utf-8 -*-
# p4r: parse p4_core.py assignment pairs (oldN/newN) -> reverse apply to core.h + core.cpp
import ast, re

def lit(n):
    if isinstance(n, ast.Constant) and isinstance(n.value, str):
        return n.value
    if isinstance(n, ast.JoinedStr):
        return ''.join(v.value for v in n.values if isinstance(v, ast.Constant))
    if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add):
        return lit(n.left) + lit(n.right)
    raise ValueError(type(n))

def pairs_of(path):
    src = open(path, encoding='utf-8').read()
    tree = ast.parse(src)
    out = []
    pending = None
    for st in tree.body:
        if isinstance(st, ast.Assign):
            for t in st.targets:
                if isinstance(t, ast.Name) and t.id.startswith('old'):
                    pending = (lit(st.value), None)
                elif isinstance(t, ast.Name) and t.id.startswith('new') and pending:
                    out.append((pending[0], lit(st.value)))
                    pending = None
    return out

# core.h pairs (file 'h') & core.cpp pairs (file 'c')
hp = pairs_of(r'D:\AIbrower\MediaEyeBrowser\_dev\p4_core.py')
print('core pairs parsed:', len(hp))

def apply_rev(path, pairs):
    s = open(path, encoding='utf-8').read()
    done = 0
    for old, new in pairs:
        if new not in s:
            continue  # 属于另一文件
        assert s.count(new) == 1, 'rev anchor fail in %s' % path
        s = s.replace(new, old)
        done += 1
    open(path, 'w', encoding='utf-8', newline='').write(s)
    print('reverted:', path, 'applied', done)

apply_rev(r'D:\AIbrower\MediaEyeBrowser\core.h', hp)
apply_rev(r'D:\AIbrower\MediaEyeBrowser\core.cpp', hp)
print('DONE')
