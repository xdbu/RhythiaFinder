"""
RhythiaFinder - Library Header & Hero Banner Component
Matches the target reference pixel-by-pixel with native crisp typography, zero text/button overlap,
textless banner art overlay, and dynamically computed filter pill counts.
"""

from __future__ import annotations

import os
from typing import Optional, Dict, Any
from PySide6.QtCore import Qt, Signal, QTimer, QRectF
from PySide6.QtGui import (
    QFont, QPixmap, QPainter, QColor, QPen, QLinearGradient, QPainterPath
)
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QPushButton, QLabel,
    QFrame, QMenu, QSizePolicy
)

from src.core.models import FilterCriteria, DifficultyTier
from src.ui.icons import get_icon
from src.utils.i18n import tr
from src.utils.paths import get_asset_path


class HeroBannerCard(QFrame):
    """
    Clean native Hero CTA card using textless eclipse artwork background + native crisp UI overlay.
    """
    discover_clicked = Signal()

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setFixedHeight(112)
        self.setCursor(Qt.PointingHandCursor)

        art_path = get_asset_path("discover_banner_art.png")
        self._bg_pix = QPixmap(art_path) if os.path.exists(art_path) else QPixmap()

        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 16, 22, 16)
        layout.setSpacing(3)

        self.title_lbl = QLabel(tr("header.banner_title"))
        self.title_lbl.setFont(QFont("Segoe UI", 15.5, QFont.Bold))
        self.title_lbl.setStyleSheet("color: #F8FAFC; background: transparent; border: none;")
        layout.addWidget(self.title_lbl)

        self.sub_lbl = QLabel(tr("header.banner_sub"))
        self.sub_lbl.setFont(QFont("Segoe UI", 9.8))
        self.sub_lbl.setStyleSheet("color: #CBD5E1; background: transparent; border: none;")
        layout.addWidget(self.sub_lbl)

        layout.addSpacing(8)

        btn_row = QHBoxLayout()
        btn_row.setContentsMargins(0, 0, 0, 0)
        self.cta_btn = QPushButton(f"{tr('header.banner_cta')}   ›")
        self.cta_btn.setIcon(get_icon("compass", "#0B0E17", 14))
        self.cta_btn.setFixedHeight(32)
        self.cta_btn.setFocusPolicy(Qt.NoFocus)
        self.cta_btn.setCursor(Qt.PointingHandCursor)
        self.cta_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #8D9AFF, stop:1 #B2BCFF);
                color: #0B0E17;
                border: none;
                border-radius: 15px;
                padding: 0 18px;
                font-size: 11px;
                font-weight: 700;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #9EA9FF, stop:1 #C4CCFF);
            }
            QPushButton:pressed {
                background: #7785FA;
            }
        """)
        self.cta_btn.clicked.connect(self.discover_clicked.emit)
        btn_row.addWidget(self.cta_btn)
        btn_row.addStretch()
        layout.addLayout(btn_row)

    def set_subtitle(self, text: str):
        self.sub_lbl.setText(text)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()

        clip_path = QPainterPath()
        clip_path.addRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 12.0, 12.0)
        p.setClipPath(clip_path)

        # Base dark indigo gradient
        bg_grad = QLinearGradient(0, 0, w, h)
        bg_grad.setColorAt(0.0, QColor("#0E1326"))
        bg_grad.setColorAt(0.6, QColor("#151C38"))
        bg_grad.setColorAt(1.0, QColor("#1B2447"))
        p.fillRect(0, 0, w, h, bg_grad)

        # Draw banner artwork smoothly aligned to right
        if not self._bg_pix.isNull():
            scaled = self._bg_pix.scaled(w, h, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            sx = max(0, scaled.width() - w)
            sy = max(0, int((scaled.height() - h) * 0.42))
            p.drawPixmap(0, 0, scaled, sx, sy, w, h)

            # Left readability vignette so text always stays ultra legible
            fade = QLinearGradient(0, 0, w * 0.72, 0)
            fade.setColorAt(0.0, QColor(11, 14, 24, 242))
            fade.setColorAt(0.55, QColor(13, 17, 32, 195))
            fade.setColorAt(1.0, QColor(15, 20, 38, 0))
            p.fillRect(0, 0, int(w * 0.72), h, fade)

        # Crisp border highlight
        p.setClipping(False)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor("#232C4A"), 1.0))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 12.0, 12.0)
        p.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.discover_clicked.emit()
        super().mousePressEvent(event)


class LibraryHeader(QWidget):
    filters_changed = Signal(object)       # FilterCriteria
    view_mode_changed = Signal(str)        # "cards" or "table"
    go_to_discover = Signal()
    advanced_filters_clicked = Signal()

    def __init__(self, initial_view_mode: str = "cards", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._criteria = FilterCriteria()
        self._view_mode = initial_view_mode
        self._pill_buttons: Dict[str, QPushButton] = {}
        self._active_pill = "all"

        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(150)
        self._search_timer.timeout.connect(self._emit_filters)

        self._init_ui()
        if self._view_mode == "table":
            self._set_view_mode("table", emit=False)

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(16, 10, 16, 8)
        main_layout.setSpacing(10)

        # 1. Top Search & Toolbar Row (Flex search box prevents ANY button collision!)
        top_row = QHBoxLayout()
        top_row.setSpacing(8)

        self.search_frame = QFrame()
        self.search_frame.setObjectName("SearchBarBox")
        self.search_frame.setFixedHeight(32)
        self.search_frame.setMinimumWidth(130)
        self.search_frame.setStyleSheet("""
            #SearchBarBox {
                background-color: #0C0F18;
                border: 1px solid #222B45;
                border-radius: 15px;
            }
            #SearchBarBox:hover {
                border: 1px solid #364369;
            }
            #SearchBarBox:focus-within {
                border: 1px solid #7480F5;
                background-color: #111524;
            }
        """)
        sf_layout = QHBoxLayout(self.search_frame)
        sf_layout.setContentsMargins(12, 0, 8, 0)
        sf_layout.setSpacing(8)

        search_ico = QLabel()
        search_ico.setPixmap(get_icon("search", "#94A3B8", 14).pixmap(14, 14))
        search_ico.setStyleSheet("border: none; background: transparent;")
        sf_layout.addWidget(search_ico)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(tr("header.search_placeholder"))
        self.search_input.setStyleSheet("""
            QLineEdit {
                background: transparent;
                border: none;
                color: #F8FAFC;
                padding: 0;
                font-size: 11.5px;
            }
        """)
        self.search_input.textChanged.connect(self._on_search_changed)
        sf_layout.addWidget(self.search_input, stretch=1)

        self.clear_search_btn = QPushButton()
        self.clear_search_btn.setIcon(get_icon("x", "#64748B", 12))
        self.clear_search_btn.setFixedSize(18, 18)
        self.clear_search_btn.setCursor(Qt.PointingHandCursor)
        self.clear_search_btn.setToolTip("Clear search")
        self.clear_search_btn.setStyleSheet("background: transparent; border: none; padding: 0;")
        self.clear_search_btn.clicked.connect(lambda: self.search_input.clear())
        self.clear_search_btn.hide()
        sf_layout.addWidget(self.clear_search_btn)

        self.keycap_lbl = QLabel("Ctrl+F")
        self.keycap_lbl.setStyleSheet(
            "color: #64748B; background-color: #151A2C; border: 1px solid #26304E; "
            "border-radius: 4px; padding: 2px 6px; font-size: 9px; font-weight: 600;"
        )
        sf_layout.addWidget(self.keycap_lbl)

        top_row.addWidget(self.search_frame, stretch=1)

        toolbar_btn_style = """
            QPushButton {
                background-color: #131829;
                color: #F8FAFC;
                border: 1px solid #222B45;
                border-radius: 14px;
                padding: 0 13px;
                font-size: 10.5px;
                font-weight: 500;
            }
            QPushButton:hover {
                background-color: #181F36;
                border: 1px solid #364369;
            }
            QPushButton::menu-indicator {
                image: none;
                width: 0px;
                height: 0px;
            }
        """

        self.filters_btn = QPushButton(f"{tr('header.filters')} ▾")
        self.filters_btn.setIcon(get_icon("filter", "#94A3B8", 12))
        self.filters_btn.setFixedHeight(30)
        self.filters_btn.setFocusPolicy(Qt.NoFocus)
        self.filters_btn.setCursor(Qt.PointingHandCursor)
        self.filters_btn.setStyleSheet(toolbar_btn_style)
        self._setup_filters_menu()
        top_row.addWidget(self.filters_btn)

        self.sort_btn = QPushButton(f"{tr('header.sort_prefix')} {tr('sort.recent')} ▾")
        self.sort_btn.setIcon(get_icon("sort", "#94A3B8", 12))
        self.sort_btn.setFixedHeight(30)
        self.sort_btn.setFocusPolicy(Qt.NoFocus)
        self.sort_btn.setCursor(Qt.PointingHandCursor)
        self.sort_btn.setStyleSheet(toolbar_btn_style)
        self._setup_sort_menu()
        top_row.addWidget(self.sort_btn)

        # Grid / Table Segmented Toggle
        toggle_frame = QFrame()
        toggle_frame.setObjectName("ToggleFrame")
        toggle_frame.setFixedHeight(30)
        toggle_frame.setStyleSheet("""
            #ToggleFrame {
                background-color: #131829;
                border: 1px solid #222B45;
                border-radius: 14px;
            }
        """)
        toggle_layout = QHBoxLayout(toggle_frame)
        toggle_layout.setContentsMargins(3, 2, 3, 2)
        toggle_layout.setSpacing(2)

        self.btn_grid = QPushButton()
        self.btn_grid.setIcon(get_icon("grid", "#FFFFFF", 12))
        self.btn_grid.setFixedSize(24, 24)
        self.btn_grid.setFocusPolicy(Qt.NoFocus)
        self.btn_grid.setCursor(Qt.PointingHandCursor)
        self.btn_grid.setToolTip(tr("header.card_view"))
        self.btn_grid.setStyleSheet("background-color: #273152; border-radius: 11px; border: none; padding: 0;")
        self.btn_grid.clicked.connect(lambda: self._set_view_mode("cards"))
        toggle_layout.addWidget(self.btn_grid)

        self.btn_list = QPushButton()
        self.btn_list.setIcon(get_icon("list", "#94A3B8", 12))
        self.btn_list.setFixedSize(24, 24)
        self.btn_list.setFocusPolicy(Qt.NoFocus)
        self.btn_list.setCursor(Qt.PointingHandCursor)
        self.btn_list.setToolTip(tr("header.table_view"))
        self.btn_list.setStyleSheet("background-color: transparent; border-radius: 11px; border: none; padding: 0;")
        self.btn_list.clicked.connect(lambda: self._set_view_mode("table"))
        toggle_layout.addWidget(self.btn_list)

        top_row.addWidget(toggle_frame)

        # "Advanced Filters" Button
        self.adv_btn = QPushButton(tr("header.advanced"))
        self.adv_btn.setIcon(get_icon("sliders", "#94A3B8", 12))
        self.adv_btn.setFixedHeight(30)
        self.adv_btn.setFocusPolicy(Qt.NoFocus)
        self.adv_btn.setToolTip(tr("adv.title"))
        self.adv_btn.setCursor(Qt.PointingHandCursor)
        self.adv_btn.setStyleSheet(toolbar_btn_style)
        self.adv_btn.clicked.connect(self.advanced_filters_clicked.emit)
        top_row.addWidget(self.adv_btn)

        main_layout.addLayout(top_row)

        # 2. Hero Banner Card ("Discover Beatmaps")
        self.hero_card = HeroBannerCard()
        self.hero_card.discover_clicked.connect(self.go_to_discover.emit)
        main_layout.addWidget(self.hero_card)

        # 3. Horizontal Difficulty / Filter Pills
        pills_layout = QHBoxLayout()
        pills_layout.setSpacing(6)

        pills_data = [
            ("all", "All (0)", None, False),
            ("tasukete", "Tasukete (0)", DifficultyTier.TASUKETE, False),
            ("easy", "Easy (0)", DifficultyTier.EASY, False),
            ("medium", "Medium (0)", DifficultyTier.MEDIUM, False),
            ("hard", "Hard (0)", DifficultyTier.HARD, False),
            ("logic", "Logic (0)", DifficultyTier.LOGIC, False),
            ("quantum", "Quantum (0)", None, True),
        ]

        for pill_id, label, diff_tier, is_quantum in pills_data:
            btn = QPushButton(label)
            btn.setFocusPolicy(Qt.NoFocus)
            btn.setCursor(Qt.PointingHandCursor)
            self._style_pill(btn, is_active=(pill_id == "all"))
            btn.clicked.connect(lambda _, pid=pill_id, dt=diff_tier, q=is_quantum: self._on_pill_clicked(pid, dt, q))
            self._pill_buttons[pill_id] = btn
            pills_layout.addWidget(btn)

        pills_layout.addStretch()
        main_layout.addLayout(pills_layout)

    def _style_pill(self, btn: QPushButton, is_active: bool):
        if is_active:
            btn.setStyleSheet("""
                QPushButton {
                    background-color: #F8FAFC;
                    color: #0B0E17;
                    border: 1px solid #FFFFFF;
                    border-radius: 12px;
                    padding: 3px 11px;
                    font-size: 10px;
                    font-weight: 700;
                }
            """)
        else:
            btn.setStyleSheet("""
                QPushButton {
                    background-color: #131829;
                    color: #94A3B8;
                    border: 1px solid #222B45;
                    border-radius: 12px;
                    padding: 3px 11px;
                    font-size: 10px;
                    font-weight: 500;
                }
                QPushButton:hover {
                    color: #F8FAFC;
                    background-color: #181F36;
                    border: 1px solid #364369;
                }
            """)

    def _setup_filters_menu(self):
        menu = QMenu(self)
        for key_id, status_key in [
            ("filter.all_status", "all"),
            ("filter.valid_only", "valid"),
            ("filter.quantum_only", "quantum"),
            ("filter.duplicates_only", "duplicate"),
            ("filter.corrupt_only", "corrupt"),
        ]:
            label = tr(key_id)
            act = menu.addAction(label)
            act.triggered.connect(lambda _, lk=key_id, sk=status_key: self._set_status(sk, lk))
        self.filters_btn.setMenu(menu)
        self._current_status_key = getattr(self, "_current_status_key", "filter.all_status")

    def _setup_sort_menu(self):
        menu = QMenu(self)
        sorts = [
            ("sort.recent", "date", True),
            ("sort.title_az", "title", False),
            ("sort.artist_az", "artist", False),
            ("sort.diff_hl", "difficulty", True),
            ("sort.diff_lh", "difficulty", False),
            ("sort.bpm", "bpm", True),
            ("sort.notes", "notes", True),
            ("sort.size", "size", True),
        ]
        for key_id, key, desc in sorts:
            act = menu.addAction(tr(key_id))
            act.triggered.connect(lambda _, lk=key_id, k=key, d=desc: self._set_sort(lk, k, d))
        self.sort_btn.setMenu(menu)
        self._current_sort_key = getattr(self, "_current_sort_key", "sort.recent")

    def _set_status(self, status: str, label_key: str = "filter.all_status"):
        self._criteria.status = status
        self._current_status_key = label_key
        if status == "all":
            self.filters_btn.setText(f"{tr('header.filters')} ▾")
        else:
            short = tr(label_key).split(" ")[0]
            self.filters_btn.setText(f"{short} ▾")
        self._emit_filters()

    def _set_sort(self, label_key: str, sort_by: str, desc: bool):
        self._current_sort_key = label_key
        short = tr(label_key).split(" (")[0]
        self.sort_btn.setText(f"{tr('header.sort_prefix')} {short} ▾")
        self._criteria.sort_by = sort_by
        self._criteria.sort_desc = desc
        self._emit_filters()

    def retranslate_ui(self):
        self.hero_card.title_lbl.setText(tr("header.banner_title"))
        self.hero_card.sub_lbl.setText(tr("header.banner_sub"))
        self.hero_card.cta_btn.setText(f"{tr('header.banner_cta')}   ›")
        self.search_input.setPlaceholderText(tr("header.search_placeholder"))
        self._setup_filters_menu()
        self._setup_sort_menu()
        if self._criteria.status == "all":
            self.filters_btn.setText(f"{tr('header.filters')} ▾")
        else:
            self.filters_btn.setText(f"{tr(self._current_status_key).split(' ')[0]} ▾")
        short_sort = tr(self._current_sort_key).split(" (")[0]
        self.sort_btn.setText(f"{tr('header.sort_prefix')} {short_sort} ▾")
        self.adv_btn.setText(tr("header.advanced"))
        self.adv_btn.setToolTip(tr("adv.title"))
        self.btn_grid.setToolTip(tr("header.card_view"))
        self.btn_list.setToolTip(tr("header.table_view"))
        if hasattr(self, "_last_counts"):
            self.update_pill_counts(self._last_counts)

    def set_advanced_criteria(self, criteria: FilterCriteria):
        """Updates advanced fields while preserving quick search/pill/sort."""
        self._criteria.min_bpm = criteria.min_bpm
        self._criteria.max_bpm = criteria.max_bpm
        self._criteria.min_notes = criteria.min_notes
        self._criteria.max_notes = criteria.max_notes
        self._criteria.allowed_formats = criteria.allowed_formats
        self._criteria.require_audio = criteria.require_audio
        self._criteria.require_cover = criteria.require_cover
        self._criteria.quantum_only = criteria.quantum_only
        self._criteria.hide_corrupt = criteria.hide_corrupt
        self._criteria.hide_duplicates = criteria.hide_duplicates

        is_adv = self._criteria.is_advanced_active
        self.adv_btn.setIcon(get_icon("sliders", "#8E99FF" if is_adv else "#94A3B8", 13))
        if is_adv:
            self.adv_btn.setStyleSheet("""
                QPushButton {
                    background-color: #17203B;
                    color: #8E99FF;
                    border: 1px solid #6F7DF6;
                    border-radius: 14px;
                    padding: 0 13px;
                    font-size: 10.5px;
                    font-weight: 600;
                }
            """)
        else:
            self.adv_btn.setStyleSheet("""
                QPushButton {
                    background-color: #131829;
                    color: #F8FAFC;
                    border: 1px solid #222B45;
                    border-radius: 14px;
                    padding: 0 13px;
                    font-size: 10.5px;
                    font-weight: 500;
                }
                QPushButton:hover {
                    background-color: #181F36;
                    border: 1px solid #364369;
                }
            """)
        self._emit_filters()

    def get_criteria(self) -> FilterCriteria:
        return self._criteria

    def _on_pill_clicked(self, pill_id: str, difficulty: Optional[DifficultyTier], is_quantum: bool):
        self._active_pill = pill_id
        for pid, btn in self._pill_buttons.items():
            self._style_pill(btn, is_active=(pid == pill_id))

        self._criteria.difficulty = difficulty
        if is_quantum:
            self._criteria.status = "quantum"
        elif self._criteria.status == "quantum":
            self._criteria.status = "all"
            self.filters_btn.setText("Filters ▾")

        self._emit_filters()

    def update_pill_counts(self, counts: Dict[str, Any]):
        self._last_counts = counts
        def fmt(val):
            return f"{val:,}" if isinstance(val, int) else str(val)

        labels = {
            "all": f"{tr('header.all')} ({fmt(counts.get('all', 0))})",
            "tasukete": f"Tasukete ({fmt(counts.get('tasukete', 0))})",
            "easy": f"Easy ({fmt(counts.get('easy', 0))})",
            "medium": f"Medium ({fmt(counts.get('medium', 0))})",
            "hard": f"Hard ({fmt(counts.get('hard', 0))})",
            "logic": f"Logic ({fmt(counts.get('logic', 0))})",
            "quantum": f"{tr('header.quantum')} ({fmt(counts.get('quantum', 0))})",
        }
        for pid, txt in labels.items():
            if pid in self._pill_buttons:
                self._pill_buttons[pid].setText(txt)

    def _set_view_mode(self, mode: str, emit: bool = True):
        self._view_mode = mode
        if mode == "cards":
            self.btn_grid.setStyleSheet("background-color: #273152; border-radius: 11px; border: none; padding: 0;")
            self.btn_grid.setIcon(get_icon("grid", "#FFFFFF", 12))
            self.btn_list.setStyleSheet("background-color: transparent; border-radius: 11px; border: none; padding: 0;")
            self.btn_list.setIcon(get_icon("list", "#94A3B8", 12))
        else:
            self.btn_list.setStyleSheet("background-color: #273152; border-radius: 11px; border: none; padding: 0;")
            self.btn_list.setIcon(get_icon("list", "#FFFFFF", 12))
            self.btn_grid.setStyleSheet("background-color: transparent; border-radius: 11px; border: none; padding: 0;")
            self.btn_grid.setIcon(get_icon("grid", "#94A3B8", 12))
        if emit:
            self.view_mode_changed.emit(mode)

    def _on_search_changed(self, text: str):
        self.clear_search_btn.setVisible(bool(text))
        self.keycap_lbl.setVisible(not bool(text))
        self._criteria.query = text.strip()
        self._search_timer.start()

    def _emit_filters(self):
        self.filters_changed.emit(self._criteria)

    def focus_search(self):
        self.search_input.setFocus()
        self.search_input.selectAll()
