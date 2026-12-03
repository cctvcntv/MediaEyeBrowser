#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MiniMT —— MediaEyeBrowser 本地离线翻译服务

设计要点
--------
* 引擎：CTranslate2（MIT）+ SentencePiece，模型为 OPUS-MT / Argos 格式的 CT2 目录
* 仅监听 127.0.0.1，纯本地推理，不出网
* 按需加载模型 + LRU 保留，首句预热；支持「无直连模型时经英语中转」
* 语言识别：脚本特征（CJK/西里尔/阿拉伯/泰）+ 拉丁语系停用词打分，零额外依赖
* 分句：正则分句（不依赖 stanza，避免联网下载）

HTTP 接口
--------
GET  /health                     -> {"ok":true,"version":..,"models":[..],"pairs":[..]}
GET  /langs                      -> {"pairs":[["en","zh"],..],"targets":["zh"]}
POST /translate                  -> {"texts":[..],"from":"auto|en|..","to":"zh"} -> {"texts":[..],"from":..,"to":..,"pivot":bool,"ms":int}
POST /shutdown                   -> {"ok":true}（仅本机可调用）

命令行
------
python server.py --port 18460 --models-dir <dir> --threads 8
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Dict, List, Optional, Tuple

VERSION = "1.0.0"
MAX_TEXTS = 256
MAX_CHARS = 20000

# ---------------------------------------------------------------- 语言识别

# 脚本特征：命中即判定（zh/ja 需区分：日文含假名）
_RE_HAN = re.compile(r"[\u4e00-\u9fff]")
_RE_KANA = re.compile(r"[\u3040-\u30ff]")
_RE_HANGUL = re.compile(r"[\uac00-\ud7af]")
_RE_CYR = re.compile(r"[\u0400-\u04ff]")
_RE_ARAB = re.compile(r"[\u0600-\u06ff]")
_RE_THAI = re.compile(r"[\u0e00-\u0e7f]")

_STOP = {
    "en": {"the", "and", "of", "to", "in", "is", "that", "for", "with", "on", "as", "was", "were", "by", "at", "from", "has", "have", "not", "but", "will", "would"},
    "fr": {"le", "la", "les", "des", "et", "est", "une", "un", "du", "dans", "pour", "que", "qui", "pas", "au", "aux", "sur", "avec", "ce", "il"},
    "de": {"der", "die", "das", "und", "ist", "nicht", "ein", "eine", "zu", "den", "von", "mit", "sich", "auf", "für", "als", "dem", "des", "auch"},
    "es": {"el", "la", "los", "las", "de", "que", "y", "en", "un", "una", "por", "con", "para", "no", "se", "del", "al", "como", "más", "pero"},
    "pt": {"o", "a", "os", "as", "de", "que", "e", "em", "um", "uma", "para", "com", "não", "se", "do", "da", "dos", "como", "mais", "mas"},
    "it": {"il", "la", "le", "di", "che", "e", "un", "una", "per", "con", "non", "si", "del", "della", "gli", "come", "più", "ma", "anche"},
    "ru": {"и", "в", "не", "на", "что", "с", "по", "это", "как", "для", "из", "к", "но", "был", "его", "они", "мы", "она", "также"},
}


def detect_lang(text: str) -> str:
    """返回 ISO639-1 近似码；无法判定返回 'unknown'。"""
    t = text or ""
    if not t.strip():
        return "unknown"
    n = max(1, len(t))
    if _RE_KANA.search(t):
        return "ja"
    if _RE_HANGUL.search(t):
        return "ko"
    han = len(_RE_HAN.findall(t))
    if han / n > 0.10:
        return "zh"
    if len(_RE_CYR.findall(t)) / n > 0.15:
        return "ru"
    if len(_RE_ARAB.findall(t)) / n > 0.15:
        return "ar"
    if len(_RE_THAI.findall(t)) / n > 0.15:
        return "th"
    words = re.findall(r"[A-Za-zÀ-ÿ']+", t.lower())
    if not words:
        return "unknown"
    ws = set(words[:400])
    best, best_score = "unknown", 0.0
    for lang, stop in _STOP.items():
        score = len(ws & stop) / max(1, len(ws))
        if score > best_score:
            best, best_score = lang, score
    return best if best_score >= 0.05 else "unknown"


# ---------------------------------------------------------------- 分句

_RE_SPLIT = re.compile(r"(?<=[.!?。！？；;])\s+|(?<=[。！？])")


def split_sentences(text: str, limit: int = 400) -> List[str]:
    if len(text) <= limit:
        return [text]
    parts, cur = [], ""
    for seg in _RE_SPLIT.split(text):
        if not seg:
            continue
        if len(cur) + len(seg) <= limit:
            cur += (" " if cur and not seg.startswith(" ") else "") + seg
        else:
            if cur:
                parts.append(cur)
            cur = seg
            while len(cur) > limit:            # 超长无标点，硬切
                parts.append(cur[:limit])
                cur = cur[limit:]
    if cur:
        parts.append(cur)
    return parts or [text]


# ---------------------------------------------------------------- 引擎

