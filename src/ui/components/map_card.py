"""
RhythiaFinder - Beatmap Card Component
Deep Midnight Indigo beatmap card matching the exact reference silhouette, with safe elision,
zero right-side button clipping, dynamic Collections submenu, and full context menu support.
"""

from __future__ import annotations

import os
from typing import Optional
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap, QPainter, QColor, QFont, QPen, QPainterPath
from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QWidget, QSizePolicy, QPushButton, QMenu
)

from src.core.models import MapMetadata, DifficultyTier
from src.core.collections import CollectionsManager
from src.ui.icons import get_icon
from src.utils.i18n import tr


def _round_thumb(pix: QPixmap, size: int = 58, radius: float = 6.0) -> QPixmap:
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


class MapCard(QFrame):
    clicked = Signal(object)                     # MapMetadata
    double_clicked = Signal(object)              # MapMetadata
    play_requested = Signal(object)              # MapMetadata
    context_action = Signal(str, object)         # action_name, MapMetadata
    add_to_collection = Signal(str, object)      # collection_name, MapMetadata
    remove_from_collection = Signal(str, object) # optional collection context

    def __init__(
        self,
        metadata: MapMetadata,
        collections_mgr: Optional[CollectionsManager] = None,
        collection_context: Optional[str] = None,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.meta = metadata
        self.collections_mgr = collections_mgr
        self.collection_context = collection_context
        self._is_selected = False
        self._is_playing_track = False

        self.setObjectName("MapCard")
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFixedHeight(76)
        self.setMinimumWidth(0)
        self.setCursor(Qt.PointingHandCursor)

        self._init_ui()
        self._update_style()

    def _init_ui(self):
        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(10, 8, 12, 8)
        main_layout.setSpacing(12)

        # 1. Cover Artwork Thumbnail (58x58 rounded)
        self.cover_label = QLabel()
        self.cover_label.setFixedSize(58, 58)
        self.cover_label.setStyleSheet("border-radius: 6px; background-color: #0D1019;")
        self._load_cover()
        main_layout.addWidget(self.cover_label)

        # 2. Main Metadata Column (elastic + ignored horizontal min width prevents clipping right actions!)
        info_widget = QWidget()
        info_widget.setMinimumWidth(0)
        info_widget.setStyleSheet("background: transparent;")
        info_layout = QVBoxLayout(info_widget)
        info_layout.setContentsMargins(0, 1, 0, 1)
        info_layout.setSpacing(2)

        self.title_label = QLabel(self.meta.title)
        self.title_label.setFont(QFont("Segoe UI", 10.5, QFont.Bold))
        self.title_label.setStyleSheet("color: #F8FAFC;")
        self.title_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.title_label.setToolTip(self.meta.title)
        info_layout.addWidget(self.title_label)

        sub_txt = f"{self.meta.artist}  ·  {tr('card.mapped_by', mapper=self.meta.mapper)}"
        self.sub_label = QLabel(sub_txt)
        self.sub_label.setFont(QFont("Segoe UI", 9.5))
        self.sub_label.setStyleSheet("color: #A1AEC4;")
        self.sub_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.sub_label.setToolTip(sub_txt)
        info_layout.addWidget(self.sub_label)

        badges_layout = QHBoxLayout()
        badges_layout.setContentsMargins(0, 1, 0, 0)
        badges_layout.setSpacing(8)

        diff_badge = self._create_diff_badge()
        badges_layout.addWidget(diff_badge)

        if self.meta.is_corrupt:
            corr_lbl = QLabel(tr("card.corrupted"))
            corr_lbl.setStyleSheet(
                "background-color: rgba(225, 125, 135, 0.16); color: #E17D87; "
                "border: 1px solid rgba(225, 125, 135, 0.4); border-radius: 4px; "
                "padding: 1px 6px; font-size: 9.5px; font-weight: 600;"
            )
            badges_layout.addWidget(corr_lbl)
        else:
            bpm_str = f"{round(self.meta.bpm)} BPM" if self.meta.bpm > 0 else "— BPM"
            bpm_lbl = QLabel(bpm_str)
            bpm_lbl.setStyleSheet("color: #73839E; font-size: 10px;")
            badges_layout.addWidget(bpm_lbl)

            notes_lbl = QLabel(tr("card.notes", n=f"{self.meta.note_count:,}"))
            notes_lbl.setStyleSheet("color: #73839E; font-size: 10px;")
            badges_layout.addWidget(notes_lbl)

            dur_lbl = QLabel(self.meta.formatted_duration)
            dur_lbl.setStyleSheet("color: #73839E; font-size: 10px;")
            badges_layout.addWidget(dur_lbl)

            if self.meta.is_quantum:
                q_badge = QLabel("Quantum")
                q_badge.setStyleSheet("""
                    background-color: #12292E;
                    color: #70B9C8;
                    border: 1px solid #224F57;
                    border-radius: 4px;
                    padding: 1px 6px;
                    font-size: 9.5px;
                    font-weight: 600;
                """)
                badges_layout.addWidget(q_badge)

            if self.meta.is_duplicate:
                dup_badge = QLabel(tr("card.dup"))
                dup_badge.setStyleSheet("""
                    background-color: rgba(227, 166, 107, 0.15);
                    color: #E3A66B;
                    border: 1px solid rgba(227, 166, 107, 0.4);
                    border-radius: 4px;
                    padding: 1px 5px;
                    font-size: 9px;
                    font-weight: 600;
                """)
                badges_layout.addWidget(dup_badge)

        badges_layout.addStretch()
        info_layout.addLayout(badges_layout)
        main_layout.addWidget(info_widget, stretch=1)

        # 3. Technical Column (Format & File Size)
        tech_widget = QWidget()
        tech_widget.setFixedWidth(68)
        tech_widget.setStyleSheet("background: transparent;")
        tech_layout = QVBoxLayout(tech_widget)
        tech_layout.setContentsMargins(0, 0, 0, 0)
        tech_layout.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        tech_layout.setSpacing(2)

        fmt_text = "RHM" if self.meta.file_name.lower().endswith(".rhm") else self.meta.format.label
        fmt_lbl = QLabel(fmt_text)
        fmt_lbl.setStyleSheet("color: #A1AEC4; font-size: 10px; font-weight: 500;")
        tech_layout.addWidget(fmt_lbl, alignment=Qt.AlignRight)

        size_lbl = QLabel(self.meta.formatted_size)
        size_lbl.setStyleSheet("color: #73839E; font-size: 10px;")
        tech_layout.addWidget(size_lbl, alignment=Qt.AlignRight)

        main_layout.addWidget(tech_widget)

        # 4. Action Buttons (Circular Play + ⋮ Context Menu)
        actions_layout = QHBoxLayout()
        actions_layout.setSpacing(4)

        self.play_btn = QPushButton()
        self.play_btn.setIcon(get_icon("play", "#F8FAFC", 12))
        self.play_btn.setFixedSize(34, 34)
        self.play_btn.setFocusPolicy(Qt.NoFocus)
        self.play_btn.setCursor(Qt.PointingHandCursor)
        self.play_btn.setToolTip(tr("right.play_preview") if self.meta.has_audio else tr("card.no_audio"))
        self.play_btn.setStyleSheet("""
            QPushButton {
                background-color: #151B2E;
                border: 1px solid #242E4C;
                border-radius: 17px;
                padding: 0;
            }
            QPushButton:hover {
                background-color: #1E2642;
                border: 1px solid #7480F5;
            }
        """)
        self.play_btn.clicked.connect(lambda: self.play_requested.emit(self.meta))
        actions_layout.addWidget(self.play_btn)

        self.more_btn = QPushButton()
        self.more_btn.setIcon(get_icon("more-vertical", "#94A3B8", 14))
        self.more_btn.setFixedSize(26, 34)
        self.more_btn.setFocusPolicy(Qt.NoFocus)
        self.more_btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 6px;
                padding: 0;
            }
            QPushButton:hover {
                background-color: #1E253D;
            }
        """)
        self.more_btn.setCursor(Qt.PointingHandCursor)
        self.more_btn.clicked.connect(self._show_context_menu_at_button)
        actions_layout.addWidget(self.more_btn)

        main_layout.addLayout(actions_layout)

    def _create_diff_badge(self) -> QLabel:
        name = "Na" if self.meta.difficulty == DifficultyTier.UNRATED else self.meta.difficulty_name
        lbl = QLabel(name)
        tier = self.meta.difficulty

        if tier == DifficultyTier.TASUKETE:
            style = "background-color: #202648; color: #8E99FF; border: 1px solid #485699;"
        elif tier == DifficultyTier.LOGIC:
            style = "background-color: #2E1A35; color: #C084FC; border: 1px solid #6B21A8;"
        elif tier == DifficultyTier.HARD:
            style = "background-color: #2E1A22; color: #E17D87; border: 1px solid #662A35;"
        elif tier == DifficultyTier.MEDIUM:
            style = "background-color: #2D2218; color: #E3A66B; border: 1px solid #664224;"
        elif tier == DifficultyTier.EASY:
            style = "background-color: #162925; color: #34D399; border: 1px solid #235947;"
        else:
            style = "background-color: #1A1F30; color: #94A3B8; border: 1px solid #2D3752;"

        lbl.setStyleSheet(f"{style} border-radius: 4px; padding: 1px 7px; font-weight: 600; font-size: 10px;")
        return lbl

    def _build_menu(self) -> QMenu:
        menu = QMenu(self)

        a_play = menu.addAction(get_icon("play", "#F8FAFC", 13), tr("right.play_preview"))
        a_play.triggered.connect(lambda: self.play_requested.emit(self.meta))

        if self.collection_context:
            a_rem = menu.addAction(get_icon("x", "#E3A66B", 13), tr("card.remove_from_coll", name=self.collection_context))
            a_rem.triggered.connect(lambda: self.remove_from_collection.emit(self.collection_context, self.meta))
        elif self.collections_mgr is not None:
            coll_menu = menu.addMenu(get_icon("heart", "#E17D87", 13), tr("card.add_to_coll"))
            for col in self.collections_mgr.get_collections():
                already_in = self.meta.id in col.map_ids
                icon_name = "check" if already_in else "plus"
                act = coll_menu.addAction(get_icon(icon_name, col.color, 13), col.name)
                act.triggered.connect(lambda _, cname=col.name: self.add_to_collection.emit(cname, self.meta))
        else:
            a_fav = menu.addAction(get_icon("heart", "#E17D87", 13), tr("card.toggle_fav"))
            a_fav.triggered.connect(lambda: self.add_to_collection.emit("Favorites", self.meta))

        menu.addSeparator()

        a_folder = menu.addAction(get_icon("folder", "#94A3B8", 13), tr("card.reveal"))
        a_folder.triggered.connect(lambda: self.context_action.emit("reveal", self.meta))

        a_copy = menu.addAction(get_icon("copy", "#94A3B8", 13), tr("right.copy_path"))
        a_copy.triggered.connect(lambda: self.context_action.emit("copy_path", self.meta))

        a_details = menu.addAction(get_icon("info", "#94A3B8", 13), tr("right.show_details"))
        a_details.triggered.connect(lambda: self.context_action.emit("show_details", self.meta))

        menu.addSeparator()

        a_del = menu.addAction(get_icon("trash", "#E17D87", 13), tr("card.recycle"))
        a_del.triggered.connect(lambda: self.context_action.emit("delete", self.meta))

        return menu

    def _show_context_menu_at_button(self):
        menu = self._build_menu()
        pos = self.more_btn.mapToGlobal(self.more_btn.rect().bottomRight())
        menu.exec(pos)

    def contextMenuEvent(self, event):
        menu = self._build_menu()
        menu.exec(event.globalPos())

    def _load_cover(self):
        if self.meta.cover_path and os.path.exists(self.meta.cover_path):
            pix = QPixmap(self.meta.cover_path)
            if not pix.isNull():
                self.cover_label.setPixmap(_round_thumb(pix, 58, 6.0))
                return

        pix = QPixmap(58, 58)
        pix.fill(QColor("#0F1322"))
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(QColor("#232C4A"), 1.2))
        painter.drawEllipse(6, 6, 46, 46)
        painter.drawEllipse(15, 15, 28, 28)
        painter.setBrush(QColor("#1B2238"))
        painter.drawEllipse(24, 24, 10, 10)
        painter.end()
        self.cover_label.setPixmap(_round_thumb(pix, 58, 6.0))

    def set_selected(self, selected: bool):
        self._is_selected = selected
        self._update_style()

    def set_playing(self, playing: bool):
        self._is_playing_track = playing
        self.play_btn.setIcon(get_icon("pause" if playing else "play", "#FFFFFF" if playing else "#F8FAFC", 12))
        if playing:
            self.play_btn.setStyleSheet("""
                QPushButton {
                    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #6F7DF6, stop:1 #98A2FF);
                    border: none;
                    border-radius: 17px;
                    padding: 0;
                }
                QPushButton:hover {
                    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #7F8DF9, stop:1 #AAB3FF);
                }
            """)
            self.play_btn.setToolTip(tr("right.pause_preview"))
        else:
            self.play_btn.setStyleSheet("""
                QPushButton {
                    background-color: #151B2E;
                    border: 1px solid #242E4C;
                    border-radius: 17px;
                    padding: 0;
                }
                QPushButton:hover {
                    background-color: #1E2642;
                    border: 1px solid #7480F5;
                }
            """)
            self.play_btn.setToolTip(tr("right.play_preview") if self.meta.has_audio else tr("card.no_audio"))

    def _update_style(self):
        if self._is_selected:
            self.setStyleSheet("""
                #MapCard {
                    background-color: #172242;
                    border: 1.5px solid #6F7DF6;
                    border-radius: 12px;
                }
                #MapCard QLabel {
                    border: none;
                    background: transparent;
                }
            """)
        else:
            self.setStyleSheet("""
                #MapCard {
                    background-color: #111624;
                    border: 1px solid #1B2238;
                    border-radius: 12px;
                }
                #MapCard:hover {
                    background-color: #171F34;
                    border: 1px solid #364470;
                }
                #MapCard QLabel {
                    border: none;
                    background: transparent;
                }
            """)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.meta)
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.double_clicked.emit(self.meta)
        super().mouseDoubleClickEvent(event)
