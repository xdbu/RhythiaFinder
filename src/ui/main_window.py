"""
RhythiaFinder - Main Window
Deep Midnight Indigo desktop application with integrated dark frameless chrome,
3-column reactive architecture, end-to-end download pipeline, drag-and-drop import,
advanced filtering, and live audio preview playback.
"""

from __future__ import annotations

import ctypes
import os
import random
import sys
import time
from pathlib import Path
from typing import List, Optional

from PySide6.QtCore import Qt, QPoint, QTimer
from PySide6.QtGui import QFont, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QStackedWidget, QScrollArea, QFrame, QApplication,
    QLineEdit, QTextEdit, QComboBox, QAbstractSpinBox
)

from src.core.models import MapMetadata, FilterCriteria, DifficultyTier
from src.core.scanner import ScannerWorker, find_default_rhythia_paths
from src.core.cleaner import StorageCleaner
from src.core.parser import MapParser
from src.core.audio_player import AudioPlayer
from src.core.downloaders import (
    DownloadManager, DownloadTask, RemoteBeatmap, DuplicatePolicy
)
from src.core.collections import CollectionsManager
from src.utils.cache import MetadataCache
from src.utils.file_utils import reveal_in_explorer, send_to_recycle_bin
from src.utils.i18n import set_language, tr
from src.utils.paths import get_sample_maps_dir
from src.utils.settings import AppSettings
from src.ui.theme import build_qss_stylesheet
from src.ui.icons import get_icon

from src.ui.components.sidebar import Sidebar
from src.ui.components.library_header import LibraryHeader
from src.ui.components.advanced_filters_panel import AdvancedFiltersPanel
from src.ui.components.map_card import MapCard
from src.ui.components.map_table import MapTable
from src.ui.components.right_sidebar import RightSidebar
from src.ui.components.playback_bar import PlaybackBar
from src.ui.components.discover_view import DiscoverView
from src.ui.components.collections_view import CollectionsView
from src.ui.components.cleaner_view import CleanerView
from src.ui.components.settings_panel import SettingsPanel
from src.ui.components.inspector_panel import InspectorPanel
from src.ui.components.toast import ToastNotification


