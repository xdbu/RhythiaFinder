"""
RhythiaFinder - Global Bottom Audio Playback Bar
Deep Midnight Indigo global player bar with working Play/Pause, Seek, Shuffle, Repeat,
Volume + Mute toggle, live animated Spectrum Visualizer widget, and Compact/Maximize mode.
"""

from __future__ import annotations

import os
import random
from typing import Optional
from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtGui import QFont, QPixmap, QPainter, QColor, QPen, QPainterPath
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QVBoxLayout, QLabel, QPushButton, QSlider, QWidget, QSizePolicy, QStyle
)

from src.core.models import MapMetadata
from src.ui.icons import get_icon
from src.utils.i18n import tr


def _rounded_square_pix(pix: QPixmap, size: int = 44, radius: float = 6.0) -> QPixmap:
    scaled = pix.scaled(size, size, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
    x_off = max(0, (scaled.width() - size) // 2)
    y_off = max(0, (scaled.height() - size) // 2)
    cropped = scaled.copy(x_off, y_off, size, size)
    out = QPixmap(size, size)
    out.fill(Qt.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(0, 0, size, size, radius, radius)
    p.setClipPath(path)
    p.drawPixmap(0, 0, cropped)
    p.end()
    return out


class ClickSeekSlider(QSlider):
    """Horizontal QSlider that jumps immediately to clicked groove coordinate and supports dragging."""
    seek_jumped = Signal(int)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self.maximum() > self.minimum():
            ratio = max(0.0, min(1.0, event.position().x() / max(1.0, float(self.width()))))
            val = self.minimum() + int(round(ratio * (self.maximum() - self.minimum())))
            self.setValue(val)
            self.sliderPressed.emit()
            self.seek_jumped.emit(val)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.LeftButton and self.maximum() > self.minimum():
            ratio = max(0.0, min(1.0, event.position().x() / max(1.0, float(self.width()))))
            val = self.minimum() + int(round(ratio * (self.maximum() - self.minimum())))
            self.setValue(val)
            self.sliderMoved.emit(val)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.sliderReleased.emit()
            event.accept()
            return
        super().mouseReleaseEvent(event)


class MiniVisualizerWidget(QPushButton):
    """Animated mini 4-bar audio visualizer button that reacts smoothly while audio is playing."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setFixedSize(28, 24)
        self.setCursor(Qt.PointingHandCursor)
        self.setStyleSheet("border: none; background: transparent; padding: 0;")
        self._active = True
        self._playing = False
        self._heights = [0.35, 0.75, 0.55, 0.30]

        self._timer = QTimer(self)
        self._timer.setInterval(110)
        self._timer.timeout.connect(self._tick)

    def set_playing(self, playing: bool):
        self._playing = playing
        if playing and self._active:
            self._timer.start()
        else:
            self._timer.stop()
            self._heights = [0.25, 0.55, 0.40, 0.25]
            self.update()

    def set_enabled_vis(self, enabled: bool):
        self._active = enabled
        if enabled and self._playing:
            self._timer.start()
        else:
            self._timer.stop()
        self.update()

    def _tick(self):
        self._heights = [random.uniform(0.25, 0.95) for _ in range(4)]
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        bar_w = 2.6
        gap = 2.4
        total_w = 4 * bar_w + 3 * gap
        start_x = (self.width() - total_w) / 2.0
        base_y = self.height() - 4.0
        max_h = 14.0

        color = QColor("#8E99FF") if (self._playing and self._active) else QColor("#94A3B8" if self._active else "#475569")
        p.setBrush(color)
        p.setPen(Qt.NoPen)

        for i, h_ratio in enumerate(self._heights):
            h = max(3.0, h_ratio * max_h)
            x = start_x + i * (bar_w + gap)
            p.drawRoundedRect(x, base_y - h, bar_w, h, 1.2, 1.2)
        p.end()


class PlaybackBar(QFrame):
    play_pause_clicked = Signal()
    prev_clicked = Signal()
    next_clicked = Signal()
    seek_requested = Signal(int)        # milliseconds
    volume_changed = Signal(int)        # 0-100
    mute_toggled = Signal(bool)         # is_muted
    shuffle_toggled = Signal(bool)
    repeat_toggled = Signal(bool)
    maximize_toggled = Signal()

    def __init__(self, initial_volume: int = 70, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setFixedHeight(62)
        self.setStyleSheet("""
            PlaybackBar {
                background-color: #0D111C;
                border-top: 1px solid #1B2238;
            }
            QLabel {
                border: none;
                background: transparent;
            }
        """)

        self._current_meta: Optional[MapMetadata] = None
        self._is_playing: bool = False
        self._is_seeking: bool = False
        self._duration_ms: int = 0
        self._shuffle_active: bool = False
        self._repeat_active: bool = False
        self._is_muted: bool = False
        self._initial_volume: int = max(0, min(100, initial_volume))
        self._vis_enabled: bool = True

        self._init_ui()

    def _init_ui(self):
        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(16, 0, 16, 0)
        main_layout.setSpacing(14)

        # 1. Left Section: Cover Artwork, Title, Artist
        left_box = QWidget()
        left_box.setFixedWidth(220)
        left_box.setStyleSheet("background: transparent;")
        left_layout = QHBoxLayout(left_box)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(10)

        self.cover_label = QLabel()
        self.cover_label.setFixedSize(42, 42)
        self.cover_label.setStyleSheet("border-radius: 6px; background-color: #131829; border: 1px solid #222B45;")
        self._set_placeholder_cover()
        left_layout.addWidget(self.cover_label)

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 8, 0, 8)
        text_col.setSpacing(2)

        self.title_label = QLabel(tr("player.no_track"))
        self.title_label.setFont(QFont("Segoe UI", 10, QFont.Bold))
        self.title_label.setStyleSheet("color: #F8FAFC;")
        self.title_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        text_col.addWidget(self.title_label)

        self.artist_label = QLabel(tr("player.select_prompt"))
        self.artist_label.setFont(QFont("Segoe UI", 8.5))
        self.artist_label.setStyleSheet("color: #94A3B8;")
        self.artist_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        text_col.addWidget(self.artist_label)

        left_layout.addLayout(text_col, stretch=1)
        main_layout.addWidget(left_box)

        # 2. Center Section: Playback Controls & Progress Bar
        center_box = QWidget()
        center_box.setStyleSheet("background: transparent;")
        center_layout = QHBoxLayout(center_box)
        center_layout.setContentsMargins(0, 0, 0, 0)
        center_layout.setSpacing(10)

        icon_btn_style = """
            QPushButton {
                border: none;
                background: transparent;
                border-radius: 14px;
                padding: 0;
            }
            QPushButton:hover {
                background-color: #1A2036;
            }
        """

        self.shuffle_btn = QPushButton()
        self.shuffle_btn.setIcon(get_icon("shuffle", "#94A3B8", 15))
        self.shuffle_btn.setFixedSize(28, 28)
        self.shuffle_btn.setFocusPolicy(Qt.NoFocus)
        self.shuffle_btn.setToolTip(tr("player.shuffle"))
        self.shuffle_btn.setCursor(Qt.PointingHandCursor)
        self.shuffle_btn.setStyleSheet(icon_btn_style)
        self.shuffle_btn.clicked.connect(self._toggle_shuffle)
        center_layout.addWidget(self.shuffle_btn)

        self.prev_btn = QPushButton()
        self.prev_btn.setIcon(get_icon("skip-back", "#F8FAFC", 15))
        self.prev_btn.setFixedSize(28, 28)
        self.prev_btn.setFocusPolicy(Qt.NoFocus)
        self.prev_btn.setToolTip(tr("player.prev"))
        self.prev_btn.setCursor(Qt.PointingHandCursor)
        self.prev_btn.setStyleSheet(icon_btn_style)
        self.prev_btn.clicked.connect(self.prev_clicked.emit)
        center_layout.addWidget(self.prev_btn)

        self.play_btn = QPushButton()
        self.play_btn.setFixedSize(36, 36)
        self.play_btn.setFocusPolicy(Qt.NoFocus)
        self.play_btn.setCursor(Qt.PointingHandCursor)
        self.play_btn.setToolTip(tr("player.play_pause"))
        self.play_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #7480F5, stop:1 #98A2FF);
                border-radius: 18px;
                border: none;
                padding: 0;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #838EF8, stop:1 #AAB3FF);
            }
            QPushButton:pressed {
                background: #5E6AE0;
            }
        """)
        self.play_btn.setIcon(get_icon("play", "#FFFFFF", 14))
        self.play_btn.clicked.connect(self.play_pause_clicked.emit)
        center_layout.addWidget(self.play_btn)

        self.next_btn = QPushButton()
        self.next_btn.setIcon(get_icon("skip-forward", "#F8FAFC", 15))
        self.next_btn.setFixedSize(28, 28)
        self.next_btn.setFocusPolicy(Qt.NoFocus)
        self.next_btn.setToolTip(tr("player.next"))
        self.next_btn.setCursor(Qt.PointingHandCursor)
        self.next_btn.setStyleSheet(icon_btn_style)
        self.next_btn.clicked.connect(self.next_clicked.emit)
        center_layout.addWidget(self.next_btn)

        self.repeat_btn = QPushButton()
        self.repeat_btn.setIcon(get_icon("repeat", "#94A3B8", 15))
        self.repeat_btn.setFixedSize(28, 28)
        self.repeat_btn.setFocusPolicy(Qt.NoFocus)
        self.repeat_btn.setToolTip(tr("player.repeat"))
        self.repeat_btn.setCursor(Qt.PointingHandCursor)
        self.repeat_btn.setStyleSheet(icon_btn_style)
        self.repeat_btn.clicked.connect(self._toggle_repeat)
        center_layout.addWidget(self.repeat_btn)

        center_layout.addSpacing(8)

        self.seek_slider = ClickSeekSlider(Qt.Horizontal)
        self.seek_slider.setRange(0, 1000)
        self.seek_slider.setValue(0)
        self.seek_slider.setFixedHeight(20)
        self.seek_slider.setFocusPolicy(Qt.NoFocus)
        self.seek_slider.setCursor(Qt.PointingHandCursor)
        self.seek_slider.setStyleSheet("""
            QSlider::groove:horizontal {
                height: 4px;
                background-color: #20263D;
                border-radius: 2px;
            }
            QSlider::sub-page:horizontal {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #6F7DF6, stop:1 #98A2FF);
                border-radius: 2px;
            }
            QSlider::handle:horizontal {
                width: 10px;
                height: 10px;
                margin: -3px 0;
                border-radius: 5px;
                background-color: #F8FAFC;
            }
            QSlider::handle:horizontal:hover {
                background-color: #FFFFFF;
                width: 12px;
                height: 12px;
                margin: -4px 0;
            }
        """)
        self.seek_slider.sliderPressed.connect(self._on_seek_pressed)
        self.seek_slider.sliderMoved.connect(self._on_seek_preview)
        self.seek_slider.sliderReleased.connect(self._on_seek_released)
        self.seek_slider.seek_jumped.connect(self._on_seek_jumped)
        center_layout.addWidget(self.seek_slider, stretch=1)

        self.time_label = QLabel("00:00 / 00:00")
        self.time_label.setFont(QFont("Segoe UI", 9))
        self.time_label.setStyleSheet("color: #94A3B8; padding-left: 6px;")
        center_layout.addWidget(self.time_label)

        main_layout.addWidget(center_box, stretch=1)

        # 3. Right Section: Mute, Volume, Visualizer, Fullscreen/Maximize
        right_box = QWidget()
        right_box.setFixedWidth(196)
        right_box.setStyleSheet("background: transparent;")
        right_layout = QHBoxLayout(right_box)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(8)

        self.vol_btn = QPushButton()
        self.vol_btn.setIcon(get_icon("volume", "#94A3B8", 15))
        self.vol_btn.setFixedSize(26, 26)
        self.vol_btn.setFocusPolicy(Qt.NoFocus)
        self.vol_btn.setCursor(Qt.PointingHandCursor)
        self.vol_btn.setToolTip(tr("player.mute"))
        self.vol_btn.setStyleSheet(icon_btn_style)
        self.vol_btn.clicked.connect(self._toggle_mute)
        right_layout.addWidget(self.vol_btn)

        self.vol_slider = ClickSeekSlider(Qt.Horizontal)
        self.vol_slider.setRange(0, 100)
        self.vol_slider.setValue(self._initial_volume)
        self.vol_slider.setFixedWidth(74)
        self.vol_slider.setFixedHeight(20)
        self.vol_slider.setFocusPolicy(Qt.NoFocus)
        self.vol_slider.setCursor(Qt.PointingHandCursor)
        self.vol_slider.setStyleSheet("""
            QSlider::groove:horizontal {
                height: 4px;
                background-color: #20263D;
                border-radius: 2px;
            }
            QSlider::sub-page:horizontal {
                background-color: #94A3B8;
                border-radius: 2px;
            }
            QSlider::handle:horizontal {
                width: 8px;
                height: 8px;
                margin: -2px 0;
                border-radius: 4px;
                background-color: #F8FAFC;
            }
        """)
        self.vol_slider.valueChanged.connect(self._on_volume_slider)
        right_layout.addWidget(self.vol_slider)

        self.vis_btn = MiniVisualizerWidget()
        self.vis_btn.setFocusPolicy(Qt.NoFocus)
        self.vis_btn.setToolTip(tr("player.vis"))
        self.vis_btn.clicked.connect(self._toggle_visualizer)
        right_layout.addWidget(self.vis_btn)

        self.max_btn = QPushButton()
        self.max_btn.setIcon(get_icon("maximize", "#94A3B8", 15))
        self.max_btn.setFixedSize(26, 26)
        self.max_btn.setFocusPolicy(Qt.NoFocus)
        self.max_btn.setCursor(Qt.PointingHandCursor)
        self.max_btn.setToolTip(tr("player.max"))
        self.max_btn.setStyleSheet(icon_btn_style)
        self.max_btn.clicked.connect(self.maximize_toggled.emit)
        right_layout.addWidget(self.max_btn)

        main_layout.addWidget(right_box)

    def _set_placeholder_cover(self):
        pix = QPixmap(42, 42)
        pix.fill(QColor("#131829"))
        p = QPainter(pix)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor("#2A3554"), 1.2))
        p.drawEllipse(7, 7, 28, 28)
        p.drawEllipse(15, 15, 12, 12)
        p.end()
        self.cover_label.setPixmap(_rounded_square_pix(pix, 42, 6.0))

    def set_track(self, meta: MapMetadata):
        self._current_meta = meta
        self.title_label.setText(self.title_label.fontMetrics().elidedText(meta.title, Qt.ElideRight, 156))
        self.title_label.setToolTip(meta.title)
        self.artist_label.setText(self.artist_label.fontMetrics().elidedText(meta.artist, Qt.ElideRight, 156))
        self._duration_ms = meta.duration_ms or 0

        if meta.cover_path and os.path.exists(meta.cover_path):
            pix = QPixmap(meta.cover_path)
            if not pix.isNull():
                self.cover_label.setPixmap(_rounded_square_pix(pix, 42, 6.0))
            else:
                self._set_placeholder_cover()
        else:
            self._set_placeholder_cover()

        self.seek_slider.setValue(0)
        self.update_position(0, self._duration_ms)

    def set_playing_state(self, is_playing: bool):
        self._is_playing = is_playing
        icon_name = "pause" if is_playing else "play"
        self.play_btn.setIcon(get_icon(icon_name, "#FFFFFF", 14))
        self.vis_btn.set_playing(is_playing)

    def update_position(self, current_ms: int, total_ms: int):
        if total_ms > 0:
            self._duration_ms = total_ms

        if not self._is_seeking and self._duration_ms > 0:
            ratio = max(0.0, min(1.0, current_ms / float(self._duration_ms)))
            self.seek_slider.setValue(int(ratio * 1000))

        cur_str = self._format_ms(current_ms)
        tot_str = self._format_ms(self._duration_ms)
        self.time_label.setText(f"{cur_str} / {tot_str}")

    def _format_ms(self, ms: int) -> str:
        s = max(0, ms // 1000)
        return f"{s // 60:02d}:{s % 60:02d}"

    def _on_seek_pressed(self):
        self._is_seeking = True

    def _on_seek_preview(self, value: int):
        if self._duration_ms > 0:
            ms = int((value / 1000.0) * self._duration_ms)
            self.time_label.setText(f"{self._format_ms(ms)} / {self._format_ms(self._duration_ms)}")

    def _on_seek_jumped(self, value: int):
        if self._duration_ms > 0:
            target = int((value / 1000.0) * self._duration_ms)
            self.time_label.setText(f"{self._format_ms(target)} / {self._format_ms(self._duration_ms)}")
            self.seek_requested.emit(target)

    def _on_seek_released(self):
        self._is_seeking = False
        if self._duration_ms > 0:
            ratio = self.seek_slider.value() / 1000.0
            self.seek_requested.emit(int(ratio * self._duration_ms))

    def set_mute_state(self, muted: bool):
        self._is_muted = muted
        self.vol_btn.setIcon(get_icon("volume-x" if self._is_muted else "volume", "#8E99FF" if self._is_muted else "#94A3B8", 15))

    def _on_volume_slider(self, val: int):
        if val > 0 and self._is_muted:
            self._is_muted = False
            self.vol_btn.setIcon(get_icon("volume", "#94A3B8", 15))
        elif val == 0 and not self._is_muted:
            self.vol_btn.setIcon(get_icon("volume-x", "#94A3B8", 15))
        self.volume_changed.emit(val)

    def _toggle_mute(self):
        self._is_muted = not self._is_muted
        self.vol_btn.setIcon(get_icon("volume-x" if self._is_muted else "volume", "#8E99FF" if self._is_muted else "#94A3B8", 15))
        self.mute_toggled.emit(self._is_muted)

    def set_shuffle(self, active: bool):
        self._shuffle_active = active
        self.shuffle_btn.setIcon(get_icon("shuffle", "#98A2FF" if active else "#A1AEC4", 15))
        self.shuffle_btn.setStyleSheet(
            "QPushButton { border: none; background-color: rgba(116,128,245,0.16); border-radius: 14px; padding: 0; }"
            if active else
            "QPushButton { border: none; background: transparent; border-radius: 14px; padding: 0; } QPushButton:hover { background-color: #171F34; }"
        )

    def set_repeat(self, active: bool):
        self._repeat_active = active
        self.repeat_btn.setIcon(get_icon("repeat", "#98A2FF" if active else "#A1AEC4", 15))
        self.repeat_btn.setStyleSheet(
            "QPushButton { border: none; background-color: rgba(116,128,245,0.16); border-radius: 14px; padding: 0; }"
            if active else
            "QPushButton { border: none; background: transparent; border-radius: 14px; padding: 0; } QPushButton:hover { background-color: #171F34; }"
        )

    def _toggle_shuffle(self):
        self.set_shuffle(not self._shuffle_active)
        self.shuffle_toggled.emit(self._shuffle_active)

    def _toggle_repeat(self):
        self.set_repeat(not self._repeat_active)
        self.repeat_toggled.emit(self._repeat_active)

    def retranslate_ui(self):
        self.shuffle_btn.setToolTip(tr("player.shuffle"))
        self.prev_btn.setToolTip(tr("player.prev"))
        self.play_btn.setToolTip(tr("player.play_pause"))
        self.next_btn.setToolTip(tr("player.next"))
        self.repeat_btn.setToolTip(tr("player.repeat"))
        self.vol_btn.setToolTip(tr("player.mute"))
        self.vis_btn.setToolTip(tr("player.vis"))
        self.max_btn.setToolTip(tr("player.max"))
        if not self._current_meta:
            self.title_label.setText(tr("player.no_track"))
            self.artist_label.setText(tr("player.select_prompt"))

    def _toggle_visualizer(self):
        self._vis_enabled = not self._vis_enabled
        self.vis_btn.set_enabled_vis(self._vis_enabled)
