"""
RhythiaFinder - Modern Toast Notifications
Non-intrusive Deep Midnight Indigo floating toast notifications with single-active replacement.
"""

from __future__ import annotations

from typing import Optional
from PySide6.QtCore import Qt, QTimer, QPropertyAnimation, QEasingCurve
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QWidget, QHBoxLayout, QLabel, QFrame, QGraphicsOpacityEffect


class ToastNotification(QFrame):
    _active_toast: Optional[ToastNotification] = None

    def __init__(self, message: str, parent: QWidget, duration_ms: int = 3200, is_error: bool = False):
        super().__init__(parent)
        if ToastNotification._active_toast is not None and ToastNotification._active_toast is not self:
            try:
                ToastNotification._active_toast.hide()
                ToastNotification._active_toast.deleteLater()
            except Exception:
                pass
        ToastNotification._active_toast = self

        self.setObjectName("ToastFrame")
        border_col = "#E17D87" if is_error else "#3B4978"
        dot_col = "#E17D87" if is_error else "#8E99FF"
        self.setStyleSheet(f"""
            #ToastFrame {{
                background-color: #171B2C;
                border: 1px solid {border_col};
                border-radius: 8px;
            }}
            #ToastFrame QLabel {{
                border: none;
                background: transparent;
            }}
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 9, 14, 9)
        layout.setSpacing(8)

        dot = QLabel("●")
        dot.setStyleSheet(f"color: {dot_col}; font-size: 9px;")
        layout.addWidget(dot)

        text_lbl = QLabel(message)
        text_lbl.setFont(QFont("Segoe UI", 9.5, QFont.DemiBold))
        text_lbl.setStyleSheet("color: #F8FAFC;")
        layout.addWidget(text_lbl)

        self.opacity_effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self.opacity_effect)
        self.opacity_effect.setOpacity(0.0)

        self.anim = QPropertyAnimation(self.opacity_effect, b"opacity", self)
        self.anim.setDuration(180)
        self.anim.setStartValue(0.0)
        self.anim.setEndValue(1.0)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)

        self.adjustSize()
        self._position(parent)
        self.show()
        self.raise_()
        self.anim.start()

        QTimer.singleShot(duration_ms, self._fade_out)

    def _position(self, parent: QWidget):
        p_geom = parent.rect()
        x = p_geom.width() - self.width() - 24
        y = p_geom.height() - self.height() - 72
        self.move(max(12, x), max(36, y))

    def _fade_out(self):
        try:
            self.fade_anim = QPropertyAnimation(self.opacity_effect, b"opacity", self)
            self.fade_anim.setDuration(220)
            self.fade_anim.setStartValue(1.0)
            self.fade_anim.setEndValue(0.0)
            self.fade_anim.finished.connect(self._cleanup)
            self.fade_anim.start()
        except RuntimeError:
            pass

    def _cleanup(self):
        if ToastNotification._active_toast is self:
            ToastNotification._active_toast = None
        self.deleteLater()
