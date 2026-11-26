# -*- coding: utf-8 -*-
"""p176: MouseDash 播放器支持「脚本步骤」高级动作（与浏览器后台的步骤编辑器共用同一份 JSON）

新增/增强：
  - move 带 dur(ms) → 平滑移动
  - click / dblclick / rclick（x,y,button,count）→ 先移到坐标再按次数点击
  - key（单键名，press+release）
  - text（中文也能输入：走剪贴板 ctrl+v，输完还原剪贴板）
  - wait（纯延时，ms 或 time 秒）
  - scroll 保持原样
  旧的录制事件（move/click+button/pressed/key_press/key_release/scroll）保持 100% 兼容。
"""
import io
import sys

P = r'D:\AIbrower\MediaEyeBrowser\tools\MouseDash\main.py'
s = io.open(P, 'r', encoding='utf-8', newline='').read()


def rep(old, new, tag, cnt=1):
    global s
    if s.count(old) != cnt:
        print('[FAIL] %s count=%d' % (tag, s.count(old)))
        sys.exit(1)
    s = s.replace(old, new, cnt)
    io.open(P, 'w', encoding='utf-8', newline='').write(s)
    print('[ok] %s' % tag)


# ① 播放循环：先处理高级步骤类型，再落到原有录制事件分支
rep("""                    self.parent.start_time = time.time()
                    if event["type"] == "move":""",
    """                    self.parent.start_time = time.time()
                    etype = event.get("type", "")
                    # ---- 高级步骤（浏览器「动作编辑器」生成的步骤）----
                    if etype == "wait":
                        ms = float(event.get("ms") or (float(event.get("time", 0)) * 1000) or 0)
                        remain = min(ms, 600000) / 1000.0
                        while remain > 0 and not self._stop_flag:
                            time.sleep(min(0.05, remain))
                            remain -= 0.05
                        continue
                    if etype == "move" and float(event.get("dur") or 0) > 0:
                        self._smooth_move(float(event.get("x", 0)), float(event.get("y", 0)),
                                          float(event.get("dur")))
                        continue
                    if etype in ("click", "dblclick", "rclick"):
                        self._do_click(etype, event)
                        continue
                    if etype == "key":
                        self._do_key(str(event.get("key", "")))
                        continue
                    if etype == "text":
                        self.parent.type_text(str(event.get("text", "")))
                        continue
                    if etype == "goto":
                        logging.warning("goto 步骤只在浏览器里试运行时有效，鼠标大师已跳过")
                        continue
                    if event["type"] == "move":""",
    '播放循环高级步骤')

# ② 线程辅助方法
rep("""    def get_adaptive_delay(self, index: int, total: int) -> float:""",
    """    def _smooth_move(self, x: float, y: float, dur_ms: float):
        \"\"\"带时长的平滑移动（模拟人手轨迹，避免瞬移被识别）\"\"\"
        mc = self.parent.mouse_controller
        try:
            sx, sy = mc.position
        except Exception:
            sx, sy = x, y
        dur_ms = max(10.0, min(10000.0, dur_ms))
        steps = max(2, min(60, int(dur_ms / 16)))
        for i in range(1, steps + 1):
            if self._stop_flag:
                return
            t = i / steps
            mc.position = (sx + (x - sx) * t, sy + (y - sy) * t)
            time.sleep(max(0.004, (dur_ms / 1000.0) / steps))

    def _do_click(self, etype: str, event):
        \"\"\"单击/双击/右键：先移动再按次数点击\"\"\"
        mc = self.parent.mouse_controller
        x, y = float(event.get("x", 0)), float(event.get("y", 0))
        mc.position = (x, y)
        time.sleep(0.03)
        button = Button.right if etype == "rclick" else Button.left
        count = 2 if etype == "dblclick" else max(1, int(event.get("count") or 1))
        for _ in range(count):
            if self._stop_flag:
                return
            mc.press(button)
            time.sleep(0.035)
            mc.release(button)
            time.sleep(0.06 if etype == "dblclick" else 0.04)

    def _do_key(self, key_name: str):
        \"\"\"单键按下并释放（支持 enter/tab/esc/方向键/单字符）\"\"\"
        if not key_name:
            return
        k = key_name.strip()
        low = k.lower()
        alias = {"enter": "enter", "return": "enter", "tab": "tab", "esc": "esc", "escape": "esc",
                 "space": "space", "up": "up", "down": "down", "left": "left", "right": "right",
                 "home": "home", "end": "end", "backspace": "backspace", "delete": "delete",
                 "pageup": "page_up", "pagedown": "page_down"}
        kc = self.parent.keyboard_controller
        try:
            if low in alias and hasattr(Key, alias[low]):
                kk = getattr(Key, alias[low])
            elif len(k) == 1:
                kk = k
            elif hasattr(Key, low.replace("Key.", "")):
                kk = getattr(Key, low.replace("Key.", ""))
            else:
                kk = k
            kc.press(kk)
            time.sleep(0.03)
            kc.release(kk)
        except Exception as e:
            logging.warning(f"按键 {key_name} 执行失败: {e}")

    def get_adaptive_delay(self, index: int, total: int) -> float:""",
    '线程辅助方法')

# ③ 主窗口：中文输入（剪贴板粘贴，输完还原）
rep("""        self.mouse_controller = MouseController()
        self.keyboard_controller = KeyboardController()""",
    """        self.mouse_controller = MouseController()
        self.keyboard_controller = KeyboardController()

    def type_text(self, text: str):
        \"\"\"输入文本：走剪贴板 + Ctrl+V，中文/emoji 都能打；输完还原原剪贴板内容\"\"\"
        if not text:
            return
        try:
            from PyQt5.QtWidgets import QApplication
            cb = QApplication.clipboard()
            old = cb.text()
            cb.setText(text)
            time.sleep(0.06)
            kc = self.keyboard_controller
            kc.press(Key.ctrl)
            kc.press('v')
            kc.release('v')
            kc.release(Key.ctrl)
            time.sleep(0.12)
            try:
                cb.setText(old or "")
            except Exception:
                pass
        except Exception as e:
            logging.warning(f"输入文本失败: {e}")""",
    '主窗口中文输入')

print('done')
