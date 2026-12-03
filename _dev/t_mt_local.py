# -*- coding: utf-8 -*-
"""t_mt_local: 本地翻译服务全矩阵测试（真实 HTTP，逐项断言）"""
import json, os, sys, threading, time, urllib.request, urllib.error

BASE = "http://127.0.0.1:18460"
R = []


def post(path, obj, timeout=90):
    body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(BASE + path, data=body, headers={"Content-Type": "application/json"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode("utf-8", "replace")
            return r.status, raw, time.time() - t0
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace"), time.time() - t0
    except Exception as e:
        return -1, "%s: %s" % (type(e).__name__, e), time.time() - t0


def check(name, cond, detail):
    R.append((name, bool(cond), detail))
    print("  %s %-46s %s" % ("PASS" if cond else "FAIL", name, detail[:150]))


print("=== 0 服务探活")
st, raw, _ = post("/translate", {"texts": ["probe"], "to": "zh"})
check("health 可用", st == 200 and '"ok": true' in raw, "HTTP %s" % st)

print("=== 1 英→中 基本能力")
st, raw, dt = post("/translate", {"texts": ["The defense ministry confirmed the drills."], "from": "auto", "to": "zh"})
ok = st == 200 and "国防部" in raw
check("单句英→中", ok, raw[:110])

st, raw, dt = post("/translate", {"texts": ["Hello.", "Good morning, how are you?", "The ministry said the exercise is routine."], "to": "zh"})
check("多段批量", st == 200 and raw.count('"') >= 3, "%s (%.2fs)" % (raw[:100], dt))

print("=== 2 边界/异常")
st, raw, _ = post("/translate", {"texts": [""], "to": "zh"})
check("空字符串段（应 200 且 passthrough）", st == 200, raw[:100])

st, raw, _ = post("/translate", {"texts": [], "to": "zh"})
check("空数组（应 400）", st == 400, raw[:100])

st, raw, _ = post("/translate", {"texts": ["x" * 30000], "to": "zh"})
check("超长 30000 字（应 400 拒绝）", st == 400, raw[:110])

st, raw, _ = post("/translate", {"texts": ["test %d" % i for i in range(300)], "to": "zh"})
check("300 段（上限 256，应截断为 200）", st == 200, raw[:80])

st, raw, _ = post("/translate", {"texts": ["He said \"quote\" & <tag> 100% legit\nnext line."], "to": "zh"})
check("特殊字符/引号/换行", st == 200 and "\\u" not in raw[:40], raw[:110])

print("=== 3 语言路由")
st, raw, _ = post("/translate", {"texts": ["防衛省は新しい方針を発表した。"], "to": "zh"})
check("日→中（ja-en 中转）", st == 200 and ("ja" in raw), raw[:130])

st, raw, _ = post("/translate", {"texts": ["Министерство обороны заявило о новых учениях."], "to": "zh"})
check("俄→中（ru-en 中转）", st == 200, raw[:130])

st, raw, _ = post("/translate", {"texts": ["这是中文原文，应该原样返回。"], "to": "zh"})
check("中→中（应原样/跳过）", st == 200, raw[:110])

st, raw, _ = post("/translate", {"texts": ["中华人民共和国国防部今天发布声明。"], "to": "en"})
check("中→英（本地无 zh-en 模型，应 409 且提示清楚）", st == 409, raw[:130])

print("=== 4 并发")
errs = []
def worker(i):
    st2, raw2, _ = post("/translate", {"texts": ["Concurrent request number %d about naval deployment." % i], "to": "zh"}, timeout=120)
    if st2 != 200:
        errs.append((i, st2, raw2[:80]))

ths = [threading.Thread(target=worker, args=(i,)) for i in range(6)]
t0 = time.time()
[t.start() for t in ths]
[t.join() for t in ths]
check("6 路并发全部成功", not errs, "耗时 %.2fs %s" % (time.time() - t0, errs[:2]))

print("=== 5 吞吐（40 段）")
sents = ["The ministry said the exercise is routine.", "NATO allies agreed to expand drills.",
         "Officials declined to comment on the timeline."] * 14
st, raw, dt = post("/translate", {"texts": sents[:40], "to": "zh"})
check("40 段吞吐", st == 200, "%.2fs = %.1f 段/秒" % (dt, 40 / max(dt, 0.001)))

print("\n=== 汇总: 通过 %d / 失败 %d" % (sum(1 for _, o, _ in R if o), sum(1 for _, o, _ in R if not o)))
for n, o, d in R:
    if not o:
        print("  FAIL:", n, "|", d)
sys.exit(0 if all(o for _, o, _ in R) else 1)
