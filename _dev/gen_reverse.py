# -*- coding: utf-8 -*-
# p5r: 逆操作生成器 — 从 p5_main.py 提取 (old,new) 对，反向应用生成 main.cpp B 还原补丁
import ast

src = open(r'D:\AIbrower\MediaEyeBrowser\_dev\p5_main.py', encoding='utf-8').read()
tree = ast.parse(src)
pairs = []
for node in ast.walk(tree):
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'rep':
        # rep(old, new, tag) — old/new 可能是 str 常量或拼接
        def lit(n):
            if isinstance(n, ast.Constant) and isinstance(n.value, str):
                return n.value
            if isinstance(n, ast.JoinedStr):
                return ''.join(v.value for v in n.values if isinstance(v, ast.Constant))
            if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add):
                return lit(n.left) + lit(n.right)
            raise ValueError('unhandled ast node: %s' % type(n))
        pairs.append((lit(node.args[0]), lit(node.args[1])))
print('rep pairs found:', len(pairs))

rev = []
for old, new in pairs:  # 逆序也无妨（各块独立），直接全部反转
    rev.append((new, old, 'rev'))
body = []
body.append('# -*- coding: utf-8 -*-  # auto-generated reverse of p5_main.py')
body.append("p = r'D:\\AIbrower\\MediaEyeBrowser\\main.cpp'")
body.append('m = open(p, encoding="utf-8").read()')
body.append('def rep(old, new, tag):')
body.append('    global m')
body.append('    assert m.count(old) == 1, "anchor x%s: %s" % (m.count(old), tag)')
body.append('    m = m.replace(old, new)')
body.append('    print("ok:", tag)')
body.append('')
for new, old, tag in rev:
    body.append('rep(%r, %r, %r)' % (new, old, tag))
body.append('')
body.append('open(p, "w", encoding="utf-8", newline="").write(m)')
body.append('print("REVERSED ALL")')
open(r'D:\AIbrower\MediaEyeBrowser\_dev\p5_reverse.py', 'w', encoding='utf-8', newline='').write('\n'.join(body))
print('p5_reverse.py written')
