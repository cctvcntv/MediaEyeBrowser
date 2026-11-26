import json
import time
import os
import logging
import psutil
import win32gui
import win32process
import random
import threading
from typing import Dict, List, Any
from winotify import Notification, audio

from PyQt5 import QtCore
from PyQt5.QtCore import Qt, QTimer, QThread, pyqtSignal, QEvent, QObject
from PyQt5.QtWidgets import (
    QApplication, QFileDialog, QMessageBox, QVBoxLayout, QWidget, QHBoxLayout, QLabel, QSpinBox,
    QTableWidget, QTableWidgetItem, QPushButton, QInputDialog, QDoubleSpinBox, QKeySequenceEdit,
    QCheckBox, QMenu, QTextBrowser, QScrollArea, QFrame, QGridLayout
)
from PyQt5.QtGui import QPixmap, QKeySequence
from PyQt5.QtNetwork import QNetworkAccessManager, QNetworkRequest, QNetworkReply
from pynput import mouse, keyboard
from pynput.mouse import Button, Controller as MouseController
from pynput.keyboard import Key, Controller as KeyboardController, Listener as KeyboardListener
from qfluentwidgets import (
    FluentWindow, NavigationItemPosition, FluentIcon, setTheme, InfoBar, InfoBarPosition,
    SubtitleLabel, BodyLabel, Theme, PrimaryPushButton, PushButton, ComboBox, SpinBox,
    HyperlinkButton, CardWidget
)

# ---- 界面字号（用户要求「字号加大 3 倍」：以默认 11~12px 为基数 ×3）----
UI_FONT_PX = 34          # 正文字号（控件、标签、输入框）
UI_FONT_SMALL_PX = 29    # 表格/表头
UI_FONT_SUB_PX = 38      # 卡片标题
UI_FONT_TITLE_PX = 44    # 页面主标题
UI_BTN_MIN_H = 68        # 按钮最小高度
UI_INPUT_MIN_H = 62      # 输入框最小高度
UI_ROW_H = 54            # 表格行高
UI_RADIUS = 16           # 卡片圆角
UI_GAP = 10              # 卡片间距
UI_WIN_W, UI_WIN_H = 1360, 1100  # 主窗基准尺寸（居中显示，内容一屏放下）
UI_WIN_MIN_W, UI_WIN_MIN_H = 1120, 840

# 目录路径（固定到脚本所在目录，避免从其它工作目录启动时读写错位）
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MACRO_DIR = os.path.join(BASE_DIR, "macros")
CONFIG_DIR = os.path.join(BASE_DIR, "config")

# 确保目录存在
os.makedirs(MACRO_DIR, exist_ok=True)
os.makedirs(CONFIG_DIR, exist_ok=True)

# 配置日志
logging.basicConfig(
    filename=os.path.join(MACRO_DIR, 'macro_controller.log'),
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    encoding='utf-8'
)


def style_table(tbl, editable: bool = False, row_h: int = None):
    """统一表格外观：无网格、斑马纹、整行选中、行高与字号匹配、隐藏行号列。"""
    from PyQt5.QtWidgets import QHeaderView, QAbstractItemView
    tbl.setShowGrid(False)
    tbl.setAlternatingRowColors(True)
    tbl.setWordWrap(False)
    tbl.horizontalHeader().setHighlightSections(False)
    tbl.horizontalHeader().setFixedHeight(int((row_h or UI_ROW_H) * 0.94))
    tbl.verticalHeader().setVisible(False)
    tbl.verticalHeader().setDefaultSectionSize(row_h or UI_ROW_H)
    tbl.setSelectionBehavior(QAbstractItemView.SelectRows)
    tbl.setSelectionMode(QAbstractItemView.SingleSelection)
    tbl.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
    tbl.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
    tbl.setEditTriggers(QAbstractItemView.DoubleClicked if editable else QAbstractItemView.NoEditTriggers)
    tbl.setFrameShape(QFrame.NoFrame)
    return tbl


class PlaybackThread(QThread):
    finished = pyqtSignal()
    interrupted = pyqtSignal()
    error = pyqtSignal(str)

    def __init__(self, parent):
        super().__init__(parent)
        self.parent = parent
        self._stop_flag = False

    def run(self):
        try:
            speed_factor = self.parent.speed_spin.value()
            for _ in range(self.parent.play_count_spin.value()):
                if self._stop_flag:
                    break
                self.parent.start_time = time.time()
                for i, event in enumerate(self.parent.events):
                    if self._stop_flag:
                        break
                    event_time = event["time"] / speed_factor
                    elapsed = time.time() - self.parent.start_time
                    if self.parent.prevent_background_detection:
                        event_time += self.get_adaptive_delay(i, len(self.parent.events))
                    time.sleep(max(0, event_time - elapsed))
                    self.parent.start_time = time.time()
                    if event["type"] == "move":
                        self.parent.mouse_controller.position = (event["x"], event["y"])
                    elif event["type"] == "click":
                        button = Button.left if event["button"] == "Button.left" else Button.right
                        if event["pressed"]:
                            self.parent.mouse_controller.press(button)
                        else:
                            self.parent.mouse_controller.release(button)
                        if self.parent.prevent_background_detection:
                            time.sleep(self.get_click_delay())
                    elif event["type"] == "scroll":
                        self.parent.mouse_controller.scroll(event["dx"], event["dy"])
                    elif event["type"] == "key_press":
                        key = event["key"]
                        try:
                            if hasattr(Key, key.replace("Key.", "")):
                                self.parent.keyboard_controller.press(getattr(Key, key.replace("Key.", "")))
                            else:
                                self.parent.keyboard_controller.press(key.strip("'"))
                            if self.parent.prevent_background_detection:
                                time.sleep(self.get_key_delay())
                        except Exception as e:
                            logging.warning(f"无效的按键 {key}: {str(e)}")
                    elif event["type"] == "key_release":
                        key = event["key"]
                        try:
                            if hasattr(Key, key.replace("Key.", "")):
                                self.parent.keyboard_controller.release(getattr(Key, key.replace("Key.", "")))
                            else:
                                self.parent.keyboard_controller.release(key.strip("'"))
                        except Exception as e:
                            logging.warning(f"无效的释放键 {key}: {str(e)}")
                if self.parent.prevent_background_detection and self.parent.play_count_spin.value() > 1:
                    time.sleep(self.get_loop_delay())
            if not self._stop_flag:
                self.finished.emit()
            else:
                self.interrupted.emit()
        except Exception as e:
            self.error.emit(str(e))

    def get_adaptive_delay(self, index: int, total: int) -> float:
        base_delay = 0.02 if index % 5 == 0 else 0.01
        variation = random.uniform(-0.005, 0.005)
        return max(0, base_delay + variation)

    def get_click_delay(self) -> float:
        return random.uniform(0.03, 0.07)

    def get_key_delay(self) -> float:
        return random.uniform(0.02, 0.05)

    def get_loop_delay(self) -> float:
        return random.uniform(0.8, 1.2)

    def stop(self):
        self._stop_flag = True


class DisclaimerWidget(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.parent = parent
        self.setObjectName("DisclaimerWidget")
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignTop)
        layout.setSpacing(15)
        card = CardWidget()
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(15, 15, 15, 15)
        self.title_label = SubtitleLabel("关于")
        self.author_label = BodyLabel("AI键鼠小助手 · 键鼠录制与脚本运行工具")
        self.disclaimer_label = BodyLabel(
            "版权所有：舆情信息部\n"
            "开发：项目组（吴）\n"
            "版本：2026 年 11 月\n\n"
            "本工具用于录制与回放鼠标键盘操作，仅限内部合规使用。")
        self.disclaimer_label.setWordWrap(True)
        self.github_link = BodyLabel("")
        self.github_link.hide()
        card_layout.addWidget(self.title_label)
        card_layout.addWidget(self.author_label)
        card_layout.addWidget(self.disclaimer_label)
        card_layout.addWidget(self.github_link)
        self.avatar_label = QLabel()
        self.avatar_label.setFixedSize(1, 1)
        self.avatar_label.hide()
        card_layout.addWidget(self.avatar_label)
        layout.addWidget(card)
        layout.addStretch()


class TutorialWidget(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.parent = parent
        self.setObjectName("TutorialWidget")
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignTop)
        layout.setSpacing(10)
        card = CardWidget()
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(15, 15, 15, 15)
        self.title_label = SubtitleLabel("使用教程")
        self.description_label = BodyLabel("了解如何使用AI键鼠小助手录制和运行脚本")
        card_layout.addWidget(self.title_label)
        card_layout.addWidget(self.description_label)
        self.tutorial_browser = QTextBrowser()
        self.tutorial_browser.setOpenExternalLinks(True)
        self.tutorial_browser.setStyleSheet("""
            QTextBrowser { 
                background-color: palette(base); 
                color: palette(text); 
                border: 1px solid palette(mid); 
                padding: 10px;
            }
        """)
        # 使用教程读取本地文件（不依赖网络）
        _tut = os.path.join(os.path.dirname(os.path.abspath(__file__)), "docs", "tutorial.html")
        try:
            with open(_tut, "r", encoding="utf-8") as f:
                self.tutorial_browser.setHtml(f.read())
        except Exception:
            self.tutorial_browser.setHtml("<h2>使用教程</h2><p>未找到本地教程文件 docs/tutorial.html</p>")
        card_layout.addWidget(self.tutorial_browser, 1)
        layout.addWidget(card, 1)


