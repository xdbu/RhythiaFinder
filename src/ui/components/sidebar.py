"""
RhythiaFinder - Sidebar Navigation Component
Deep Midnight Indigo navigation rail with high-DPI vector 'R' monogram, live badges,
and dynamic real-time Library Stats widget.
"""

from __future__ import annotations

import shutil
import time
from typing import Optional
from PySide6.QtCore import Qt, Signal, QTimer, QRectF
from PySide6.QtGui import (
    QFont, QPixmap, QPainter, QColor, QPen, QLinearGradient, QPainterPath
)
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame, QProgressBar
)

from src.ui.icons import get_icon
from src.utils.i18n import tr
from src.utils.paths import get_asset_path


def render_brand_monogram(size: int = 38, dpr: float = 2.0) -> QPixmap:
    """Loads the custom high-DPI RhythiaFinder logo asset, falling back to vector monogram if missing."""
    import os
    logo_path = get_asset_path("app_logo.png")
    if os.path.exists(logo_path):
        src = QPixmap(logo_path)
        if not src.isNull():
            px = int(size * dpr)
            scaled = src.scaled(px, px, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            scaled.setDevicePixelRatio(dpr)
            return scaled

    """Renders the fallback indigo-violet glowing rounded-square 'R' monogram badge."""
    px = int(size * dpr)
    pix = QPixmap(px, px)
    pix.fill(Qt.transparent)
    pix.setDevicePixelRatio(dpr)

    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)

    rect = QRectF(1.5, 1.5, size - 3.0, size - 3.0)
    # Dark outer sheen + diagonal indigo gradient box
    grad = QLinearGradient(0, 0, size, size)
    grad.setColorAt(0.0, QColor("#1D2448"))
    grad.setColorAt(0.5, QColor("#29346B"))
    grad.setColorAt(1.0, QColor("#4350A8"))
    p.setBrush(grad)
    p.setPen(QPen(QColor("#6E7CF6"), 1.3))
    p.drawRoundedRect(rect, 9.5, 9.5)

    # Inner top highlight
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor(255, 255, 255, 28), 1.0))
    p.drawRoundedRect(QRectF(2.5, 2.5, size - 5.0, size - 5.0), 8.5, 8.5)

    # Stylized outline/bold vector 'R'
    text_grad = QLinearGradient(0, 8, size, size - 8)
    text_grad.setColorAt(0.0, QColor("#A5B4FC"))
    text_grad.setColorAt(1.0, QColor("#E0E7FF"))
    p.setPen(QPen(text_grad, 2.3, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))

    path = QPainterPath()
    cx = size / 2.0
    cy = size / 2.0
    left = cx - 5.5
    right = cx + 5.0
    top = cy - 7.5
    bot = cy + 7.5
    mid = cy + 0.2

    # Vertical stem
    path.moveTo(left, bot)
    path.lineTo(left, top)
    # Upper bowl
    path.lineTo(right - 1.5, top)
    path.quadTo(right + 2.0, top, right + 2.0, top + 3.8)
    path.quadTo(right + 2.0, mid, right - 1.5, mid)
    path.lineTo(left, mid)
    # Leg
    path.moveTo(left + 4.0, mid)
    path.lineTo(right + 1.8, bot)

    p.drawPath(path)
    p.end()
    return pix


