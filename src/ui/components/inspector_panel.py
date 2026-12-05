"""
RhythiaFinder - Inline Beatmap Inspector View Panel
Deep technical analysis page rendered seamlessly inside the main application stack (no modal popups).
"""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path
from typing import Optional
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont, QPixmap, QPainter, QColor, QPen, QPainterPath
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame,
    QTableWidget, QTableWidgetItem, QHeaderView, QApplication
)

from src.core.models import MapMetadata
from src.ui.icons import get_icon
from src.utils.file_utils import open_folder, reveal_in_explorer
from src.utils.i18n import tr


class InspectorPanel(QWidget):
    back_requested = Signal()
    play_requested = Signal(object)     # MapMetadata
    favorite_toggled = Signal(object)   # MapMetadata
    path_copied = Signal(str)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._meta: Optional[MapMetadata] = None
        self.setStyleSheet("""
            InspectorPanel {
                background-color: #0B0E17;
            }
            QLabel {
                border: none;
                background: transparent;
            }
        """)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 14, 20, 16)
        layout.setSpacing(12)

        # Top navigation row
        nav_row = QHBoxLayout()
        self.back_btn = QPushButton(tr("insp.back"))
        self.back_btn.setFixedHeight(30)
        self.back_btn.setFocusPolicy(Qt.NoFocus)
        self.back_btn.setCursor(Qt.PointingHandCursor)
        self.back_btn.setStyleSheet("""
            QPushButton {
                background-color: #131829;
                border: 1px solid #222B45;
                border-radius: 14px;
                color: #F8FAFC;
                padding: 0 14px;
                min-height: 28px;
                font-size: 11px;
                font-weight: 600;
            }
            QPushButton:hover {
                border: 1px solid #6F7DF6;
                background-color: #181F36;
            }
        """)
        self.back_btn.clicked.connect(self.back_requested.emit)
        nav_row.addWidget(self.back_btn)

        nav_row.addSpacing(8)
        self.page_title_lbl = QLabel(tr("insp.title"))
        self.page_title_lbl.setFont(QFont("Segoe UI", 13, QFont.Bold))
        self.page_title_lbl.setStyleSheet("color: #94A3B8;")
        nav_row.addWidget(self.page_title_lbl)
        nav_row.addStretch()
        layout.addLayout(nav_row)

        # Header Card
        header_card = QFrame()
        header_card.setObjectName("InspHeadCard")
        header_card.setStyleSheet("""
            #InspHeadCard {
                background-color: #131829;
                border: 1px solid #222B45;
                border-radius: 12px;
            }
        """)
        header_row = QHBoxLayout(header_card)
        header_row.setContentsMargins(14, 12, 14, 12)
        header_row.setSpacing(14)

        self.cover_lbl = QLabel()
        self.cover_lbl.setFixedSize(72, 72)
        self.cover_lbl.setStyleSheet("border-radius: 10px; background-color: #0D1019; border: 1px solid #222B45;")
        header_row.addWidget(self.cover_lbl)

        title_col = QVBoxLayout()
        title_col.setSpacing(3)
        self.title_lbl = QLabel("—")
        self.title_lbl.setFont(QFont("Segoe UI", 14, QFont.Bold))
        self.title_lbl.setStyleSheet("color: #F8FAFC;")
        title_col.addWidget(self.title_lbl)

        self.sub_lbl = QLabel("—")
        self.sub_lbl.setFont(QFont("Segoe UI", 10))
        self.sub_lbl.setStyleSheet("color: #94A3B8;")
        title_col.addWidget(self.sub_lbl)

        self.fmt_lbl = QLabel("—")
        self.fmt_lbl.setFont(QFont("Segoe UI", 9))
        self.fmt_lbl.setStyleSheet("color: #64748B;")
        title_col.addWidget(self.fmt_lbl)
        header_row.addLayout(title_col, stretch=1)

        layout.addWidget(header_card)

        # Technical Specs Table
        table_frame = QFrame()
        table_frame.setObjectName("InspTableBox")
        table_frame.setStyleSheet("""
            #InspTableBox {
                background-color: #131829;
                border: 1px solid #222B45;
                border-radius: 12px;
            }
        """)
        tf_layout = QVBoxLayout(table_frame)
        tf_layout.setContentsMargins(10, 10, 10, 10)

        self.table = QTableWidget()
        self.table.setColumnCount(2)
        self.table.setHorizontalHeaderLabels(["Property", "Value"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        tf_layout.addWidget(self.table)
        layout.addWidget(table_frame, stretch=1)

        # Bottom Pill Actions Row
        actions_row = QHBoxLayout()
        actions_row.setSpacing(8)

        pill_btn = """
            QPushButton {
                background-color: #131829;
                border: 1px solid #222B45;
                border-radius: 14px;
                color: #F8FAFC;
                padding: 0 14px;
                min-height: 28px;
                font-size: 11px;
                font-weight: 500;
            }
            QPushButton:hover {
                background-color: #181F36;
                border: 1px solid #6F7DF6;
            }
        """

        self.play_btn = QPushButton(tr("right.play_preview"))
        self.play_btn.setIcon(get_icon("play", "#FFFFFF", 13))
        self.play_btn.setFixedHeight(32)
        self.play_btn.setFocusPolicy(Qt.NoFocus)
        self.play_btn.setCursor(Qt.PointingHandCursor)
        self.play_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #6F7DF6, stop:1 #98A2FF);
                color: #FFFFFF;
                border: none;
                border-radius: 15px;
                padding: 0 16px;
                min-height: 32px;
                font-weight: 600;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #7F8DF9, stop:1 #AAB3FF);
            }
        """)
        self.play_btn.clicked.connect(lambda: self._meta and self.play_requested.emit(self._meta))
        actions_row.addWidget(self.play_btn)

        self.fav_btn = QPushButton(tr("card.toggle_fav"))
        self.fav_btn.setIcon(get_icon("heart", "#E17D87", 13))
        self.fav_btn.setFixedHeight(30)
        self.fav_btn.setFocusPolicy(Qt.NoFocus)
        self.fav_btn.setStyleSheet(pill_btn)
        self.fav_btn.setCursor(Qt.PointingHandCursor)
        self.fav_btn.clicked.connect(lambda: self._meta and self.favorite_toggled.emit(self._meta))
        actions_row.addWidget(self.fav_btn)

        self.open_btn = QPushButton(tr("right.open_folder"))
        self.open_btn.setIcon(get_icon("folder", "#F8FAFC", 13))
        self.open_btn.setFixedHeight(30)
        self.open_btn.setFocusPolicy(Qt.NoFocus)
        self.open_btn.setStyleSheet(pill_btn)
        self.open_btn.setCursor(Qt.PointingHandCursor)
        self.open_btn.clicked.connect(self._open_parent_folder)
        actions_row.addWidget(self.open_btn)

        self.reveal_btn = QPushButton(tr("card.reveal"))
        self.reveal_btn.setIcon(get_icon("external-link", "#F8FAFC", 13))
        self.reveal_btn.setFixedHeight(30)
        self.reveal_btn.setFocusPolicy(Qt.NoFocus)
        self.reveal_btn.setStyleSheet(pill_btn)
        self.reveal_btn.setCursor(Qt.PointingHandCursor)
        self.reveal_btn.clicked.connect(lambda: self._meta and reveal_in_explorer(self._meta.file_path))
        actions_row.addWidget(self.reveal_btn)

        self.copy_btn = QPushButton(tr("right.copy_path"))
        self.copy_btn.setIcon(get_icon("copy", "#F8FAFC", 13))
        self.copy_btn.setFixedHeight(30)
        self.copy_btn.setFocusPolicy(Qt.NoFocus)
        self.copy_btn.setStyleSheet(pill_btn)
        self.copy_btn.setCursor(Qt.PointingHandCursor)
        self.copy_btn.clicked.connect(self._copy_path)
        actions_row.addWidget(self.copy_btn)

        actions_row.addStretch()
        layout.addLayout(actions_row)

    def set_metadata(self, meta: MapMetadata):
        self._meta = meta
        self.title_lbl.setText(meta.title)
        self.sub_lbl.setText(f"{meta.artist}  ·  {tr('card.mapped_by', mapper=meta.mapper)}")
        fmt_text = "RHM Archive" if meta.file_name.lower().endswith(".rhm") else meta.format.label
        self.fmt_lbl.setText(f"Format: {fmt_text}  ·  ID: {meta.id}")

        if meta.cover_path and os.path.exists(meta.cover_path):
            pix = QPixmap(meta.cover_path)
            if not pix.isNull():
                scaled = pix.scaled(72, 72, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
                out = QPixmap(72, 72)
                out.fill(Qt.transparent)
                p = QPainter(out)
                p.setRenderHint(QPainter.Antialiasing)
                path = QPainterPath()
                path.addRoundedRect(0, 0, 72, 72, 9, 9)
                p.setClipPath(path)
                p.drawPixmap(0, 0, scaled)
                p.end()
                self.cover_lbl.setPixmap(out)
            else:
                self._draw_placeholder()
        else:
            self._draw_placeholder()

        mtime_str = datetime.fromtimestamp(meta.mtime).strftime("%Y-%m-%d %H:%M:%S") if meta.mtime else "Unknown"
        rows = [
            ("Difficulty Tier", f"{meta.difficulty.display_name} ({meta.difficulty_name})"),
            ("Star Rating", f"{meta.difficulty_rating:.2f} ★" if meta.difficulty_rating > 0 else "Unrated"),
            ("Tempo / BPM", f"{meta.bpm:.1f} BPM" if meta.bpm > 0 else "Unknown"),
            ("Total Notes", f"{meta.note_count:,}"),
            ("Song Duration", f"{meta.formatted_duration} ({meta.duration_ms} ms)"),
            ("Quantum Grid", "Enabled (Continuous Coordinates)" if meta.is_quantum else "Disabled (3x3 Grid)"),
            ("File Format", fmt_text),
            ("File Size", f"{meta.file_size:,} bytes ({meta.formatted_size})"),
            ("File Hash (SHA-256)", meta.file_hash or "N/A"),
            ("Content Hash", meta.content_hash or "N/A"),
            ("Audio Track", "Playable / Extracted" if meta.has_audio else "None"),
            ("Cover Artwork", "Available" if meta.has_cover else "None"),
            ("File Path", meta.file_path),
            ("Last Modified", mtime_str),
            ("Integrity Status", "Corrupted: " + (meta.error_message or "") if meta.is_corrupt else "Valid & Verified"),
        ]
        self.table.setRowCount(len(rows))
        for r_idx, (prop, val) in enumerate(rows):
            p_item = QTableWidgetItem(prop)
            p_item.setForeground(QColor("#94A3B8"))
            v_item = QTableWidgetItem(str(val))
            v_item.setForeground(QColor("#E17D87" if prop == "Integrity Status" and meta.is_corrupt else "#F8FAFC"))
            self.table.setItem(r_idx, 0, p_item)
            self.table.setItem(r_idx, 1, v_item)

    def _draw_placeholder(self):
        pix = QPixmap(72, 72)
        pix.fill(QColor("#131829"))
        p = QPainter(pix)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor("#232C4A"), 1.3))
        p.drawEllipse(11, 11, 50, 50)
        p.drawEllipse(23, 23, 26, 26)
        p.end()
        self.cover_lbl.setPixmap(pix)

    def retranslate_ui(self):
        self.back_btn.setText(tr("insp.back"))
        self.page_title_lbl.setText(tr("insp.title"))
        self.play_btn.setText(tr("right.play_preview"))
        self.fav_btn.setText(tr("card.toggle_fav"))
        self.open_btn.setText(tr("right.open_folder"))
        self.reveal_btn.setText(tr("card.reveal"))
        self.copy_btn.setText(tr("right.copy_path"))
        if self._meta:
            self.set_metadata(self._meta)

    def _open_parent_folder(self):
        if self._meta:
            p = Path(self._meta.file_path)
            if p.exists():
                open_folder(str(p if p.is_dir() else p.parent))

    def _copy_path(self):
        if self._meta:
            QApplication.clipboard().setText(self._meta.file_path)
            self.path_copied.emit(self._meta.file_path)