class Engine:
    """模型目录约定：<models-dir>/<src>-<tgt>/{model/,sentencepiece.model}"""

    def __init__(self, models_dir: str, threads: int = 0, cache: int = 3):
        self.models_dir = models_dir
        self.threads = threads or max(1, min(8, (os.cpu_count() or 4)))
        self.cache_size = cache
        self._lock = threading.Lock()
        self._loaded: Dict[Tuple[str, str], Tuple[object, object]] = {}
        self._order: List[Tuple[str, str]] = []
        self.ct2 = None
        self.spm = None
        self._import_engine()

    def _import_engine(self):
        import ctranslate2           # 延迟导入，/health 在缺依赖时也能回错误而非崩溃
        import sentencepiece
        self.ct2, self.spm = ctranslate2, sentencepiece

    # -- 模型发现
    def available_pairs(self) -> List[Tuple[str, str]]:
        pairs = []
        if not os.path.isdir(self.models_dir):
            return pairs
        for name in sorted(os.listdir(self.models_dir)):
            d = os.path.join(self.models_dir, name)
            if not os.path.isdir(d):
                continue
            if not os.path.isfile(os.path.join(d, "model", "model.bin")):
                continue
            if not os.path.isfile(os.path.join(d, "sentencepiece.model")):
                continue
            m = re.fullmatch(r"([a-z]{2,3})-([a-z]{2,3})", name)
            if m:
                pairs.append((m.group(1), m.group(2)))
        return pairs

    def _load(self, src: str, tgt: str):
        key = (src, tgt)
        with self._lock:
            if key in self._loaded:
                self._order.remove(key)
                self._order.append(key)
                return self._loaded[key]
            d = os.path.join(self.models_dir, f"{src}-{tgt}")
            if not os.path.isfile(os.path.join(d, "model", "model.bin")):
                raise KeyError(f"模型未安装: {src}->{tgt}")
            t0 = time.time()
            translator = self.ct2.Translator(os.path.join(d, "model"), device="cpu",
                                             compute_type="int8", inter_threads=1,
                                             intra_threads=self.threads)
            tokenizer = self.spm.SentencePieceProcessor(
                model_file=os.path.join(d, "sentencepiece.model"))
            self._loaded[key] = (translator, tokenizer)
            self._order.append(key)
            while len(self._order) > self.cache_size:
                old = self._order.pop(0)
                self._loaded.pop(old, None)
            print(f"[minimt] 加载模型 {src}->{tgt} 用时 {time.time()-t0:.2f}s", flush=True)
            return translator, tokenizer

    @staticmethod
    def _clean(out: str) -> str:
        s = out.replace("▁", " ").replace("⁇", "").strip()
        s = re.sub(r"\s{2,}", " ", s)
        # 中文标点空格清理
        s = re.sub(r"\s+([,.;:!?)\]}，。；：！？）】」])", r"\1", s)
        s = re.sub(r"([(\[{（【「])\s+", r"\1", s)
        return s

    def _translate_direct(self, texts: List[str], src: str, tgt: str) -> List[str]:
        translator, tokenizer = self._load(src, tgt)
        jobs, index = [], []
        for i, t in enumerate(texts):
            for seg in split_sentences(t):
                if seg.strip():
                    jobs.append(tokenizer.encode(seg, out_type=str))
                    index.append(i)
        if not jobs:
            return list(texts)
        result = translator.translate_batch(jobs, beam_size=4, max_batch_size=64,
                                            max_decoding_length=512,
                                            replace_unknowns=True)
        outs = [self._clean(tokenizer.decode(h.hypotheses[0])) for h in result]
        merged: List[List[str]] = [[] for _ in texts]
        for i, o in zip(index, outs):
            merged[i].append(o)
        return ["".join(parts) if len(parts) <= 1 else " ".join(parts) for parts in merged]

    def translate(self, texts: List[str], src: str, tgt: str) -> Tuple[List[str], bool]:
        """返回 (译文列表, 是否走中转)。src/tgt 为具体语言码。"""
        pairs = set(self.available_pairs())
        if (src, tgt) in pairs:
            return self._translate_direct(texts, src, tgt), False
        if (src, "en") in pairs and ("en", tgt) in pairs:
            mid = self._translate_direct(texts, src, "en")
            return self._translate_direct(mid, "en", tgt), True
        raise KeyError(f"缺少 {src}->{tgt} 的模型（可用: {sorted(pairs)}）")


# ---------------------------------------------------------------- HTTP

