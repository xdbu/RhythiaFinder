"""
RhythiaFinder - Inline Settings View Panel
Renders cleanly inside the main application stack with zero popup dialogs,
elevated Midnight Indigo section cards, pinned Save footer, live multi-language
switching, inline folder auto-detection bar, and inline cache confirmation.
"""

from __future__ import annotations

import os
from typing import Optional
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QFileDialog, QComboBox, QCheckBox, QScrollArea, QFrame
)

from src.core.scanner import find_default_rhythia_paths
from src.utils.cache import MetadataCache
from src.utils.file_utils import open_folder
from src.utils.i18n import SUPPORTED_LANGUAGES, tr
from src.utils.settings import AppSettings
from src.ui.icons import get_icon


class SettingsPanel(QWidget):
    settings_saved = Signal(object)     # AppSettings
    language_changed = Signal(str)      # language code
    cache_cleared = Signal()
    status_notice = Signal(str, bool)   # message, is_error

    def __init__(self, settings: AppSettings, current_path: str, cache: MetadataCache, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.settings = settings
        self.current_path = current_path
        self.cache = cache

        self.setStyleSheet("""
            SettingsPanel {
                background-color: #0B0E17;
            }
            SettingsPanel QLabel {
                border: none;
                background: transparent;
            }
        """)
        self._init_ui()

    def _make_card(self, title_key: str):
        card = QFrame()
        card.setObjectName("SettingsSectionCard")
        card.setStyleSheet("""
            #SettingsSectionCard {
                background-color: #111524;
                border: 1px solid #222B45;
                border-radius: 12px;
            }
        """)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(15, 10, 15, 11)
        cl.setSpacing(7)

        t_lbl = QLabel(tr(title_key))
        t_lbl.setFont(QFont("Segoe UI", 10.5, QFont.Bold))
        t_lbl.setStyleSheet("color: #8E99FF;")
        cl.addWidget(t_lbl)
        return card, cl, t_lbl

    def _init_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 12, 20, 12)
        outer.setSpacing(8)

        # Page Header
        self.header_lbl = QLabel(tr("settings.title"))
        self.header_lbl.setFont(QFont("Segoe UI", 15, QFont.Bold))
        self.header_lbl.setStyleSheet("color: #F8FAFC;")
        outer.addWidget(self.header_lbl)

        self.sub_lbl = QLabel(tr("settings.subtitle"))
        self.sub_lbl.setFont(QFont("Segoe UI", 9.5))
        self.sub_lbl.setStyleSheet("color: #94A3B8;")
        outer.addWidget(self.sub_lbl)

        # Scrollable cards body
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("background: transparent; border: none;")

        container = QWidget()
        container.setStyleSheet("background: transparent;")
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 2, 4, 2)
        layout.setSpacing(8)

        pill_btn_css = """
            QPushButton {
                background-color: #161B2E;
                border: 1px solid #252E4D;
                border-radius: 14px;
                color: #F8FAFC;
                padding: 0 14px;
                min-height: 28px;
                font-size: 11px;
                font-weight: 500;
            }
            QPushButton:hover {
                background-color: #1F2744;
                border: 1px solid #6F7DF6;
            }
        """

        combo_css = """
            QComboBox {
                background-color: #0C0F18;
                border: 1px solid #222B45;
                border-radius: 13px;
                padding: 0 14px;
                color: #F8FAFC;
            }
            QComboBox:hover { border: 1px solid #6F7DF6; }
        """

        # 1. Language Section
        self.lang_group, lang_card_l, self.lang_title_lbl = self._make_card("settings.lang_group")
        lang_l = QHBoxLayout()
        lang_l.setSpacing(12)

        self.lang_lbl = QLabel(tr("settings.lang_label"))
        self.lang_lbl.setStyleSheet("color: #CBD5E1; font-size: 11px;")
        lang_l.addWidget(self.lang_lbl)

        self.lang_combo = QComboBox()
        self.lang_combo.setFixedHeight(30)
        self.lang_combo.setMinimumWidth(200)
        self.lang_combo.setStyleSheet(combo_css)
        for code, label in SUPPORTED_LANGUAGES:
            self.lang_combo.addItem(label, code)
        idx_l = self.lang_combo.findData(self.settings.language or "en")
        self.lang_combo.setCurrentIndex(max(0, idx_l))
        self.lang_combo.currentIndexChanged.connect(self._on_language_selected)
        lang_l.addWidget(self.lang_combo)
        lang_l.addStretch()
        lang_card_l.addLayout(lang_l)
        layout.addWidget(self.lang_group)

        # 2. Directory Section
        self.dir_group, dir_layout, self.dir_title_lbl = self._make_card("settings.dir_group")

        self.dir_desc = QLabel(tr("settings.dir_desc"))
        self.dir_desc.setStyleSheet("color: #94A3B8; font-size: 11px;")
        dir_layout.addWidget(self.dir_desc)

        path_row = QHBoxLayout()
        path_row.setSpacing(8)
        self.path_input = QLineEdit(self.current_path)
        self.path_input.setFixedHeight(32)
        self.path_input.setStyleSheet("""
            QLineEdit {
                background-color: #0C0F18;
                border: 1px solid #222B45;
                border-radius: 15px;
                color: #F8FAFC;
                padding: 0 14px;
                font-size: 11px;
            }
            QLineEdit:focus {
                border: 1px solid #7480F5;
            }
        """)
        path_row.addWidget(self.path_input, stretch=1)

        self.browse_btn = QPushButton(tr("settings.browse"))
        self.browse_btn.setIcon(get_icon("folder", "#F8FAFC", 13))
        self.browse_btn.setFixedHeight(30)
        self.browse_btn.setFocusPolicy(Qt.NoFocus)
        self.browse_btn.setStyleSheet(pill_btn_css)
        self.browse_btn.setCursor(Qt.PointingHandCursor)
        self.browse_btn.clicked.connect(self._browse_folder)
        path_row.addWidget(self.browse_btn)

        self.open_btn = QPushButton()
        self.open_btn.setIcon(get_icon("external-link", "#94A3B8", 13))
        self.open_btn.setFixedSize(32, 30)
        self.open_btn.setFocusPolicy(Qt.NoFocus)
        self.open_btn.setToolTip(tr("right.open_folder"))
        self.open_btn.setStyleSheet(pill_btn_css)
        self.open_btn.setCursor(Qt.PointingHandCursor)
        self.open_btn.clicked.connect(lambda: open_folder(self.path_input.text().strip() or self.current_path))
        path_row.addWidget(self.open_btn)
        dir_layout.addLayout(path_row)

        auto_row = QHBoxLayout()
        self.auto_btn = QPushButton(tr("settings.auto_detect"))
        self.auto_btn.setIcon(get_icon("search", "#94A3B8", 13))
        self.auto_btn.setFixedHeight(30)
        self.auto_btn.setFocusPolicy(Qt.NoFocus)
        self.auto_btn.setCursor(Qt.PointingHandCursor)
        self.auto_btn.setStyleSheet("""
            QPushButton {
                background-color: #161B2E;
                border: 1px solid #252E4D;
                border-radius: 14px;
                color: #CBD5E1;
                padding: 0 14px;
                min-height: 28px;
                font-size: 10.5px;
                font-weight: 500;
            }
            QPushButton:hover {
                border: 1px solid #7480F5;
                color: #F8FAFC;
                background-color: #1F2744;
            }
        """)
        self.auto_btn.clicked.connect(self._auto_detect)
        auto_row.addWidget(self.auto_btn)
        auto_row.addStretch()
        dir_layout.addLayout(auto_row)

        # Inline multi-folder selector (zero modal popups!)
        self.detected_bar = QFrame()
        self.detected_bar.setStyleSheet("background-color: #0D111E; border: 1px solid #1E253D; border-radius: 10px;")
        self.detected_layout = QVBoxLayout(self.detected_bar)
        self.detected_layout.setContentsMargins(10, 8, 10, 8)
        self.detected_layout.setSpacing(6)
        self.detected_bar.hide()
        dir_layout.addWidget(self.detected_bar)

        layout.addWidget(self.dir_group)

        # 3. Downloads & Auto-Installation Pipeline Section
        self.dl_group, dl_layout, self.dl_title_lbl = self._make_card("settings.dl_group")

        row_conc = QHBoxLayout()
        self.conc_lbl = QLabel(tr("settings.max_conc"))
        self.conc_lbl.setStyleSheet("color: #94A3B8; font-size: 11px;")
        row_conc.addWidget(self.conc_lbl)
        row_conc.addStretch()

        self.conc_combo = QComboBox()
        self.conc_combo.setFixedHeight(28)
        self.conc_combo.setMinimumWidth(140)
        self.conc_combo.setStyleSheet(combo_css)
        for val in (1, 2, 3, 5):
            self.conc_combo.addItem(f"{val}", val)
        idx_conc = self.conc_combo.findData(self.settings.max_concurrent_downloads)
        self.conc_combo.setCurrentIndex(max(0, idx_conc))
        row_conc.addWidget(self.conc_combo)
        dl_layout.addLayout(row_conc)

        row_dup = QHBoxLayout()
        self.dup_lbl = QLabel(tr("settings.dup_policy"))
        self.dup_lbl.setStyleSheet("color: #94A3B8; font-size: 11px;")
        row_dup.addWidget(self.dup_lbl)
        row_dup.addStretch()

        self.dup_combo = QComboBox()
        self.dup_combo.setFixedHeight(28)
        self.dup_combo.setMinimumWidth(240)
        self.dup_combo.setStyleSheet(combo_css)
        self._populate_dup_combo()
        row_dup.addWidget(self.dup_combo)
        dl_layout.addLayout(row_dup)

        self.auto_install_chk = QCheckBox(tr("settings.auto_install"))
        self.auto_install_chk.setChecked(self.settings.auto_install)
        dl_layout.addWidget(self.auto_install_chk)

        layout.addWidget(self.dl_group)

        # 4. Cache Section (Inline 2-step confirmation)
        self.cache_group, cache_layout, self.cache_title_lbl = self._make_card("settings.cache_group")

        self.cache_info = QLabel(tr("settings.cache_info"))
        self.cache_info.setWordWrap(True)
        self.cache_info.setStyleSheet("color: #94A3B8; font-size: 11px;")
        cache_layout.addWidget(self.cache_info)

        danger_pill_css = """
            QPushButton {
                background-color: rgba(225, 125, 135, 0.14);
                color: #E17D87;
                border: 1px solid rgba(225, 125, 135, 0.4);
                border-radius: 14px;
                padding: 0 14px;
                min-height: 28px;
                font-size: 10.5px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: rgba(225, 125, 135, 0.25);
                border: 1px solid #E17D87;
            }
        """

        cache_btn_row = QHBoxLayout()
        cache_btn_row.setSpacing(8)
        self.clear_cache_btn = QPushButton(tr("settings.clear_cache"))
        self.clear_cache_btn.setIcon(get_icon("trash", "#E17D87", 13))
        self.clear_cache_btn.setFixedHeight(30)
        self.clear_cache_btn.setFocusPolicy(Qt.NoFocus)
        self.clear_cache_btn.setStyleSheet(danger_pill_css)
        self.clear_cache_btn.setCursor(Qt.PointingHandCursor)
        self.clear_cache_btn.clicked.connect(lambda: self._toggle_confirm_cache(True))
        cache_btn_row.addWidget(self.clear_cache_btn)

        self.confirm_cache_lbl = QLabel(tr("settings.confirm_clear"))
        self.confirm_cache_lbl.setStyleSheet("color: #E3A66B; font-size: 10.5px; font-weight: 600;")
        self.confirm_cache_lbl.hide()
        cache_btn_row.addWidget(self.confirm_cache_lbl)

        self.confirm_cache_btn = QPushButton(tr("settings.confirm_btn"))
        self.confirm_cache_btn.setFixedHeight(30)
        self.confirm_cache_btn.setFocusPolicy(Qt.NoFocus)
        self.confirm_cache_btn.setStyleSheet(danger_pill_css)
        self.confirm_cache_btn.setCursor(Qt.PointingHandCursor)
        self.confirm_cache_btn.clicked.connect(self._execute_clear_cache)
        self.confirm_cache_btn.hide()
        cache_btn_row.addWidget(self.confirm_cache_btn)

        self.cancel_cache_btn = QPushButton(tr("settings.cancel_btn"))
        self.cancel_cache_btn.setFixedHeight(30)
        self.cancel_cache_btn.setFocusPolicy(Qt.NoFocus)
        self.cancel_cache_btn.setStyleSheet(pill_btn_css)
        self.cancel_cache_btn.setCursor(Qt.PointingHandCursor)
        self.cancel_cache_btn.clicked.connect(lambda: self._toggle_confirm_cache(False))
        self.cancel_cache_btn.hide()
        cache_btn_row.addWidget(self.cancel_cache_btn)

        cache_btn_row.addStretch()
        cache_layout.addLayout(cache_btn_row)
        layout.addWidget(self.cache_group)

        layout.addStretch()
        scroll.setWidget(container)
        outer.addWidget(scroll, stretch=1)

        # Pinned Bottom Save Pill Footer (never clips in viewport!)
        bottom_row = QHBoxLayout()
        bottom_row.setContentsMargins(0, 4, 4, 0)
        bottom_row.addStretch()
        self.save_btn = QPushButton(tr("settings.save_apply"))
        self.save_btn.setFixedHeight(34)
        self.save_btn.setFocusPolicy(Qt.NoFocus)
        self.save_btn.setCursor(Qt.PointingHandCursor)
        self.save_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #7480F5, stop:1 #98A2FF);
                color: #FFFFFF;
                border: none;
                border-radius: 16px;
                padding: 0 22px;
                min-height: 34px;
                font-size: 11.5px;
                font-weight: 600;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #838EF8, stop:1 #AAB3FF);
            }
            QPushButton:pressed {
                background: #5E6AE0;
            }
        """)
        self.save_btn.clicked.connect(self._save_and_apply)
        bottom_row.addWidget(self.save_btn)
        outer.addLayout(bottom_row)

    def _populate_dup_combo(self):
        cur_val = self.dup_combo.currentData() or self.settings.duplicate_policy
        self.dup_combo.clear()
        self.dup_combo.addItem(tr("settings.dup_rename"), "rename")
        self.dup_combo.addItem(tr("settings.dup_overwrite"), "overwrite")
        self.dup_combo.addItem(tr("settings.dup_skip"), "skip")
        idx = self.dup_combo.findData(cur_val)
        self.dup_combo.setCurrentIndex(max(0, idx))

    def sync_from_state(self, settings: AppSettings, current_path: str):
        self.settings = settings
        self.current_path = current_path
        self.path_input.setText(current_path)
        idx_l = self.lang_combo.findData(settings.language or "en")
        self.lang_combo.blockSignals(True)
        self.lang_combo.setCurrentIndex(max(0, idx_l))
        self.lang_combo.blockSignals(False)
        idx_c = self.conc_combo.findData(settings.max_concurrent_downloads)
        self.conc_combo.setCurrentIndex(max(0, idx_c))
        self._populate_dup_combo()
        self.auto_install_chk.setChecked(settings.auto_install)
        self.detected_bar.hide()
        self._toggle_confirm_cache(False)

    def _on_language_selected(self):
        code = str(self.lang_combo.currentData() or "en")
        self.settings.language = code
        self.settings.save()
        self.language_changed.emit(code)

    def retranslate_ui(self):
        self.header_lbl.setText(tr("settings.title"))
        self.sub_lbl.setText(tr("settings.subtitle"))
        self.lang_title_lbl.setText(tr("settings.lang_group").replace("&&", "&"))
        self.lang_lbl.setText(tr("settings.lang_label"))
        self.dir_title_lbl.setText(tr("settings.dir_group").replace("&&", "&"))
        self.dir_desc.setText(tr("settings.dir_desc"))
        self.browse_btn.setText(tr("settings.browse"))
        self.open_btn.setToolTip(tr("right.open_folder"))
        self.auto_btn.setText(tr("settings.auto_detect"))
        self.dl_title_lbl.setText(tr("settings.dl_group").replace("&&", "&"))
        self.conc_lbl.setText(tr("settings.max_conc"))
        self.dup_lbl.setText(tr("settings.dup_policy"))
        self._populate_dup_combo()
        self.auto_install_chk.setText(tr("settings.auto_install"))
        self.cache_title_lbl.setText(tr("settings.cache_group").replace("&&", "&"))
        self.cache_info.setText(tr("settings.cache_info"))
        self.clear_cache_btn.setText(tr("settings.clear_cache"))
        self.confirm_cache_lbl.setText(tr("settings.confirm_clear"))
        self.confirm_cache_btn.setText(tr("settings.confirm_btn"))
        self.cancel_cache_btn.setText(tr("settings.cancel_btn"))
        self.save_btn.setText(tr("settings.save_apply"))

    def _browse_folder(self):
        folder = QFileDialog.getExistingDirectory(self, tr("settings.dir_desc"), self.path_input.text() or self.current_path)
        if folder:
            self.path_input.setText(folder)

    def _auto_detect(self):
        paths = find_default_rhythia_paths()
        while self.detected_layout.count():
            item = self.detected_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if not paths:
            self.detected_bar.hide()
            self.status_notice.emit("No default Rhythia folders found", True)
            return

        if len(paths) == 1:
            self.path_input.setText(paths[0])
            self.detected_bar.hide()
            self.status_notice.emit(f"Detected: {paths[0]}", False)
            return

        title = QLabel(tr("settings.detected_pick"))
        title.setStyleSheet("color: #8E99FF; font-size: 10px; font-weight: 600;")
        self.detected_layout.addWidget(title)
        for p in paths:
            btn = QPushButton(p)
            btn.setFixedHeight(28)
            btn.setFocusPolicy(Qt.NoFocus)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setStyleSheet("""
                QPushButton {
                    text-align: left;
                    background-color: #14192C;
                    border: 1px solid #252E4D;
                    border-radius: 13px;
                    min-height: 26px;
                    color: #F8FAFC;
                    padding: 0 12px;
                    font-size: 10px;
                }
                QPushButton:hover { border: 1px solid #6F7DF6; background-color: #19213B; }
            """)
            btn.clicked.connect(lambda _, path=p: self._pick_detected_path(path))
            self.detected_layout.addWidget(btn)
        self.detected_bar.show()

    def _pick_detected_path(self, path: str):
        self.path_input.setText(path)
        self.detected_bar.hide()
        self.status_notice.emit(f"Selected: {path}", False)

    def _toggle_confirm_cache(self, show: bool):
        self.clear_cache_btn.setVisible(not show)
        self.confirm_cache_lbl.setVisible(show)
        self.confirm_cache_btn.setVisible(show)
        self.cancel_cache_btn.setVisible(show)

    def _execute_clear_cache(self):
        self.cache.clear()
        self._toggle_confirm_cache(False)
        self.cache_cleared.emit()
        self.status_notice.emit("Cache cleared and index rebuilt", False)

    def _save_and_apply(self):
        new_path = self.path_input.text().strip()
        if not new_path or not os.path.exists(new_path):
            self.status_notice.emit("Invalid folder path", True)
            return

        self.settings.maps_directory = new_path
        self.settings.language = str(self.lang_combo.currentData() or "en")
        self.settings.max_concurrent_downloads = int(self.conc_combo.currentData())
        self.settings.duplicate_policy = str(self.dup_combo.currentData())
        self.settings.auto_install = bool(self.auto_install_chk.isChecked())
        self.settings.save()

        self.settings_saved.emit(self.settings)
