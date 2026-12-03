# -*- coding: utf-8 -*-
"""p263: 修「本地引擎错误被当成译文」等翻译链路缺陷
1 server.py /translate_text：缺模型时给出可操作提示
2 main.cpp tr_local：用 HttpPostJsonSt 判 2xx，非 2xx 把错误文本作为 msg（不再当译文）
3 main.cpp tr_local：缺反向模型时提示可切大模型
4 panel：翻译引擎页说明「整页翻译固定走本地模型」，避免用户误解
"""
import io, sys

MAIN = r"D:\AIbrower\MediaEyeBrowser\main.cpp"
SRV = r"D:\AIbrower\MediaEyeBrowser\tools\MiniMT\server.py"
PNL = r"D:\AIbrower\MediaEyeBrowser\panel\panel.html"
done = []


def patch(path, edits):
    s = io.open(path, encoding="utf-8", newline="").read()
    for tag, old, new, cnt in edits:
        n = s.count(old)
        if n != cnt:
            print("[FAIL] %s/%s 期望 %d 实际 %d\n  %r" % (path.split("\\")[-1], tag, cnt, n, old[:130]))
            sys.exit(1)
        s = s.replace(old, new, cnt)
        done.append(tag)
    io.open(path, "w", encoding="utf-8", newline="").write(s)


patch(SRV, [
    ("1 translate_text 缺模型提示",
     '''        if self.path.startswith("/translate_text"):''',
     '''        if self.path.startswith("/translate_text"):
            # 注意：本端点成功返回 text/plain 译文；失败返回 4xx + text/plain 错误说明。
            # 客户端必须按 HTTP 状态码判断，绝不能把响应体当译文（历史缺陷）。''', 1),
    ("1b 错误文案",
     '''            except Exception as e:
                body = str(e).encode("utf-8")
                self.send_response(400)''',
     '''            except KeyError as e:
                body = ("本地引擎未安装该语言对：%s。可在工作台「翻译引擎」里改用大模型，"
                        "或运行 tools/MiniMT/fetch_models.py 安装对应模型。" % str(e)).encode("utf-8")
                self.send_response(409)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except Exception as e:
                body = str(e).encode("utf-8")
                self.send_response(400)''', 1),
])

patch(MAIN, [
    ("2 tr_local 判状态码",
     '''                    std::string resp;
                    bool ok = HttpPostJson("http://127.0.0.1:18460/translate_text", req, 60, resp);
                    std::string outU8;
                    if (ok && !resp.empty()) { std::wstring w = TrimWs(u8to16(resp)); outU8 = u16to8(w); }
                    d.set("ok", Json::makeBool(ok && !outU8.empty()));
                    if (!outU8.empty()) d.set("text", Json::makeStr(outU8));
                    else d.set("msg", Json::makeStr(ok ? "本地服务无返回" : "本地翻译请求失败"));''',
     '''                    std::string resp;
                    int status = 0;
                    bool sent = HttpPostJsonSt("http://127.0.0.1:18460/translate_text", req, 120, resp, &status);
                    std::wstring w = TrimWs(u8to16(resp));
                    std::string bodyU8 = u16to8(w);
                    if (!sent) {
                        d.set("ok", Json::makeBool(false));
                        d.set("msg", Json::makeStr("本地翻译服务无响应（端口 18460）"));
                    } else if (status < 200 || status >= 300) {
                        // 关键：错误响应体不能当译文（历史缺陷：面板把它显示成"译文"）
                        d.set("ok", Json::makeBool(false));
                        d.set("msg", Json::makeStr(bodyU8.empty()
                            ? ("本地引擎返回 HTTP " + std::to_string(status))
                            : (bodyU8 + "（HTTP " + std::to_string(status) + "）")));
                    } else if (bodyU8.empty()) {
                        d.set("ok", Json::makeBool(false));
                        d.set("msg", Json::makeStr("本地引擎返回空译文"));
                    } else {
                        d.set("ok", Json::makeBool(true));
                        d.set("text", Json::makeStr(bodyU8));
                    }''', 1),
])

patch(PNL, [
    ("4 引擎说明",
     '''<div class="hint">本地模型完全离线、无需联网与密钥；大模型需联网并消耗额度。</div>''',
     '''<div class="hint">本地模型完全离线、无需联网与密钥；大模型需联网并消耗额度。<br>
      选择只影响下方「左右对照翻译」；浏览器里的<b>整页翻译</b>固定使用本地模型（速度优先，避免整页几十次接口调用）。</div>''', 1),
])
print("[OK] p263 应用 %d 处: %s" % (len(done), ", ".join(done)))