class MacroEditor(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.parent = parent
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(0)
        card = CardWidget()
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(20, 18, 20, 18)
        card_layout.setSpacing(UI_GAP)
        head = QHBoxLayout()
        head.setSpacing(10)
        self.title_label = SubtitleLabel("脚本编辑器")
        self.row_count_label = BodyLabel("0 个事件")
        self.row_count_label.setObjectName("DimLabel")
        head.addWidget(self.title_label)
        head.addStretch()
        head.addWidget(self.row_count_label)
        card_layout.addLayout(head)
        self.description_label = BodyLabel("双击单元格直接修改；改完点「保存更改」生效")
        self.description_label.setObjectName("DimLabel")
        card_layout.addWidget(self.description_label)

        from PyQt5.QtWidgets import QHeaderView
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["类型", "时间 (秒)", "X 坐标", "Y 坐标", "详情"])
        style_table(self.table, editable=True)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Fixed)
        hh.setSectionResizeMode(1, QHeaderView.Fixed)
        hh.setSectionResizeMode(2, QHeaderView.Fixed)
        hh.setSectionResizeMode(3, QHeaderView.Fixed)
        hh.setSectionResizeMode(4, QHeaderView.Stretch)
        self.table.setColumnWidth(0, 180)
        self.table.setColumnWidth(1, 170)
        self.table.setColumnWidth(2, 140)
        self.table.setColumnWidth(3, 140)
        card_layout.addWidget(self.table, 1)          # 表格吃掉剩余高度

        button_layout = QHBoxLayout()
        button_layout.setSpacing(10)
        self.add_button = PushButton("添加事件", icon=FluentIcon.ADD)
        self.delete_button = PushButton("删除选中", icon=FluentIcon.DELETE)
        self.save_button = PrimaryPushButton("保存更改", icon=FluentIcon.SAVE)
        button_layout.addWidget(self.add_button)
        button_layout.addWidget(self.delete_button)
        button_layout.addStretch()
        button_layout.addWidget(self.save_button)
        card_layout.addLayout(button_layout)
        layout.addWidget(card, 1)
        self.add_button.clicked.connect(self.add_event)
        self.delete_button.clicked.connect(self.delete_event)
        self.save_button.clicked.connect(self.save_changes)
        self.load_events()

    def load_events(self):
        self.table.setRowCount(0)
        try:
            events = getattr(self.parent, 'events', [])
            if hasattr(self, 'row_count_label'):
                if events:
                    self.row_count_label.setText(f"{len(events)} 个事件")
                else:
                    self.row_count_label.setText("0 个事件 · 可从「脚本管理」双击载入，或点「添加事件」")
            for event in events:
                row = self.table.rowCount()
                self.table.insertRow(row)
                self.table.setItem(row, 0, QTableWidgetItem(event["type"]))
                self.table.setItem(row, 1, QTableWidgetItem(f"{event['time']:.2f}"))
                x = event.get("x", "-")
                y = event.get("y", "-")
                self.table.setItem(row, 2, QTableWidgetItem(str(x)))
                self.table.setItem(row, 3, QTableWidgetItem(str(y)))
                details = self.get_event_details(event)
                self.table.setItem(row, 4, QTableWidgetItem(details))
        except Exception as e:
            self.parent.show_warning("加载失败", f"加载失败: {str(e)}")
            self.parent.show_windows_notification("加载失败", f"加载脚本事件失败: {str(e)}", urgency="error")
            logging.error(f"加载脚本事件失败: {str(e)}")

    def get_event_details(self, event: Dict[str, Any]) -> str:
        if event["type"] == "click":
            return f"按钮: {event['button']}, 按下: {event['pressed']}"
        elif event["type"] == "scroll":
            return f"DX: {event['dx']}, DY: {event['dy']}"
        elif event["type"] in ["key_press", "key_release"]:
            return f"按键: {event['key']}"
        return "-"

    def add_event(self):
        event_type, ok = QInputDialog.getItem(
            self, "添加事件", "选择事件类型",
            ["move", "click", "scroll", "key_press", "key_release"], 0, False
        )
        if ok:
            event = {"type": event_type, "time": 0.0}
            if event_type in ["move", "click", "scroll"]:
                event["x"] = 0
                event["y"] = 0
            if event_type == "click":
                event["button"] = "Button.left"
                event["pressed"] = True
            elif event_type == "scroll":
                event["dx"] = 0
                event["dy"] = 0
            elif event_type in ["key_press", "key_release"]:
                event["key"] = "'a'"
            self.parent.events.append(event)
            self.load_events()
            logging.info(f"添加新事件: {event_type}")

    def delete_event(self):
        selected_rows = set(index.row() for index in self.table.selectedIndexes())
        if not selected_rows:
            self.parent.show_warning("无选中", "请先选择要删除的事件")
            self.parent.show_windows_notification("无选中", "请先选择要删除的事件", urgency="warning")
            return

        for row in sorted(selected_rows, reverse=True):
            self.parent.events.pop(row)
        self.load_events()
        logging.info(f"删除事件: {selected_rows}")

    def save_changes(self):
        try:
            for row in range(self.table.rowCount()):
                event = self.parent.events[row]
                event["type"] = self.table.item(row, 0).text()
                try:
                    event["time"] = float(self.table.item(row, 1).text())
                except ValueError:
                    raise ValueError("时间必须是数字")
                if event["type"] in ["move", "click", "scroll"]:
                    try:
                        event["x"] = float(self.table.item(row, 2).text())
                        event["y"] = float(self.table.item(row, 3).text())
                    except ValueError:
                        raise ValueError("X/Y坐标必须是数字")
                if event["type"] == "click":
                    details = self.table.item(row, 4).text()
                    event["button"] = details.split(",")[0].split(":")[1].strip()
                    event["pressed"] = "True" in details
                elif event["type"] == "scroll":
                    details = self.table.item(row, 4).text()
                    try:
                        event["dx"] = int(details.split(",")[0].split(":")[1].strip())
                        event["dy"] = int(details.split(",")[1].split(":")[1].strip())
                    except ValueError:
                        raise ValueError("DX/DY必须是整数")
                elif event["type"] in ["key_press", "key_release"]:
                    event["key"] = self.table.item(row, 4).text().split(":")[1].strip()
            self.parent.show_success("成功", "脚本事件更新成功")
            self.parent.show_windows_notification("成功", "脚本事件更新成功", urgency="success")
            logging.info("脚本事件已修改")
        except Exception as e:
            self.parent.show_error("保存失败", f"保存失败: {str(e)}")
            self.parent.show_windows_notification("保存失败", f"保存脚本事件失败: {str(e)}", urgency="error")
            logging.error(f"保存脚本事件失败: {str(e)}")


class MacroManager(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.parent = parent
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(0)
        card = CardWidget()
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(20, 18, 20, 18)
        card_layout.setSpacing(UI_GAP)
        head = QHBoxLayout()
        head.setSpacing(10)
        self.title_label = SubtitleLabel("脚本管理")
        self.count_label = BodyLabel("0 个脚本")
        self.count_label.setObjectName("DimLabel")
        head.addWidget(self.title_label)
        head.addStretch()
        head.addWidget(self.count_label)
        card_layout.addLayout(head)
        self.description_label = BodyLabel("双击一行可载入编辑器；行尾「操作」还可以运行 / 删除")
        self.description_label.setObjectName("DimLabel")
        card_layout.addWidget(self.description_label)

        from PyQt5.QtWidgets import QHeaderView
        self.table = QTableWidget()
        self.table.setColumnCount(3)
        self.table.setHorizontalHeaderLabels(["文件名", "事件数", "操作"])
        style_table(self.table, editable=False)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Stretch)      # 文件名吃掉多余宽度
        hh.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(2, QHeaderView.Fixed)
        self.table.setColumnWidth(2, 170)
        card_layout.addWidget(self.table, 1)                 # 表格随窗口增高

        button_layout = QHBoxLayout()
        button_layout.setSpacing(10)
        self.refresh_button = PrimaryPushButton("刷新列表", icon=FluentIcon.SYNC)
        self.open_dir_button = PushButton("打开脚本目录", icon=FluentIcon.FOLDER)
        button_layout.addWidget(self.refresh_button)
        button_layout.addWidget(self.open_dir_button)
        button_layout.addStretch()
        card_layout.addLayout(button_layout)
        layout.addWidget(card, 1)
        self.refresh_button.clicked.connect(self.load_macros)
        self.open_dir_button.clicked.connect(self.open_macro_dir)
        self.table.doubleClicked.connect(self._on_row_double_clicked)
        self.load_macros()

    def _on_row_double_clicked(self, index):
        try:
            fn = self.table.item(index.row(), 0).text()
        except Exception:
            return
        if fn:
            self.edit_macro(fn)

    def open_macro_dir(self):
        try:
            os.startfile(MACRO_DIR)
        except Exception as e:
            self.parent.show_error("打开失败", f"打开脚本目录失败: {e}")

    def load_macros(self):
        self.table.setRowCount(0)
        try:
            for file_name in os.listdir(MACRO_DIR):
                if file_name.endswith(".json"):
                    file_path = os.path.join(MACRO_DIR, file_name)
                    with open(file_path, 'r', encoding='utf-8') as f:
                        events = json.load(f)
                    row = self.table.rowCount()
                    self.table.insertRow(row)
                    self.table.setItem(row, 0, QTableWidgetItem(file_name))
                    self.table.setItem(row, 1, QTableWidgetItem(str(len(events))))
                    action_button = PushButton("操作", icon=FluentIcon.MORE)
                    action_button.setObjectName("RowBtn")
                    action_button.setFixedSize(132, 44)
                    self.table.setCellWidget(row, 2, action_button)
                    action_button.clicked.connect(lambda _, fn=file_name: self.show_action_menu(fn, action_button))
                    logging.info(f"创建操作按钮: {file_name}")
        except Exception as e:
            self.parent.show_error("加载失败", f"加载失败: {str(e)}")
            self.parent.show_windows_notification("加载失败", f"加载脚本列表失败: {str(e)}", urgency="error")
            logging.error(f"加载脚本列表失败: {str(e)}")
        try:
            if hasattr(self, 'count_label'):
                self.count_label.setText(f"{self.table.rowCount()} 个脚本")
        except Exception:
            pass

    def show_action_menu(self, file_name: str, button: QPushButton):
        menu = QMenu(self)
        use_action = menu.addAction("使用")
        edit_action = menu.addAction("编辑")
        delete_action = menu.addAction("删除")
        use_action.triggered.connect(lambda: self.use_macro(file_name))
        edit_action.triggered.connect(lambda: self.edit_macro(file_name))
        delete_action.triggered.connect(lambda: self.delete_macro(file_name))
        button_pos = button.mapToGlobal(QtCore.QPoint(0, button.height()))
        menu.exec_(button_pos)

    def use_macro(self, file_name: str):
        try:
            file_path = os.path.join(MACRO_DIR, file_name)
            with open(file_path, 'r', encoding='utf-8') as f:
                self.parent.events = json.load(f)
            self.parent.show_success("成功", f"已加载脚本: {file_name}")
            self.parent.show_windows_notification("成功", f"已加载脚本: {file_name}", urgency="success")
            logging.info(f"加载脚本: {file_name}")
        except Exception as e:
            self.parent.show_error("加载失败", f"加载失败: {str(e)}")
            self.parent.show_windows_notification("加载失败", f"加载脚本 {file_name} 失败: {str(e)}", urgency="error")
            logging.error(f"加载脚本 {file_name} 失败: {str(e)}")

    def edit_macro(self, file_name: str):
        try:
            file_path = os.path.join(MACRO_DIR, file_name)
            with open(file_path, 'r', encoding='utf-8') as f:
                self.parent.events = json.load(f)
            self.parent.editor_widget.load_events()
            self.parent.stackedWidget.setCurrentWidget(self.parent.editor_widget)
            self.parent.show_success("成功", f"已加载脚本: {file_name}")
            self.parent.show_windows_notification("成功", f"已加载脚本: {file_name}", urgency="success")
            logging.info(f"编辑脚本: {file_name}")
        except Exception as e:
            self.parent.show_error("编辑失败", f"编辑失败 {file_name}: {str(e)}")
            self.parent.show_windows_notification("编辑失败", f"编辑脚本 {file_name} 失败: {str(e)}", urgency="error")
            logging.error(f"编辑脚本 {file_name} 失败: {str(e)}")

    def delete_macro(self, file_name: str):
        result = self.parent.show_prompt_notification(
            f"确认删除: {file_name}",
            f"确认删除: {file_name}",
            icon="question",
            buttons=["Yes", "No"]
        )
        if result == "Yes":
            try:
                os.remove(os.path.join(MACRO_DIR, file_name))
                self.load_macros()
                self.parent.show_success("成功", f"已删除脚本: {file_name}")
                self.parent.show_windows_notification("成功", f"已删除脚本: {file_name}", urgency="success")
                logging.info(f"删除脚本: {file_name}")
            except Exception as e:
                self.parent.show_error("删除失败", f"删除失败 {file_name}: {str(e)}")
                self.parent.show_windows_notification("删除失败", f"删除脚本 {file_name} 失败: {str(e)}", urgency="error")
                logging.error(f"删除脚本 {file_name} 失败: {str(e)}")


