#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MiniMT 模型获取工具（离线翻译模型，按需下载）

用法
----
  python fetch_models.py list                 # 列出 Argos 索引里可用的中/英相关语言包
  python fetch_models.py install en-zh        # 安装英->中（默认，离线翻译主力模型，约 70MB）
  python fetch_models.py install ja-en ru-en  # 其它语种 -> 英语（配合 en-zh 走中转）
  python fetch_models.py install --recommend  # 推荐组合：en-zh + ja-en + ru-en + ko-en

说明
----
* 模型来自 OPUS-MT / Argos 官方分发（.argosmodel = zip，内含 CTranslate2 int8 模型 +
  sentencepiece 词表），下载后解压到 models/<src>-<tgt>/ 并做目录规整。
* 下载后完全离线推理，不再访问网络。
* 目录约定与服务端 server.py 一致：models/<src>-<tgt>/{model/, sentencepiece.model}
"""
from __future__ import annotations

import io
import json
import os
import sys
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
MODELS = os.path.join(HERE, "models")
INDEX_URLS = [
    "https://gh-proxy.com/https://raw.githubusercontent.com/argosopentech/argospm-index/main/index.json",
    "https://raw.githubusercontent.com/argosopentech/argospm-index/main/index.json",
]
CACHE_INDEX = os.path.join(HERE, "index.json")

RECOMMEND = ["en-zh", "ja-en", "ru-en", "ko-en", "fr-en", "de-en", "es-en"]
UA = {"User-Agent": "MiniMT/1.0 (+MediaEyeBrowser)"}


def load_index(force: bool = False) -> list:
    if not force and os.path.isfile(CACHE_INDEX):
        try:
            return json.load(io.open(CACHE_INDEX, encoding="utf-8"))
        except Exception:
            pass
    last = None
    for url in INDEX_URLS:
        try:
            print("[index] 拉取 %s" % url)
            req = urllib.request.Request(url, headers=UA)
            data = json.load(urllib.request.urlopen(req, timeout=60))
            io.open(CACHE_INDEX, "w", encoding="utf-8").write(json.dumps(data, ensure_ascii=False, indent=1))
            return data
        except Exception as e:
            last = e
            print("        失败: %s" % e)
    if os.path.isfile(CACHE_INDEX):
        print("[index] 使用本地缓存 index.json")
        return json.load(io.open(CACHE_INDEX, encoding="utf-8"))
    raise SystemExit("无法获取模型索引：%s" % last)


def find_pkg(index: list, pair: str) -> dict:
    if "-" not in pair:
        raise SystemExit("语言对格式应为 <src>-<tgt>，例如 en-zh")
    src, tgt = pair.split("-", 1)
    for p in index:
        if p.get("from_code") == src and p.get("to_code") == tgt:
            return p
    raise SystemExit("索引中没有 %s 语言包" % pair)


def normalize(target_dir: str) -> None:
    """Argos 包解压后可能多一层目录（translate-xx_yy-x_y/），统一收拢到 target_dir 下。"""
    need = ("model", "sentencepiece.model")
    if all(os.path.exists(os.path.join(target_dir, n)) for n in need):
        return
    for name in os.listdir(target_dir):
        sub = os.path.join(target_dir, name)
        if os.path.isdir(sub) and all(os.path.exists(os.path.join(sub, n)) for n in need):
            for f in os.listdir(sub):
                os.replace(os.path.join(sub, f), os.path.join(target_dir, f))
            os.rmdir(sub)
            return
    raise SystemExit("模型包结构异常：%s" % target_dir)


def install(pair: str, index: list) -> bool:
    dst = os.path.join(MODELS, pair)
    if os.path.isfile(os.path.join(dst, "model", "model.bin")):
        print("[skip] %s 已安装" % pair)
        return True
    pkg = find_pkg(index, pair)
    url = pkg["links"][0]
    tmp = os.path.join(HERE, "_dl")
    os.makedirs(tmp, exist_ok=True)
    zip_path = os.path.join(tmp, os.path.basename(url))
    print("[get ] %s -> %s" % (pair, os.path.basename(url)))
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=600) as r, io.open(zip_path, "wb") as f:
            total = int(r.headers.get("Content-Length") or 0)
            got = 0
            while True:
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                f.write(chunk)
                got += len(chunk)
                if total:
                    sys.stdout.write("\r        %5.1f%%  %.1f/%.1f MB" %
                                     (got * 100.0 / total, got / 1048576, total / 1048576))
                    sys.stdout.flush()
        print()
    except Exception as e:
        print("[fail] 下载失败：%s" % e)
        return False
    os.makedirs(dst, exist_ok=True)
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(dst)
    normalize(dst)
    print("[ok  ] %s 安装完成（%.0f MB）" % (pair, sum(
        os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(dst) for f in fs) / 1048576))
    return True


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    cmd = sys.argv[1]
    index = load_index(force=(cmd == "refresh"))
    if cmd in ("list", "refresh"):
        print("%-10s %-8s %s" % ("PAIR", "VERSION", "PACKAGE"))
        for p in index:
            if p.get("to_code") in ("zh", "en"):
                print("%-10s %-8s %s" % ("%s-%s" % (p["from_code"], p["to_code"]),
                                         p.get("package_version", ""),
                                         p["links"][0].split("/")[-1]))
        return 0
    if cmd != "install":
        print(__doc__)
        return 2
    pairs = sys.argv[2:]
    if not pairs:
        pairs = ["en-zh"]
    elif pairs == ["--recommend"]:
        pairs = RECOMMEND
    bad = 0
    for pair in pairs:
        if not install(pair, index):
            bad += 1
    print("\n完成：成功 %d，失败 %d。模型目录 %s" % (len(pairs) - bad, bad, MODELS))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