class FramelessTitleBar(QFrame):
    """Sleek 26px integrated dark Midnight Indigo chrome strip with drag & window controls."""

    def __init__(self, window: QMainWindow, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._win = window
        self._drag_pos: Optional[QPoint] = None
        self.setObjectName("TitleBar")
        self.setFixedHeight(26)
        self.setStyleSheet("""
            #TitleBar {
                background-color: #090C14;
                border: none;
            }
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 0, 6, 0)
        layout.setSpacing(2)
        layout.addStretch()

        win_btn_style = """
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 4px;
                padding: 0;
            }
            QPushButton:hover {
                background-color: #1A2036;
            }
        """
        close_btn_style = """
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 4px;
                padding: 0;
            }
            QPushButton:hover {
                background-color: rgba(225, 125, 135, 0.25);
            }
        """

        self.min_btn = QPushButton()
        self.min_btn.setIcon(get_icon("minus", "#94A3B8", 12))
        self.min_btn.setFixedSize(32, 22)
        self.min_btn.setFocusPolicy(Qt.NoFocus)
        self.min_btn.setToolTip("Minimize")
        self.min_btn.setStyleSheet(win_btn_style)
        self.min_btn.clicked.connect(self._win.showMinimized)
        layout.addWidget(self.min_btn)

        self.max_btn = QPushButton()
        self.max_btn.setIcon(get_icon("square", "#94A3B8", 11))
        self.max_btn.setFixedSize(32, 22)
        self.max_btn.setFocusPolicy(Qt.NoFocus)
        self.max_btn.setToolTip("Maximize / Restore")
        self.max_btn.setStyleSheet(win_btn_style)
        self.max_btn.clicked.connect(self._toggle_max)
        layout.addWidget(self.max_btn)

        self.close_btn = QPushButton()
        self.close_btn.setIcon(get_icon("x", "#94A3B8", 12))
        self.close_btn.setFixedSize(32, 22)
        self.close_btn.setFocusPolicy(Qt.NoFocus)
        self.close_btn.setToolTip("Close")
        self.close_btn.setStyleSheet(close_btn_style)
        self.close_btn.clicked.connect(self._win.close)
        layout.addWidget(self.close_btn)

    def _toggle_max(self):
        if self._win.isMaximized():
            self._win.showNormal()
        else:
            self._win.showMaximized()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self._win.frameGeometry().topLeft()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_pos is not None and event.buttons() & Qt.LeftButton and not self._win.isMaximized():
            self._win.move(event.globalPosition().toPoint() - self._drag_pos)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_pos = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._toggle_max()
        super().mouseDoubleClickEvent(event)


class MainWindow(QMainWindow):
    """Primary desktop application window for RhythiaFinder."""

    RESIZE_MARGIN = 6

    def __init__(self, initial_path: Optional[str] = None):
        super().__init__()
        self.setWindowTitle("RhythiaFinder")
        self.setWindowFlags(
            Qt.Window | Qt.FramelessWindowHint | Qt.WindowMinimizeButtonHint | Qt.WindowMaximizeButtonHint
        )
        self.resize(1280, 720)
        self.setMinimumSize(1024, 576)
        self.setAcceptDrops(True)

        self.setStyleSheet(build_qss_stylesheet())

        # Persistent Settings & Core Services
        self.settings = AppSettings.load()
        set_language(self.settings.language or "en")
        self.cache = MetadataCache()
        self.audio_player = AudioPlayer(self)
        self.audio_player.set_volume(self.settings.volume)

        self.current_directory = self._resolve_directory(initial_path)
        self.settings.maps_directory = self.current_directory

        try:
            dup_policy = DuplicatePolicy(self.settings.duplicate_policy)
        except ValueError:
            dup_policy = DuplicatePolicy.RENAME

        self.download_manager = DownloadManager(
            target_install_dir=self.current_directory,
            cache=self.cache,
            max_concurrent=self.settings.max_concurrent_downloads,
            auto_install=self.settings.auto_install,
            duplicate_policy=dup_policy,
            parent=self,
        )
        self.collections_mgr = CollectionsManager()

        # Data State
        self.all_maps: List[MapMetadata] = []
        self.filtered_maps: List[MapMetadata] = []
        self.selected_map: Optional[MapMetadata] = None
        self.playing_map: Optional[MapMetadata] = None
        self.active_criteria = FilterCriteria()
        self.current_view_mode = self.settings.view_mode or "cards"
        self._scanner_worker: Optional[ScannerWorker] = None
        self._rendered_cards: List[MapCard] = []
        self._last_scan_ts: float = self.settings.last_scan_timestamp
        self._retried_audio_for: Optional[str] = None
        self._pending_delete_map: Optional[MapMetadata] = None
        self._inspector_return_tab: int = 0

        self._init_ui()
        self._connect_signals()
        self._setup_shortcuts()

        if self.current_view_mode == "table":
            self._on_view_mode_changed("table")

        QTimer.singleShot(80, self.start_scan)

    def _resolve_directory(self, initial_path: Optional[str]) -> str:
        if initial_path and os.path.exists(initial_path):
            return str(Path(initial_path).resolve())
        if self.settings.maps_directory and os.path.exists(self.settings.maps_directory):
            return str(Path(self.settings.maps_directory).resolve())
        defaults = find_default_rhythia_paths()
        if defaults:
            return defaults[0]
        local_sample = get_sample_maps_dir().resolve()
        local_sample.mkdir(parents=True, exist_ok=True)
        return str(local_sample)

    def _init_ui(self):
        central_widget = QWidget()
        central_widget.setObjectName("CentralWidget")
        central_widget.setStyleSheet("#CentralWidget { background-color: #090C14; border: 1px solid #1B2238; }")
        self.setCentralWidget(central_widget)

        root_layout = QVBoxLayout(central_widget)
        root_layout.setContentsMargins(1, 1, 1, 1)
        root_layout.setSpacing(0)

        # 0. Slim Dark Integrated Titlebar Chrome
        self.title_bar = FramelessTitleBar(self)
        root_layout.addWidget(self.title_bar)

        # 1. Main 3-Column Body
        body_layout = QHBoxLayout()
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(0)

        self.sidebar = Sidebar()
        body_layout.addWidget(self.sidebar)

        self.stack = QStackedWidget()
        self.stack.setStyleSheet("background-color: #090C14;")

        explorer_page = self._create_explorer_page()
        self.stack.addWidget(explorer_page)

        self.discover_view = DiscoverView(self.download_manager)
        self.stack.addWidget(self.discover_view)

        self.collections_view = CollectionsView(self.collections_mgr)
        self.stack.addWidget(self.collections_view)

        self.cleaner_view = CleanerView()
        self.stack.addWidget(self.cleaner_view)

        self.settings_panel = SettingsPanel(self.settings, self.current_directory, self.cache)
        self.stack.addWidget(self.settings_panel)

        self.inspector_panel = InspectorPanel()
        self.stack.addWidget(self.inspector_panel)

        body_layout.addWidget(self.stack, stretch=1)

        self.right_sidebar = RightSidebar(self.download_manager)
        body_layout.addWidget(self.right_sidebar)

        root_layout.addLayout(body_layout, stretch=1)

        # 2. Global Bottom Playback Bar
        self.playback_bar = PlaybackBar(initial_volume=self.settings.volume)
        self.playback_bar.set_shuffle(self.settings.shuffle)
        self.playback_bar.set_repeat(self.settings.repeat)
        root_layout.addWidget(self.playback_bar)

    def _create_explorer_page(self) -> QWidget:
        page = QWidget()
        page.setStyleSheet("background-color: #090C14;")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.library_header = LibraryHeader(initial_view_mode=self.current_view_mode)
        layout.addWidget(self.library_header)

        # Inline Collapsible Advanced Filters Panel (zero popup!)
        self.adv_filters_panel = AdvancedFiltersPanel()
        adv_wrap = QHBoxLayout()
        adv_wrap.setContentsMargins(16, 0, 16, 0)
        adv_wrap.addWidget(self.adv_filters_panel)
        layout.addLayout(adv_wrap)
        self.adv_filters_panel.hide()

        # Inline Map Delete Confirmation Bar (zero popup!)
        self.del_confirm_bar = QFrame()
        self.del_confirm_bar.setStyleSheet(
            "background-color: rgba(225, 125, 135, 0.12); border: 1px solid rgba(225, 125, 135, 0.45); border-radius: 12px;"
        )
        dcb_l = QHBoxLayout(self.del_confirm_bar)
        dcb_l.setContentsMargins(14, 7, 14, 7)
        dcb_l.setSpacing(8)
        self.del_confirm_lbl = QLabel()
        self.del_confirm_lbl.setStyleSheet("color: #FCA5A5; font-size: 11px; font-weight: 600; border: none; background: transparent;")
        dcb_l.addWidget(self.del_confirm_lbl, stretch=1)

        self.del_confirm_yes = QPushButton(tr("settings.confirm_btn"))
        self.del_confirm_yes.setFixedHeight(26)
        self.del_confirm_yes.setFocusPolicy(Qt.NoFocus)
        self.del_confirm_yes.setCursor(Qt.PointingHandCursor)
        self.del_confirm_yes.setStyleSheet(
            "background-color: #E17D87; color: #0B0E17; border: none; border-radius: 12px; padding: 0 12px; font-weight: 700; font-size: 10.5px;"
        )
        self.del_confirm_yes.clicked.connect(self._execute_pending_delete_map)
        dcb_l.addWidget(self.del_confirm_yes)

        self.del_confirm_no = QPushButton(tr("settings.cancel_btn"))
        self.del_confirm_no.setFixedHeight(26)
        self.del_confirm_no.setFocusPolicy(Qt.NoFocus)
        self.del_confirm_no.setCursor(Qt.PointingHandCursor)
        self.del_confirm_no.setStyleSheet("border-radius: 12px; padding: 0 12px; font-size: 10.5px;")
        self.del_confirm_no.clicked.connect(self._cancel_pending_delete_map)
        dcb_l.addWidget(self.del_confirm_no)

        dcb_wrap = QHBoxLayout()
        dcb_wrap.setContentsMargins(16, 0, 16, 0)
        dcb_wrap.addWidget(self.del_confirm_bar)
        layout.addLayout(dcb_wrap)
        self.del_confirm_bar.hide()

        self.content_stack = QStackedWidget()
        self.content_stack.setStyleSheet("background: transparent;")

        self.cards_scroll = QScrollArea()
        self.cards_scroll.setWidgetResizable(True)
        self.cards_scroll.setFrameShape(QFrame.NoFrame)
        self.cards_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.cards_scroll.setStyleSheet("background: transparent; border: none;")

        self.cards_container = QWidget()
        self.cards_container.setStyleSheet("background: transparent;")
        self.cards_layout = QVBoxLayout(self.cards_container)
        self.cards_layout.setContentsMargins(16, 0, 16, 12)
        self.cards_layout.setSpacing(6)
        self.cards_scroll.setWidget(self.cards_container)
        self.content_stack.addWidget(self.cards_scroll)

        self.map_table = MapTable(collections_mgr=self.collections_mgr)
        self.content_stack.addWidget(self.map_table)

        layout.addWidget(self.content_stack, stretch=1)
        return page

    def _connect_signals(self):
        # Sidebar navigation
        self.sidebar.tab_changed.connect(self._on_nav_tab_changed)
        self.sidebar.rescan_requested.connect(self.start_scan)

        # Library Header & Inline Advanced Filters
        self.library_header.filters_changed.connect(self._on_filters_changed)
        self.library_header.view_mode_changed.connect(self._on_view_mode_changed)
        self.library_header.go_to_discover.connect(lambda: self.sidebar.set_active_tab(1))
        self.library_header.advanced_filters_clicked.connect(self._open_advanced_filters)
        self.adv_filters_panel.criteria_applied.connect(self.library_header.set_advanced_criteria)
        self.adv_filters_panel.close_requested.connect(lambda: self.adv_filters_panel.hide())

        # Table view
        self.map_table.item_selected.connect(self._on_map_selected)
        self.map_table.item_double_clicked.connect(self._toggle_or_play_map)
        self.map_table.context_action.connect(self._on_card_context_action)
        self.map_table.add_to_collection.connect(self._on_add_to_collection)

        # Right Sidebar
        self.right_sidebar.play_requested.connect(self._toggle_or_play_map)
        self.right_sidebar.open_details_dialog.connect(self._open_inspector)
        self.right_sidebar.favorite_toggled.connect(self._toggle_favorite)
        self.right_sidebar.view_downloads_clicked.connect(self._open_all_downloads_view)
        self.right_sidebar.path_copied.connect(lambda p: ToastNotification("Path copied to clipboard", self))

        # Bottom Playback Bar
        self.playback_bar.play_pause_clicked.connect(self._on_bar_play_pause)
        self.playback_bar.seek_requested.connect(self._on_seek_requested)
        self.playback_bar.volume_changed.connect(self._on_volume_changed)
        self.playback_bar.mute_toggled.connect(self.audio_player.set_muted)
        self.playback_bar.prev_clicked.connect(self._play_prev)
        self.playback_bar.next_clicked.connect(self._play_next)
        self.playback_bar.shuffle_toggled.connect(self._on_shuffle_toggled)
        self.playback_bar.repeat_toggled.connect(self._on_repeat_toggled)
        self.playback_bar.maximize_toggled.connect(self._toggle_maximize)

        # Audio Player
        self.audio_player.state_changed.connect(self._on_audio_state_changed)
        self.audio_player.position_changed.connect(self.playback_bar.update_position)
        self.audio_player.playback_finished.connect(self._on_playback_finished)
        self.audio_player.error_occurred.connect(self._on_audio_error)

        # Discover View
        self.discover_view.download_requested.connect(self._on_download_requested)
        self.discover_view.sources_health_updated.connect(self._on_sources_health_updated)

        # Collections View
        self.collections_view.map_selected.connect(self._on_map_selected)
        self.collections_view.play_requested.connect(self._toggle_or_play_map)
        self.collections_view.context_action.connect(self._on_card_context_action)
        self.collections_view.status_notice.connect(lambda m, err: ToastNotification(m, self, is_error=err))

        # Cleaner View
        self.cleaner_view.files_cleaned.connect(self._on_files_cleaned)
        self.cleaner_view.status_notice.connect(lambda m, err: ToastNotification(m, self, is_error=err))

        # Inline Settings & Inspector Panels
        self.settings_panel.settings_saved.connect(self._on_settings_saved)
        self.settings_panel.language_changed.connect(self._on_language_changed)
        self.settings_panel.cache_cleared.connect(self.start_scan)
        self.settings_panel.status_notice.connect(lambda m, err: ToastNotification(m, self, is_error=err))

        self.inspector_panel.back_requested.connect(self._close_inspector)
        self.inspector_panel.play_requested.connect(self._toggle_or_play_map)
        self.inspector_panel.favorite_toggled.connect(self._toggle_favorite)
        self.inspector_panel.path_copied.connect(lambda p: ToastNotification("Path copied to clipboard", self))

        # Download Manager pipeline
        self.download_manager.task_installed.connect(self._on_task_installed)
        self.download_manager.task_failed.connect(self._on_task_failed)

    def _setup_shortcuts(self):
        QShortcut(QKeySequence("Ctrl+F"), self, self.library_header.focus_search)
        QShortcut(QKeySequence("F5"), self, self.start_scan)
        QShortcut(QKeySequence("Space"), self, self._handle_space_shortcut)
        QShortcut(QKeySequence("Ctrl+R"), self, self._play_random_map)
        QShortcut(QKeySequence("Left"), self, lambda: self._seek_relative(-5000))
        QShortcut(QKeySequence("Right"), self, lambda: self._seek_relative(5000))
        QShortcut(QKeySequence("M"), self, self._handle_mute_shortcut)

    def _is_text_input_focused(self) -> bool:
        w = QApplication.focusWidget()
        return isinstance(w, (QLineEdit, QTextEdit, QComboBox, QAbstractSpinBox))

    def _handle_space_shortcut(self):
        if self._is_text_input_focused():
            return
        self._on_bar_play_pause()

    def _handle_mute_shortcut(self):
        if self._is_text_input_focused():
            return
        muted = not self.audio_player.is_muted
        self.audio_player.set_muted(muted)
        self.playback_bar.set_mute_state(muted)

    def _seek_relative(self, delta_ms: int):
        if self._is_text_input_focused() or not self.audio_player.current_path:
            return
        dur = self.audio_player.duration_ms
        cur = self.audio_player.current_position_ms
        if dur > 0:
            self.audio_player.seek(max(0, min(dur - 200, cur + delta_ms)))

    def _play_random_map(self):
        playable = [m for m in self.filtered_maps if not m.is_corrupt]
        if not playable:
            return
        choices = [m for m in playable if not self.playing_map or m.file_path != self.playing_map.file_path]
        self._play_map(random.choice(choices or playable))

    # =========================================================================
    # Windows Native Edge Resizing for Frameless Window
    # =========================================================================

    def nativeEvent(self, eventType, message):
        if sys.platform == "win32" and eventType == b"windows_generic_MSG" and not self.isMaximized():
            try:
                msg = ctypes.wintypes.MSG.from_address(int(message))
                WM_NCHITTEST = 0x0084
                if msg.message == WM_NCHITTEST:
                    x = ctypes.c_short(msg.lParam & 0xFFFF).value
                    y = ctypes.c_short((msg.lParam >> 16) & 0xFFFF).value
                    local = self.mapFromGlobal(QPoint(x, y))
                    lx, ly = local.x(), local.y()
                    w, h = self.width(), self.height()
                    m = self.RESIZE_MARGIN

                    left = lx < m
                    right = lx >= w - m
                    top = ly < m
                    bottom = ly >= h - m

                    if top and left:
                        return True, 13    # HTTOPLEFT
                    if top and right:
                        return True, 14    # HTTOPRIGHT
                    if bottom and left:
                        return True, 16    # HTBOTTOMLEFT
                    if bottom and right:
                        return True, 17    # HTBOTTOMRIGHT
                    if left:
                        return True, 10    # HTLEFT
                    if right:
                        return True, 11    # HTRIGHT
                    if top:
                        return True, 12    # HTTOP
                    if bottom:
                        return True, 15    # HTBOTTOM
            except Exception:
                pass
        return super().nativeEvent(eventType, message)

    def _toggle_maximize(self):
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()

    # =========================================================================
    # Navigation & Inline Views (Single Window - Zero Modals)
    # =========================================================================

    def _on_nav_tab_changed(self, index: int):
        if index == 4:
            self.settings_panel.sync_from_state(self.settings, self.current_directory)
            self.stack.setCurrentIndex(4)
        else:
            self.stack.setCurrentIndex(index)
            if index == 2:
                self.collections_view.set_all_maps(self.all_maps)
            elif index == 3:
                cleaner_report = StorageCleaner.analyze(self.all_maps)
                self.cleaner_view.set_report(cleaner_report)

    def _open_all_downloads_view(self):
        self.sidebar.set_active_tab(1)
        self.discover_view.show_downloads_drawer(True)

    def _on_language_changed(self, code: str):
        set_language(code)
        self.sidebar.retranslate_ui()
        self.library_header.retranslate_ui()
        self.adv_filters_panel.retranslate_ui()
        self.right_sidebar.retranslate_ui()
        self.playback_bar.retranslate_ui()
        self.discover_view.retranslate_ui()
        self.collections_view.retranslate_ui()
        self.cleaner_view.retranslate_ui()
        self.settings_panel.retranslate_ui()
        self.inspector_panel.retranslate_ui()
        self.map_table.retranslate_ui()
        self.del_confirm_yes.setText(tr("settings.confirm_btn"))
        self.del_confirm_no.setText(tr("settings.cancel_btn"))
        self._render_view()

    def _on_settings_saved(self, new_settings: AppSettings):
        self.settings = new_settings
        dir_changed = os.path.normpath(new_settings.maps_directory) != os.path.normpath(self.current_directory)
        self.current_directory = new_settings.maps_directory

        self.download_manager.set_target_directory(self.current_directory)
        self.download_manager.set_max_concurrent(new_settings.max_concurrent_downloads)
        self.download_manager.set_auto_install(new_settings.auto_install)
        try:
            self.download_manager.set_duplicate_policy(DuplicatePolicy(new_settings.duplicate_policy))
        except ValueError:
            pass

        ToastNotification(tr("settings.saved_toast"), self)
        if dir_changed:
            self.selected_map = None
            self.start_scan()

    def _open_advanced_filters(self):
        vis = self.adv_filters_panel.isHidden()
        if vis:
            self.adv_filters_panel.load_criteria(self.library_header.get_criteria())
        self.adv_filters_panel.setVisible(vis)

    def _open_inspector(self, meta: MapMetadata):
        cur = self.stack.currentIndex()
        if cur != 5:
            self._inspector_return_tab = cur
        self.inspector_panel.set_metadata(meta)
        self.stack.setCurrentIndex(5)

    def _close_inspector(self):
        ret = self._inspector_return_tab if 0 <= self._inspector_return_tab <= 4 else 0
        self.stack.setCurrentIndex(ret)

    def _on_sources_health_updated(self, total_maps: int, active_count: int):
        if total_maps >= 1000:
            self.sidebar.set_discover_badge(f"{total_maps / 1000.0:.1f}k")
            self.library_header.hero_card.set_subtitle(tr("header.banner_sub"))
        elif active_count > 0:
            self.sidebar.set_discover_badge("Live")
        else:
            self.sidebar.set_discover_badge("")

    # =========================================================================
    # Scanner & Indexing
    # =========================================================================

    def start_scan(self):
        if self._scanner_worker and self._scanner_worker.isRunning():
            return

        self.sidebar.set_scanning(True, tr("sidebar.scanning_folder"))
        self._scanner_worker = ScannerWorker(self.current_directory, self.cache, self)
        self._scanner_worker.progress.connect(self._on_scan_progress)
        self._scanner_worker.finished_scan.connect(self._on_scan_finished)
        self._scanner_worker.failed.connect(self._on_scan_failed)
        self._scanner_worker.start()

    def _on_scan_progress(self, cur: int, total: int, filename: str):
        if total > 0:
            self.sidebar.set_scanning(True, tr("sidebar.indexing", cur=cur, total=total))

    def _on_scan_finished(self, results: List[MapMetadata], elapsed: float):
        self.all_maps = results
        self._last_scan_ts = time.time()
        self.settings.last_scan_timestamp = self._last_scan_ts
        self.settings.save()

        # Run duplicate / integrity analysis across full library immediately
        cleaner_report = StorageCleaner.analyze(self.all_maps)
        self.cleaner_view.set_report(cleaner_report)
        dup_extras = sum(len(g.items) - 1 for g in cleaner_report.duplicate_groups)
        self.sidebar.set_cleaner_badge(dup_extras + len(cleaner_report.corrupted_files))

        self.collections_view.set_all_maps(self.all_maps)
        self.discover_view.set_local_installed_titles({(m.artist, m.title) for m in self.all_maps})

        self._update_library_stats()
        self._apply_filters()

        if (not self.selected_map or not os.path.exists(self.selected_map.file_path)) and self.filtered_maps:
            first = self.filtered_maps[0]
            self._on_map_selected(first)
            if not self.playing_map:
                self.playback_bar.set_track(first)

    def _update_library_stats(self):
        total_size = sum(m.file_size for m in self.all_maps)
        self.sidebar.update_stats(
            len(self.all_maps),
            total_size,
            directory=self.current_directory,
            scan_ts=self._last_scan_ts or time.time(),
        )
        counts = {
            "all": len(self.all_maps),
            "tasukete": sum(1 for m in self.all_maps if m.difficulty == DifficultyTier.TASUKETE),
            "easy": sum(1 for m in self.all_maps if m.difficulty == DifficultyTier.EASY),
            "medium": sum(1 for m in self.all_maps if m.difficulty == DifficultyTier.MEDIUM),
            "hard": sum(1 for m in self.all_maps if m.difficulty == DifficultyTier.HARD),
            "logic": sum(1 for m in self.all_maps if m.difficulty == DifficultyTier.LOGIC),
            "quantum": sum(1 for m in self.all_maps if m.is_quantum),
        }
        self.library_header.update_pill_counts(counts)

    def _on_scan_failed(self, error: str):
        self.sidebar.set_scanning(False)
        ToastNotification(f"Scan error: {error}", self, is_error=True)

    # =========================================================================
    # Filtering & Sorting Engine
    # =========================================================================

    def _on_filters_changed(self, criteria: FilterCriteria):
        self.active_criteria = criteria
        self._apply_filters()

    def _apply_filters(self):
        c = self.active_criteria
        q = c.query.lower()

        results = []
        for m in self.all_maps:
            if q:
                if (q not in m.title.lower() and
                    q not in m.artist.lower() and
                    q not in m.mapper.lower() and
                    q not in m.file_name.lower()):
                    continue

            if c.difficulty is not None and m.difficulty != c.difficulty:
                continue

            if c.status == "valid" and (m.is_corrupt or m.is_duplicate):
                continue
            elif c.status == "quantum" and not m.is_quantum:
                continue
            elif c.status == "duplicate" and not m.is_duplicate:
                continue
            elif c.status == "corrupt" and not m.is_corrupt:
                continue

            # Advanced Filters
            if c.quantum_only and not m.is_quantum:
                continue
            if c.hide_corrupt and m.is_corrupt:
                continue
            if c.hide_duplicates and m.is_duplicate:
                continue
            if c.require_audio and not m.has_audio:
                continue
            if c.require_cover and not m.has_cover:
                continue
            if c.min_bpm is not None and m.bpm < c.min_bpm:
                continue
            if c.max_bpm is not None and m.bpm > c.max_bpm:
                continue
            if c.min_notes is not None and m.note_count < c.min_notes:
                continue
            if c.max_notes is not None and m.note_count > c.max_notes:
                continue
            if c.allowed_formats is not None and m.format.value not in c.allowed_formats:
                continue

            results.append(m)

        sort_key = c.sort_by
        reverse = c.sort_desc

        if sort_key == "title":
            results.sort(key=lambda x: x.title.lower(), reverse=reverse)
        elif sort_key == "artist":
            results.sort(key=lambda x: x.artist.lower(), reverse=reverse)
        elif sort_key == "mapper":
            results.sort(key=lambda x: x.mapper.lower(), reverse=reverse)
        elif sort_key == "difficulty":
            results.sort(key=lambda x: int(x.difficulty), reverse=reverse)
        elif sort_key == "bpm":
            results.sort(key=lambda x: x.bpm, reverse=reverse)
        elif sort_key == "notes":
            results.sort(key=lambda x: x.note_count, reverse=reverse)
        elif sort_key == "size":
            results.sort(key=lambda x: x.file_size, reverse=reverse)
        else:  # "date" -> mtime descending cleanly (corrupted last if same)
            results.sort(key=lambda x: (0 if not x.is_corrupt else 1, -x.mtime if reverse else x.mtime))

        self.filtered_maps = results
        self._render_view()

    def _on_view_mode_changed(self, mode: str):
        self.current_view_mode = mode
        self.settings.view_mode = mode
        self.settings.save()
        if mode == "table":
            self.content_stack.setCurrentIndex(1)
            self.map_table.load_maps(self.filtered_maps)
        else:
            self.content_stack.setCurrentIndex(0)
            self._render_cards()

    def _render_view(self):
        if self.current_view_mode == "table":
            self.map_table.load_maps(self.filtered_maps)
        else:
            self._render_cards()

    def _render_cards(self):
        while self.cards_layout.count():
            item = self.cards_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._rendered_cards.clear()

        if not self.filtered_maps:
            empty_lbl = QLabel(tr("empty.no_matches"))
            empty_lbl.setFont(QFont("Segoe UI", 11))
            empty_lbl.setStyleSheet("color: #64748B; padding: 48px;")
            empty_lbl.setAlignment(Qt.AlignCenter)
            self.cards_layout.addWidget(empty_lbl)
            self.cards_layout.addStretch()
            return

        playing_path = self.playing_map.file_path if (self.playing_map and self.audio_player.is_playing) else None

        for m in self.filtered_maps:
            card = MapCard(m, collections_mgr=self.collections_mgr)
            if self.selected_map and self.selected_map.file_path == m.file_path:
                card.set_selected(True)
            if playing_path and playing_path == m.file_path:
                card.set_playing(True)
            card.clicked.connect(self._on_map_selected)
            card.double_clicked.connect(self._toggle_or_play_map)
            card.play_requested.connect(self._toggle_or_play_map)
            card.context_action.connect(self._on_card_context_action)
            card.add_to_collection.connect(self._on_add_to_collection)
            self.cards_layout.addWidget(card)
            self._rendered_cards.append(card)

        self.cards_layout.addStretch()

    # =========================================================================
    # Selection, Audio Playback & Inspection
    # =========================================================================

    def _on_map_selected(self, meta: MapMetadata):
        self.selected_map = meta
        self.right_sidebar.set_map(meta)
        self.right_sidebar.set_favorite_state(self.collections_mgr.is_favorite(meta.id))

        if self.current_view_mode == "cards":
            for card in self._rendered_cards:
                card.set_selected(card.meta.file_path == meta.file_path)

    def _on_seek_requested(self, position_ms: int):
        if self.playing_map and self.audio_player.current_path:
            self.audio_player.seek(position_ms)
        elif self.selected_map:
            self._play_map(self.selected_map, start_ms=position_ms)

    def _on_bar_play_pause(self):
        if self.playing_map and self.audio_player.current_path:
            self.audio_player.toggle()
        elif self.selected_map:
            self._play_map(self.selected_map)
        elif self.filtered_maps:
            self._play_map(self.filtered_maps[0])

    def _toggle_or_play_map(self, meta: MapMetadata):
        if self.playing_map and self.playing_map.file_path == meta.file_path and self.audio_player.current_path:
            self.audio_player.toggle()
        else:
            self._play_map(meta)

    def _play_map(self, meta: MapMetadata, start_ms: int = 0):
        if meta.is_corrupt:
            ToastNotification(f"Cannot play corrupted file: {meta.file_name}", self, is_error=True)
            return

        self._retried_audio_for = None
        self.selected_map = meta
        self.playing_map = meta
        self.right_sidebar.set_map(meta)
        self.right_sidebar.set_favorite_state(self.collections_mgr.is_favorite(meta.id))
        self.playback_bar.set_track(meta)

        if self.current_view_mode == "cards":
            for card in self._rendered_cards:
                card.set_selected(card.meta.file_path == meta.file_path)

        audio_file = meta.audio_path
        if not audio_file or not os.path.exists(audio_file) or os.path.getsize(audio_file) < 64:
            audio_file = self._try_extract_audio(meta)

        if audio_file and os.path.exists(audio_file):
            self.audio_player.load_and_play(audio_file, start_ms=start_ms)
        else:
            self.audio_player.unload()
            self.playback_bar.update_position(0, meta.duration_ms)
            self._on_audio_state_changed(False)
            ToastNotification(f"No embedded audio preview inside {meta.title}", self)

    def _try_extract_audio(self, meta: MapMetadata) -> Optional[str]:
        if not os.path.exists(meta.file_path):
            return None
        try:
            reparsed = MapParser.parse(meta.file_path, cache_manager=self.cache)
            if reparsed.audio_path and os.path.exists(reparsed.audio_path):
                meta.audio_path = reparsed.audio_path
                meta.audio_ext = reparsed.audio_ext
                meta.has_audio = True
                if reparsed.cover_path and os.path.exists(reparsed.cover_path):
                    meta.cover_path = reparsed.cover_path
                    meta.has_cover = True
                self.cache.put(meta)
                self.cache.save()
                return reparsed.audio_path
        except Exception:
            pass
        return None

    def _on_audio_error(self, err: str):
        # Self-heal once by purging cached preview & re-extracting directly from source map
        if self.playing_map and self._retried_audio_for != self.playing_map.file_path:
            self._retried_audio_for = self.playing_map.file_path
            old_path = self.playing_map.audio_path
            if old_path and os.path.exists(old_path) and str(self.cache.audio_cache_dir) in old_path:
                try:
                    os.remove(old_path)
                except Exception:
                    pass
            fresh = self._try_extract_audio(self.playing_map)
            if fresh and os.path.exists(fresh):
                self.audio_player.load_and_play(fresh)
                return
        ToastNotification(f"Audio: {err}", self, is_error=True)

    def _on_audio_state_changed(self, is_playing: bool):
        self.playback_bar.set_playing_state(is_playing)
        playing_path = self.playing_map.file_path if self.playing_map else None
        self.right_sidebar.set_playback_state(playing_path, is_playing)
        self.collections_view.set_playing_state(playing_path, is_playing)
        if self.current_view_mode == "cards":
            for card in self._rendered_cards:
                card.set_playing(is_playing and playing_path == card.meta.file_path)

    def _on_playback_finished(self):
        if self.settings.repeat and self.playing_map:
            self.audio_player.seek(0)
            self.audio_player.play()
        elif self.settings.shuffle and len(self.filtered_maps) > 1:
            self._play_next()
        else:
            self._on_audio_state_changed(False)

    def _play_next(self):
        playable = [m for m in self.filtered_maps if not m.is_corrupt]
        if not playable:
            return
        if self.settings.shuffle and len(playable) > 1:
            choices = [m for m in playable if not self.playing_map or m.file_path != self.playing_map.file_path]
            self._play_map(random.choice(choices))
            return
        idx = 0
        ref = self.playing_map or self.selected_map
        if ref:
            for i, m in enumerate(playable):
                if m.file_path == ref.file_path:
                    idx = (i + 1) % len(playable)
                    break
        self._play_map(playable[idx])

    def _play_prev(self):
        playable = [m for m in self.filtered_maps if not m.is_corrupt]
        if not playable:
            return
        idx = 0
        ref = self.playing_map or self.selected_map
        if ref:
            for i, m in enumerate(playable):
                if m.file_path == ref.file_path:
                    idx = (i - 1 + len(playable)) % len(playable)
                    break
        self._play_map(playable[idx])

    def _on_volume_changed(self, volume: int):
        self.audio_player.set_volume(volume)
        self.settings.volume = volume
        self.settings.save()

    def _on_shuffle_toggled(self, active: bool):
        self.settings.shuffle = active
        self.settings.save()

    def _on_repeat_toggled(self, active: bool):
        self.settings.repeat = active
        self.settings.save()

    # =========================================================================
    # Context Menu Actions, Collections & Recycle Bin
    # =========================================================================

    def _toggle_favorite(self, meta: MapMetadata):
        is_fav = self.collections_mgr.toggle_favorite(meta.id)
        if self.selected_map and self.selected_map.id == meta.id:
            self.right_sidebar.set_favorite_state(is_fav)
        self.collections_view.set_all_maps(self.all_maps)
        ToastNotification(
            f"{'Added' if is_fav else 'Removed'} '{meta.title}' {'to' if is_fav else 'from'} Favorites",
            self,
        )

    def _on_add_to_collection(self, collection_name: str, meta: MapMetadata):
        col = self.collections_mgr.get_collection(collection_name)
        if not col:
            return
        if meta.id in col.map_ids:
            self.collections_mgr.remove_from_collection(collection_name, meta.id)
            ToastNotification(f"Removed '{meta.title}' from {collection_name}", self)
        else:
            self.collections_mgr.add_to_collection(collection_name, meta.id)
            ToastNotification(f"Added '{meta.title}' to {collection_name}", self)
        if self.selected_map and self.selected_map.id == meta.id:
            self.right_sidebar.set_favorite_state(self.collections_mgr.is_favorite(meta.id))
        self.collections_view.set_all_maps(self.all_maps)

    def _on_card_context_action(self, action: str, meta: MapMetadata):
        if action == "reveal":
            reveal_in_explorer(meta.file_path)
        elif action == "copy_path":
            QApplication.clipboard().setText(meta.file_path)
            ToastNotification("File path copied to clipboard", self)
        elif action in ("show_details", "inspect"):
            self._open_inspector(meta)
        elif action == "delete":
            self._delete_map(meta)

    def _delete_map(self, meta: MapMetadata):
        self._pending_delete_map = meta
        self.del_confirm_lbl.setText(tr("common.confirm_delete_map", name=meta.file_name))
        self.del_confirm_bar.show()
        if self.stack.currentIndex() != 0:
            self.sidebar.set_active_tab(0)

    def _cancel_pending_delete_map(self):
        self._pending_delete_map = None
        self.del_confirm_bar.hide()

    def _execute_pending_delete_map(self):
        meta = self._pending_delete_map
        self._pending_delete_map = None
        self.del_confirm_bar.hide()
        if not meta:
            return
        if self.playing_map and self.playing_map.file_path == meta.file_path:
            self.audio_player.unload()
            self.playing_map = None
        ok, msg = send_to_recycle_bin(meta.file_path)
        if ok:
            ToastNotification(f"Moved to Recycle Bin: {meta.title}", self)
            self.cache.remove(meta.file_path)
            self.cache.save()
            self.all_maps = [m for m in self.all_maps if m.file_path != meta.file_path]
            report = StorageCleaner.analyze(self.all_maps)
            self.cleaner_view.set_report(report)
            self.sidebar.set_cleaner_badge(sum(len(g.items) - 1 for g in report.duplicate_groups) + len(report.corrupted_files))
            self._update_library_stats()
            self._apply_filters()
        else:
            ToastNotification(f"Delete error: {msg}", self, is_error=True)

    # =========================================================================
    # Discover, Download Pipeline & Drag-Drop Import
    # =========================================================================

    def _on_download_requested(self, beatmap: RemoteBeatmap):
        self.download_manager.add_download(beatmap)
        ToastNotification(f"Download queued: {beatmap.title}", self)

    def _on_task_installed(self, task: DownloadTask, meta: Optional[MapMetadata] = None):
        ToastNotification(f"Installed & ready: {task.title}", self)
        if meta:
            self.all_maps = [m for m in self.all_maps if m.file_path != meta.file_path]
            self.all_maps.insert(0, meta)
            report = StorageCleaner.analyze(self.all_maps)
            self.cleaner_view.set_report(report)
            self.discover_view.set_local_installed_titles({(m.artist, m.title) for m in self.all_maps})
            self.collections_view.set_all_maps(self.all_maps)
            self._update_library_stats()
            self._apply_filters()
        else:
            self.start_scan()

    def _on_task_failed(self, task: DownloadTask, error: str):
        ToastNotification(f"Download failed ({task.title}): {error}", self, is_error=True)

    def _on_files_cleaned(self, cleaned_paths: list):
        cleaned_set = set(cleaned_paths)
        if self.playing_map and self.playing_map.file_path in cleaned_set:
            self.audio_player.stop()
            self.playing_map = None
        for p in cleaned_paths:
            self.cache.remove(p)
        self.cache.save()
        ToastNotification(f"Cleaned {len(cleaned_paths)} file(s)", self)
        self.start_scan()

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                ext = Path(url.toLocalFile()).suffix.lower()
                if ext in (".sspm", ".rhm", ".zip", ".osz"):
                    event.acceptProposedAction()
                    return
        event.ignore()

    def dropEvent(self, event):
        if event.mimeData().hasUrls():
            installed = 0
            errors = []
            for url in event.mimeData().urls():
                local_path = url.toLocalFile()
                if os.path.exists(local_path):
                    ext = Path(local_path).suffix.lower()
                    if ext in (".sspm", ".rhm", ".zip", ".osz"):
                        res = self.download_manager.installer.install(local_path)
                        if res.success and res.metadata:
                            self.all_maps = [m for m in self.all_maps if m.file_path != res.metadata.file_path]
                            self.all_maps.insert(0, res.metadata)
                            installed += 1
                        elif not res.success:
                            errors.append(res.message)
            if installed > 0:
                report = StorageCleaner.analyze(self.all_maps)
                self.cleaner_view.set_report(report)
                self._update_library_stats()
                self._apply_filters()
                ToastNotification(f"Installed {installed} beatmap(s) via drag & drop", self)
                event.acceptProposedAction()
                return
            elif errors:
                ToastNotification(errors[0], self, is_error=True)
        event.ignore()

    def closeEvent(self, event):
        self.audio_player.stop()
        if self._scanner_worker and self._scanner_worker.isRunning():
            self._scanner_worker.cancel()
            self._scanner_worker.wait(800)
        for worker in list(self.download_manager._active_workers.values()):
            worker.cancel()
            worker.wait(500)
        for dw in list(self.discover_view._active_workers):
            if dw.isRunning():
                dw.wait(400)
        if self.discover_view._health_worker and self.discover_view._health_worker.isRunning():
            self.discover_view._health_worker.wait(400)
        super().closeEvent(event)