class SettingsWidget(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.parent = parent
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignTop)
        layout.setSpacing(10)
        card = CardWidget()
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(15, 15, 15, 15)
        self.title_label = SubtitleLabel("设置")
        self.description_label = BodyLabel("配置应用设置")
        card_layout.addWidget(self.title_label)
        card_layout.addWidget(self.description_label)

        # 统一网格：标签列固定宽、控件列左对齐、右侧留白 → 上下对齐、视觉整齐
        grid = QGridLayout()
        grid.setHorizontalSpacing(20)
        grid.setVerticalSpacing(12)
        grid.setColumnMinimumWidth(0, 300)
        grid.setColumnStretch(3, 1)

        self.start_key_edit = QKeySequenceEdit(QKeySequence("F1"))
        self.stop_key_edit = QKeySequenceEdit(QKeySequence("F2"))
        self.play_key_edit = QKeySequenceEdit(QKeySequence("F4"))
        self.stop_play_key_edit = QKeySequenceEdit(QKeySequence("F5"))
        self.process_combo = ComboBox()
        self.process_combo.addItem("全局")
        self.populate_processes()
        self.process_combo.setCurrentIndex(0)
        self.playback_mode_combo = ComboBox()
        self.playback_mode_combo.addItems(["开关模式", "释放模式"])
        self.playback_mode_combo.setCurrentIndex(0)
        self.playback_mode_status = BodyLabel("当前模式: 开关")
        self.playback_mode_status.setObjectName("DimLabel")
        self.theme_combo = ComboBox()
        self.theme_combo.addItems(["系统模式", "亮色模式", "暗色模式"])
        self.theme_combo.setCurrentIndex(0)
        self.theme_combo.currentIndexChanged.connect(self.apply_theme)

        rows = [
            ("开始录制快捷键", self.start_key_edit),
            ("停止录制快捷键", self.stop_key_edit),
            ("运行脚本快捷键", self.play_key_edit),
            ("停止运行快捷键", self.stop_play_key_edit),
            ("监控进程", self.process_combo),
            ("运行模式", self.playback_mode_combo),
            ("主题", self.theme_combo),
        ]
        for r, (text, widget) in enumerate(rows):
            lb = BodyLabel(text)
            lb.setObjectName("FormLabel")
            widget.setMaximumWidth(460)
            widget.setMinimumWidth(300)
            grid.addWidget(lb, r, 0)
            grid.addWidget(widget, r, 1)
            if widget is self.playback_mode_combo:
                grid.addWidget(self.playback_mode_status, r, 2)
        card_layout.addLayout(grid)

        card_layout.addWidget(self._divider())

        self.prevent_background_detection_checkbox = QCheckBox("启用反检测（随机化操作间隔，降低被识别风险）")
        self.prevent_background_detection_checkbox.setChecked(True)
        card_layout.addWidget(self.prevent_background_detection_checkbox)

        self.windows_notification_checkbox = QCheckBox("启用 Windows 通知")
        self.windows_notification_checkbox.setChecked(True)
        card_layout.addWidget(self.windows_notification_checkbox)

        self.test_notification_button = PushButton("测试通知", icon=FluentIcon.INFO)
        self.test_notification_button.clicked.connect(self.test_notification)
        self.test_notification_button.setMaximumWidth(300)
        card_layout.addWidget(self.test_notification_button)

        card_layout.addStretch()
        card_layout.addWidget(self._divider())

        self.apply_button = PrimaryPushButton("应用设置", icon=FluentIcon.SAVE)
        self.apply_button.clicked.connect(self.apply_settings)
        self.apply_button.setMaximumWidth(360)
        apply_row = QHBoxLayout()
        apply_row.addWidget(self.apply_button)
        apply_row.addStretch()
        card_layout.addLayout(apply_row)

        layout.addWidget(card, 1)
        self.playback_mode_combo.currentIndexChanged.connect(self.update_mode_status)

    @staticmethod
    def _divider():
        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet("background:#e9eef7;border:none;")
        return line

    def populate_processes(self):
        try:
            processes = set()
            for proc in psutil.process_iter(['name']):
                try:
                    name = proc.info['name'].lower()
                    if name.endswith('.exe'):
                        processes.add(name)
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            sorted_processes = sorted(processes)
            self.process_combo.addItems(sorted_processes)
        except Exception as e:
            logging.error(f"无法列举进程: {str(e)}")

    def update_mode_status(self, index: int):
        mode = "释放" if index == 1 else "开关"
        self.playback_mode_status.setText(f"当前模式: {mode}")

    def test_notification(self):
        self.parent.show_windows_notification("测试通知", "这是一个测试 Windows 通知", urgency="normal")
        self.parent.show_info("测试通知", "已发送测试通知，请检查系统通知栏")

    def apply_settings(self):
        try:
            start_seq = self.start_key_edit.keySequence().toString()
            stop_seq = self.stop_key_edit.keySequence().toString()
            play_seq = self.play_key_edit.keySequence().toString()
            stop_play_seq = self.stop_play_key_edit.keySequence().toString()
            if not all([start_seq, stop_seq, play_seq, stop_play_seq]):
                raise ValueError("快捷键不能为空")
            sequences = {start_seq, stop_seq, play_seq, stop_play_seq}
            if len(sequences) != 4:
                raise ValueError("快捷键必须唯一")
            process_name = self.process_combo.currentText()
            playback_mode = self.playback_mode_combo.currentText() == "释放模式"
            self.parent.prevent_background_detection = self.prevent_background_detection_checkbox.isChecked()
            self.parent.windows_notification_enabled = self.windows_notification_checkbox.isChecked()
            self.parent.update_settings(start_seq, stop_seq, play_seq, stop_play_seq, process_name, playback_mode)
            self.parent.setFocus()
            self.parent.activateWindow()
            if self.parent.listener_thread:
                self.parent.listener_thread.stop()
                self.parent.start_global_listener()
            self.update_mode_status(self.playback_mode_combo.currentIndex())
            self.parent.show_success("成功", "设置更新成功")
            self.parent.show_windows_notification("设置更新", "设置已成功应用", urgency="success")
            logging.info(
                f"设置更新: 开始={start_seq}, 停止={stop_seq}, 运行={play_seq}, 停止运行={stop_play_seq}, "
                f"进程={process_name}, 反检测={self.parent.prevent_background_detection}, "
                f"运行模式={'释放' if playback_mode else '开关'}, 通知={self.parent.windows_notification_enabled}"
            )
        except Exception as e:
            self.parent.show_error("错误", f"错误: {str(e)}")
            self.parent.show_windows_notification("错误", f"应用设置失败: {str(e)}", urgency="error")
            logging.error(f"应用设置失败: {str(e)}")

    def apply_theme(self, index: int):
        themes = ['auto', 'light', 'dark']
        self.parent.set_theme(themes[index])
        self.parent.save_config()


class PynputSignals(QObject):
    move_signal = pyqtSignal(int, int)
    click_signal = pyqtSignal(int, int, str, bool)
    scroll_signal = pyqtSignal(int, int, int, int)
    press_signal = pyqtSignal(str)
    release_signal = pyqtSignal(str)
    shortcut_signal = pyqtSignal(str)


