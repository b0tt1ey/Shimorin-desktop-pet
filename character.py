"""芝麻凛桌宠角色 — PNG精灵图"""
import math, time, os
from PyQt5.QtWidgets import QWidget
from PyQt5.QtCore import Qt, QTimer, QPoint, QPointF, QRectF
from PyQt5.QtGui import (
    QPainter, QColor, QBrush, QPen, QFont, QPixmap,
    QRadialGradient, QPolygonF,
)

SPRITE_DIR = os.path.join(os.path.dirname(__file__), "sprites", "shimorin")
SPRITE_SIZE = 160
WIN_W, WIN_H = 240, 290

# 气泡区域（下方固定）
BUBBLE_X, BUBBLE_Y = 5, 188
BUBBLE_W, BUBBLE_H = 230, 90
BUBBLE_LINE_H = 20
BUBBLE_PAD = 10


class ShimorinPetWidget(QWidget):
    """芝麻凛桌宠 + 固定滚动气泡"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._state = "idle"
        self._breath_phase = 0.0
        self._offset_y = 0
        self._offset_x = 0
        self._tick = 0
        self._thinking_dots = 0
        self._talk_open = False
        self._mouth_phase = 0.0
        self._talk_end_time = 0

        # 气泡相关
        self.bubble_text = ""
        self._bubble_scroll = 0      # 当前滚动偏移（像素）
        self._bubble_max_scroll = 0  # 最大可滚动量

        # 状态轮换（15秒/状态，按文件系统顺序）
        self._suppress_inactivity = False
        self._cycle_order = self._build_cycle_order()
        self._cycle_index = 0
        self._cycle_timer = QTimer(self)
        self._cycle_timer.timeout.connect(self._on_cycle_tick)
        self._cycle_timer.start(15000)

        self._sprites = {}
        self._load_sprites()
        self._current_sprite = self._sprites.get("idle")

        # 呼吸
        self._breath_timer = QTimer(self)
        self._breath_timer.timeout.connect(self._on_breath)
        self._breath_timer.start(50)

        # 表情动画
        self._anim_timer = QTimer(self)
        self._anim_timer.timeout.connect(self._on_anim_tick)
        self._anim_timer.start(200)

        
        # ── 眨眼定时器（独立叠加，不影响状态） ──
        self._is_blinking = False
        self._blink_restore_timer = QTimer(self)
        self._blink_restore_timer.setSingleShot(True)
        self._blink_restore_timer.timeout.connect(self._on_blink_end)

        self._blink_timer = QTimer(self)
        self._blink_timer.timeout.connect(self._on_blink)
        self._blink_timer.start(3500)

        # ── 空闲超时 → 自动睡觉 ──
        self._inactivity_timer = QTimer(self)
        self._inactivity_timer.setSingleShot(True)
        self._inactivity_timer.timeout.connect(self._go_sleep)
        self._reset_inactivity()

        # ── 跳舞动画相位 ──
        self._dance_phase = 0.0

        # ── 睡觉监控 ──
        self._sleep_start_time = None
        self._auto_wake_timer = QTimer(self)
        self._auto_wake_timer.setSingleShot(True)
        self._auto_wake_timer.timeout.connect(self._auto_wake)
        self.setFixedSize(WIN_W, WIN_H)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setMouseTracking(True)

    # ???????????????? ???? ????????????????

    def _build_cycle_order(self):
        """? sprites/shimorin ????????? blink.png????????"""
        fname_to_state = {
            "daidai.png": "idle",
            "kaixin.png": "happy",
            "scorn.png": "scorn",
            "shuijiao.png": "sleeping",
            "siwei.png": "thinking",
            "tiaowu.png": "dance",
            "unhappy.png": "unhappy",
        }
        files = sorted(
            f for f in os.listdir(SPRITE_DIR)
            if f.endswith('.png') and f in fname_to_state
        )
        return [fname_to_state[f] for f in files]

    def _advance_cycle(self):
        """切换到轮换顺序中的下一个状态（用户触发，重置闲置计时）。"""
        if not self._cycle_order:
            return
        try:
            idx = self._cycle_order.index(self._state)
        except ValueError:
            idx = -1
        self._cycle_index = (idx + 1) % len(self._cycle_order)
        self.state = self._cycle_order[self._cycle_index]

    def _on_cycle_tick(self):
        """15秒自动切换到下一个轮换状态（不重置闲置计时）。"""
        if self._state not in self._cycle_order or self._state == "sleeping":
            return
        self._suppress_inactivity = True
        self._advance_cycle()
        self._suppress_inactivity = False


    def _load_sprites(self):
        """加载志摩凛的 8 张精灵图。"""
        names = {
            "idle": "daidai.png",      # 发呆 — 默认状态
            "think": "siwei.png",      # 思考
            "happy": "kaixin.png",     # 开心
            "blink": "blink.png",      # 眨眼
            "scorn": "scorn.png",      # 不屑
            "sleep": "shuijiao.png",   # 睡觉
            "dance": "tiaowu.png",     # 跳舞
            "unhappy": "unhappy.png",  # 不开心
        }
        for key, fname in names.items():
            path = os.path.join(SPRITE_DIR, fname)
            if os.path.exists(path):
                pix = QPixmap(path)
                if not pix.isNull():
                    self._sprites[key] = pix.scaled(
                        SPRITE_SIZE, SPRITE_SIZE, Qt.KeepAspectRatio, Qt.SmoothTransformation)

    @property
    def state(self):
        return self._state

    @state.setter
    def state(self, val):
        old = self._state
        self._state = val
        if val == "talking":
            self._talk_end_time = time.time() + 10
        elif val == "idle":
            if old != "idle":
                self._thinking_dots = 0
            if not self._suppress_inactivity:
                self._reset_inactivity()
        elif val == "sleeping" and old != "sleeping":
            self._thinking_dots = 0
            if not self._suppress_inactivity:
                self._inactivity_timer.stop()
                self._sleep_start_time = time.time()
                self._auto_wake_timer.start(120000)
        elif val == "dance":
            self._thinking_dots = 0
            if not self._suppress_inactivity:
                self._inactivity_timer.stop()
        elif val in ("scorn", "unhappy"):
            self._thinking_dots = 0
            if not self._suppress_inactivity:
                self._inactivity_timer.stop()
        if val != "idle" and val != "sleeping" and not self._suppress_inactivity:
            self._inactivity_timer.stop()
        self._update_sprite()
        self.update()

    def _update_sprite(self):
        """状态 → 精灵图映射。"""
        s = self._state
        key = {
            "idle": "idle",
            "thinking": "think",
            "talking": "idle",
            "happy": "happy",
            "scorn": "scorn",
            "sleeping": "sleep",
            "dance": "dance",
            "unhappy": "unhappy",
        }.get(s, "idle")
        spr = self._sprites.get(key)
        if spr:
            self._current_sprite = spr

    # ── 动画 ──
    def _on_breath(self):
        s = self._state
        if s == "sleeping":
            self._breath_phase += 0.02
            self._offset_y = int(math.sin(self._breath_phase) * 2)
            self._offset_x = 0
        elif s == "dance":
            self._breath_phase += 0.12
            self._offset_y = int(math.sin(self._breath_phase) * 8)
            self._offset_x = int(math.sin(self._breath_phase * 1.5) * 5)
            self._dance_phase = self._breath_phase
        elif s in ("scorn", "unhappy"):
            self._breath_phase += 0.03
            self._offset_y = int(math.sin(self._breath_phase) * 2)
            self._offset_x = 0
        else:
            self._breath_phase += 0.06
            self._offset_y = int(math.sin(self._breath_phase) * 4)
            self._offset_x = 0
        self._tick += 1
        self.update()

    def _on_anim_tick(self):
        s = self._state
        if s == "talking":
            if time.time() > self._talk_end_time:
                self.state = "idle"
        elif s == "thinking":
            self._thinking_dots = (self._thinking_dots + 1) % 4
            self.update()
        elif s == "dance":
            self._thinking_dots = 0
            self.update()
        else:
            if self._thinking_dots != 0:
                self._thinking_dots = 0

    # ── 滚轮滚动气泡 ──

    # ──────────────── 眨眼（状态无关叠加） ────────────────

    def _on_blink(self):
        if self._state in ("sleeping", "dance"):
            return
        if self._is_blinking:
            return
        self._is_blinking = True
        blink_spr = self._sprites.get("blink")
        if blink_spr:
            self._current_sprite = blink_spr
            self.update()
        self._blink_restore_timer.start(150)

    def _on_blink_end(self):
        self._is_blinking = False
        self._update_sprite()
        self.update()

    # ──────────────── 空闲 → 睡觉 ────────────────

    def _reset_inactivity(self):
        self._inactivity_timer.start(60000)

    def _go_sleep(self):
        if self._state == "idle":
            self.state = "sleeping"
            self._sleep_start_time = time.time()
            self._auto_wake_timer.start(120000)

    def _auto_wake(self):
        """睡太久了自动醒。"""
        if self._state == "sleeping":
            self.state = "idle"
            self._show_temp_bubble("哈～睡醒了")

    def _wake_up(self):
        if self._state == "sleeping":
            self.state = "idle"
            self._show_temp_bubble("… 主人回来啦？")

    def _show_temp_bubble(self, text, duration=3000):
        self.bubble_text = text
        self.update()
        QTimer.singleShot(duration, self._clear_bubble)

    def _clear_bubble(self):
        self.bubble_text = ""
        self.update()

    def wheelEvent(self, event):
        if self.bubble_text and self._bubble_max_scroll > 0:
            delta = event.angleDelta().y()
            self._bubble_scroll -= delta
            self._bubble_scroll = max(0, min(self._bubble_scroll, self._bubble_max_scroll))
            self.update()
        event.accept()

    # ── 绘制 ──

    def mousePressEvent(self, event):
        """左键点击 → 切换轮换状态。"""
        if event.button() == Qt.LeftButton:
            if self._state == "sleeping":
                self._wake_up()
                self._reset_inactivity()
            elif self._state in self._cycle_order:
                self._advance_cycle()
                self._reset_inactivity()
            else:
                self._wake_up()
                self._reset_inactivity()
        super().mousePressEvent(event)


    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)

        cx = WIN_W // 2 + self._offset_x
        # 角色位置：上半部分居中
        char_base_y = 105 + self._offset_y

        # 阴影
        self._draw_shadow(p, cx, char_base_y + SPRITE_SIZE // 2 + 10)

        # 精灵图
        sprite = self._current_sprite
        if sprite and not sprite.isNull():
            sx = cx - sprite.width() // 2
            sy = char_base_y - sprite.height() // 2
            p.drawPixmap(int(sx), int(sy), sprite)

        # 思考点点（在角色上方）
        if self._thinking_dots > 0:
            self._draw_dots(p, cx, char_base_y - SPRITE_SIZE // 2 - 15)

        # 固定气泡（下方）
        if self.bubble_text:
            self._draw_bubble_fixed(p)

        p.end()

    def _draw_shadow(self, p, cx, y):
        grad = QRadialGradient(cx, y, 40)
        grad.setColorAt(0, QColor(0, 0, 0, 55))
        grad.setColorAt(0.6, QColor(0, 0, 0, 20))
        grad.setColorAt(1, QColor(0, 0, 0, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(grad)
        s = 38 - abs(self._offset_y) * 2
        p.drawEllipse(QPoint(cx, y), s, s * 0.25)

    def _draw_dots(self, p, cx, cy):
        p.setPen(Qt.NoPen)
        for i in range(self._thinking_dots):
            p.setBrush(QColor(180, 160, 220, 200 - i * 50))
            p.drawEllipse(QPoint(cx + i * 10, cy - i * 4), 4 - i * 0.8, 4 - i * 0.8)

    def _draw_bubble_fixed(self, p):
        """固定大小滚动气泡，位于角色下方"""
        # ── 背景 ──
        p.setPen(QPen(QColor(180, 160, 200, 120), 1.5))
        p.setBrush(QColor(255, 252, 250, 238))
        p.drawRoundedRect(BUBBLE_X, BUBBLE_Y, BUBBLE_W, BUBBLE_H, 12, 12)

        # ── 上方小三角（指向角色） ──
        tri_cx = WIN_W // 2
        tri_y = BUBBLE_Y
        poly = QPolygonF([
            QPointF(tri_cx, tri_y - 8),
            QPointF(tri_cx - 7, tri_y),
            QPointF(tri_cx + 7, tri_y),
        ])
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 252, 250, 238))
        p.drawPolygon(poly)
        # 三角边框
        p.setPen(QPen(QColor(180, 160, 200, 120), 1.5))
        p.drawLine(QPointF(tri_cx, tri_y - 8), QPointF(tri_cx - 7, tri_y))
        p.drawLine(QPointF(tri_cx, tri_y - 8), QPointF(tri_cx + 7, tri_y))

        # ── 文字（带滚动裁剪） ──
        font = QFont("Microsoft YaHei", 10)
        p.setFont(font)
        fm = p.fontMetrics()

        # 折行计算
        max_text_w = BUBBLE_W - BUBBLE_PAD * 2
        lines = []
        for paragraph in self.bubble_text.split('\n'):
            if not paragraph:
                lines.append('')
                continue
            line = ""
            for ch in paragraph:
                if fm.horizontalAdvance(line + ch) > max_text_w and line:
                    lines.append(line)
                    line = ch
                else:
                    line += ch
            if line:
                lines.append(line)

        if not lines:
            return

        total_text_h = len(lines) * BUBBLE_LINE_H
        visible_lines = BUBBLE_H // BUBBLE_LINE_H - 1  # 减去1行padding
        self._bubble_max_scroll = max(0, total_text_h - (visible_lines * BUBBLE_LINE_H))

        # 裁剪区域
        p.save()
        clip = QRectF(BUBBLE_X + 4, BUBBLE_Y + 8, BUBBLE_W - 8, BUBBLE_H - 16)
        p.setClipRect(clip)
        p.setPen(QColor("#3a2a33"))

        start_y = BUBBLE_Y + BUBBLE_PAD + BUBBLE_LINE_H - self._bubble_scroll
        for i, line in enumerate(lines):
            ly = start_y + i * BUBBLE_LINE_H
            if ly + BUBBLE_LINE_H >= BUBBLE_Y + 8 and ly <= BUBBLE_Y + BUBBLE_H - 8:
                p.drawText(BUBBLE_X + BUBBLE_PAD, int(ly), line)

        p.restore()

        # ── 滚动条指示器 ──
        if self._bubble_max_scroll > 0:
            bar_x = BUBBLE_X + BUBBLE_W - 8
            bar_h = max(20, BUBBLE_H * visible_lines / len(lines))
            bar_y = BUBBLE_Y + 8 + (BUBBLE_H - 16 - bar_h) * self._bubble_scroll / self._bubble_max_scroll
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(180, 160, 200, 100))
            p.drawRoundedRect(QRectF(bar_x, bar_y, 4, bar_h), 2, 2)
