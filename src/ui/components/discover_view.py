"""
RhythiaFinder - Discover Beatmaps Platform View
Live community beatmap explorer connected to official Rhythia repositories (13,900+ maps),
featuring async cover caching, server-side search/sort/pagination, URL import,
and a full interactive Downloads Queue & History drawer.
"""

from __future__ import annotations

from typing import List, Optional, Dict
from PySide6.QtCore import Qt, Signal, QThread, QTimer
from PySide6.QtGui import QFont, QPixmap, QPainter, QColor, QPen, QPainterPath
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QScrollArea, QFrame, QSizePolicy, QComboBox
)

from src.core.downloaders import (
    SourceRegistry, RemoteBeatmap, DownloadManager, DownloadStatus, DownloadTask, SourceStatus
)
from src.core.models import DifficultyTier
from src.ui.icons import get_icon
from src.utils.i18n import tr
from src.utils.image_loader import AsyncImageLoader


def _round_cover(pix: QPixmap, size: int = 62, radius: float = 6.0) -> QPixmap:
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


# (ImportUrl is now an inline drawer directly inside DiscoverView - zero modal popups!)


class SearchWorker(QThread):
    results_ready = Signal(int, list)  # request_id, List[RemoteBeatmap]

    def __init__(
        self,
        request_id: int,
        registry: SourceRegistry,
        query: str,
        difficulty: Optional[DifficultyTier],
        page: int,
        sort: Optional[str] = None,
        status: Optional[str] = None,
        source_filter: Optional[str] = None,
        parent=None,
    ):
        super().__init__(parent)
        self.request_id = request_id
        self.registry = registry
        self.query = query
        self.difficulty = difficulty
        self.page = page
        self.sort = sort
        self.status = status
        self.source_filter = source_filter

    def run(self):
        results = self.registry.search_all(
            query=self.query,
            difficulty=self.difficulty,
            page=self.page,
            limit_per_source=40,
            source_filter=self.source_filter,
            sort=self.sort,
            status=self.status,
        )
        self.results_ready.emit(self.request_id, results)


class HealthWorker(QThread):
    health_ready = Signal(dict)

    def __init__(self, registry: SourceRegistry, parent=None):
        super().__init__(parent)
        self.registry = registry

    def run(self):
        statuses = self.registry.health_check_all()
        self.health_ready.emit(statuses)