class Handler(BaseHTTPRequestHandler):
    engine: Engine = None            # 由 main() 注入
    server_version = "MiniMT/" + VERSION
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):        # 静默：避免每次请求刷屏
        pass

    def _send(self, code: int, obj: dict):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")
        self.send_header("Access-Control-Allow-Private-Network", "true")   # https 页面 → 本机 http 服务（PNA）
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self._send(200, {"ok": True})

    def do_GET(self):
        if self.path.startswith("/health"):
            pairs = [list(p) for p in self.engine.available_pairs()]
            self._send(200, {"ok": True, "version": VERSION, "pairs": pairs,
                             "threads": self.engine.threads,
                             "models_dir": self.engine.models_dir})
        elif self.path.startswith("/langs"):
            pairs = [list(p) for p in self.engine.available_pairs()]
            self._send(200, {"pairs": pairs, "targets": sorted({p[1] for p in pairs})})
        else:
            self._send(404, {"ok": False, "error": "not found"})

    def do_POST(self):
        if self.path.startswith("/shutdown"):
            self._send(200, {"ok": True})
            threading.Thread(target=lambda: (time.sleep(0.2), os._exit(0)), daemon=True).start()
            return
        if self.path.startswith("/translate_text"):
            # 注意：本端点成功返回 text/plain 译文；失败返回 4xx + text/plain 错误说明。
            # 客户端必须按 HTTP 状态码判断，绝不能把响应体当译文（历史缺陷）。
            # 纯文本端点（供 C++/面板代理调用，省去 JSON 解析）
            try:
                n = int(self.headers.get("Content-Length") or 0)
                req = json.loads(self.rfile.read(n).decode("utf-8")) if n > 0 else {}
                text = str(req.get("text") or "")
                to_code = (req.get("to") or "zh").lower()
                if not text.strip():
                    raise ValueError("text 不能为空")
                from_code = detect_lang(text) or "en"
                if from_code == to_code:
                    out, pivot = text, False
                else:
                    out, pivot = self.engine.translate([text[:MAX_CHARS]], from_code, to_code)
                    out = out[0] if out else ""
                body = out.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("X-MiniMT-From", from_code)
                self.send_header("X-MiniMT-Pivot", "1" if pivot else "0")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(body)
            except KeyError as e:
                body = ("本地引擎未安装该语言对：%s。可在工作台「翻译引擎」里改用大模型，"
                        "或运行 tools/MiniMT/fetch_models.py 安装对应模型。" % str(e)).encode("utf-8")
                self.send_response(409)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except Exception as e:
                body = str(e).encode("utf-8")
                self.send_response(400)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            return
        if not self.path.startswith("/translate"):
            self._send(404, {"ok": False, "error": "not found"})
            return
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if n <= 0 or n > 8 * 1024 * 1024:
                self._send(400, {"ok": False, "error": "bad content length"})
                return
            req = json.loads(self.rfile.read(n).decode("utf-8"))
        except Exception as e:
            self._send(400, {"ok": False, "error": f"bad json: {e}"})
            return
        try:
            texts = req.get("texts")
            if isinstance(req.get("text"), str) and not texts:
                texts = [req["text"]]
            if not isinstance(texts, list) or not texts:
                raise ValueError("texts 必须是非空数组")
            texts = ["" if t is None else str(t) for t in texts[:MAX_TEXTS]]
            if sum(len(t) for t in texts) > MAX_CHARS:
                raise ValueError(f"单次总量超限（>{MAX_CHARS} 字符）")
            to_code = (req.get("to") or "zh").lower()
            from_code = (req.get("from") or "auto").lower()
            if from_code in ("auto", "", None):
                joined = "\n".join(texts)
                from_code = detect_lang(joined)
                if from_code == "unknown":
                    from_code = "en"
            if from_code == to_code:
                self._send(200, {"ok": True, "texts": texts, "from": from_code,
                                 "to": to_code, "pivot": False, "ms": 0})
                return
            t0 = time.time()
            out, pivot = self.engine.translate(texts, from_code, to_code)
            self._send(200, {"ok": True, "texts": out, "from": from_code, "to": to_code,
                             "pivot": pivot, "ms": int((time.time() - t0) * 1000)})
        except ValueError as e:
            self._send(400, {"ok": False, "error": str(e)})
        except KeyError as e:
            self._send(409, {"ok": False, "error": str(e)})
        except Exception as e:
            self._send(500, {"ok": False, "error": f"{type(e).__name__}: {e}"})


def main():
    ap = argparse.ArgumentParser(description="MiniMT 本地离线翻译服务")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=18460)
    # 冻结模式（PyInstaller）下 __file__ 在 _MEIxxxx 临时目录，基准目录要取 exe 自身所在目录
    if getattr(sys, "frozen", False):
        base_dir = os.path.dirname(os.path.abspath(sys.executable))
    else:
        base_dir = os.path.dirname(os.path.abspath(__file__))
    ap.add_argument("--models-dir", default=os.path.join(base_dir, "models"))
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument("--cache", type=int, default=3)
    ap.add_argument("--warmup", action="store_true", help="启动时预热已装模型")
    args = ap.parse_args()

    engine = Engine(args.models_dir, args.threads, args.cache)
    pairs = engine.available_pairs()
    print(f"[minimt] v{VERSION} 模型目录 {args.models_dir} 已装 {pairs}", flush=True)
    if not pairs:
        print("[minimt] 警告：没有任何翻译模型。请执行 "
              "python fetch_models.py install en-zh 获取模型（约 70MB）", flush=True)
    if args.warmup:
        for s, t in pairs:
            try:
                engine.translate(["warm up"], s, t)
            except Exception as e:
                print("[minimt] 预热失败", s, t, e, flush=True)

    Handler.engine = engine
    srv = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"[minimt] READY http://{args.host}:{args.port} (pid {os.getpid()})", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
