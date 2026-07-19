"""Shimorin 桌宠 — 桌面精灵（志摩凛版）"""
import sys, os, random, time
from pathlib import Path
from functools import partial

try:
    import PyQt5
except ImportError as exc:
    raise SystemExit(f"PyQt5 未安装，请先安装依赖：pip install PyQt5\n{exc}") from exc

if sys.platform.startswith("win"):
    pyqt_root = Path(PyQt5.__file__).resolve().parent
    plugin_dir = pyqt_root / "Qt5" / "plugins" / "platforms"
    if plugin_dir.exists():
        os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"] = str(plugin_dir)
        os.environ["QT_PLUGIN_PATH"] = str(pyqt_root / "Qt5" / "plugins")

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QMenu, QDialog, QVBoxLayout,
    QHBoxLayout, QTextEdit, QPushButton, QLabel, QWidget,
)
from PyQt5.QtCore import Qt, QPoint, QTimer, QEvent
from PyQt5.QtGui import QMouseEvent, QFont, QColor

from config import WIN_TITLE, IDLE_QUOTES
from character import ShimorinPetWidget
from ai_client import ask_codex
from tts_client import speak


# ═══════════════════════════════════════════
# 聊天对话框
# ═══════════════════════════════════════════

class ChatDialog(QDialog):
    """Shimorin 聊天弹窗（志摩凛配色）"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(300, 150)
        self._result = None

        container = QWidget(self)
        container.setGeometry(0, 0, 300, 150)
        container.setStyleSheet("""
            QWidget#container {
                background: #f5f3f0;
                border-radius: 18px;
                border: 2px solid #b8a898;
            }
        """)
        container.setObjectName("container")

        layout = QVBoxLayout(container)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(6)

        title = QLabel("\U0001f3d5 和志摩凛聊天")
        title.setFont(QFont("Microsoft YaHei", 11, QFont.Bold))
        title.setStyleSheet("color: #5a4a3a; background: transparent;")
        layout.addWidget(title)

        self.input_box = QTextEdit()
        self.input_box.setPlaceholderText("想对小凛说什么呢...?")
        self.input_box.setFont(QFont("Microsoft YaHei", 10))
        self.input_box.setFixedHeight(55)
        self.input_box.setStyleSheet("""
            QTextEdit {
                background: #faf8f5;
                border: 1.5px solid #d0c0b0;
                border-radius: 10px;
                padding: 8px 10px;
                color: #3a2a1a;
                selection-background-color: #e8ddd0;
            }
            QTextEdit:focus {
                border-color: #a09080;
            }
        """)
        layout.addWidget(self.input_box)

        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(12)
        btn_layout.addStretch()

        cancel_btn = QPushButton("算了")
        cancel_btn.setFixedSize(60, 28)
        cancel_btn.setFont(QFont("Microsoft YaHei", 9))
        cancel_btn.setStyleSheet("""
            QPushButton {
                background: #e8e0d8;
                color: #6a5a4a;
                border: 1px solid #d0c0b0;
                border-radius: 8px;
            }
            QPushButton:hover {
                background: #ddd5cc;
            }
            QPushButton:pressed {
                background: #ccc0b0;
            }
        """)
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)

        send_btn = QPushButton("发送")
        send_btn.setFixedSize(72, 28)
        send_btn.setFont(QFont("Microsoft YaHei", 9, QFont.Bold))
        send_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #a09080, stop:1 #807060);
                color: white;
                border: none;
                border-radius: 8px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #b0a090, stop:1 #908070);
            }
            QPushButton:pressed {
                background: #706050;
            }
        """)
        send_btn.clicked.connect(self._send)
        btn_layout.addWidget(send_btn)

        layout.addLayout(btn_layout)
        self.input_box.installEventFilter(self)

        if parent:
            screen = QApplication.primaryScreen().availableGeometry()
            pg = parent.frameGeometry()
            dx = pg.center().x() - 150
            dy = pg.top() + 175
            dx = max(0, min(dx, screen.width() - 300))
            dy = max(10, min(dy, screen.height() - 170))
            self.move(dx, dy)
        else:
            screen = QApplication.primaryScreen().availableGeometry()
            self.move(screen.width() // 2 - 150, screen.height() // 2 - 75)

    def eventFilter(self, obj, event):
        if obj is self.input_box and event.type() == QEvent.KeyPress:
            if event.key() == Qt.Key_Return and not event.modifiers():
                self._send()
                return True
            if event.key() == Qt.Key_Escape:
                self.reject()
                return True
        return super().eventFilter(obj, event)

    def showEvent(self, event):
        super().showEvent(event)
        self.raise_()
        self.activateWindow()
        self.input_box.setFocus()

    def _send(self):
        text = self.input_box.toPlainText().strip()
        if text:
            self._result = text
            self.accept()

    def get_text(self):
        return self._result

    @staticmethod
    def ask(parent):
        dlg = ChatDialog(parent)
        if dlg.exec_() == QDialog.Accepted:
            return dlg.get_text(), True
        return "", False


# ═══════════════════════════════════════════
# 主窗口
# ═══════════════════════════════════════════

class ShimorinMainWindow(QMainWindow):

    POS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".position")

    def __init__(self):
        super().__init__()
        self.setWindowTitle("")
        self.setWindowFlags(
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(240, 290)

        screen = QApplication.primaryScreen().availableGeometry()
        saved = self._load_position()
        if saved:
            self.move(max(0, min(saved[0], screen.width() - 100)),
                      max(0, min(saved[1], screen.height() - 100)))
        else:
            self.move(screen.width() - 240, screen.height() - 340)

        self._dragging = False
        self._drag_pos = QPoint()

        self.pet = ShimorinPetWidget(self)
        self.setCentralWidget(self.pet)

        # AI 轮询
        self._ai_pending = None
        self._ai_timer = QTimer(self)
        self._ai_timer.timeout.connect(self._check_ai)
        self._ai_timer.start(500)

        # 气泡管理
        self._bubble_id = 0

        # 右键菜单
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._menu)

        # 欢迎气泡
        QTimer.singleShot(1500, self._hello)

    # ── 位置持久化 ──

    def _load_position(self):
        try:
            with open(self.POS_FILE, 'r') as f:
                return [int(x) for x in f.read().strip().split(',')]
        except Exception:
            return None

    def _save_position(self):
        try:
            with open(self.POS_FILE, 'w') as f:
                f.write(f"{self.x()},{self.y()}")
        except Exception:
            pass

    # ── 欢迎 ──

    def _hello(self):
        self._show_bubble("こんにちは~ 志摩凛だよ！")

    # ── 拖拽 ──

    def mousePressEvent(self, e: QMouseEvent):
        if e.button() == Qt.LeftButton:
            self._dragging = True
            self._drag_pos = e.globalPos() - self.frameGeometry().topLeft()
            self.pet.mousePressEvent(e)

    def mouseMoveEvent(self, e: QMouseEvent):
        if self._dragging and e.buttons() == Qt.LeftButton:
            self.move(e.globalPos() - self._drag_pos)

    def mouseReleaseEvent(self, e: QMouseEvent):
        if e.button() == Qt.LeftButton:
            dist = (e.globalPos() - self._drag_pos - self.frameGeometry().topLeft()).manhattanLength()
            self._dragging = False
            self._save_position()
            if dist < 5:
                self._on_click()

    def mouseDoubleClickEvent(self, e: QMouseEvent):
        if e.button() == Qt.LeftButton:
            self._chat()

    # ── 单击 ──

    def _on_click(self):
        if self._ai_pending is not None:
            return

        # 状态轮换已在 pet.mousePressEvent 中处理
        # 这里仅显示随机语录，不覆盖轮换状态
        if self.pet.state == "sleeping":
            self.pet._wake_up()
            self.pet._reset_inactivity()
            return

        quote = random.choice(IDLE_QUOTES)
        self._show_bubble(quote)

    def _return_to_idle(self):
        self.pet.state = "idle"

    # ── 子功能：开心 / 睡觉 ──

    def _start_happy(self):
        self.pet.state = "happy"
        self._show_bubble("えへへ~ 嬉しい！")
        QTimer.singleShot(3000, self._return_to_idle)

    def _start_sleep(self):
        if self.pet.state != "sleeping":
            self.pet.state = "sleeping"
            self._show_bubble("おやすみ~")
        else:
            self.pet._wake_up()

    # ── 双击 ──

    def _chat(self):
        if self._ai_pending is not None:
            return
        if self.pet.state == "sleeping":
            self.pet._wake_up()
            QTimer.singleShot(1500, self._chat)
            return

        msg, ok = ChatDialog.ask(self)
        if ok and msg:
            self._show_bubble(msg)
            self.pet.state = "thinking"
            self._ai_pending = ask_codex(msg)

    # ── AI 回复轮询 ──

    def _check_ai(self):
        if self._ai_pending is None:
            return
        if not self._ai_pending.get("done"):
            return
        reply = self._ai_pending.get("text") or ""
        error = self._ai_pending.get("error")
        self._ai_pending = None

        if error:
            self.pet.state = "unhappy"
            self._show_bubble(error)
            QTimer.singleShot(4000, self._return_to_idle)
        else:
            self.pet.state = "talking"
            self._show_bubble(reply)
            speak(reply)
            # 30% 概率切换为开心表情
            if random.random() < 0.3:
                QTimer.singleShot(800, lambda: setattr(self.pet, 'state', 'happy'))
                QTimer.singleShot(3800, self._return_to_idle)

    # ── 气泡管理 ──

    def _show_bubble(self, text):
        self._bubble_id += 1
        bid = self._bubble_id
        self.pet.bubble_text = text
        self.pet.update()
        delay = max(3000, len(text) * 300)
        QTimer.singleShot(delay, partial(self._delayed_clear, bid))

    def _delayed_clear(self, bid):
        if bid == self._bubble_id:
            self.pet.bubble_text = ""
            self.pet.update()

    # ── 右键菜单 ──

    def _menu(self, pos):
        m = QMenu(self)
        m.addAction("\U0001f3d5 聊天", self._chat)
        m.addAction("\U0001f4ad 发呆", self._on_click)
        m.addAction("\U0001f60a 开心", self._start_happy)
        m.addAction("\U0001f634 睡觉", self._start_sleep)

        if self.pet.state == "dance":
            m.addAction("\U0001f6d1 停下", self._stop_dance)
        else:
            m.addAction("\U0001f483 跳舞", self._start_dance)

        m.addSeparator()
        m.addAction("\U0001f6aa 退出", self._quit)
        m.exec_(self.mapToGlobal(pos))

    # ── 跳舞 ──

    def _start_dance(self):
        self.pet.state = "dance"
        self._show_bubble("啦啦啦~ 志摩凛的舞蹈！")

    def _stop_dance(self):
        self.pet.state = "idle"
        self._show_bubble("呼…有点累了")
        QTimer.singleShot(3000, self._return_to_idle)

    # ── 退出 ──

    def _quit(self):
        self._save_position()
        self.pet.state = "idle"
        QApplication.quit()

    def closeEvent(self, event):
        self._quit()


def main():
    import traceback
    try:
        app = QApplication(sys.argv)
        app.setQuitOnLastWindowClosed(False)
        w = ShimorinMainWindow()
        w.show()
        sys.exit(app.exec_())
    except Exception:
        log = os.path.join(
            os.path.dirname(__file__) if "__file__" in dir() else os.path.expanduser("~"),
            "shimorin_pet_crash.log",
        )
        with open(log, "w", encoding="utf-8") as f:
            traceback.print_exc(file=f)


if __name__ == "__main__":
    main()