class DiscoverCard(QFrame):
    download_requested = Signal(object)  # RemoteBeatmap

    def __init__(
        self,
        beatmap: RemoteBeatmap,
        status: Optional[DownloadStatus] = None,
        progress_pct: int = 0,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.beatmap = beatmap
        self._dl_status = status
        self._progress_pct = progress_pct

        self.setObjectName("DiscoverCard")
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFixedHeight(84)
        self.setMinimumWidth(0)
        self.setStyleSheet("""
            #DiscoverCard {
                background-color: #0E111A;
                border: 1px solid #1C2236;
                border-radius: 9px;
            }
            #DiscoverCard:hover {
                border: 1px solid #2F3B61;
                background-color: #141A2C;
            }
            #DiscoverCard QLabel {
                border: none;
                background: transparent;
            }
        """)

        self._init_ui()
        self.set_download_state(status, progress_pct)

    def _init_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 10, 14, 10)
        layout.setSpacing(12)

        # 1. Cover Art Thumbnail (62x62)
        self.cover_lbl = QLabel()
        self.cover_lbl.setFixedSize(62, 62)
        self.cover_lbl.setStyleSheet("border-radius: 6px; background-color: #0D1019;")
        self.load_cover()
        layout.addWidget(self.cover_lbl)

        # 2. Main Details Column (elastic, never clips right-side download button!)
        info_widget = QWidget()
        info_widget.setMinimumWidth(0)
        info_widget.setStyleSheet("background: transparent;")
        col = QVBoxLayout(info_widget)
        col.setContentsMargins(0, 1, 0, 1)
        col.setSpacing(4)

        title_lbl = QLabel(self.beatmap.title)
        title_lbl.setFont(QFont("Segoe UI", 10.5, QFont.Bold))
        title_lbl.setStyleSheet("color: #F8FAFC;")
        title_lbl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        title_lbl.setToolTip(self.beatmap.title)
        col.addWidget(title_lbl)

        sub_txt = f"{self.beatmap.artist}  ·  Mapped by {self.beatmap.mapper}"
        sub_lbl = QLabel(sub_txt)
        sub_lbl.setFont(QFont("Segoe UI", 9))
        sub_lbl.setStyleSheet("color: #94A3B8;")
        sub_lbl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        sub_lbl.setToolTip(sub_txt)
        col.addWidget(sub_lbl)

        badge_row = QHBoxLayout()
        badge_row.setContentsMargins(0, 1, 0, 0)
        badge_row.setSpacing(6)

        tier = self.beatmap.difficulty
        diff_label = "Na" if tier == DifficultyTier.UNRATED else self.beatmap.difficulty_name
        diff_badge = QLabel(diff_label)
        diff_badge.setFont(QFont("Segoe UI", 8.5, QFont.Bold))
        diff_col = tier.badge_color
        diff_badge.setStyleSheet(
            f"background-color: rgba({int(diff_col[1:3], 16)}, {int(diff_col[3:5], 16)}, {int(diff_col[5:7], 16)}, 0.16); "
            f"color: {diff_col}; border: 1px solid {diff_col}; border-radius: 4px; padding: 1px 7px;"
        )
        badge_row.addWidget(diff_badge)

        if self.beatmap.star_rating > 0:
            star_lbl = QLabel(f"★ {self.beatmap.star_rating:.2f}")
            star_lbl.setStyleSheet("color: #E3A66B; font-size: 9.5px; font-weight: 600;")
            badge_row.addWidget(star_lbl)

        if self.beatmap.bpm > 0:
            bpm_lbl = QLabel(f"{int(self.beatmap.bpm)} BPM")
            bpm_lbl.setStyleSheet("color: #94A3B8; font-size: 9.5px;")
            badge_row.addWidget(bpm_lbl)

        if self.beatmap.duration_ms > 0:
            dur_lbl = QLabel(self.beatmap.formatted_duration)
            dur_lbl.setStyleSheet("color: #94A3B8; font-size: 9.5px;")
            badge_row.addWidget(dur_lbl)

        if self.beatmap.status_label in ("RANKED", "APPROVED", "QUALIFIED"):
            st_lbl = QLabel(self.beatmap.status_label.title())
            st_lbl.setStyleSheet(
                "background-color: rgba(52, 211, 153, 0.14); color: #34D399; "
                "border: 1px solid rgba(52, 211, 153, 0.4); border-radius: 4px; "
                "padding: 1px 6px; font-size: 8.5px; font-weight: 600;"
            )
            badge_row.addWidget(st_lbl)

        if self.beatmap.download_count > 0:
            plays_lbl = QLabel(f"{self.beatmap.download_count:,} plays")
            plays_lbl.setStyleSheet("color: #64748B; font-size: 9.5px;")
            badge_row.addWidget(plays_lbl)

        badge_row.addStretch()
        col.addLayout(badge_row)
        layout.addWidget(info_widget, stretch=1)

        # 3. Right Format/Size & Download Button
        right_widget = QWidget()
        right_widget.setFixedWidth(114)
        right_widget.setStyleSheet("background: transparent;")
        right_box = QVBoxLayout(right_widget)
        right_box.setContentsMargins(0, 0, 0, 0)
        right_box.setAlignment(Qt.AlignCenter)
        right_box.setSpacing(4)

        size_lbl = QLabel(self.beatmap.formatted_size)
        size_lbl.setFont(QFont("Segoe UI", 8.5))
        size_lbl.setStyleSheet("color: #64748B;")
        size_lbl.setAlignment(Qt.AlignCenter)
        right_box.addWidget(size_lbl)

        self.dl_btn = QPushButton("Download")
        self.dl_btn.setFixedHeight(30)
        self.dl_btn.setFixedWidth(108)
        self.dl_btn.setFocusPolicy(Qt.NoFocus)
        self.dl_btn.setCursor(Qt.PointingHandCursor)
        self.dl_btn.clicked.connect(self._on_download_clicked)
        right_box.addWidget(self.dl_btn)

        layout.addWidget(right_widget)

    def load_cover(self):
        pix = AsyncImageLoader.instance().get_pixmap_sync(self.beatmap.cover_url, 62) if self.beatmap.cover_url else None
        if pix:
            self.cover_lbl.setPixmap(_round_cover(pix, 62, 6.0))
        else:
            fallback = QPixmap(62, 62)
            fallback.fill(QColor("#111524"))
            p = QPainter(fallback)
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(QPen(QColor("#232C4A"), 1.2))
            p.drawEllipse(7, 7, 48, 48)
            p.drawEllipse(17, 17, 28, 28)
            p.setBrush(QColor("#1B2238"))
            p.drawEllipse(26, 26, 10, 10)
            p.end()
            self.cover_lbl.setPixmap(_round_cover(fallback, 62, 6.0))

    def set_download_state(self, status: Optional[DownloadStatus], progress_pct: int = 0):
        self._dl_status = status
        self._progress_pct = progress_pct

        if status == DownloadStatus.COMPLETED:
            self.dl_btn.setText(tr("discover.installed"))
            self.dl_btn.setIcon(get_icon("check", "#34D399", 13))
            self.dl_btn.setEnabled(False)
            self.dl_btn.setStyleSheet("""
                QPushButton {
                    background-color: #132524;
                    color: #34D399;
                    border: 1px solid #235947;
                    border-radius: 14px;
                    min-height: 28px;
                    font-size: 10.5px;
                    font-weight: 600;
                    padding: 0 10px;
                }
            """)
        elif status == DownloadStatus.DOWNLOADING:
            self.dl_btn.setText(f"{progress_pct}%")
            self.dl_btn.setIcon(get_icon("download", "#8E99FF", 12))
            self.dl_btn.setEnabled(False)
            self.dl_btn.setStyleSheet("""
                QPushButton {
                    background-color: #17203B;
                    color: #8E99FF;
                    border: 1px solid #6F7DF6;
                    border-radius: 14px;
                    min-height: 28px;
                    font-size: 10.5px;
                    font-weight: 700;
                    padding: 0 10px;
                }
            """)
        elif status in (DownloadStatus.QUEUED, DownloadStatus.PAUSED, DownloadStatus.INSTALLING, DownloadStatus.EXTRACTING):
            txt = tr("discover.installing") if status == DownloadStatus.INSTALLING else (tr("discover.paused") if status == DownloadStatus.PAUSED else tr("discover.queued"))
            self.dl_btn.setText(txt)
            self.dl_btn.setIcon(get_icon("clock", "#94A3B8", 12))
            self.dl_btn.setEnabled(False)
            self.dl_btn.setStyleSheet("""
                QPushButton {
                    background-color: #151A2E;
                    color: #94A3B8;
                    border: 1px solid #222B45;
                    border-radius: 14px;
                    min-height: 28px;
                    font-size: 10.5px;
                    font-weight: 600;
                    padding: 0 10px;
                }
            """)
        else:
            self.dl_btn.setText(tr("discover.retry") if status == DownloadStatus.FAILED else tr("discover.download"))
            self.dl_btn.setIcon(get_icon("download", "#0B0E17", 13))
            self.dl_btn.setEnabled(True)
            self.dl_btn.setStyleSheet("""
                QPushButton {
                    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #7480F5, stop:1 #98A2FF);
                    color: #0B0E17;
                    border: none;
                    border-radius: 14px;
                    min-height: 28px;
                    font-size: 10.5px;
                    font-weight: 700;
                    padding: 0 10px;
                }
                QPushButton:hover {
                    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #838EF8, stop:1 #AAB3FF);
                }
                QPushButton:pressed {
                    background: #5E6AE0;
                }
            """)

    def _on_download_clicked(self):
        self.set_download_state(DownloadStatus.QUEUED, 0)
        self.download_requested.emit(self.beatmap)


