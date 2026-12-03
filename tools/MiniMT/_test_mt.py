# -*- coding: utf-8 -*-
"""opus-mt(en-zh) CTranslate2 本地翻译冒烟测试：质量 + 速度"""
import os, time, sys
import ctranslate2
import sentencepiece as spm

HERE = os.path.dirname(os.path.abspath(__file__))
MD = os.path.join(HERE, "models", "en-zh-fp32")

threads = max(1, (os.cpu_count() or 4) // 2)
t0 = time.time()
model = ctranslate2.Translator(MD, device="cpu", compute_type="int8",
                               inter_threads=1, intra_threads=threads)
src_sp = spm.SentencePieceProcessor(model_file=os.path.join(MD, "source.spm"))
tgt_sp = spm.SentencePieceProcessor(model_file=os.path.join(MD, "target.spm"))
print("模型加载 %.2fs | CPU 线程 %d" % (time.time() - t0, threads))

sents = [
    "The Pentagon said on Tuesday that it would deploy additional naval assets to the region.",
    "China's defense ministry rejected the report as groundless and urged calm.",
    "Moscow warned that further sanctions would only escalate tensions between the two countries.",
    "A magnitude 6.2 earthquake struck off the coast of Japan early Wednesday, no tsunami warning issued.",
    "The president signed the new security bill into law, citing rising regional threats.",
]

def translate(texts):
    b = [src_sp.encode(s, out_type=str) for s in texts]
    t0 = time.time()
    out = model.translate_batch(b, beam_size=4, max_batch_size=32, max_decoding_length=256)
    dt = time.time() - t0
    res = ["".join(tgt_sp.decode(h.hypotheses[0])) for h in out]
    return res, dt

# 冷启一次
translate([sents[0]])
print("\n=== 质量抽检")
res, dt = translate(sents)
for s, r in zip(sents, res):
    print("  EN:", s)
    print("  ZH:", r)
print("\n=== 速度：5 句耗时 %.2fs（%.0f 字/秒）" % (dt, sum(len(x) for x in sents) / dt))

# 吞吐：模拟一页 60 段
page = (sents * 12)[:60]
res2, dt2 = translate(page)
print("=== 吞吐：60 段/%.2fs = %.1f 段/秒，输出 %d 字" %
      (dt2, 60 / dt2, sum(len(x) for x in res2)))