class ListenerThread(QThread):
    def __init__(self, parent):
        super().__init__(parent)
        self.parent = parent
        self.hotkey_listener = None
        self.is_running = False

    def run(self):
        self.is_running = True
        try:
            while self.is_running:
                time.sleep(0.1)
        except Exception as e:
            self.parent.logger.error(f"监听器线程异常: {str(e)}")
            self.parent.show_error("监听器错误", f"监听器错误: {str(e)}")
            self.parent.show_windows_notification("监听器错误", f"监听器错误: {str(e)}", urgency="error")

    def update_hotkeys(self, shortcuts: Dict[str, str]):
        """全局热键：改用 Win32 RegisterHotKey（pynput 在 Qt 线程里会原生崩溃）"""
        try:
            self.stop_listener()
            import ctypes
            from ctypes import wintypes
            from PyQt5.QtCore import QTimer
            u = ctypes.windll.user32
            for hid in getattr(self, '_hot_ids', []):
                try: u.UnregisterHotKey(None, hid)
                except Exception: pass
            self._hot_ids = []
            self._hot = {}
            MODS = {'ctrl': 2, 'alt': 1, 'shift': 4}
            VK = {'f1': 0x70, 'f2': 0x71, 'f3': 0x72, 'f4': 0x73, 'f5': 0x74, 'f6': 0x75, 'f7': 0x76,
                  'f8': 0x77, 'f9': 0x78, 'f10': 0x79, 'f11': 0x7A, 'f12': 0x7B}
            hid = 0xA100
            for seq, action in (shortcuts or {}).items():
                parts = [x.strip() for x in str(seq).lower().split('+') if x.strip()]
                if not parts:
                    continue
                base = parts[-1]
                mods = 0
                for m in parts[:-1]:
                    mods |= MODS.get(m, 0)
                vk = VK.get(base) or (ord(base.upper()) if len(base) == 1 else 0)
                if not vk:
                    continue
                hid += 1
                if u.RegisterHotKey(None, hid, mods, vk):
                    self._hot[hid] = action
                    self._hot_ids.append(hid)
            self.hotkey_listener = None
            if not hasattr(self, '_hot_poll') or self._hot_poll is None:
                self._hot_poll = QTimer(self.parent)
                self._hot_poll.setInterval(80)
                self._hot_poll.timeout.connect(self._poll_hotkey)
                self._hot_poll.start()
            self.parent.logger.info(f"全局热键已注册: {list(self._hot.values())}")
        except Exception as e:
            self.parent.logger.error(f"注册全局热键失败: {str(e)}")

    def _poll_hotkey(self):
        try:
            import ctypes
            from ctypes import wintypes
            msg = wintypes.MSG()
            u = ctypes.windll.user32
            while u.PeekMessageW(ctypes.byref(msg), None, 0x0312, 0x0312, 1):
                act = getattr(self, '_hot', {}).get(msg.wParam)
                if act:
                    self.parent.pynput_signals.shortcut_signal.emit(act)
        except Exception:
            pass

    def convert_to_pynput_format(self, seq: str) -> str:
        try:
            seq = seq.lower()
            parts = seq.split('+')
            formatted_parts = []
            for part in parts:
                part = part.strip()
                if part == 'ctrl':
                    formatted_parts.append('<ctrl>')
                elif part == 'shift':
                    formatted_parts.append('<shift>')
                elif part == 'alt':
                    formatted_parts.append('<alt>')
                elif part.startswith('f') and part[1:].isdigit():
                    formatted_parts.append(f'<{part}>')
                else:
                    formatted_parts.append(part)
            return '+'.join(formatted_parts)
        except Exception as e:
            self.parent.logger.error(f"转换快捷键格式失败 ({seq}): {str(e)}")
            return ""

    def stop_listener(self):
        try:
            if getattr(self, '_hot_poll', None):
                self._hot_poll.stop(); self._hot_poll = None
            import ctypes
            for hid in getattr(self, '_hot_ids', []):
                ctypes.windll.user32.UnregisterHotKey(None, hid)
            self._hot_ids = []
        except Exception:
            pass
        if self.hotkey_listener:
            try:
                self.hotkey_listener.stop()
                self.hotkey_listener = None
                self.parent.logger.info("全局快捷键监听器已停止")
            except Exception as e:
                self.parent.logger.error(f"停止全局快捷键监听器失败: {str(e)}")

    def stop(self):
        self.is_running = False
        self.stop_listener()
        self.quit()
        self.wait()


