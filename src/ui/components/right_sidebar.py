"""
RhythiaFinder - Right Sidebar Component
Live Download Queue with interactive Pause/Resume/Retry/Cancel controls + Selected Beatmap technical inspector.
Zero hardcoded dummy data or fake timestamps: reflects real application state cleanly.
"""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap, QPainter, QColor, QFont, QPen, QPainterPath
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame,
    QProgressBar, QSizePolicy, QScrollArea
)

from src.core.models import MapMetadata, DifficultyTier, MapFormat
from src.core.downloaders import DownloadManager, DownloadTask, DownloadStatus
from src.ui.icons import get_icon
from src.utils.file_utils import open_folder
from src.utils.i18n import tr
from src.utils.image_loader import AsyncImageLoader


def _round_pixmap(pix: QPixmap, width: int, height: int, radius: float = 8.0) -> QPixmap:
    scaled = pix.scaled(width, height, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
    x_off = max(0, (scaled.width() - width) // 2)
    y_off = max(0, (scaled.height() - height) // 2)
    cropped = scaled.copy(x_off, y_off, min(width, scaled.width()), min(height, scaled.height()))

    out = QPixmap(width, height)
    out.fill(Qt.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(0, 0, width, height, radius, radius)
    p.setClipPath(path)
    p.drawPixmap(0, 0, cropped)
    p.end()
    return out


class _QueueItemWidget(QFrame):
    pause_clicked = Signal(str)
    resume_clicked = Signal(str)
    retry_clicked = Signal(str)
    cancel_clicked = Signal(str)

    def __init__(self, task: DownloadTask, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.task_id = task.id
        self._cover_url = task.artwork_path
        self.setObjectName("QueueItemBox")
        self.setStyleSheet("""
            #QueueItemBox {
                background-color: #111524;
                border: 1px solid #1E253B;
                border-radius: 7px;
            }
            #QueueItemBox QLabel {
                border: none;
                background: transparent;
            }
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(7, 6, 7, 6)
        layout.setSpacing(8)

        self.thumb = QLabel()
        self.thumb.setFixedSize(36, 36)
        self.thumb.setStyleSheet("border-radius: 5px; background-color: #0D1019;")
        layout.addWidget(self.thumb)

        col = QVBoxLayout()
        col.setSpacing(2)

        top = QHBoxLayout()
        top.setSpacing(4)
        self.title_lbl = QLabel()
        self.title_lbl.setFont(QFont("Segoe UI", 9, QFont.DemiBold))
        self.title_lbl.setStyleSheet("color: #F8FAFC;")
        self.title_lbl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        top.addWidget(self.title_lbl, stretch=1)

        self.pct_lbl = QLabel()
        self.pct_lbl.setFont(QFont("Segoe UI", 8.5, QFont.Bold))
        top.addWidget(self.pct_lbl)
        col.addLayout(top)

        self.pb = QProgressBar()
        self.pb.setRange(0, 100)
        self.pb.setFixedHeight(3)
        self.pb.setTextVisible(False)
        col.addWidget(self.pb)

        self.sub_lbl = QLabel()
        self.sub_lbl.setStyleSheet("color: #94A3B8; font-size: 8.5px;")
        self.sub_lbl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        col.addWidget(self.sub_lbl)

        layout.addLayout(col, stretch=1)

        # Action buttons
        btn_style = """
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 4px;
                padding: 0;
            }
            QPushButton:hover {
                background-color: #202742;
            }
        """
        self.action_btn = QPushButton()
        self.action_btn.setFixedSize(20, 20)
        self.action_btn.setStyleSheet(btn_style)
        self.action_btn.setCursor(Qt.PointingHandCursor)
        self.action_btn.clicked.connect(self._on_action_btn)
        layout.addWidget(self.action_btn)

        self.close_btn = QPushButton()
        self.close_btn.setIcon(get_icon("x", "#94A3B8", 12))
        self.close_btn.setFixedSize(20, 20)
        self.close_btn.setToolTip("Cancel / Remove")
        self.close_btn.setStyleSheet(btn_style)
        self.close_btn.setCursor(Qt.PointingHandCursor)
        self.close_btn.clicked.connect(lambda: self.cancel_clicked.emit(self.task_id))
        layout.addWidget(self.close_btn)

        self._current_status = task.status
        self.update_task(task)
        self.load_cover()

    def load_cover(self):
        pix = AsyncImageLoader.instance().get_pixmap_sync(self._cover_url, 36) if self._cover_url else None
        if pix:
            self.thumb.setPixmap(_round_pixmap(pix, 36, 36, 5.0))
        else:
            p = QPixmap(36, 36)
            p.fill(QColor("#131829"))
            painter = QPainter(p)
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setPen(QPen(QColor("#2A3554"), 1.2))
            painter.drawEllipse(6, 6, 24, 24)
            painter.drawEllipse(13, 13, 10, 10)
            painter.end()
            self.thumb.setPixmap(p)

    def _elide(self, lbl: QLabel, text: str, max_w: int = 135) -> str:
        return lbl.fontMetrics().elidedText(text, Qt.ElideRight, max_w)

    def update_task(self, task: DownloadTask):
        self._current_status = task.status
        self.title_lbl.setText(self._elide(self.title_lbl, task.title, 128))
        self.title_lbl.setToolTip(f"{task.artist} - {task.title}")

        st = task.status
        if st == DownloadStatus.DOWNLOADING:
            pct = task.progress_pct
            self.pct_lbl.setText(f"{pct}%")
            self.pct_lbl.setStyleSheet("color: #8E99FF; font-size: 8.5px; font-weight: bold;")
            self.pb.setValue(pct)
            self.pb.show()
            spd = f" · {task.formatted_speed}" if task.formatted_speed else ""
            self.sub_lbl.setText(self._elide(self.sub_lbl, f"{task.formatted_transferred}{spd}", 155))
            self.action_btn.setIcon(get_icon("pause", "#94A3B8", 12))
            self.action_btn.setToolTip("Pause")
            self.action_btn.show()
        elif st == DownloadStatus.QUEUED:
            self.pct_lbl.setText("Queued")
            self.pct_lbl.setStyleSheet("color: #94A3B8; font-size: 8px; font-weight: 600;")
            self.pb.setValue(task.progress_pct)
            self.pb.hide()
            self.sub_lbl.setText("Waiting in queue...")
            self.action_btn.setIcon(get_icon("clock", "#64748B", 12))
            self.action_btn.setToolTip("Pause queued download")
            self.action_btn.show()
        elif st == DownloadStatus.PAUSED:
            self.pct_lbl.setText(f"{task.progress_pct}%")
            self.pct_lbl.setStyleSheet("color: #E3A66B; font-size: 8.5px; font-weight: bold;")
            self.pb.setValue(task.progress_pct)
            self.pb.show()
            self.sub_lbl.setText(f"Paused · {task.formatted_transferred}")
            self.action_btn.setIcon(get_icon("play", "#8E99FF", 11))
            self.action_btn.setToolTip("Resume")
            self.action_btn.show()
        elif st in (DownloadStatus.EXTRACTING, DownloadStatus.INSTALLING):
            self.pct_lbl.setText("100%")
            self.pct_lbl.setStyleSheet("color: #70B9C8; font-size: 8.5px; font-weight: bold;")
            self.pb.setValue(100)
            self.pb.show()
            self.sub_lbl.setText("Installing into library...")
            self.action_btn.hide()
        elif st == DownloadStatus.COMPLETED:
            self.pct_lbl.setText("Ready")
            self.pct_lbl.setStyleSheet("color: #34D399; font-size: 8.5px; font-weight: bold;")
            self.pb.hide()
            self.sub_lbl.setText("Installed cleanly")
            self.action_btn.setIcon(get_icon("check", "#34D399", 12))
            self.action_btn.setToolTip("Installed")
            self.action_btn.show()
        elif st == DownloadStatus.FAILED:
            self.pct_lbl.setText("Failed")
            self.pct_lbl.setStyleSheet("color: #E17D87; font-size: 8.5px; font-weight: bold;")
            self.pb.hide()
            self.sub_lbl.setText(self._elide(self.sub_lbl, task.error_message or "Download error", 150))
            self.sub_lbl.setToolTip(task.error_message)
            self.action_btn.setIcon(get_icon("refresh", "#E17D87", 12))
            self.action_btn.setToolTip("Retry")
            self.action_btn.show()
        else:
            self.pct_lbl.setText("Cancelled")
            self.pct_lbl.setStyleSheet("color: #64748B; font-size: 8px;")
            self.pb.hide()
            self.sub_lbl.setText("Cancelled")
            self.action_btn.setIcon(get_icon("refresh", "#94A3B8", 12))
            self.action_btn.setToolTip("Retry")
            self.action_btn.show()

    def _on_action_btn(self):
        if self._current_status in (DownloadStatus.DOWNLOADING, DownloadStatus.QUEUED):
            self.pause_clicked.emit(self.task_id)
        elif self._current_status == DownloadStatus.PAUSED:
            self.resume_clicked.emit(self.task_id)
        elif self._current_status in (DownloadStatus.FAILED, DownloadStatus.CANCELLED):
            self.retry_clicked.emit(self.task_id)


class RightSidebar(QFrame):
    play_requested = Signal(object)         # MapMetadata
    open_details_dialog = Signal(object)    # MapMetadata
    favorite_toggled = Signal(object)       # MapMetadata
    view_downloads_clicked = Signal()
    path_copied = Signal(str)               # copied path

    def __init__(self, download_manager: DownloadManager, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.download_manager = download_manager
        self._current_meta: Optional[MapMetadata] = None
        self._playing_meta_path: Optional[str] = None
        self._is_playing: bool = False
        self._queue_collapsed: bool = False
        self._task_widgets: Dict[str, _QueueItemWidget] = {}

        self.setFixedWidth(300)
        self.setStyleSheet("""
            RightSidebar {
                background-color: #0D111C;
                border-left: 1px solid #1B2238;
            }
        """)

        self._init_ui()
        self._connect_downloader()
        AsyncImageLoader.instance().image_loaded.connect(self._on_remote_cover_loaded)
        self.refresh_queue()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(12, 10, 12, 10)
        main_layout.setSpacing(10)

        # 1. Top Card: Download Queue
        self.queue_card = QFrame()
        self.queue_card.setObjectName("QueueCard")
        self.queue_card.setStyleSheet("""
            #QueueCard {
                background-color: #111624;
                border: 1px solid #1B2238;
                border-radius: 12px;
            }
            #QueueCard QLabel {
                border: none;
                background: transparent;
            }
        """)
        self.queue_layout = QVBoxLayout(self.queue_card)
        self.queue_layout.setContentsMargins(12, 10, 12, 10)
        self.queue_layout.setSpacing(7)

        # Header
        q_head = QHBoxLayout()
        q_icon = QLabel()
        q_icon.setPixmap(get_icon("download", "#F8FAFC", 13).pixmap(13, 13))
        q_head.addWidget(q_icon)

        self.q_title = QLabel(tr("right.dl_queue"))
        self.q_title.setFont(QFont("Segoe UI", 10, QFont.DemiBold))
        self.q_title.setStyleSheet("color: #F8FAFC; font-weight: 600;")
        q_head.addWidget(self.q_title)
        q_head.addStretch()

        self.active_count_pill = QLabel(tr("right.active_count", n=0))
        self.active_count_pill.setStyleSheet(
            "background-color: #1E243B; color: #8E99FF; border-radius: 8px; "
            "padding: 2px 8px; font-size: 9.5px; font-weight: 600;"
        )
        q_head.addWidget(self.active_count_pill)

        self.collapse_btn = QPushButton()
        self.collapse_btn.setIcon(get_icon("chevron-down", "#94A3B8", 12))
        self.collapse_btn.setFixedSize(20, 20)
        self.collapse_btn.setFocusPolicy(Qt.NoFocus)
        self.collapse_btn.setCursor(Qt.PointingHandCursor)
        self.collapse_btn.setStyleSheet("background: transparent; border: none; padding: 0;")
        self.collapse_btn.clicked.connect(self._toggle_queue_collapse)
        q_head.addWidget(self.collapse_btn)
        self.queue_layout.addLayout(q_head)

        # Dynamic Tasks Container
        self.tasks_host = QWidget()
        self.tasks_host.setStyleSheet("background: transparent;")
        self.tasks_container = QVBoxLayout(self.tasks_host)
        self.tasks_container.setContentsMargins(0, 0, 0, 0)
        self.tasks_container.setSpacing(5)
        self.queue_layout.addWidget(self.tasks_host)

        # "View all downloads →" button
        self.view_dl_btn = QPushButton(tr("right.view_all_dl"))
        self.view_dl_btn.setFocusPolicy(Qt.NoFocus)
        self.view_dl_btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                color: #8E99FF;
                font-size: 10px;
                font-weight: 600;
                padding: 2px;
            }
            QPushButton:hover {
                color: #AAB3FF;
            }
        """)
        self.view_dl_btn.setCursor(Qt.PointingHandCursor)
        self.view_dl_btn.clicked.connect(self.view_downloads_clicked.emit)
        self.queue_layout.addWidget(self.view_dl_btn, alignment=Qt.AlignCenter)

        main_layout.addWidget(self.queue_card)

        # 2. Bottom Card: Selected Beatmap Inspection (flex-col: scrollable upper specs + pinned footer dock)
        self.details_card = QFrame()
        self.details_card.setObjectName("DetailsCard")
        self.details_card.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
        self.details_card.setMinimumHeight(0)
        self.details_card.setStyleSheet("""
            #DetailsCard {
                background-color: #111624;
                border: 1px solid #1B2238;
                border-radius: 12px;
            }
            #DetailsCard QLabel {
                border: none;
                background: transparent;
            }
        """)
        card_outer = QVBoxLayout(self.details_card)
        card_outer.setContentsMargins(0, 0, 0, 0)
        card_outer.setSpacing(0)

        # Upper scrollable metadata container (min-h-0 flex-1 overflow-y-auto)
        self.meta_scroll = QScrollArea()
        self.meta_scroll.setWidgetResizable(True)
        self.meta_scroll.setFrameShape(QFrame.NoFrame)
        self.meta_scroll.setMinimumHeight(0)
        self.meta_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.meta_scroll.setStyleSheet("background: transparent; border: none;")

        meta_host = QWidget()
        meta_host.setStyleSheet("background: transparent;")
        details_layout = QVBoxLayout(meta_host)
        details_layout.setContentsMargins(12, 10, 12, 8)
        details_layout.setSpacing(6)

        # Cover Artwork
        self.cover_box = QLabel()
        self.cover_box.setFixedHeight(78)
        self.cover_box.setAlignment(Qt.AlignCenter)
        self.cover_box.setStyleSheet("background-color: #090C14; border: 1px solid #1B2238; border-radius: 8px;")
        self._draw_placeholder_cover()
        details_layout.addWidget(self.cover_box)

        # Track Title Row (+ compact Favorite Heart toggle)
        title_row = QHBoxLayout()
        title_row.setContentsMargins(0, 0, 0, 0)
        title_row.setSpacing(4)

        self.title_lbl = QLabel(tr("right.no_map"))
        self.title_lbl.setFont(QFont("Segoe UI", 11.5, QFont.Bold))
        self.title_lbl.setStyleSheet("color: #F8FAFC;")
        self.title_lbl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        title_row.addWidget(self.title_lbl, stretch=1)

        self.fav_btn = QPushButton()
        self.fav_btn.setIcon(get_icon("heart", "#73839E", 14))
        self.fav_btn.setFixedSize(24, 24)
        self.fav_btn.setFocusPolicy(Qt.NoFocus)
        self.fav_btn.setCursor(Qt.PointingHandCursor)
        self.fav_btn.setToolTip(tr("card.toggle_fav"))
        self.fav_btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 12px;
                padding: 0;
            }
            QPushButton:hover {
                background-color: #1B233B;
            }
        """)
        self.fav_btn.clicked.connect(lambda: self._current_meta and self.favorite_toggled.emit(self._current_meta))
        title_row.addWidget(self.fav_btn)
        details_layout.addLayout(title_row)

        self.artist_lbl = QLabel(tr("right.select_map"))
        self.artist_lbl.setFont(QFont("Segoe UI", 9.5))
        self.artist_lbl.setStyleSheet("color: #A1AEC4;")
        self.artist_lbl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        details_layout.addWidget(self.artist_lbl)

        # Badges Row
        self.badges_layout = QHBoxLayout()
        self.badges_layout.setSpacing(5)

        self.diff_badge = QLabel("—")
        self.diff_badge.setStyleSheet(
            "background-color: #1A2033; color: #A1AEC4; border: 1px solid #2A334D; "
            "border-radius: 4px; padding: 1px 6px; font-weight: 600; font-size: 9.5px;"
        )
        self.badges_layout.addWidget(self.diff_badge)

        self.bpm_badge = QLabel("— BPM")
        self.bpm_badge.setStyleSheet("color: #A1AEC4; font-size: 9.5px;")
        self.badges_layout.addWidget(self.bpm_badge)

        self.notes_badge = QLabel("0 notes")
        self.notes_badge.setStyleSheet("color: #A1AEC4; font-size: 9.5px;")
        self.badges_layout.addWidget(self.notes_badge)

        self.dur_badge = QLabel("--:--")
        self.dur_badge.setStyleSheet("color: #A1AEC4; font-size: 9.5px;")
        self.badges_layout.addWidget(self.dur_badge)

        self.quantum_badge = QLabel("Quantum")
        self.quantum_badge.setStyleSheet(
            "background-color: #12292E; color: #70B9C8; border: 1px solid #224F57; "
            "border-radius: 4px; padding: 1px 5px; font-size: 9.5px; font-weight: 600;"
        )
        self.quantum_badge.hide()
        self.badges_layout.addWidget(self.quantum_badge)

        self.badges_layout.addStretch()
        details_layout.addLayout(self.badges_layout)

        # Two-Column Technical Specs (Gameplay vs File Info)
        specs_row = QHBoxLayout()
        specs_row.setSpacing(14)

        gameplay_col = QVBoxLayout()
        gameplay_col.setSpacing(2)
        gh_row = QHBoxLayout()
        gh_row.setSpacing(4)
        gh_ico = QLabel()
        gh_ico.setPixmap(get_icon("disc", "#98A2FF", 11).pixmap(11, 11))
        gh_row.addWidget(gh_ico)
        self.gh_lbl = QLabel(tr("right.gameplay"))
        self.gh_lbl.setFont(QFont("Segoe UI", 8.8, QFont.Bold))
        self.gh_lbl.setStyleSheet("color: #98A2FF;")
        gh_row.addWidget(self.gh_lbl)
        gh_row.addStretch()
        gameplay_col.addLayout(gh_row)

        self.lbl_diff, self.val_diff = self._add_spec_item(gameplay_col, tr("right.difficulty"), "—")
        self.lbl_bpm, self.val_bpm = self._add_spec_item(gameplay_col, "BPM", "—")
        self.lbl_notes, self.val_notes = self._add_spec_item(gameplay_col, tr("right.notes"), "—")
        self.lbl_dur, self.val_dur = self._add_spec_item(gameplay_col, tr("right.duration"), "—")
        self.lbl_fmt, self.val_fmt = self._add_spec_item(gameplay_col, tr("right.format"), "—")
        specs_row.addLayout(gameplay_col, stretch=1)

        file_col = QVBoxLayout()
        file_col.setSpacing(2)
        self.fh_lbl = QLabel(tr("right.file_info"))
        self.fh_lbl.setFont(QFont("Segoe UI", 8.8, QFont.Bold))
        self.fh_lbl.setStyleSheet("color: #98A2FF;")
        file_col.addWidget(self.fh_lbl)

        self.lbl_size, self.val_size = self._add_spec_item(file_col, tr("right.size"), "—")
        self.lbl_mod, self.val_mod = self._add_spec_item(file_col, tr("right.modified"), "—")
        self.lbl_mapper, self.val_mapper = self._add_spec_item(file_col, tr("right.mapper"), "—")
        self.lbl_ver, self.val_ver = self._add_spec_item(file_col, tr("right.version"), "—")
        file_col.addStretch()
        specs_row.addLayout(file_col, stretch=1)

        details_layout.addLayout(specs_row)
        details_layout.addStretch(1)

        self.meta_scroll.setWidget(meta_host)
        card_outer.addWidget(self.meta_scroll, stretch=1)

        # Hairline Divider between scrollable specs and pinned action dock
        dock_sep = QFrame()
        dock_sep.setFrameShape(QFrame.HLine)
        dock_sep.setFixedHeight(1)
        dock_sep.setStyleSheet("background-color: #1B2238; border: none;")
        card_outer.addWidget(dock_sep)

        # Pinned Bottom Action Dock (flex-col with consistent 8px gap — ZERO overlap at any resolution)
        self.footer_dock = QWidget()
        self.footer_dock.setStyleSheet("background: transparent;")
        footer_layout = QVBoxLayout(self.footer_dock)
        footer_layout.setContentsMargins(12, 10, 12, 10)
        footer_layout.setSpacing(8)

        # Primary Play / Pause Preview Pill Button (exact 34px height, 0 vertical CSS padding)
        self.play_btn = QPushButton(tr("right.play_preview"))
        self.play_btn.setIcon(get_icon("play", "#FFFFFF", 13))
        self.play_btn.setFixedHeight(34)
        self.play_btn.setFocusPolicy(Qt.NoFocus)
        self.play_btn.setCursor(Qt.PointingHandCursor)
        self.play_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #7480F5, stop:1 #98A2FF);
                color: #FFFFFF;
                border: none;
                border-radius: 17px;
                min-height: 34px;
                max-height: 34px;
                padding: 0 14px;
                font-weight: 600;
                font-size: 11.5px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #838EF8, stop:1 #AAB3FF);
            }
            QPushButton:pressed {
                background: #5E6AE0;
            }
            QPushButton:disabled {
                background: #1B2034;
                color: #475569;
            }
        """)
        self.play_btn.clicked.connect(lambda: self._current_meta and self.play_requested.emit(self._current_meta))
        footer_layout.addWidget(self.play_btn)

        # Secondary Actions Row strictly BELOW play_btn (Open Folder & Copy Path)
        sec_row = QHBoxLayout()
        sec_row.setContentsMargins(0, 0, 0, 0)
        sec_row.setSpacing(8)

        sec_btn_style = """
            QPushButton {
                background-color: #151B2E;
                border: 1px solid #242E4C;
                border-radius: 14px;
                color: #F8FAFC;
                font-size: 10.5px;
                font-weight: 500;
                min-height: 28px;
                max-height: 28px;
                padding: 0 10px;
            }
            QPushButton:hover {
                background-color: #1E2642;
                border: 1px solid #6F7DF6;
            }
            QPushButton:pressed {
                background-color: #222C4A;
            }
        """
        self.open_folder_btn = QPushButton(tr("right.open_folder"))
        self.open_folder_btn.setIcon(get_icon("folder", "#F8FAFC", 12))
        self.open_folder_btn.setFixedHeight(30)
        self.open_folder_btn.setFocusPolicy(Qt.NoFocus)
        self.open_folder_btn.setCursor(Qt.PointingHandCursor)
        self.open_folder_btn.setStyleSheet(sec_btn_style)
        self.open_folder_btn.clicked.connect(self._open_folder)
        sec_row.addWidget(self.open_folder_btn, stretch=1)

        self.copy_path_btn = QPushButton(tr("right.copy_path"))
        self.copy_path_btn.setIcon(get_icon("copy", "#F8FAFC", 12))
        self.copy_path_btn.setFixedHeight(30)
        self.copy_path_btn.setFocusPolicy(Qt.NoFocus)
        self.copy_path_btn.setCursor(Qt.PointingHandCursor)
        self.copy_path_btn.setStyleSheet(sec_btn_style)
        self.copy_path_btn.clicked.connect(self._copy_path)
        sec_row.addWidget(self.copy_path_btn, stretch=1)
        footer_layout.addLayout(sec_row)

        # Show Details link strictly below sec_row
        self.show_details_btn = QPushButton(tr("right.show_details"))
        self.show_details_btn.setIcon(get_icon("info", "#A1AEC4", 11))
        self.show_details_btn.setFixedHeight(22)
        self.show_details_btn.setFocusPolicy(Qt.NoFocus)
        self.show_details_btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                color: #A1AEC4;
                font-size: 10px;
                font-weight: 500;
                padding: 0 10px;
                border-radius: 11px;
                min-height: 22px;
                max-height: 22px;
            }
            QPushButton:hover {
                color: #F8FAFC;
                background-color: rgba(116, 128, 245, 0.12);
            }
        """)
        self.show_details_btn.setCursor(Qt.PointingHandCursor)
        self.show_details_btn.clicked.connect(
            lambda: self._current_meta and self.open_details_dialog.emit(self._current_meta)
        )
        footer_layout.addWidget(self.show_details_btn, alignment=Qt.AlignCenter)

        card_outer.addWidget(self.footer_dock)
        main_layout.addWidget(self.details_card, stretch=1)

    def _add_spec_item(self, layout: QVBoxLayout, label: str, value: str):
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(4)
        l_lbl = QLabel(label)
        l_lbl.setStyleSheet("color: #73839E; font-size: 9.5px;")
        row.addWidget(l_lbl)
        v_lbl = QLabel(value)
        v_lbl.setAlignment(Qt.AlignRight)
        v_lbl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        v_lbl.setStyleSheet("color: #F8FAFC; font-size: 9.5px;")
        row.addWidget(v_lbl, stretch=1)
        layout.addLayout(row)
        return l_lbl, v_lbl

    def retranslate_ui(self):
        self.q_title.setText(tr("right.dl_queue"))
        self.view_dl_btn.setText(tr("right.view_all_dl"))
        self.gh_lbl.setText(tr("right.gameplay"))
        self.fh_lbl.setText(tr("right.file_info"))
        self.lbl_diff.setText(tr("right.difficulty"))
        self.lbl_notes.setText(tr("right.notes"))
        self.lbl_dur.setText(tr("right.duration"))
        self.lbl_fmt.setText(tr("right.format"))
        self.lbl_size.setText(tr("right.size"))
        self.lbl_mod.setText(tr("right.modified"))
        self.lbl_mapper.setText(tr("right.mapper"))
        self.lbl_ver.setText(tr("right.version"))
        self.open_folder_btn.setText(tr("right.open_folder"))
        self.copy_path_btn.setText(tr("right.copy_path"))
        self.show_details_btn.setText(tr("right.show_details"))
        self.refresh_queue()
        if self._current_meta:
            self.set_map(self._current_meta)
        else:
            self.title_lbl.setText(tr("right.no_map"))
            self.artist_lbl.setText(tr("right.select_map"))
            self._refresh_play_btn()

    def _connect_downloader(self):
        self.download_manager.queue_changed.connect(self.refresh_queue)
        self.download_manager.task_updated.connect(self._on_task_updated)

    def _toggle_queue_collapse(self):
        self._queue_collapsed = not self._queue_collapsed
        self.tasks_host.setVisible(not self._queue_collapsed)
        self.collapse_btn.setIcon(
            get_icon("chevron-up" if self._queue_collapsed else "chevron-down", "#94A3B8", 12)
        )

    def _on_remote_cover_loaded(self, url: str, local_path: str):
        for w in self._task_widgets.values():
            if w._cover_url == url:
                w.load_cover()

    def refresh_queue(self):
        tasks = self.download_manager.get_all_tasks()
        active_count = self.download_manager.get_active_count()
        self.active_count_pill.setText(tr("right.active_count", n=active_count))

        # Prioritize active/queued/paused first, then newest completed/failed (limit 2 rows to keep UI spacious)
        priority_order = {
            DownloadStatus.DOWNLOADING: 0,
            DownloadStatus.INSTALLING: 1,
            DownloadStatus.EXTRACTING: 2,
            DownloadStatus.QUEUED: 3,
            DownloadStatus.PAUSED: 4,
            DownloadStatus.FAILED: 5,
            DownloadStatus.COMPLETED: 6,
            DownloadStatus.CANCELLED: 7,
        }
        visible_tasks = sorted(
            tasks,
            key=lambda t: (priority_order.get(t.status, 9), -t.created_at)
        )[:2]

        while self.tasks_container.count():
            item = self.tasks_container.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._task_widgets.clear()

        if not visible_tasks:
            empty_box = QFrame()
            empty_box.setObjectName("EmptyQueueBox")
            empty_box.setStyleSheet("""
                #EmptyQueueBox {
                    background-color: #111524;
                    border: 1px dashed #222B45;
                    border-radius: 7px;
                }
                #EmptyQueueBox QLabel {
                    border: none;
                    background: transparent;
                }
            """)
            el = QVBoxLayout(empty_box)
            el.setContentsMargins(10, 12, 10, 12)
            el.setSpacing(3)
            e1 = QLabel(tr("right.no_downloads"))
            e1.setFont(QFont("Segoe UI", 9.5, QFont.DemiBold))
            e1.setStyleSheet("color: #94A3B8;")
            e1.setAlignment(Qt.AlignCenter)
            el.addWidget(e1)
            e2 = QLabel(tr("right.no_downloads_sub"))
            e2.setStyleSheet("color: #64748B; font-size: 8.5px;")
            e2.setAlignment(Qt.AlignCenter)
            el.addWidget(e2)
            self.tasks_container.addWidget(empty_box)
            return

        for t in visible_tasks:
            w = _QueueItemWidget(t, self.tasks_host)
            w.pause_clicked.connect(self.download_manager.pause_download)
            w.resume_clicked.connect(self.download_manager.resume_download)
            w.retry_clicked.connect(self.download_manager.retry_download)
            w.cancel_clicked.connect(self._on_item_cancel_or_remove)
            self.tasks_container.addWidget(w)
            self._task_widgets[t.id] = w

    def _on_item_cancel_or_remove(self, task_id: str):
        task = self.download_manager.get_task(task_id)
        if not task:
            return
        if task.status in (DownloadStatus.DOWNLOADING, DownloadStatus.QUEUED, DownloadStatus.PAUSED):
            self.download_manager.cancel_download(task_id)
        else:
            self.download_manager.remove_task(task_id)

    def _on_task_updated(self, task: DownloadTask):
        if task.id in self._task_widgets:
            self._task_widgets[task.id].update_task(task)
            self.active_count_pill.setText(tr("right.active_count", n=self.download_manager.get_active_count()))
        else:
            self.refresh_queue()

    def set_playback_state(self, playing_path: Optional[str], is_playing: bool):
        self._playing_meta_path = playing_path
        self._is_playing = is_playing
        self._refresh_play_btn()

    def _refresh_play_btn(self):
        is_current_playing = (
            self._is_playing
            and self._current_meta is not None
            and self._playing_meta_path == self._current_meta.file_path
        )
        if is_current_playing:
            self.play_btn.setText(tr("right.pause_preview"))
            self.play_btn.setIcon(get_icon("pause", "#FFFFFF", 13))
        else:
            self.play_btn.setText(tr("right.play_preview"))
            self.play_btn.setIcon(get_icon("play", "#FFFFFF", 13))

    def set_favorite_state(self, is_favorite: bool):
        if is_favorite:
            self.fav_btn.setIcon(get_icon("heart-filled", "#E17D87", 14))
            self.fav_btn.setToolTip("Remove from Favorites")
        else:
            self.fav_btn.setIcon(get_icon("heart", "#64748B", 14))
            self.fav_btn.setToolTip("Add to Favorites")

    def set_map(self, meta: MapMetadata):
        self._current_meta = meta

        elided_title = self.title_lbl.fontMetrics().elidedText(meta.title, Qt.ElideRight, 232)
        self.title_lbl.setText(elided_title)
        self.title_lbl.setToolTip(meta.title)

        sub = f"{meta.artist}  ·  {tr('card.mapped_by', mapper=meta.mapper)}"
        elided_sub = self.artist_lbl.fontMetrics().elidedText(sub, Qt.ElideRight, 260)
        self.artist_lbl.setText(elided_sub)
        self.artist_lbl.setToolTip(sub)

        # Cover Art strictly from parsed beatmap cover_path
        if meta.cover_path and os.path.exists(meta.cover_path):
            pix = QPixmap(meta.cover_path)
            if not pix.isNull():
                self.cover_box.setPixmap(_round_pixmap(pix, 250, 78, 7.0))
            else:
                self._draw_placeholder_cover()
        else:
            self._draw_placeholder_cover()

        # Badges
        diff_label = "Na" if meta.difficulty == DifficultyTier.UNRATED else meta.difficulty_name
        self.diff_badge.setText(diff_label)
        tier = meta.difficulty
        if tier == DifficultyTier.TASUKETE:
            b_style = "background-color: #202648; color: #8E99FF; border: 1px solid #485699;"
            val_col = "#8E99FF"
        elif tier == DifficultyTier.LOGIC:
            b_style = "background-color: #2E1A35; color: #C084FC; border: 1px solid #6B21A8;"
            val_col = "#C084FC"
        elif tier == DifficultyTier.HARD:
            b_style = "background-color: #2E1A22; color: #E17D87; border: 1px solid #662A35;"
            val_col = "#E17D87"
        elif tier == DifficultyTier.MEDIUM:
            b_style = "background-color: #2D2218; color: #E3A66B; border: 1px solid #664224;"
            val_col = "#E3A66B"
        elif tier == DifficultyTier.EASY:
            b_style = "background-color: #162925; color: #34D399; border: 1px solid #235947;"
            val_col = "#34D399"
        else:
            b_style = "background-color: #1A1F30; color: #94A3B8; border: 1px solid #2D3752;"
            val_col = "#94A3B8"

        self.diff_badge.setStyleSheet(f"{b_style} border-radius: 4px; padding: 1px 6px; font-weight: 600; font-size: 9.5px;")
        self.bpm_badge.setText(f"{round(meta.bpm)} BPM" if meta.bpm > 0 else "— BPM")
        self.notes_badge.setText(tr("card.notes", n=f"{meta.note_count:,}"))
        self.dur_badge.setText(meta.formatted_duration)
        self.quantum_badge.setVisible(meta.is_quantum)

        # Two-Column Technical Specs (strictly real values)
        self.val_diff.setText(diff_label)
        self.val_diff.setStyleSheet(f"color: {val_col}; font-size: 9.5px; font-weight: 600;")

        self.val_bpm.setText(f"{round(meta.bpm)}" if meta.bpm > 0 else "—")
        self.val_notes.setText(f"{meta.note_count:,}")
        self.val_dur.setText(meta.formatted_duration)
        self.val_fmt.setText(meta.format.label)

        self.val_size.setText(meta.formatted_size)
        mod_str = datetime.fromtimestamp(meta.mtime).strftime("%Y-%m-%d") if meta.mtime > 0 else "—"
        self.val_mod.setText(mod_str)

        elided_mapper = self.val_mapper.fontMetrics().elidedText(meta.mapper, Qt.ElideRight, 90)
        self.val_mapper.setText(elided_mapper)
        self.val_mapper.setToolTip(meta.mapper)

        if meta.format == MapFormat.SSPM_V2:
            ver_str = "2.0.0"
        elif meta.format == MapFormat.SSPM_V1:
            ver_str = "1.0.0"
        elif meta.file_name.lower().endswith(".rhm"):
            ver_str = "RHM 1.0"
        else:
            ver_str = f"{meta.format_version}.0.0" if meta.format_version else "1.0"
        self.val_ver.setText(ver_str)

        self.play_btn.setEnabled(not meta.is_corrupt)
        self._refresh_play_btn()

    def _draw_placeholder_cover(self):
        pix = QPixmap(250, 78)
        pix.fill(QColor("#0D1019"))
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing)
        pen = QPen(QColor("#222B45"), 1.2)
        painter.setPen(pen)
        painter.drawEllipse(91, 5, 68, 68)
        painter.drawEllipse(106, 20, 38, 38)
        painter.setBrush(QColor("#171E36"))
        painter.drawEllipse(119, 33, 12, 12)
        painter.end()
        self.cover_box.setPixmap(_round_pixmap(pix, 250, 78, 7.0))

    def _open_folder(self):
        if self._current_meta and os.path.exists(self._current_meta.file_path):
            p = Path(self._current_meta.file_path)
            open_folder(str(p if p.is_dir() else p.parent))

    def _copy_path(self):
        if self._current_meta:
            from PySide6.QtWidgets import QApplication
            QApplication.clipboard().setText(self._current_meta.file_path)
            self.path_copied.emit(self._current_meta.file_path)
