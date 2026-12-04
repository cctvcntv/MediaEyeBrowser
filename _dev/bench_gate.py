# -*- coding: utf-8 -*-
"""bench_gate: 整页翻译吞吐压测（大模型并发+限流是否真的生效）
模拟页面 JS：260 段 → 26 批 × 10 段，4 路并发（网关并行上限 3）
输出：总耗时、成功批数、平均单批耗时、tr_status 指标
"""
import json, os, subprocess, sys, threading, time, urllib.request, urllib.error

ROOT = r"D:\AIbrower\MediaEyeBrowser"
GATE = "http://127.0.0.1:18463"
SENTS = [
    "The defense ministry confirmed that the naval exercise will proceed as planned.",
    "NATO allies agreed to expand military drills in the Baltic Sea region.",
    "Moscow warned that further sanctions would only escalate regional tensions.",
    "Officials declined to comment on the timeline of the deployment.",
    "The carrier strike group is expected to arrive within two weeks.",
]


def post(obj, timeout=180):
    body = json.dumps(obj, ensure_ascii=False).encode()
    req = urllib.request.Request(GATE + "/translate", data=body, headers={"Content-Type": "application/json"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode()), time.time() - t0
    except urllib.error.HTTPError as e:
        return e.code, {}, time.time() - t0
    except Exception as e:
        return -1, {"error": str(e)}, time.time() - t0


def status():
    try:
        with urllib.request.urlopen(GATE + "/engine", timeout=10) as r:
            return json.loads(r.read().decode())
    except Exception:
        return {}


if __name__ == "__main__":
    segs_total = 260
    batches = []
    i = 0
    while i < segs_total:
        n = min(10, segs_total - i)
        batches.append([SENTS[(i + k) % len(SENTS)] + (" #%d" % (i + k)) for k in range(n)])
        i += n
    print("批数 %d，每批 ≤10 段，共 %d 段" % (len(batches), segs_total))

    results, lock = [], threading.Lock()
    idx = [0]
    def worker(wid):
        while True:
            with lock:
                if idx[0] >= len(batches):
                    return
                b = batches[idx[0]]; idx[0] += 1
            st, j, dt = post({"texts": b, "to": "zh"}, 240)
            with lock:
                results.append((st, len(j.get("texts") or []), dt, j.get("engine")))

    t0 = time.time()
    ths = [threading.Thread(target=worker, args=(k,)) for k in range(4)]
    [t.start() for t in ths]
    [t.join() for t in ths]
    wall = time.time() - t0
    ok = sum(1 for st, n, dt, e in results if st == 200 and n > 0)
    lat = sorted(dt for st, n, dt, e in results)
    print("总耗时 %.1fs | 成功 %d/%d 批 | 单批 p50 %.1fs p95 %.1fs" %
          (wall, ok, len(batches), lat[len(lat) // 2] if lat else 0, lat[int(len(lat) * 0.95)] if lat else 0))
    eng = set(e for st, n, dt, e in results)
    print("响应引擎:", eng)
    print("串行基线估算: 26 批 × p50 ≈ %.0fs" % (26 * (lat[len(lat) // 2] if lat else 0)))
    print("PASS" if ok == len(batches) and eng == {"llm"} else "FAIL")