class FloatingStopButton(QWidget):
    """脚本运行期间浮在最上层的「停止运行」按钮。

    主窗口在运行时隐藏，用户只能看到这个小方块；点击它 → 停止脚本 + 恢复主窗口。
    可拖动（避免挡住正在操作的目标窗口），拖动不算点击。
    """

    clicked = pyqtSignal()

    def __init__(self, text: str = "■ 停止运行", parent=None):
        super().__init__(parent, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setCursor(Qt.PointingHandCursor)
        self._drag_off = None
        self._press_pos = None
        self._label = QLabel(text, self)
        self._label.setAlignment(Qt.AlignCenter)
        self._label.setStyleSheet(
            'font-family:"Microsoft YaHei UI"; font-size:%dpx; font-weight:700; color:#ffffff;'
            % UI_FONT_PX)
        self.setWindowTitle(text.replace("■", "").strip() or "停止运行")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(30, 14, 30, 14)
        lay.addWidget(self._label)
        self.setStyleSheet(
            'FloatingStopButton{background:#d93a3a;border:2px solid #b52a2a;border-radius:18px;}'
            'FloatingStopButton:hover{background:#e64a4a;border-color:#c93333;}')
        # 按实际字体度量定尺寸：QSS 字号只在 polish 之后才进 fontMetrics，
        # 否则 sizeHint 用的是默认小字号 → 大字号下文字会被裁掉。
        self.ensurePolished()
        self._label.ensurePolished()
        fm = self._label.fontMetrics()
        tw = fm.boundingRect(text).width()
        th = fm.height()
        self.setFixedSize(max(300, tw + 76), max(84, th + 34))

    def move_to_default(self):
        """默认位置：主屏可用区左上角偏内，避开任务栏与窗口标题栏。"""
        scr = QApplication.primaryScreen()
        if scr is None:
            return
        geo = scr.availableGeometry()
        self.move(geo.left() + 40, geo.top() + 140)

    def mousePressEvent(self, ev):
        if ev.button() == Qt.LeftButton:
            self._drag_off = ev.globalPos() - self.frameGeometry().topLeft()
            self._press_pos = ev.globalPos()
            ev.accept()
            return
        super().mousePressEvent(ev)

    def mouseMoveEvent(self, ev):
        if self._drag_off is not None and (ev.buttons() & Qt.LeftButton):
            self.move(ev.globalPos() - self._drag_off)
            ev.accept()
            return
        super().mouseMoveEvent(ev)

    def closeEvent(self, ev):
        # 用户 Alt+F4 / 点关时：当作「停止运行」，不让按钮凭空消失导致无法中断脚本
        ev.ignore()
        self.clicked.emit()

    def mouseReleaseEvent(self, ev):
        moved = 0
        if self._press_pos is not None:
            d = ev.globalPos() - self._press_pos
            moved = abs(d.x()) + abs(d.y())
        self._drag_off = None
        self._press_pos = None
        if ev.button() == Qt.LeftButton and moved < 8:
            self.clicked.emit()          # 视为点击（拖动后松手不触发）
        ev.accept()


class MacroController(FluentWindow):
    def __init__(self):
        super().__init__()
        self.theme = 'auto'
        self.events: List[Dict[str, Any]] = []
        self.playback_thread = None
        self.listener_thread = None
        self.start_shortcut = "F1"
        self.stop_shortcut = "F2"
        self.play_shortcut = "F4"
        self.stop_play_shortcut = "F5"
        self.target_process = "全局"
        self.prevent_background_detection = True
        self.playback_mode = False
        self.windows_notification_enabled = True
        self.recording = False
        self.start_time = None
        self.mouse_listener = None
        self.keyboard_listener = None
        self.last_move_time = 0.0
        self.last_shortcut_time = 0.0
        self.is_play_key_pressed = False
        self.pynput_signals = PynputSignals()
        self.pynput_signals.move_signal.connect(self.handle_move)
        self.pynput_signals.click_signal.connect(self.handle_click)
        self.pynput_signals.scroll_signal.connect(self.handle_scroll)
        self.pynput_signals.press_signal.connect(self.handle_press)
        self.pynput_signals.release_signal.connect(self.handle_release)
        self.pynput_signals.shortcut_signal.connect(self.handle_shortcut)
        self.network_manager = QNetworkAccessManager()
        self.pressed_keys = set()
        self.mouse_controller = MouseController()
        self.keyboard_controller = KeyboardController()
        self.timer = QTimer()
        self.main_widget = None
        self.manager_widget = None
        self.editor_widget = None
        self.settings_widget = None
        self.disclaimer_widget = None
        self.tutorial_widget = None
        self.start_button = None
        self.stop_button = None
        self.save_button = None
        self.cancel_button = None
        self.play_button = None
        self.stop_playback_button = None
        self.load_button = None
        self.manager_button = None
        self.float_stop = None            # 运行期间的顶层停止按钮（懒创建）
        self._hidden_for_run = False      # 主窗是否因运行而隐藏
        self.mode_combo = None
        self.play_count_spin = None
        self.speed_spin = None
        self.time_label = None
        self.event_label = None

        self.init_logger()
        self.init_ui()
        self.init_recorder()
        self.load_config()
        self.start_global_listener()
        self.load_avatar()
        self.logger.info("应用启动")
        if not self.is_admin():
            self.show_warning("权限警告", "请以管理员权限运行以确保所有功能正常")
            self.show_windows_notification("权限警告", "请以管理员权限运行以确保所有功能正常", urgency="warning")
            self.show_prompt_notification("权限警告", "请以管理员权限运行以确保所有功能正常", icon="warning")

    def is_admin(self) -> bool:
        try:
            import ctypes
            return ctypes.windll.shell32.IsUserAnAdmin()
        except Exception:
            return False

    def init_logger(self):
        self.logger = logging.getLogger(__name__)
        self.logger.info("日志初始化")

    def save_config(self):
        config_file = os.path.join(CONFIG_DIR, 'config.json')
        try:
            config = {
                'theme': self.theme,
                'speed': self.speed_spin.value(),
                'start_shortcut': self.start_shortcut,
                'stop_shortcut': self.stop_shortcut,
                'play_shortcut': self.play_shortcut,
                'stop_play_shortcut': self.stop_play_shortcut,
                'target_process': self.target_process,
                'playback_mode': self.playback_mode,
                'prevent_background_detection': self.prevent_background_detection,
                'windows_notification_enabled': self.windows_notification_enabled
            }
            with open(config_file, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=4)
        except Exception as e:
            self.logger.error(f"保存配置失败: {str(e)}")
            self.show_error("配置错误", f"配置错误: {str(e)}")
            self.show_windows_notification("配置错误", f"配置错误: {str(e)}", urgency="error")

    def load_config(self):
        config_file = os.path.join(CONFIG_DIR, 'config.json')
        try:
            if os.path.exists(config_file):
                with open(config_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    self.theme = config.get('theme', 'auto')
                    speed = config.get('speed', 1.0)
                    self.start_shortcut = config.get('start_shortcut', 'F1')
                    self.stop_shortcut = config.get('stop_shortcut', 'F2')
                    self.play_shortcut = config.get('play_shortcut', 'F4')
                    self.stop_play_shortcut = config.get('stop_play_shortcut', 'F5')
                    self.target_process = config.get('target_process', '全局')
                    self.playback_mode = config.get('playback_mode', False)
                    self.prevent_background_detection = config.get('prevent_background_detection', True)
                    self.windows_notification_enabled = config.get('windows_notification_enabled', True)
                    self.speed_spin.setValue(speed)
                    self.update_settings(
                        self.start_shortcut,
                        self.stop_shortcut,
                        self.play_shortcut,
                        self.stop_play_shortcut,
                        self.target_process,
                        self.playback_mode
                    )
                self.set_theme(self.theme)
        except Exception as e:
            self.logger.error(f"加载配置失败: {str(e)}")
            self.show_error("配置错误", f"配置错误: {str(e)}")
            self.show_windows_notification("配置错误", f"配置错误: {str(e)}", urgency="error")

    def set_theme(self, theme: str):
        self.theme = theme
        if theme == 'auto':
            setTheme(Theme.LIGHT)
        elif theme == 'light':
            setTheme(Theme.LIGHT)
        elif theme == 'dark':
            setTheme(Theme.LIGHT)
        for widget in [self.main_widget, self.manager_widget, self.editor_widget,
                       self.settings_widget, self.disclaimer_widget, self.tutorial_widget]:
            if widget:
                widget.setStyleSheet("")

    def load_avatar(self):
        return   # 头像已移除（避免悬浮图片遮挡界面）
        url = ""
        request = QNetworkRequest(QtCore.QUrl(url))
        reply = self.network_manager.get(request)
        reply.finished.connect(lambda: self.on_avatar_loaded(reply))

    def on_avatar_loaded(self, reply: QNetworkReply):
        try:
            data = reply.readAll()
            pixmap = QPixmap()
            pixmap.loadFromData(data)
            if not pixmap.isNull() and self.disclaimer_widget:
                self.disclaimer_widget.avatar_label.setPixmap(
                    pixmap.scaled(100, 100, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            else:
                self.logger.warning("头像加载失败: 数据无效或关于页面未初始化")
        except Exception as e:
            self.logger.error(f"头像加载失败: {str(e)}")
        reply.deleteLater()

    def init_ui(self):
        self.setWindowTitle("AI键鼠小助手")
        self.resize(UI_WIN_W, UI_WIN_H)
        _apply_brand_style(self)          # 亮色 + 大字号（字号基线见 UI_FONT_PX）
        # 大字号下内容会超出窗口高度 → 主页放滚动容器，保证任何 DPI 下都能看全
        self.main_widget = QScrollArea()
        self.main_widget.setObjectName("MainInterface")
        self.main_widget.setWidgetResizable(True)
        self.main_widget.setFrameShape(QFrame.NoFrame)
        self.main_widget.setStyleSheet("QScrollArea{background:transparent;border:none;}")
        main_inner = QWidget()
        main_inner.setStyleSheet("background:transparent;")
        self.main_widget.setWidget(main_inner)
        main_layout = QVBoxLayout(main_inner)
        main_layout.setAlignment(Qt.AlignTop)
        main_layout.setContentsMargins(4, 4, 4, 4)
        main_layout.setSpacing(UI_GAP)

        # 运行控制卡片（用户要求：放在录制控制上方）
        playback_card = CardWidget()
        playback_layout = QVBoxLayout(playback_card)
        playback_layout.setContentsMargins(20, 14, 20, 14)
        playback_layout.setSpacing(10)
        self.playback_card_title = SubtitleLabel("运行控制")
        playback_layout.addWidget(self.playback_card_title)

        play_control_layout = QHBoxLayout()
        play_control_layout.setSpacing(10)
        self.play_button = PrimaryPushButton(f"运行脚本 ({self.play_shortcut})", icon=FluentIcon.PLAY)
        self.stop_playback_button = PushButton(f"停止运行 ({self.stop_play_shortcut})", icon=FluentIcon.CANCEL)
        self.load_button = PushButton("加载脚本", icon=FluentIcon.FOLDER)
        play_control_layout.addWidget(self.play_button)
        play_control_layout.addWidget(self.stop_playback_button)
        play_control_layout.addWidget(self.load_button)
        playback_layout.addLayout(play_control_layout)

        settings_layout = QHBoxLayout()
        settings_layout.setSpacing(10)
        self.play_count_label = BodyLabel("运行次数")
        self.play_count_spin = SpinBox()
        self.play_count_spin.setRange(1, 100)
        self.play_count_spin.setValue(1)
        self.speed_label = BodyLabel("运行速度 (x)")
        self.speed_spin = QDoubleSpinBox()
        self.speed_spin.setRange(0.01, 1000)
        self.speed_spin.setValue(1.0)
        self.speed_spin.setSingleStep(0.1)
        self.speed_spin.setKeyboardTracking(True)
        self.speed_spin.valueChanged.connect(self.validate_speed)
        self.play_count_spin.setFixedWidth(170)
        self.speed_spin.setFixedWidth(190)
        settings_layout.addWidget(self.play_count_label)
        settings_layout.addWidget(self.play_count_spin)
        settings_layout.addSpacing(34)
        settings_layout.addWidget(self.speed_label)
        settings_layout.addWidget(self.speed_spin)
        settings_layout.addStretch()
        playback_layout.addLayout(settings_layout)
        main_layout.addWidget(playback_card)

        # 录制控制卡片
        recording_card = CardWidget()
        recording_layout = QVBoxLayout(recording_card)
        recording_layout.setContentsMargins(20, 14, 20, 14)
        recording_layout.setSpacing(10)
        self.recording_card_title = SubtitleLabel("录制控制")
        recording_layout.addWidget(self.recording_card_title)

        mode_layout = QHBoxLayout()
        self.mode_label = BodyLabel("录制模式")
        self.mode_combo = ComboBox()
        self.mode_combo.addItems(["仅鼠标", "仅键盘", "鼠标和键盘"])
        self.mode_combo.setCurrentIndex(2)
        self.mode_combo.setMaximumWidth(420)
        mode_layout.addWidget(self.mode_label)
        mode_layout.addWidget(self.mode_combo)
        mode_layout.addStretch()
        recording_layout.addLayout(mode_layout)

        # 大字号下 4 个按钮排一行会顶出卡片 → 拆成两行（开始/停止，保存/取消）
        self.start_button = PrimaryPushButton(f"开始录制 ({self.start_shortcut})", icon=FluentIcon.PLAY)
        self.stop_button = PushButton(f"停止录制 ({self.stop_shortcut})", icon=FluentIcon.CANCEL)
        self.save_button = PushButton("保存录制", icon=FluentIcon.SAVE)
        self.cancel_button = PushButton("取消录制", icon=FluentIcon.CANCEL)
        control_row1 = QHBoxLayout()
        control_row1.setSpacing(10)
        control_row1.addWidget(self.start_button)
        control_row1.addWidget(self.stop_button)
        recording_layout.addLayout(control_row1)
        control_row2 = QHBoxLayout()
        control_row2.setSpacing(10)
        control_row2.addWidget(self.save_button)
        control_row2.addWidget(self.cancel_button)
        recording_layout.addLayout(control_row2)
        main_layout.addWidget(recording_card)

        # 管理脚本按钮
        self.manager_button = PrimaryPushButton("管理脚本", icon=FluentIcon.FOLDER)
        self.manager_button.clicked.connect(self.show_macro_manager)
        manager_row = QHBoxLayout()
        self.manager_button.setMaximumWidth(520)
        manager_row.addWidget(self.manager_button)
        manager_row.addStretch()
        main_layout.addLayout(manager_row)

        # 状态卡片（用户要求：放在「管理脚本」下方）
        status_card = CardWidget()
        status_layout = QVBoxLayout(status_card)
        status_layout.setContentsMargins(20, 14, 20, 14)
        status_layout.setSpacing(10)
        self.status_card_title = SubtitleLabel("状态")
        self.author_label = BodyLabel("")
        self.author_label.hide()
        status_info_layout = QHBoxLayout()
        status_info_layout.setSpacing(12)
        self.time_label = BodyLabel("录制时间  0.0s")
        self.event_label = BodyLabel("事件数  0")
        for _lb in (self.time_label, self.event_label):
            _chip = QFrame()
            _chip.setObjectName("StatChip")
            _cl = QHBoxLayout(_chip)
            _cl.setContentsMargins(20, 8, 20, 8)
            _cl.addWidget(_lb)
            status_info_layout.addWidget(_chip)
        status_info_layout.addStretch()
        status_layout.addWidget(self.status_card_title)
        status_layout.addWidget(self.author_label)
        status_layout.addLayout(status_info_layout)
        main_layout.addWidget(status_card)

        # 一行提示（新交互说明）：不占卡片高度，避免主页出现滚动条
        tip_line = BodyLabel("提示：运行脚本后主窗口会自动隐藏，桌面只留红色「■ 停止运行」按钮，"
                             "点它即停止并回到本窗口（也可按 F5）。")
        tip_line.setWordWrap(True)
        tip_line.setObjectName("DimLabel")
        main_layout.addSpacing(2)
        main_layout.addWidget(tip_line)

        # 初始化其他页面
        self.disclaimer_widget = DisclaimerWidget(self)
        self.disclaimer_widget.setObjectName("DisclaimerInterface")
        self.tutorial_widget = TutorialWidget(self)
        self.tutorial_widget.setObjectName("TutorialWidget")
        self.settings_widget = SettingsWidget(self)
        self.settings_widget.setObjectName("SettingsInterface")
        self.editor_widget = MacroEditor(self)
        self.editor_widget.setObjectName("EditorInterface")
        self.manager_widget = MacroManager(self)
        self.manager_widget.setObjectName("ManagerInterface")

        # 设置初始按钮状态
        self.stop_button.setEnabled(False)
        self.save_button.setEnabled(False)
        self.cancel_button.setEnabled(False)
        self.stop_playback_button.setEnabled(False)

        # 连接信号
        self.start_button.clicked.connect(self.start_recording)
        self.stop_button.clicked.connect(self.stop_recording)
        self.save_button.clicked.connect(self.save_recording)
        self.cancel_button.clicked.connect(self.cancel_recording)
        self.play_button.clicked.connect(self.start_playback)
        self.stop_playback_button.clicked.connect(self.stop_playback)
        self.load_button.clicked.connect(self.load_macro)

        # 导航栏
        self.addSubInterface(self.main_widget, FluentIcon.HOME, "主页")
        self.addSubInterface(self.manager_widget, FluentIcon.FOLDER, "脚本管理")
        self.addSubInterface(self.editor_widget, FluentIcon.EDIT, "编辑脚本")
        self.addSubInterface(self.tutorial_widget, FluentIcon.BOOK_SHELF, "使用教程",
                             position=NavigationItemPosition.BOTTOM)
        self.addSubInterface(self.settings_widget, FluentIcon.SETTING, "设置", position=NavigationItemPosition.BOTTOM)
        self.addSubInterface(self.disclaimer_widget, FluentIcon.INFO, "关于", position=NavigationItemPosition.BOTTOM)

        # 大字号下导航只显示图标 → 放宽展开宽度并默认展开，让栏目名可见
        try:
            self.navigationInterface.setExpandWidth(300)
            self.navigationInterface.expand(useAni=False)
        except Exception:
            pass

    # ---------------- 运行期浮窗（隐藏主窗，只留顶层停止按钮） ----------------
    def _ensure_float_stop(self):
        if self.float_stop is None:
            self.float_stop = FloatingStopButton()
            self.float_stop.clicked.connect(self._on_float_stop_clicked)
        return self.float_stop

    def _show_float_stop(self):
        try:
            fb = self._ensure_float_stop()
            fb.move_to_default()
            fb.show()
            fb.raise_()
            self._hidden_for_run = True
            self.hide()                       # 主窗让位：脚本要操作的是目标软件
            self.logger.info("运行开始：主窗口隐藏，显示顶层停止按钮")
        except Exception as e:
            self.logger.error(f"显示浮动停止按钮失败: {e}")

    def _hide_float_stop(self, restore: bool = True):
        try:
            if self.float_stop is not None:
                self.float_stop.hide()
        except Exception as e:
            self.logger.error(f"隐藏浮动停止按钮失败: {e}")
        if restore and self._hidden_for_run:
            self._hidden_for_run = False
            try:
                self.showNormal()
                self.raise_()
                self.activateWindow()
                self.logger.info("运行结束：主窗口已恢复")
            except Exception as e:
                self.logger.error(f"恢复主窗口失败: {e}")

    def _on_float_stop_clicked(self):
        self.logger.info("浮动按钮：用户请求停止运行")
        try:
            self.stop_playback()
        except Exception as e:
            self.logger.error(f"浮动按钮停止运行失败: {e}")
        finally:
            self._hide_float_stop(True)

    def validate_speed(self, value: float):
        if value <= 0:
            self.speed_spin.setValue(0.01)
            self.show_warning("无效速度", "运行速度必须为正数")
            self.show_windows_notification("无效速度", "运行速度必须为正数", urgency="warning")

    def init_recorder(self):
        self.recording = False
        self.start_time = None
        self.mouse_controller = MouseController()
        self.keyboard_controller = KeyboardController()
        self.mouse_listener = None
        self.keyboard_listener = None
        self.timer.timeout.connect(self.update_status)
        self.last_move_time = 0

    def start_global_listener(self):
        if self.listener_thread:
            self.listener_thread.stop()
            self.listener_thread.wait()
        self.listener_thread = ListenerThread(self)
        shortcuts = {
            self.start_shortcut: "start_record",
            self.stop_shortcut: "stop_record",
            self.play_shortcut: "play_macro",
            self.stop_play_shortcut: "stop_play"
        }
        self.listener_thread.start()
        self.listener_thread.update_hotkeys(shortcuts)
        self.logger.info("全局键盘监听器启动")

    def show_windows_notification(self, title: str, message: str, duration: int = 5, urgency: str = "normal"):
        if not self.windows_notification_enabled:
            self.logger.debug("Windows 通知已禁用")
            return

        def send_notification():
            try:
                self.logger.debug(f"尝试发送 Windows 通知: {title} - {message}")
                toast = Notification(
                    app_id="AI键鼠小助手",
                    title=title,
                    msg=message,
                    duration="short" if duration <= 5 else "long"
                )

                # 根据紧急程度自定义声音
                sound = {
                    "normal": audio.Default,
                    "warning": audio.Mail,
                    "error": audio.SMS,
                    "success": audio.Reminder
                }.get(urgency, audio.Default)
                toast.set_audio(sound, loop=False)

                # 添加操作按钮
                toast.add_actions("查看帮助", "")

                toast.show()
                self.logger.info(f"Windows 通知发送成功: {title}")
            except Exception as e:
                self.logger.error(f"发送 Windows 通知失败: {str(e)}")
                # 如果通知失败，使用应用内通知作为后备
                if urgency == "success":
                    InfoBar.success(title, message, position=InfoBarPosition.TOP_RIGHT, duration=5000, parent=self)
                elif urgency == "warning":
                    InfoBar.warning(title, message, position=InfoBarPosition.TOP_RIGHT, duration=5000, parent=self)
                elif urgency == "error":
                    InfoBar.error(title, message, position=InfoBarPosition.TOP_RIGHT, duration=5000, parent=self)
                else:
                    InfoBar.info(title, message, position=InfoBarPosition.TOP_RIGHT, duration=5000, parent=self)

        threading.Thread(target=send_notification, daemon=True).start()

    def show_prompt_notification(self, title: str, message: str, icon: str = "information",
                                 buttons: list = ["Ok"]) -> str:
        """
        显示模态提示弹窗，使用 QMessageBox。

        参数:
            title (str): 对话框标题
            message (str): 对话框消息
            icon (str): 图标类型 ("information", "warning", "critical", "question")
            buttons (list): 按钮标签列表 (如 ["Ok", "Cancel"])

        返回:
            str: 点击的按钮文本，若无匹配则返回 None
        """
        msg_box = QMessageBox(self)
        msg_box.setWindowTitle(title)
        msg_box.setText(message)

        # 设置图标
        icon_map = {
            "information": QMessageBox.Information,
            "warning": QMessageBox.Warning,
            "critical": QMessageBox.Critical,
            "question": QMessageBox.Question
        }
        msg_box.setIcon(icon_map.get(icon, QMessageBox.Information))

        # 添加按钮
        button_map = {}
        for btn_text in buttons:
            if btn_text.lower() == "ok":
                btn = msg_box.addButton(QMessageBox.Ok)
            elif btn_text.lower() == "cancel":
                btn = msg_box.addButton(QMessageBox.Cancel)
            else:
                btn = msg_box.addButton(btn_text, QMessageBox.ActionRole)
            button_map[btn_text] = btn

        msg_box.exec_()

        # 返回点击的按钮文本
        clicked_button = msg_box.clickedButton()
        for text, btn in button_map.items():
            if btn == clicked_button:
                return text
        return None

    def handle_shortcut(self, action: str):
        if not self.is_target_process_active():
            return
        current_time = time.time()
        if current_time - self.last_shortcut_time < 0.1:
            return
        self.last_shortcut_time = current_time
        if action == "start_record" and not self.recording:
            QApplication.postEvent(self, QEvent(QEvent.User))
            self.logger.info("触发开始录制快捷键")
        elif action == "stop_record" and self.recording:
            QApplication.postEvent(self, QEvent(QEvent.User + 1))
            self.logger.info("触发停止录制快捷键")
        elif action == "play_macro" and not self.recording:
            if self.playback_mode:
                if not self.is_play_key_pressed:
                    self.is_play_key_pressed = True
                    if not self.playback_thread or not self.playback_thread.isRunning():
                        QApplication.postEvent(self, QEvent(QEvent.User + 2))
                        self.logger.info("触发运行脚本快捷键 (释放模式 - 开始)")
            else:
                if not self.playback_thread or not self.playback_thread.isRunning():
                    QApplication.postEvent(self, QEvent(QEvent.User + 2))
                    self.logger.info("触发运行脚本快捷键 (开关模式)")
        elif action == "stop_play":
            if self.playback_mode:
                if self.is_play_key_pressed:
                    self.is_play_key_pressed = False
                    if self.playback_thread and self.playback_thread.isRunning():
                        QApplication.postEvent(self, QEvent(QEvent.User + 3))
                        self.logger.info("触发停止运行快捷键 (释放模式)")
            else:
                if self.playback_thread and self.playback_thread.isRunning():
                    QApplication.postEvent(self, QEvent(QEvent.User + 3))
                    self.logger.info("触发停止运行快捷键 (开关模式)")

    def is_target_process_active(self) -> bool:
        if self.target_process == "全局":
            return True
        try:
            hwnd = win32gui.GetForegroundWindow()
            if not hwnd:
                return False
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            proc = psutil.Process(pid)
            return proc.name().lower() == self.target_process.lower()
        except (psutil.NoSuchProcess, psutil.AccessDenied, Exception) as e:
            self.logger.debug(f"检查进程失败: {str(e)}")
            return False

    def update_settings(self, start_seq: str, stop_seq: str, play_seq: str, stop_play_seq: str,
                        process_name: str, playback_mode: bool):
        try:
            self.start_shortcut = start_seq
            self.stop_shortcut = stop_seq
            self.play_shortcut = play_seq
            self.stop_play_shortcut = stop_play_seq
            self.target_process = process_name
            self.playback_mode = playback_mode
            shortcuts = {
                start_seq: "start_record",
                stop_seq: "stop_record",
                play_seq: "play_macro",
                stop_play_seq: "stop_play"
            }
            if self.listener_thread:
                self.listener_thread.update_hotkeys(shortcuts)
            self.start_button.setText(f"开始录制 ({self.start_shortcut})")
            self.stop_button.setText(f"停止录制 ({self.stop_shortcut})")
            self.play_button.setText(f"运行脚本 ({self.play_shortcut})")
            self.stop_playback_button.setText(f"停止运行 ({self.stop_play_shortcut})")
            self.logger.info(
                f"更新设置: 开始={start_seq}, 停止={stop_seq}, 运行={play_seq}, 停止运行={stop_play_seq}, "
                f"进程={process_name}, 运行模式={'释放' if playback_mode else '开关'}")
        except Exception as e:
            self.logger.error(f"更新设置失败: {str(e)}")
            raise ValueError(f"错误: {str(e)}")

    def customEvent(self, event: QEvent):
        if event.type() == QEvent.User:
            self.start_recording()
        elif event.type() == QEvent.User + 1:
            self.stop_recording()
        elif event.type() == QEvent.User + 2:
            self.start_playback()
        elif event.type() == QEvent.User + 3:
            self.stop_playback()

    def update_status(self):
        if self.recording:
            elapsed = time.time() - self.start_time
            self.time_label.setText(f"录制时间: {elapsed:.1f}s")
            self.event_label.setText(f"事件数: {len(self.events)}")
            if elapsed > 300:
                self.stop_recording()
                self.show_info("超时", "达到最大录制时间 (5分钟)")
                self.show_windows_notification("超时", "达到最大录制时间 (5分钟)", urgency="warning")
                self.show_prompt_notification("超时", "达到最大录制时间 (5分钟)", icon="warning")

    def start_recording(self):
        if self.recording:
            return
        self.recording = True
        self.events = []
        self.start_time = time.time()
        self.pressed_keys.clear()
        self.timer.start(100)
        mode = self.mode_combo.currentIndex()
        try:
            if mode in [0, 2]:  # 鼠标或两者
                self.mouse_listener = mouse.Listener(
                    on_move=lambda x, y: self.pynput_signals.move_signal.emit(x, y),
                    on_click=lambda x, y, button, pressed: self.pynput_signals.click_signal.emit(x, y, str(button),
                                                                                                 pressed),
                    on_scroll=lambda x, y, dx, dy: self.pynput_signals.scroll_signal.emit(x, y, dx, dy)
                )
                self.mouse_listener.start()
                self.logger.info("鼠标监听器启动")
            if mode in [1, 2]:  # 键盘或两者
                self.keyboard_listener = KeyboardListener(
                    on_press=lambda key: self.pynput_signals.press_signal.emit(str(key)),
                    on_release=lambda key: self.pynput_signals.release_signal.emit(str(key))
                )
                self.keyboard_listener.start()
                self.logger.info("键盘监听器启动")
        except Exception as e:
            self.recording = False
            self.show_error("监听器错误", f"监听器错误: {str(e)}")
            self.show_windows_notification("监听器错误", f"监听器错误: {str(e)}", urgency="error")
            self.show_prompt_notification("监听器错误", f"监听器错误: {str(e)}", icon="critical")
            return
        self.start_button.setEnabled(False)
        self.stop_button.setEnabled(True)
        self.save_button.setEnabled(False)
        self.cancel_button.setEnabled(True)
        self.play_button.setEnabled(False)
        self.load_button.setEnabled(False)
        self.manager_button.setEnabled(False)
        mode_text = ["仅鼠标", "仅键盘", "鼠标和键盘"][mode]
        self.show_success("开始录制", f"以 {mode_text} 模式开始录制")
        self.show_windows_notification("开始录制", f"以 {mode_text} 模式开始录制", urgency="success")
        self.logger.info(f"开始录制，模式: {mode_text}")

    def stop_recording(self):
        if not self.recording:
            return
        self.recording = False
        self.timer.stop()
        try:
            if self.mouse_listener:
                self.mouse_listener.stop()
                self.mouse_listener = None
                self.logger.info("鼠标监听器停止")
        except Exception as e:
            self.logger.error(f"停止鼠标监听器失败: {str(e)}")
        try:
            if self.keyboard_listener:
                self.keyboard_listener.stop()
                self.keyboard_listener = None
                self.logger.info("键盘监听器停止")
        except Exception as e:
            self.logger.error(f"停止键盘监听器失败: {str(e)}")
        self.start_button.setEnabled(True)
        self.stop_button.setEnabled(False)
        self.save_button.setEnabled(True)
        self.cancel_button.setEnabled(True)
        self.play_button.setEnabled(True)
        self.load_button.setEnabled(True)
        self.manager_button.setEnabled(True)
        self.show_info("录制停止", "请保存或取消录制")
        self.show_windows_notification("录制停止", "请保存或取消录制", urgency="normal")
        if len(self.events) > 100:  # 如果事件过多则警告
            self.show_prompt_notification("警告", "录制事件过多，可能影响性能", icon="warning")
        self.logger.info("录制停止")

    def handle_move(self, x: int, y: int):
        if self.recording and self.is_target_process_active():
            current_time = time.time()
            if current_time - self.last_move_time >= 0.05:
                self.events.append({
                    "type": "move",
                    "x": x,
                    "y": y,
                    "time": current_time - self.start_time
                })
                self.last_move_time = current_time

    def handle_click(self, x: int, y: int, button: str, pressed: bool):
        if self.recording and self.is_target_process_active():
            self.events.append({
                "type": "click",
                "x": x,
                "y": y,
                "button": button,
                "pressed": pressed,
                "time": time.time() - self.start_time
            })

    def handle_scroll(self, x: int, y: int, dx: int, dy: int):
        if self.recording and self.is_target_process_active():
            self.events.append({
                "type": "scroll",
                "x": x,
                "y": y,
                "dx": dx,
                "dy": dy,
                "time": time.time() - self.start_time
            })

    def handle_press(self, key: str):
        if self.recording and self.is_target_process_active():
            key_str = key.lower().replace("key.", "").replace("'", "")
            if key_str in ['ctrl_l', 'ctrl_r']:
                key_str = 'ctrl'
            elif key_str in ['shift_l', 'shift_r']:
                key_str = 'shift'
            elif key_str in ['alt_l', 'alt_r']:
                key_str = 'alt'
            shortcut_keys = {self.start_shortcut.lower(), self.stop_shortcut.lower(),
                             self.play_shortcut.lower(), self.stop_play_shortcut.lower()}
            if key_str not in shortcut_keys and key_str not in self.pressed_keys:
                self.pressed_keys.add(key_str)
                self.events.append({
                    "type": "key_press",
                    "key": key,
                    "time": time.time() - self.start_time
                })

    def handle_release(self, key: str):
        if self.recording and self.is_target_process_active():
            key_str = key.lower().replace("key.", "").replace("'", "")
            if key_str in ['ctrl_l', 'ctrl_r']:
                key_str = 'ctrl'
            elif key_str in ['shift_l', 'shift_r']:
                key_str = 'shift'
            elif key_str in ['alt_l', 'alt_r']:
                key_str = 'alt'
            shortcut_keys = {self.start_shortcut.lower(), self.stop_shortcut.lower(),
                             self.play_shortcut.lower(), self.stop_play_shortcut.lower()}
            if key_str not in shortcut_keys:
                self.pressed_keys.discard(key_str)
                self.events.append({
                    "type": "key_release",
                    "key": key,
                    "time": time.time() - self.start_time
                })

    def save_recording(self):
        if not self.events:
            self.show_warning("无内容", "未录制任何操作")
            self.show_windows_notification("无内容", "未录制任何操作", urgency="warning")
            self.show_prompt_notification("无内容", "未录制任何操作", icon="warning")
            return
        file_name, _ = QFileDialog.getSaveFileName(self, "保存录制", MACRO_DIR, "JSON Files (*.json)")
        if file_name:
            try:
                with open(file_name, 'w', encoding='utf-8') as f:
                    json.dump(self.events, f, indent=4, ensure_ascii=False)
                self.show_success("成功", f"脚本已保存至 {file_name}")
                self.show_windows_notification("成功", f"脚本已保存至 {file_name}", urgency="success")
                self.logger.info(f"脚本保存至 {file_name}")
                self.reset_ui()
            except Exception as e:
                self.show_error("保存失败", f"保存失败: {str(e)}")
                self.show_windows_notification("保存失败", f"保存失败: {str(e)}", urgency="error")
                self.show_prompt_notification("保存失败", f"保存失败: {str(e)}", icon="critical")
                self.logger.error(f"保存脚本失败: {str(e)}")

    def cancel_recording(self):
        self.events = []
        self.reset_ui()
        self.show_info("已取消", "录制已丢弃")
        self.show_windows_notification("已取消", "录制已丢弃", urgency="normal")
        self.logger.info("录制取消")

    def reset_ui(self):
        self.start_button.setEnabled(True)
        self.stop_button.setEnabled(False)
        self.save_button.setEnabled(False)
        self.cancel_button.setEnabled(False)
        self.play_button.setEnabled(True)
        self.load_button.setEnabled(True)
        self.manager_button.setEnabled(True)
        self.time_label.setText("录制时间: 0.0s")
        self.event_label.setText("事件数: 0")

    def load_macro(self):
        file_name, _ = QFileDialog.getOpenFileName(self, "加载脚本", MACRO_DIR, "JSON Files (*.json)")
        if file_name:
            try:
                with open(file_name, 'r', encoding='utf-8') as f:
                    self.events = json.load(f)
                self.show_success("成功", f"已从 {file_name} 加载脚本")
                self.show_windows_notification("成功", f"已从 {file_name} 加载脚本", urgency="success")
                self.logger.info(f"从 {file_name} 加载脚本")
                self.editor_widget.load_events()
            except Exception as e:
                self.show_error("加载失败", f"加载失败: {str(e)}")
                self.show_windows_notification("加载失败", f"加载失败: {str(e)}", urgency="error")
                self.show_prompt_notification("加载失败", f"加载失败: {str(e)}", icon="critical")
                self.logger.error(f"加载脚本失败: {str(e)}")

    def start_playback(self):
        if not self.events:
            self.show_warning("无脚本", "未加载任何脚本")
            self.show_windows_notification("无脚本", "未加载任何脚本", urgency="warning")
            self.show_prompt_notification("无脚本", "未加载任何脚本", icon="warning")
            return
        if self.playback_thread and self.playback_thread.isRunning():
            self.show_warning("正在运行", "脚本正在运行")
            self.show_windows_notification("正在运行", "脚本正在运行", urgency="warning")
            self.show_prompt_notification("正在运行", "脚本正在运行", icon="warning")
            return
        self.playback_thread = PlaybackThread(self)
        self.playback_thread.finished.connect(self.on_playback_finished)
        self.playback_thread.interrupted.connect(self.on_playback_interrupted)
        self.playback_thread.error.connect(self.on_playback_error)
        self.playback_thread.start()
        self._show_float_stop()           # 隐藏主窗 + 顶层停止按钮
        self.play_button.setEnabled(False)
        self.stop_playback_button.setEnabled(not self.playback_mode)
        self.manager_button.setEnabled(False)
        self.show_info("开始运行", f"正在以 {self.speed_spin.value()}x 速度运行脚本")
        self.show_windows_notification("开始运行", f"正在以 {self.speed_spin.value()}x 速度运行脚本", urgency="success")
        self.logger.info(
            f"开始运行，重复: {self.play_count_spin.value()} 次，速度: {self.speed_spin.value()}x，"
            f"模式: {'释放' if self.playback_mode else '开关'}"
        )

    def stop_playback(self):
        if self.playback_thread and self.playback_thread.isRunning():
            self.playback_thread.stop()
            self.playback_thread.wait()
            self.on_playback_interrupted()

    def on_playback_finished(self):
        self._hide_float_stop(True)
        self.play_button.setEnabled(True)
        self.stop_playback_button.setEnabled(False)
        self.manager_button.setEnabled(True)
        self.playback_thread = None
        self.is_play_key_pressed = False
        self.show_success("运行完成", "脚本运行完成")
        self.show_windows_notification("运行完成", "脚本运行完成", urgency="success")
        self.logger.info("运行完成")

    def on_playback_interrupted(self):
        self._hide_float_stop(True)
        self.play_button.setEnabled(True)
        self.stop_playback_button.setEnabled(False)
        self.manager_button.setEnabled(True)
        self.playback_thread = None
        self.is_play_key_pressed = False
        self.show_warning("运行中断", "用户中断了运行")
        self.logger.info("运行中断")

    def on_playback_error(self, error_msg: str):
        self._hide_float_stop(True)
        self.play_button.setEnabled(True)
        self.stop_playback_button.setEnabled(False)
        self.manager_button.setEnabled(True)
        self.playback_thread = None
        self.is_play_key_pressed = False
        self.show_error("运行错误", f"运行错误: {error_msg}")
        self.show_windows_notification("运行错误", f"运行错误: {error_msg}", urgency="error")
        self.show_prompt_notification("运行错误", f"运行错误: {error_msg}", icon="critical")
        self.logger.error(f"运行错误: {error_msg}")

    def show_macro_manager(self):
        self.stackedWidget.setCurrentWidget(self.manager_widget)
        self.manager_widget.load_macros()

    def show_success(self, title: str, content: str):
        InfoBar.success(title, content, position=InfoBarPosition.TOP_RIGHT, duration=3000, parent=self)

    def show_info(self, title: str, content: str):
        InfoBar.info(title, content, position=InfoBarPosition.TOP_RIGHT, duration=3000, parent=self)

    def show_warning(self, title: str, content: str):
        InfoBar.warning(title, content, position=InfoBarPosition.TOP_RIGHT, duration=3000, parent=self)

    def show_error(self, title: str, content: str):
        InfoBar.error(title, content, position=InfoBarPosition.TOP_RIGHT, duration=3000, parent=self)

    def closeEvent(self, event: QEvent):
        if self.recording:
            result = self.show_prompt_notification(
                "确认退出",
                "正在录制，是否退出？",
                icon="question",
                buttons=["Yes", "No"]
            )
            if result == "Yes":
                self.stop_recording()
            else:
                event.ignore()
                return
        if self.playback_thread and self.playback_thread.isRunning():
            result = self.show_prompt_notification(
                "确认退出",
                "正在运行，是否退出？",
                icon="question",
                buttons=["Yes", "No"]
            )
            if result == "Yes":
                self.stop_playback()
            else:
                event.ignore()
                return
        try:
            if self.listener_thread:
                self.listener_thread.stop()
                self.logger.info("全局键盘监听器停止")
        except Exception as e:
            self.logger.error(f"停止全局监听器失败: {str(e)}")
        event.accept()
        self.logger.info("应用关闭")


def _apply_brand_style(win):
    """亮色主题 + 大字号 + 统一的按钮/表格/滚动条视觉（尺寸全部来自 UI_* 令牌）"""
    try:
        from PyQt5.QtGui import QFont
        from PyQt5.QtWidgets import QApplication
        try:
            from qfluentwidgets import setTheme, Theme
            setTheme(Theme.LIGHT)
        except Exception:
            pass
        QApplication.instance().setFont(QFont("Microsoft YaHei UI", max(9, UI_FONT_PX - 22)))
        win.setStyleSheet(f"""
            * {{ font-family: "Microsoft YaHei UI"; font-size: {UI_FONT_PX}px; color: #1f2430; }}
            SubtitleLabel {{ font-size: {UI_FONT_SUB_PX}px; font-weight: 700; color: #1a1f28; }}
            TitleLabel {{ font-size: {UI_FONT_TITLE_PX}px; font-weight: 700; color: #12161d; }}
            BodyLabel {{ font-size: {UI_FONT_PX}px; color: #21262f; }}
            StrongBodyLabel {{ font-size: {UI_FONT_PX}px; font-weight: 600; color: #12161d; }}
            #DimLabel {{ color: #6b7382; font-size: {UI_FONT_SMALL_PX}px; }}
            #FormLabel {{ color: #333c4c; }}
            #RowBtn {{ min-height: 40px; padding: 2px 12px; font-size: {UI_FONT_SMALL_PX}px;
                      border-radius: 10px; }}

            QPushButton {{ min-height: {UI_BTN_MIN_H}px; padding: 6px 22px; border-radius: 12px;
                          background: #f2f5fb; border: 1px solid #dbe2ef;
                          color: #1f2430; font-size: {UI_FONT_PX}px; }}
            QPushButton:hover {{ background: #e8efff; border-color: #a9c4f7; }}
            QPushButton:pressed {{ background: #d9e5fb; }}
            QPushButton:disabled {{ color: #a2a9b6; background: #f6f7fa; border-color: #e8ecf3; }}
            PrimaryPushButton {{ min-height: {UI_BTN_MIN_H}px; font-size: {UI_FONT_PX}px;
                                border-radius: 12px; font-weight: 600; }}

            QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QTextEdit, QKeySequenceEdit {{
                min-height: {UI_INPUT_MIN_H}px; padding: 4px 14px; border-radius: 10px;
                background: #ffffff; border: 1px solid #dbe2ef; color: #1f2430;
                font-size: {UI_FONT_PX}px; }}
            QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QKeySequenceEdit:focus {{
                border-color: #7aa7f8; }}
            QSpinBox::up-button, QSpinBox::down-button,
            QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{ width: 30px; }}

            QTableWidget {{ background: #ffffff; alternate-background-color: #f7f9fd;
                           border: 1px solid #e6ecf6; border-radius: 12px;
                           font-size: {UI_FONT_SMALL_PX}px; color: #1f2430;
                           selection-background-color: #e4edff; selection-color: #12161d;
                           gridline-color: transparent; }}
            QTableWidget::item {{ padding: 6px 10px; border: none; }}
            QTableWidget::item:selected {{ background: #e4edff; color: #12161d; }}
            QHeaderView::section {{ font-size: {UI_FONT_SMALL_PX}px; font-weight: 600;
                                   padding: 8px 10px; background: #f1f5fc; color: #465063;
                                   border: none; border-bottom: 1px solid #e2e9f4; }}
            QTableCornerButton::section {{ background: #f1f5fc; border: none; }}

            QScrollBar:vertical {{ background: transparent; width: 14px; margin: 4px 2px 4px 2px; }}
            QScrollBar::handle:vertical {{ background: #ccd6e6; border-radius: 5px; min-height: 40px; }}
            QScrollBar::handle:vertical:hover {{ background: #a9b8d1; }}
            QScrollBar:horizontal {{ background: transparent; height: 14px; margin: 2px 4px; }}
            QScrollBar::handle:horizontal {{ background: #ccd6e6; border-radius: 5px; min-width: 40px; }}
            QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
            QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

            QCheckBox {{ font-size: {UI_FONT_PX}px; color: #21262f; spacing: 10px; }}
            QCheckBox::indicator {{ width: 28px; height: 28px; border-radius: 8px;
                                   border: 2px solid #c8d3e6; background: #ffffff; }}
            QCheckBox::indicator:checked {{ background: #4f7ff0; border-color: #4f7ff0; }}

            QMenu {{ background: #ffffff; border: 1px solid #e2e9f4; border-radius: 10px; padding: 6px; }}
            QMenu::item {{ padding: 8px 26px; border-radius: 8px; font-size: {UI_FONT_SMALL_PX}px; }}
            QMenu::item:selected {{ background: #eaf0ff; }}
            QToolTip {{ background: #1f2430; color: #ffffff; border: none; padding: 6px 10px;
                       border-radius: 8px; font-size: {UI_FONT_SMALL_PX}px; }}

            QTextBrowser {{ background: #ffffff; border: 1px solid #e6ecf6; border-radius: 12px;
                           padding: 14px; font-size: {UI_FONT_SMALL_PX}px; color: #21262f; }}

            CardWidget {{ border-radius: {UI_RADIUS}px; background: #ffffff; border: 1px solid #e9eef7; }}
            #StatChip {{ background: #f3f7ff; border: 1px solid #e0e9fb; border-radius: 12px; }}
            #StatChip BodyLabel {{ color: #3b4658; font-size: {UI_FONT_SMALL_PX}px; }}
        """)
    except Exception as e:
        try:
            win.logger.error(f"应用样式失败: {str(e)}")
        except Exception:
            pass


if __name__ == "__main__":
    app = QApplication([])
    from qfluentwidgets import setTheme, Theme

    def _fit_geometry(win):
        """按屏幕可用区算「基准尺寸 / 屏宽高-余量」的较小值 + 居中坐标。"""
        scr = win.screen() or QApplication.primaryScreen()
        geo = scr.availableGeometry() if scr else None
        if geo is None:
            return UI_WIN_W, UI_WIN_H, 100, 100
        w = min(UI_WIN_W, max(UI_WIN_MIN_W, geo.width() - 80))
        h = min(UI_WIN_H, max(UI_WIN_MIN_H, geo.height() - 80))
        x = geo.left() + max(0, (geo.width() - w) // 2)
        y = geo.top() + max(0, (geo.height() - h) // 2)
        return w, h, x, y

    window = MacroController()
    # 关键：先算好几何再 show —— 首帧就出现在屏幕正中，不会「先钻到右上角再跳中间」
    _w0, _h0, _x0, _y0 = _fit_geometry(window)
    window.setMinimumSize(min(UI_WIN_MIN_W, _w0), min(UI_WIN_MIN_H, _h0))
    window.setGeometry(_x0, _y0, _w0, _h0)
    setTheme(Theme.LIGHT)
    window.show()
    window.move(_x0, _y0)          # show 后再落一次位（部分壳会在首帧改几何）
    _g = window.frameGeometry()
    window.logger.info(f"窗口首帧: 设定 {_w0}x{_h0} @({_x0},{_y0}) / 实际 {_g.width()}x{_g.height()} @({_g.x()},{_g.y()})")

    from PyQt5.QtCore import QTimer

    def _force_size():
        """兜底校正：几何已经正确就不动（不动 = 用户看不到跳变）。"""
        try:
            w, h, x, y = _fit_geometry(window)
            g = window.frameGeometry()
            if (g.width(), g.height()) != (w, h) or abs(g.x() - x) > 4 or abs(g.y() - y) > 4:
                window.setMinimumSize(min(UI_WIN_MIN_W, w), min(UI_WIN_MIN_H, h))
                window.setGeometry(x, y, w, h)
                window.logger.info(f"窗口几何校正: {w}x{h} @({x},{y})")
            setTheme(Theme.LIGHT)
            window.raise_()
            window.activateWindow()
        except Exception as e:
            try:
                window.logger.error(f"调整窗口尺寸失败: {e}")
            except Exception:
                pass

    QTimer.singleShot(80, _force_size)      # 首帧后极早校正一次（肉眼不可见）
    QTimer.singleShot(1200, _force_size)    # 兜底（届时几何已正确，什么都不做）
    app.exec_()