class DiscoverView(QWidget):
    download_requested = Signal(object)           # RemoteBeatmap
    sources_health_updated = Signal(int, int)     # total_maps, online_sources_count

    def __init__(self, download_manager: DownloadManager, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.download_manager = download_manager
        self.registry = SourceRegistry()
        self._active_tag = "all"
        self._active_diff: Optional[DifficultyTier] = None
        self._cards: List[DiscoverCard] = []
        self._search_worker: Optional[SearchWorker] = None
        self._health_worker: Optional[HealthWorker] = None
        self._active_workers: List[QThread] = []
        self._request_seq: int = 0
        self._current_page: int = 1
        self._installed_titles: set[str] = set()
        self._drawer_visible: bool = False

        self._search_debounce = QTimer(self)
        self._search_debounce.setSingleShot(True)
        self._search_debounce.setInterval(260)
        self._search_debounce.timeout.connect(self.refresh_catalog)

        self.setStyleSheet("""
            DiscoverView {
                background-color: #0B0E17;
            }
            QLabel {
                border: none;
                background: transparent;
            }
        """)

        self._init_ui()
        self._connect_downloader()
        AsyncImageLoader.instance().image_loaded.connect(self._on_cover_loaded)
        self._start_health_check()
        self.refresh_catalog()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(16, 14, 16, 10)
        main_layout.setSpacing(10)

        # 1. Header Row
        top_row = QHBoxLayout()
        top_row.setSpacing(10)

        header_col = QVBoxLayout()
        header_col.setSpacing(2)
        self.title_lbl = QLabel(tr("discover.title"))
        self.title_lbl.setFont(QFont("Segoe UI", 15, QFont.Bold))
        self.title_lbl.setStyleSheet("color: #F8FAFC;")
        header_col.addWidget(self.title_lbl)

        self.source_status_lbl = QLabel(tr("discover.connecting"))
        self.source_status_lbl.setFont(QFont("Segoe UI", 9))
        self.source_status_lbl.setStyleSheet("color: #94A3B8;")
        header_col.addWidget(self.source_status_lbl)
        top_row.addLayout(header_col)

        top_row.addStretch()

        self.queue_toggle_btn = QPushButton(tr("discover.downloads_btn", n=0))
        self.queue_toggle_btn.setIcon(get_icon("download", "#8E99FF", 13))
        self.queue_toggle_btn.setFixedHeight(32)
        self.queue_toggle_btn.setFocusPolicy(Qt.NoFocus)
        self.queue_toggle_btn.setCursor(Qt.PointingHandCursor)
        self.queue_toggle_btn.setStyleSheet("""
            QPushButton {
                background-color: #131829;
                border: 1px solid #222B45;
                border-radius: 15px;
                color: #F8FAFC;
                padding: 0 14px;
                font-size: 11px;
                font-weight: 600;
            }
            QPushButton:hover {
                border: 1px solid #6F7DF6;
                background-color: #181F36;
            }
        """)
        self.queue_toggle_btn.clicked.connect(self.toggle_downloads_drawer)
        top_row.addWidget(self.queue_toggle_btn)

        self.import_url_btn = QPushButton(tr("discover.import_url"))
        self.import_url_btn.setIcon(get_icon("link", "#F8FAFC", 13))
        self.import_url_btn.setFixedHeight(32)
        self.import_url_btn.setFocusPolicy(Qt.NoFocus)
        self.import_url_btn.setCursor(Qt.PointingHandCursor)
        self.import_url_btn.setStyleSheet("""
            QPushButton {
                background-color: #131829;
                border: 1px solid #222B45;
                border-radius: 15px;
                color: #F8FAFC;
                padding: 0 14px;
                font-size: 11px;
                font-weight: 600;
            }
            QPushButton:hover {
                border: 1px solid #7480F5;
                background-color: #181F36;
            }
        """)
        self.import_url_btn.clicked.connect(self._toggle_url_drawer)
        top_row.addWidget(self.import_url_btn)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(tr("discover.search_placeholder"))
        self.search_input.setFixedWidth(220)
        self.search_input.setFixedHeight(32)
        self.search_input.addAction(get_icon("search", "#94A3B8", 13), QLineEdit.LeadingPosition)
        self.search_input.setStyleSheet("""
            QLineEdit {
                background-color: #0C0F18;
                border: 1px solid #222B45;
                border-radius: 15px;
                color: #F8FAFC;
                padding: 0 12px 0 28px;
                font-size: 11px;
            }
            QLineEdit:focus {
                border: 1px solid #7480F5;
                background-color: #131829;
            }
        """)
        self.search_input.returnPressed.connect(self._on_immediate_search)
        self.search_input.textChanged.connect(self._on_search_changed)
        top_row.addWidget(self.search_input)

        main_layout.addLayout(top_row)

        # 1b. Inline Import URL Drawer (replaces modal dialog cleanly!)
        self.url_drawer = QFrame()
        self.url_drawer.setObjectName("UrlImportDrawer")
        self.url_drawer.setStyleSheet("""
            #UrlImportDrawer {
                background-color: #121728;
                border: 1px solid #2A3557;
                border-radius: 12px;
            }
        """)
        ud_l = QHBoxLayout(self.url_drawer)
        ud_l.setContentsMargins(12, 8, 12, 8)
        ud_l.setSpacing(8)

        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText(tr("discover.url_placeholder"))
        self.url_input.setFixedHeight(30)
        self.url_input.setStyleSheet(
            "background-color: #0C0F18; border: 1px solid #222B45; border-radius: 14px; color: #F8FAFC; padding: 0 12px; font-size: 11px;"
        )
        self.url_input.returnPressed.connect(self._submit_inline_url)
        ud_l.addWidget(self.url_input, stretch=1)

        self.url_go_btn = QPushButton(tr("discover.url_go"))
        self.url_go_btn.setProperty("primary", "true")
        self.url_go_btn.setFixedHeight(30)
        self.url_go_btn.setFocusPolicy(Qt.NoFocus)
        self.url_go_btn.setCursor(Qt.PointingHandCursor)
        self.url_go_btn.setStyleSheet(
            "background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #7480F5, stop:1 #98A2FF);"
            "color: #0B0E17; border: none; border-radius: 14px; padding: 0 14px; font-weight: 700; font-size: 10.5px;"
        )
        self.url_go_btn.clicked.connect(self._submit_inline_url)
        ud_l.addWidget(self.url_go_btn)

        url_close = QPushButton()
        url_close.setIcon(get_icon("x", "#94A3B8", 12))
        url_close.setFixedSize(26, 26)
        url_close.setFocusPolicy(Qt.NoFocus)
        url_close.setStyleSheet("background: transparent; border: none; border-radius: 12px;")
        url_close.clicked.connect(lambda: self.url_drawer.hide())
        ud_l.addWidget(url_close)

        self.url_drawer.hide()
        main_layout.addWidget(self.url_drawer)

        # 2. Expandable All Downloads Queue & History Panel
        self.dl_drawer = QFrame()
        self.dl_drawer.setObjectName("DownloadsDrawer")
        self.dl_drawer.setStyleSheet("""
            #DownloadsDrawer {
                background-color: #131724;
                border: 1px solid #222B45;
                border-radius: 9px;
            }
            #DownloadsDrawer QLabel {
                border: none;
                background: transparent;
            }
        """)
        dl_l = QVBoxLayout(self.dl_drawer)
        dl_l.setContentsMargins(12, 10, 12, 10)
        dl_l.setSpacing(6)

        dh = QHBoxLayout()
        self.dh_title = QLabel(tr("discover.drawer_title"))
        self.dh_title.setFont(QFont("Segoe UI", 10.5, QFont.Bold))
        self.dh_title.setStyleSheet("color: #F8FAFC;")
        dh.addWidget(self.dh_title)
        dh.addStretch()

        self.clear_done_btn = QPushButton(tr("discover.clear_done"))
        self.clear_done_btn.setFixedHeight(26)
        self.clear_done_btn.setFocusPolicy(Qt.NoFocus)
        self.clear_done_btn.setCursor(Qt.PointingHandCursor)
        self.clear_done_btn.setStyleSheet("font-size: 10px; padding: 0 12px; border-radius: 12px;")
        self.clear_done_btn.clicked.connect(self.download_manager.clear_completed)
        dh.addWidget(self.clear_done_btn)

        hide_drawer_btn = QPushButton()
        hide_drawer_btn.setIcon(get_icon("x", "#94A3B8", 12))
        hide_drawer_btn.setFixedSize(22, 22)
        hide_drawer_btn.setStyleSheet("background: transparent; border: none;")
        hide_drawer_btn.clicked.connect(lambda: self.show_downloads_drawer(False))
        dh.addWidget(hide_drawer_btn)
        dl_l.addLayout(dh)

        self.drawer_scroll = QScrollArea()
        self.drawer_scroll.setMaximumHeight(160)
        self.drawer_scroll.setWidgetResizable(True)
        self.drawer_scroll.setFrameShape(QFrame.NoFrame)
        self.drawer_scroll.setStyleSheet("background: transparent; border: none;")
        self.drawer_list_w = QWidget()
        self.drawer_list_l = QVBoxLayout(self.drawer_list_w)
        self.drawer_list_l.setContentsMargins(0, 0, 0, 0)
        self.drawer_list_l.setSpacing(5)
        self.drawer_scroll.setWidget(self.drawer_list_w)
        dl_l.addWidget(self.drawer_scroll)

        self.dl_drawer.hide()
        main_layout.addWidget(self.dl_drawer)

        # 3. Category & Difficulty Filter Chips Bar
        chips_row = QHBoxLayout()
        chips_row.setSpacing(6)

        tags = [
            ("all", "discover.latest"),
            ("ranked", "discover.ranked"),
            ("popular", "discover.popular"),
            ("top_rated", "discover.top_rated"),
            ("quantum", "discover.quantum"),
        ]
        self._chip_key_map = dict(tags)

        self.chip_btns = {}
        for tag_id, t_key in tags:
            btn = QPushButton(tr(t_key))
            btn.setFixedHeight(28)
            btn.setFocusPolicy(Qt.NoFocus)
            btn.setCursor(Qt.PointingHandCursor)
            self._style_chip(btn, is_active=(tag_id == "all"))
            btn.clicked.connect(lambda checked=False, t=tag_id: self._select_tag(t))
            chips_row.addWidget(btn)
            self.chip_btns[tag_id] = btn

        chips_row.addStretch()

        self.diff_combo = QComboBox()
        self.diff_combo.addItem(tr("discover.all_diff"), None)
        self.diff_combo.addItem("Tasukete", DifficultyTier.TASUKETE)
        self.diff_combo.addItem("Logic", DifficultyTier.LOGIC)
        self.diff_combo.addItem("Hard", DifficultyTier.HARD)
        self.diff_combo.addItem("Medium", DifficultyTier.MEDIUM)
        self.diff_combo.addItem("Easy", DifficultyTier.EASY)
        self.diff_combo.addItem("Unrated", DifficultyTier.UNRATED)
        self.diff_combo.setFixedHeight(28)
        self.diff_combo.setStyleSheet("border-radius: 13px; padding: 0 12px;")
        self.diff_combo.currentIndexChanged.connect(self._on_diff_changed)
        chips_row.addWidget(self.diff_combo)

        main_layout.addLayout(chips_row)

        # 4. Scrollable Catalog List
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setStyleSheet("background: transparent; border: none;")

        self.cards_container = QWidget()
        self.cards_container.setStyleSheet("background: transparent;")
        self.cards_layout = QVBoxLayout(self.cards_container)
        self.cards_layout.setContentsMargins(0, 0, 2, 0)
        self.cards_layout.setSpacing(7)

        self.scroll.setWidget(self.cards_container)
        main_layout.addWidget(self.scroll, stretch=1)

        # 5. Footer Pagination Row
        pag_row = QHBoxLayout()
        pag_row.setContentsMargins(0, 2, 0, 0)
        pag_btn_style = """
            QPushButton {
                background-color: #131829;
                color: #F8FAFC;
                border: 1px solid #222B45;
                border-radius: 13px;
                min-height: 26px;
                padding: 0 14px;
                font-size: 10.5px;
                font-weight: 500;
            }
            QPushButton:hover {
                background-color: #181F36;
                border: 1px solid #6F7DF6;
            }
            QPushButton:disabled {
                background-color: #0E111A;
                color: #475569;
                border: 1px solid #1A2033;
            }
        """
        self.prev_page_btn = QPushButton(tr("discover.prev"))
        self.prev_page_btn.setFixedHeight(28)
        self.prev_page_btn.setFocusPolicy(Qt.NoFocus)
        self.prev_page_btn.setCursor(Qt.PointingHandCursor)
        self.prev_page_btn.setStyleSheet(pag_btn_style)
        self.prev_page_btn.clicked.connect(self._prev_page)
        pag_row.addWidget(self.prev_page_btn)

        pag_row.addStretch()
        self.page_lbl = QLabel("Page 1")
        self.page_lbl.setStyleSheet("color: #94A3B8; font-size: 10.5px; font-weight: 600;")
        pag_row.addWidget(self.page_lbl)
        pag_row.addStretch()

        self.next_page_btn = QPushButton(tr("discover.next"))
        self.next_page_btn.setFixedHeight(28)
        self.next_page_btn.setFocusPolicy(Qt.NoFocus)
        self.next_page_btn.setCursor(Qt.PointingHandCursor)
        self.next_page_btn.setStyleSheet(pag_btn_style)
        self.next_page_btn.clicked.connect(self._next_page)
        pag_row.addWidget(self.next_page_btn)
        main_layout.addLayout(pag_row)

        self._refresh_drawer()

    def _style_chip(self, btn: QPushButton, is_active: bool):
        if is_active:
            btn.setStyleSheet("""
                QPushButton {
                    background-color: #17203B;
                    color: #8E99FF;
                    border: 1px solid #6F7DF6;
                    border-radius: 13px;
                    min-height: 26px;
                    padding: 0 14px;
                    font-size: 10.5px;
                    font-weight: 600;
                }
            """)
        else:
            btn.setStyleSheet("""
                QPushButton {
                    background-color: #131829;
                    color: #94A3B8;
                    border: 1px solid #222B45;
                    border-radius: 13px;
                    min-height: 26px;
                    padding: 0 14px;
                    font-size: 10.5px;
                }
                QPushButton:hover {
                    background-color: #181F36;
                    border: 1px solid #364369;
                    color: #F8FAFC;
                }
            """)

    def _connect_downloader(self):
        self.download_manager.queue_changed.connect(self._sync_download_states)
        self.download_manager.task_updated.connect(self._on_task_updated)

    def set_local_installed_titles(self, titles_and_artists: set[tuple[str, str]]):
        self._installed_titles = {f"{a.lower()}::{t.lower()}" for a, t in titles_and_artists}

    def toggle_downloads_drawer(self):
        self.show_downloads_drawer(not self._drawer_visible)

    def show_downloads_drawer(self, show: bool = True):
        self._drawer_visible = show
        self.dl_drawer.setVisible(show)
        if show:
            self._refresh_drawer()

    def _refresh_drawer(self):
        tasks = self.download_manager.get_all_tasks()
        self.queue_toggle_btn.setText(tr("discover.downloads_btn", n=len(tasks)))

        if not self._drawer_visible:
            return

        while self.drawer_list_l.count():
            item = self.drawer_list_l.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if not tasks:
            lbl = QLabel("No downloads in history or queue yet.")
            lbl.setStyleSheet("color: #64748B; font-size: 10.5px; padding: 12px;")
            lbl.setAlignment(Qt.AlignCenter)
            self.drawer_list_l.addWidget(lbl)
            return

        for t in reversed(tasks[-15:]):
            row = QFrame()
            row.setStyleSheet("background-color: #0E111A; border: 1px solid #1E253B; border-radius: 6px;")
            rl = QHBoxLayout(row)
            rl.setContentsMargins(10, 6, 10, 6)
            rl.setSpacing(8)

            name = QLabel(f"{t.artist} - {t.title}")
            name.setFont(QFont("Segoe UI", 9.5, QFont.DemiBold))
            name.setStyleSheet("color: #F8FAFC; border: none; background: transparent;")
            name.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            rl.addWidget(name, stretch=1)

            st_text = f"{t.progress_pct}% · {t.formatted_speed}" if t.status == DownloadStatus.DOWNLOADING else t.status.value.capitalize()
            st_lbl = QLabel(st_text)
            st_col = "#34D399" if t.status == DownloadStatus.COMPLETED else ("#E17D87" if t.status == DownloadStatus.FAILED else "#8E99FF")
            st_lbl.setStyleSheet(f"color: {st_col}; font-size: 9.5px; font-weight: 600; border: none; background: transparent;")
            rl.addWidget(st_lbl)

            if t.status in (DownloadStatus.DOWNLOADING, DownloadStatus.QUEUED):
                p_btn = QPushButton("Pause")
                p_btn.setFixedHeight(22)
                p_btn.setStyleSheet("font-size: 9.5px; padding: 1px 8px; border-radius: 4px;")
                p_btn.clicked.connect(lambda _, tid=t.id: self.download_manager.pause_download(tid))
                rl.addWidget(p_btn)
            elif t.status == DownloadStatus.PAUSED:
                r_btn = QPushButton("Resume")
                r_btn.setFixedHeight(22)
                r_btn.setStyleSheet("font-size: 9.5px; padding: 1px 8px; border-radius: 4px;")
                r_btn.clicked.connect(lambda _, tid=t.id: self.download_manager.resume_download(tid))
                rl.addWidget(r_btn)
            elif t.status in (DownloadStatus.FAILED, DownloadStatus.CANCELLED):
                re_btn = QPushButton("Retry")
                re_btn.setFixedHeight(22)
                re_btn.setStyleSheet("font-size: 9.5px; padding: 1px 8px; border-radius: 4px;")
                re_btn.clicked.connect(lambda _, tid=t.id: self.download_manager.retry_download(tid))
                rl.addWidget(re_btn)

            rm_btn = QPushButton()
            rm_btn.setIcon(get_icon("x", "#94A3B8", 11))
            rm_btn.setFixedSize(20, 20)
            rm_btn.setStyleSheet("background: transparent; border: none;")
            rm_btn.clicked.connect(lambda _, tid=t.id: self.download_manager.remove_task(tid))
            rl.addWidget(rm_btn)

            self.drawer_list_l.addWidget(row)

    def _on_task_updated(self, task: DownloadTask):
        for card in self._cards:
            if card.beatmap.download_url == task.remote_map.download_url:
                card.set_download_state(task.status, task.progress_pct)
        self._refresh_drawer()

    def _sync_download_states(self):
        task_by_url = {t.remote_map.download_url: t for t in self.download_manager.get_all_tasks()}
        for card in self._cards:
            t = task_by_url.get(card.beatmap.download_url)
            if t:
                card.set_download_state(t.status, t.progress_pct)
        self._refresh_drawer()

    def _on_cover_loaded(self, url: str, local_path: str):
        for card in self._cards:
            if card.beatmap.cover_url == url:
                card.load_cover()

    def _select_tag(self, tag_id: str):
        self._active_tag = tag_id
        self._current_page = 1
        for t, btn in self.chip_btns.items():
            self._style_chip(btn, is_active=(t == tag_id))
        self.refresh_catalog()

    def _on_diff_changed(self):
        self._active_diff = self.diff_combo.currentData()
        self._current_page = 1
        self.refresh_catalog()

    def _on_search_changed(self):
        self._current_page = 1
        self._search_debounce.start()

    def _on_immediate_search(self):
        self._search_debounce.stop()
        self._current_page = 1
        self.refresh_catalog()

    def _prev_page(self):
        if self._current_page > 1:
            self._current_page -= 1
            self.refresh_catalog()

    def _next_page(self):
        self._current_page += 1
        self.refresh_catalog()

    def _start_health_check(self):
        self._last_health_statuses = None
        self._last_results_count = None
        self._health_worker = HealthWorker(self.registry, self)
        self._health_worker.health_ready.connect(self._on_health_ready)
        self._health_worker.start()

    def _on_health_ready(self, statuses: Dict[str, SourceStatus]):
        self._last_health_statuses = statuses
        active_count = sum(1 for s in statuses.values() if s.is_available)
        rcom = statuses.get("rhythia_com")
        total_maps = rcom.map_count if (rcom and rcom.map_count > 0) else 0
        ms = int(rcom.latency_ms) if rcom else 0
        if active_count > 0 and total_maps > 0:
            self.source_status_lbl.setText(
                tr("discover.live_status", active=active_count, total_src=len(statuses), maps=total_maps, ms=ms)
            )
            self.source_status_lbl.setStyleSheet("color: #34D399; font-size: 9.5px; font-weight: 500;")
        else:
            self.source_status_lbl.setText(tr("discover.offline_status"))
            self.source_status_lbl.setStyleSheet("color: #E3A66B; font-size: 9.5px; font-weight: 500;")
        self.sources_health_updated.emit(total_maps, active_count)

    def _toggle_url_drawer(self):
        vis = self.url_drawer.isHidden()
        self.url_drawer.setVisible(vis)
        if vis:
            self.url_input.setFocus()

    def _submit_inline_url(self):
        url = self.url_input.text().strip()
        from src.ui.components.toast import ToastNotification
        if not (url.startswith("http://") or url.startswith("https://")):
            ToastNotification("Invalid HTTP/HTTPS link", self.window(), is_error=True)
            return
        task = self.download_manager.add_url_download(url, "")
        self.url_input.clear()
        self.url_drawer.hide()
        ToastNotification(f"Download queued: {task.title}", self.window())

    def retranslate_ui(self):
        self.title_lbl.setText(tr("discover.title"))
        self.import_url_btn.setText(tr("discover.import_url"))
        self.search_input.setPlaceholderText(tr("discover.search_placeholder"))
        self.url_input.setPlaceholderText(tr("discover.url_placeholder"))
        self.url_go_btn.setText(tr("discover.url_go"))
        self.dh_title.setText(tr("discover.drawer_title"))
        self.clear_done_btn.setText(tr("discover.clear_done"))
        self.prev_page_btn.setText(tr("discover.prev"))
        self.next_page_btn.setText(tr("discover.next"))
        self.diff_combo.setItemText(0, tr("discover.all_diff"))
        for tid, btn in self.chip_btns.items():
            btn.setText(tr(self._chip_key_map[tid]))
        if getattr(self, "_last_health_statuses", None) is not None:
            self._on_health_ready(self._last_health_statuses)
        else:
            self.source_status_lbl.setText(tr("discover.connecting"))
        if getattr(self, "_last_results_count", None) is not None:
            self.page_lbl.setText(tr("discover.page_count", page=self._current_page, n=self._last_results_count))
        self._refresh_drawer()
        for card in self._cards:
            card.set_download_state(card._dl_status, card._progress_pct)

    def refresh_catalog(self):
        query = self.search_input.text().strip()
        diff = self._active_diff

        sort_param = "newest"
        status_param = None
        src_filter = "rhythia_com"

        if self._active_tag == "ranked":
            status_param = "RANKED"
            src_filter = "rhythia_ranked"
        elif self._active_tag == "popular":
            sort_param = "playCount"
            src_filter = "rhythia_popular"
        elif self._active_tag == "top_rated":
            sort_param = "starRating"
        elif self._active_tag == "quantum":
            if not query:
                query = "quantum"

        self.page_lbl.setText(tr("discover.page_loading", page=self._current_page))
        self.prev_page_btn.setEnabled(self._current_page > 1)

        self._request_seq += 1
        req_id = self._request_seq

        worker = SearchWorker(
            req_id, self.registry, query, diff, self._current_page,
            sort=sort_param, status=status_param, source_filter=src_filter, parent=self
        )
        worker.results_ready.connect(self._on_results_ready)
        worker.finished.connect(lambda w=worker: self._cleanup_worker(w))
        self._active_workers.append(worker)
        worker.start()

    def _cleanup_worker(self, w: QThread):
        if w in self._active_workers:
            self._active_workers.remove(w)

    def _on_results_ready(self, request_id: int, items: List[RemoteBeatmap]):
        if request_id != self._request_seq:
            return  # Stale search response, discard cleanly

        self._last_results_count = len(items)
        self.page_lbl.setText(tr("discover.page_count", page=self._current_page, n=len(items)))
        self.next_page_btn.setEnabled(len(items) >= 15)
        self.scroll.verticalScrollBar().setValue(0)

        while self.cards_layout.count():
            item = self.cards_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._cards.clear()

        if not items:
            empty = QLabel(tr("discover.empty_catalog"))
            empty.setStyleSheet("color: #64748B; font-size: 11.5px; padding: 36px;")
            empty.setAlignment(Qt.AlignCenter)
            self.cards_layout.addWidget(empty)
            self.cards_layout.addStretch()
            return

        tasks_by_url = {t.remote_map.download_url: t for t in self.download_manager.get_all_tasks()}

        for beatmap in items:
            task = tasks_by_url.get(beatmap.download_url)
            status = task.status if task else None
            pct = task.progress_pct if task else 0
            if status is None and f"{beatmap.artist.lower()}::{beatmap.title.lower()}" in self._installed_titles:
                status = DownloadStatus.COMPLETED
                pct = 100
            card = DiscoverCard(beatmap, status=status, progress_pct=pct)
            card.download_requested.connect(self._handle_download)
            self.cards_layout.addWidget(card)
            self._cards.append(card)

        self.cards_layout.addStretch()

    def _handle_download(self, beatmap: RemoteBeatmap):
        self.download_requested.emit(beatmap)