class Sidebar(QFrame):
    tab_changed = Signal(int)       # 0: Beatmaps, 1: Discover, 2: Collections, 3: Cleaner, 4: Settings
    rescan_requested = Signal()

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setFixedWidth(192)
        self.setStyleSheet("""
            Sidebar {
                background-color: #0D111C;
                border-right: 1px solid #1B2238;
            }
            QLabel {
                border: none;
                background: transparent;
            }
        """)

        self._active_index = 0
        self._last_scan_ts: float = 0.0
        self._is_scanning: bool = False
        self._init_ui()

        # Refresh relative "Last scan" text periodically without heavy overhead
        self._ago_timer = QTimer(self)
        self._ago_timer.setInterval(20000)
        self._ago_timer.timeout.connect(self._refresh_scan_timestamp)
        self._ago_timer.start()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(12, 16, 12, 14)
        main_layout.setSpacing(12)

        # 1. Brand / Logo Header (clean title without version label)
        brand_row = QHBoxLayout()
        brand_row.setContentsMargins(2, 2, 0, 2)
        brand_row.setSpacing(10)

        badge_lbl = QLabel()
        badge_lbl.setFixedSize(38, 38)
        badge_lbl.setPixmap(render_brand_monogram(38, 2.0))
        brand_row.addWidget(badge_lbl)

        name_lbl = QLabel("RhythiaFinder")
        name_lbl.setFont(QFont("Segoe UI", 12, QFont.Bold))
        name_lbl.setStyleSheet("color: #F8FAFC;")
        brand_row.addWidget(name_lbl, alignment=Qt.AlignVCenter)
        brand_row.addStretch()

        main_layout.addLayout(brand_row)
        main_layout.addSpacing(8)

        # 2. Navigation Items List
        self.nav_buttons: list[QPushButton] = []
        self._nav_keys = [
            ("nav.beatmaps", "audio-lines", 0),
            ("nav.discover", "compass", 1),
            ("nav.collections", "heart", 2),
            ("nav.cleaner", "hard-drive", 3),
            ("nav.settings", "settings", 4),
        ]

        self.discover_badge_lbl: Optional[QLabel] = None
        self.cleaner_badge_lbl: Optional[QLabel] = None

        for key, icon_name, idx in self._nav_keys:
            btn = QPushButton(tr(key))
            btn.setIcon(get_icon(icon_name, "#F8FAFC" if idx == 0 else "#94A3B8", 16))
            btn.setProperty("nav_item", "true")
            btn.setProperty("active", "true" if idx == 0 else "false")
            btn.setFocusPolicy(Qt.NoFocus)
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _, i=idx: self.set_active_tab(i))

            if idx == 1:
                b_layout = QHBoxLayout(btn)
                b_layout.setContentsMargins(0, 0, 10, 0)
                b_layout.addStretch()
                self.discover_badge_lbl = QLabel("")
                self.discover_badge_lbl.setStyleSheet(
                    "background-color: #1A2138; color: #8E99FF; border-radius: 9px; "
                    "padding: 1px 7px; font-size: 9.5px; font-weight: bold;"
                )
                self.discover_badge_lbl.hide()
                b_layout.addWidget(self.discover_badge_lbl)
            elif idx == 3:
                b_layout = QHBoxLayout(btn)
                b_layout.setContentsMargins(0, 0, 10, 0)
                b_layout.addStretch()
                self.cleaner_badge_lbl = QLabel("")
                self.cleaner_badge_lbl.setStyleSheet(
                    "background-color: rgba(225, 125, 135, 0.16); color: #E17D87; border-radius: 9px; "
                    "padding: 1px 7px; font-size: 9.5px; font-weight: bold;"
                )
                self.cleaner_badge_lbl.hide()
                b_layout.addWidget(self.cleaner_badge_lbl)

            self.nav_buttons.append(btn)
            main_layout.addWidget(btn)

        main_layout.addStretch()

        # 3. Bottom "Library Stats" Card
        self.stats_card = QFrame()
        self.stats_card.setObjectName("StatsCard")
        self.stats_card.setStyleSheet("""
            #StatsCard {
                background-color: #111624;
                border: 1px solid #1B2238;
                border-radius: 12px;
            }
            #StatsCard QLabel {
                border: none;
                background: transparent;
            }
        """)
        stats_layout = QVBoxLayout(self.stats_card)
        stats_layout.setContentsMargins(9, 10, 8, 10)
        stats_layout.setSpacing(6)

        # Header row
        stats_head = QHBoxLayout()
        stats_head.setSpacing(6)
        head_icon = QLabel()
        head_icon.setPixmap(get_icon("audio-lines", "#94A3B8", 13).pixmap(13, 13))
        stats_head.addWidget(head_icon)
        self.stats_title_lbl = QLabel(tr("sidebar.stats_title"))
        self.stats_title_lbl.setFont(QFont("Segoe UI", 9.5, QFont.DemiBold))
        self.stats_title_lbl.setStyleSheet("color: #94A3B8;")
        stats_head.addWidget(self.stats_title_lbl)
        stats_head.addStretch()
        stats_layout.addLayout(stats_head)

        # Count & Size
        self.maps_count_lbl = QLabel(tr("sidebar.maps_plural", count=0))
        self.maps_count_lbl.setFont(QFont("Segoe UI", 11.5, QFont.Bold))
        self.maps_count_lbl.setStyleSheet("color: #F8FAFC;")
        stats_layout.addWidget(self.maps_count_lbl)

        size_row = QHBoxLayout()
        self.storage_size_lbl = QLabel("0.0 MB")
        self.storage_size_lbl.setStyleSheet("color: #94A3B8; font-size: 10.5px;")
        size_row.addWidget(self.storage_size_lbl)
        size_row.addStretch()

        self.storage_pct_lbl = QLabel(tr("sidebar.local_disk"))
        self.storage_pct_lbl.setStyleSheet("color: #64748B; font-size: 9.5px;")
        size_row.addWidget(self.storage_pct_lbl)
        stats_layout.addLayout(size_row)

        self.storage_bar = QProgressBar()
        self.storage_bar.setRange(0, 100)
        self.storage_bar.setValue(0)
        self.storage_bar.setFixedHeight(4)
        self.storage_bar.setTextVisible(False)
        self.storage_bar.setStyleSheet("""
            QProgressBar {
                background-color: #20263D;
                border: none;
                border-radius: 2px;
            }
            QProgressBar::chunk {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #6F7DF6, stop:1 #98A2FF);
                border-radius: 2px;
            }
        """)
        stats_layout.addWidget(self.storage_bar)

        # Divider
        div = QFrame()
        div.setFrameShape(QFrame.HLine)
        div.setFixedHeight(1)
        div.setStyleSheet("background-color: #222B45; border: none;")
        stats_layout.addWidget(div)

        # Bottom Scan Status Line
        status_line = QHBoxLayout()
        status_line.setSpacing(5)
        self.status_dot = QLabel("●")
        self.status_dot.setStyleSheet("color: #34D399; font-size: 7.5px;")
        status_line.addWidget(self.status_dot)

        status_text_col = QVBoxLayout()
        status_text_col.setSpacing(1)
        self.status_title_lbl = QLabel(tr("sidebar.index_uptodate"))
        self.status_title_lbl.setFont(QFont("Segoe UI", 8.5, QFont.DemiBold))
        self.status_title_lbl.setStyleSheet("color: #34D399;")

        self.last_scan_lbl = QLabel(tr("sidebar.last_scan_none"))
        self.last_scan_lbl.setFont(QFont("Segoe UI", 7.6))
        self.last_scan_lbl.setStyleSheet("color: #64748B;")
        status_text_col.addWidget(self.status_title_lbl)
        status_text_col.addWidget(self.last_scan_lbl)
        status_line.addLayout(status_text_col, stretch=1)

        self.refresh_btn = QPushButton()
        self.refresh_btn.setIcon(get_icon("refresh", "#94A3B8", 12))
        self.refresh_btn.setFixedSize(20, 20)
        self.refresh_btn.setFocusPolicy(Qt.NoFocus)
        self.refresh_btn.setToolTip(tr("sidebar.rescan_tooltip"))
        self.refresh_btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 10px;
                padding: 0;
            }
            QPushButton:hover {
                background: #202740;
            }
        """)
        self.refresh_btn.setCursor(Qt.PointingHandCursor)
        self.refresh_btn.clicked.connect(self.rescan_requested.emit)
        status_line.addWidget(self.refresh_btn)

        stats_layout.addLayout(status_line)
        self.stats_card.setCursor(Qt.PointingHandCursor)
        self.stats_card.mousePressEvent = self._on_stats_card_clicked
        main_layout.addWidget(self.stats_card)

    def _on_stats_card_clicked(self, event):
        if event.button() == Qt.LeftButton:
            self.set_active_tab(4)

    def set_active_tab(self, index: int):
        self._active_index = index
        icons = ["audio-lines", "compass", "heart", "hard-drive", "settings"]
        for i, btn in enumerate(self.nav_buttons):
            is_active = (i == index)
            btn.setProperty("active", "true" if is_active else "false")
            btn.setIcon(get_icon(icons[i], "#F8FAFC" if is_active else "#94A3B8", 16))
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        self.tab_changed.emit(index)

    def set_discover_badge(self, text: str = ""):
        if self.discover_badge_lbl is None:
            return
        if text:
            self.discover_badge_lbl.setText(text)
            self.discover_badge_lbl.show()
        else:
            self.discover_badge_lbl.hide()

    def set_cleaner_badge(self, count: int = 0):
        if self.cleaner_badge_lbl is None:
            return
        if count > 0:
            self.cleaner_badge_lbl.setText(str(count))
            self.cleaner_badge_lbl.show()
        else:
            self.cleaner_badge_lbl.hide()

    def retranslate_ui(self):
        for (key, _, _), btn in zip(self._nav_keys, self.nav_buttons):
            btn.setText(tr(key))
        self.stats_title_lbl.setText(tr("sidebar.stats_title"))
        self.refresh_btn.setToolTip(tr("sidebar.rescan_tooltip"))
        if hasattr(self, "_last_count"):
            self.update_stats(self._last_count, self._last_bytes, self._last_dir, self._last_scan_ts or None)
        else:
            self.status_title_lbl.setText(tr("sidebar.index_uptodate"))
            self.last_scan_lbl.setText(tr("sidebar.last_scan_none"))

    def set_scanning(self, scanning: bool, progress_text: str = ""):
        self._is_scanning = scanning
        if scanning:
            self.status_dot.setStyleSheet("color: #8E99FF; font-size: 8px;")
            self.status_title_lbl.setText(tr("sidebar.scanning"))
            self.status_title_lbl.setStyleSheet("color: #8E99FF;")
            self.last_scan_lbl.setText(progress_text or tr("sidebar.scanning_folder"))
        else:
            self.status_dot.setStyleSheet("color: #34D399; font-size: 8px;")
            self.status_title_lbl.setText(tr("sidebar.index_uptodate"))
            self.status_title_lbl.setStyleSheet("color: #34D399;")
            self._refresh_scan_timestamp()

    def update_stats(self, count: int, total_bytes: int, directory: str = "", scan_ts: Optional[float] = None):
        self._last_count = count
        self._last_bytes = total_bytes
        self._last_dir = directory
        self.maps_count_lbl.setText(tr("sidebar.maps_plural", count=f"{count:,}") if count != 1 else tr("sidebar.maps_singular"))

        gb = total_bytes / (1024 * 1024 * 1024)
        if gb >= 1.0:
            self.storage_size_lbl.setText(f"{gb:.1f} GB")
        else:
            mb = total_bytes / (1024 * 1024)
            self.storage_size_lbl.setText(f"{mb:.1f} MB")

        # Real drive usage from disk_usage — labeled clearly with drive letter & tooltip details
        pct_used = 0
        drive_prefix = "C:"
        tooltip_lines = [
            f"{tr('sidebar.stats_title')}: {count:,} ({self.storage_size_lbl.text()})"
        ]
        if directory:
            try:
                import os
                drive, _ = os.path.splitdrive(os.path.abspath(directory))
                if drive:
                    drive_prefix = drive
                usage = shutil.disk_usage(directory)
                if usage.total > 0:
                    pct_used = min(100, max(1, int(round((usage.used / usage.total) * 100))))
                    used_gb = usage.used / (1024 ** 3)
                    total_gb = usage.total / (1024 ** 3)
                    free_gb = usage.free / (1024 ** 3)
                    tooltip_lines.append(
                        f"{drive_prefix} {pct_used}% ({used_gb:.1f} / {total_gb:.1f} GB, {free_gb:.1f} GB free)"
                    )
                    tooltip_lines.append(directory)
            except Exception:
                pct_used = 0
        self.storage_pct_lbl.setText(tr("sidebar.drive_pct", drive=drive_prefix, pct=pct_used) if pct_used > 0 else tr("sidebar.local_disk"))
        self.storage_bar.setValue(pct_used)
        self.stats_card.setToolTip("\n".join(tooltip_lines))

        if scan_ts is not None:
            self._last_scan_ts = scan_ts
        elif self._last_scan_ts <= 0:
            self._last_scan_ts = time.time()

        self.set_scanning(False)

    def _refresh_scan_timestamp(self):
        if self._is_scanning or self._last_scan_ts <= 0:
            return
        elapsed = max(0, int(time.time() - self._last_scan_ts))
        if elapsed < 45:
            txt = tr("sidebar.last_scan_now")
        elif elapsed < 3600:
            txt = tr("sidebar.last_scan_min", n=max(1, elapsed // 60))
        elif elapsed < 86400:
            txt = tr("sidebar.last_scan_hr", n=elapsed // 3600)
        else:
            txt = tr("sidebar.last_scan_day", n=elapsed // 86400)
        self.last_scan_lbl.setText(txt)
