"""
RhythiaFinder - Collections View Component
Deep Midnight Indigo playlist & favorites manager with inline create/rename/delete controls,
Play All & Export List actions, rounded pill buttons, and full multi-language support.
"""

from __future__ import annotations

from typing import List, Optional
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QListWidget, QListWidgetItem, QFrame, QScrollArea, QLineEdit, QApplication
)

from src.core.models import MapMetadata
from src.core.collections import CollectionsManager, BeatmapCollection
from src.ui.icons import get_icon
from src.ui.components.map_card import MapCard
from src.utils.i18n import tr


class CollectionsView(QWidget):
    map_selected = Signal(object)              # MapMetadata
    play_requested = Signal(object)            # MapMetadata
    context_action = Signal(str, object)       # action_name, MapMetadata
    status_notice = Signal(str, bool)          # message, is_error

    def __init__(self, collections_mgr: CollectionsManager, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.mgr = collections_mgr
        self.all_maps: List[MapMetadata] = []
        self._current_collection: Optional[BeatmapCollection] = None
        self._rendered_cards: List[MapCard] = []
        self._playing_path: Optional[str] = None
        self._is_playing: bool = False

        self.setStyleSheet("CollectionsView { background-color: #0B0E17; }")
        self._init_ui()
        self.refresh_collections()

    def _init_ui(self):
        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(16, 14, 16, 14)
        main_layout.setSpacing(14)

        # 1. Left List of Collections
        left_box = QFrame()
        left_box.setObjectName("CollLeftPane")
        left_box.setFixedWidth(250)
        left_box.setStyleSheet("""
            #CollLeftPane {
                background-color: #131829;
                border: 1px solid #222B45;
                border-radius: 12px;
            }
            #CollLeftPane QLabel {
                border: none;
                background: transparent;
            }
        """)
        left_layout = QVBoxLayout(left_box)
        left_layout.setContentsMargins(12, 14, 12, 12)
        left_layout.setSpacing(10)

        head_row = QHBoxLayout()
        self.title_lbl = QLabel(tr("coll.title"))
        self.title_lbl.setFont(QFont("Segoe UI", 12, QFont.Bold))
        self.title_lbl.setStyleSheet("color: #F8FAFC;")
        head_row.addWidget(self.title_lbl)
        head_row.addStretch()

        self.add_btn = QPushButton(tr("coll.new"))
        self.add_btn.setIcon(get_icon("plus", "#8E99FF", 12))
        self.add_btn.setFixedHeight(26)
        self.add_btn.setFocusPolicy(Qt.NoFocus)
        self.add_btn.setCursor(Qt.PointingHandCursor)
        self.add_btn.setStyleSheet("""
            QPushButton {
                background-color: #17203B;
                color: #8E99FF;
                border: 1px solid #303D6E;
                border-radius: 12px;
                font-size: 10.5px;
                font-weight: bold;
                padding: 0 11px;
            }
            QPushButton:hover {
                background-color: #1F2A4D;
                border: 1px solid #6F7DF6;
            }
        """)
        self.add_btn.clicked.connect(self._toggle_new_bar)
        head_row.addWidget(self.add_btn)
        left_layout.addLayout(head_row)

        # Inline New Collection row (zero popup!)
        self.new_bar = QFrame()
        self.new_bar.setStyleSheet("background-color: #0E121E; border: 1px solid #252E4D; border-radius: 10px;")
        nb_l = QVBoxLayout(self.new_bar)
        nb_l.setContentsMargins(8, 8, 8, 8)
        nb_l.setSpacing(6)
        self.new_input = QLineEdit()
        self.new_input.setFixedHeight(28)
        self.new_input.setPlaceholderText(tr("coll.new_placeholder"))
        self.new_input.setStyleSheet(
            "background-color: #0C0F18; border: 1px solid #222B45; border-radius: 13px; color: #F8FAFC; padding: 0 10px; font-size: 10.5px;"
        )
        self.new_input.returnPressed.connect(self._create_new_collection)
        nb_l.addWidget(self.new_input)

        nb_btns = QHBoxLayout()
        nb_btns.setSpacing(6)
        self.new_ok_btn = QPushButton(tr("coll.create"))
        self.new_ok_btn.setFixedHeight(24)
        self.new_ok_btn.setFocusPolicy(Qt.NoFocus)
        self.new_ok_btn.setStyleSheet(
            "background-color: #7480F5; color: #FFFFFF; border: none; border-radius: 11px; font-size: 10px; font-weight: 600; padding: 0 10px;"
        )
        self.new_ok_btn.clicked.connect(self._create_new_collection)
        nb_btns.addWidget(self.new_ok_btn)

        self.new_cancel_btn = QPushButton(tr("settings.cancel_btn"))
        self.new_cancel_btn.setFixedHeight(24)
        self.new_cancel_btn.setFocusPolicy(Qt.NoFocus)
        self.new_cancel_btn.setStyleSheet(
            "background-color: #161B2E; color: #94A3B8; border: 1px solid #252E4D; border-radius: 11px; font-size: 10px; padding: 0 10px;"
        )
        self.new_cancel_btn.clicked.connect(lambda: self.new_bar.hide())
        nb_btns.addWidget(self.new_cancel_btn)
        nb_l.addLayout(nb_btns)
        self.new_bar.hide()
        left_layout.addWidget(self.new_bar)

        self.coll_list = QListWidget()
        self.coll_list.setStyleSheet("""
            QListWidget {
                background: transparent;
                border: none;
                outline: none;
            }
            QListWidget::item {
                padding: 9px 10px;
                border-radius: 10px;
                color: #94A3B8;
                font-size: 11px;
                margin-bottom: 2px;
            }
            QListWidget::item:hover {
                background-color: #181F36;
                color: #F8FAFC;
            }
            QListWidget::item:selected {
                background-color: #1B2442;
                color: #8E99FF;
                font-weight: 600;
            }
        """)
        self.coll_list.currentRowChanged.connect(self._on_collection_selected)
        left_layout.addWidget(self.coll_list)

        main_layout.addWidget(left_box)

        # 2. Right Pane: Collection Content
        right_box = QFrame()
        right_box.setObjectName("CollRightPane")
        right_box.setStyleSheet("""
            #CollRightPane {
                background-color: #0E121E;
                border: 1px solid #1E253D;
                border-radius: 12px;
            }
            #CollRightPane QLabel {
                border: none;
                background: transparent;
            }
        """)
        right_layout = QVBoxLayout(right_box)
        right_layout.setContentsMargins(18, 16, 18, 16)
        right_layout.setSpacing(10)

        # Details Header with Play All / Export / Rename / Delete pills
        rh_row = QHBoxLayout()
        rh_text = QVBoxLayout()
        rh_text.setSpacing(2)
        self.coll_title = QLabel("Collection Details")
        self.coll_title.setFont(QFont("Segoe UI", 14, QFont.Bold))
        self.coll_title.setStyleSheet("color: #F8FAFC;")
        rh_text.addWidget(self.coll_title)

        self.coll_desc = QLabel("Manage saved beatmaps")
        self.coll_desc.setFont(QFont("Segoe UI", 9.5))
        self.coll_desc.setStyleSheet("color: #94A3B8;")
        rh_text.addWidget(self.coll_desc)
        rh_row.addLayout(rh_text, stretch=1)

        pill_btn = """
            QPushButton {
                background-color: #161B2E;
                border: 1px solid #252E4D;
                border-radius: 13px;
                color: #F8FAFC;
                padding: 0 12px;
                font-size: 10.5px;
                font-weight: 500;
            }
            QPushButton:hover {
                background-color: #1F2744;
                border: 1px solid #6F7DF6;
            }
        """

        self.play_all_btn = QPushButton(tr("coll.play_all"))
        self.play_all_btn.setIcon(get_icon("play", "#FFFFFF", 12))
        self.play_all_btn.setFixedHeight(28)
        self.play_all_btn.setFocusPolicy(Qt.NoFocus)
        self.play_all_btn.setCursor(Qt.PointingHandCursor)
        self.play_all_btn.setStyleSheet(
            "background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #6F7DF6, stop:1 #98A2FF);"
            "color: #FFFFFF; border: none; border-radius: 13px; padding: 0 12px; font-size: 10.5px; font-weight: 600;"
        )
        self.play_all_btn.clicked.connect(self._play_first_in_collection)
        rh_row.addWidget(self.play_all_btn)

        self.export_btn = QPushButton(tr("coll.export"))
        self.export_btn.setIcon(get_icon("copy", "#94A3B8", 12))
        self.export_btn.setFixedHeight(28)
        self.export_btn.setFocusPolicy(Qt.NoFocus)
        self.export_btn.setStyleSheet(pill_btn)
        self.export_btn.setCursor(Qt.PointingHandCursor)
        self.export_btn.clicked.connect(self._export_collection_list)
        rh_row.addWidget(self.export_btn)

        self.rename_btn = QPushButton(tr("coll.rename"))
        self.rename_btn.setIcon(get_icon("edit", "#94A3B8", 12))
        self.rename_btn.setFixedHeight(28)
        self.rename_btn.setFocusPolicy(Qt.NoFocus)
        self.rename_btn.setStyleSheet(pill_btn)
        self.rename_btn.setCursor(Qt.PointingHandCursor)
        self.rename_btn.clicked.connect(self._toggle_rename_bar)
        rh_row.addWidget(self.rename_btn)

        self.delete_btn = QPushButton(tr("coll.delete"))
        self.delete_btn.setIcon(get_icon("trash", "#E17D87", 12))
        self.delete_btn.setFixedHeight(28)
        self.delete_btn.setFocusPolicy(Qt.NoFocus)
        self.delete_btn.setProperty("danger", "true")
        self.delete_btn.setStyleSheet(
            "background-color: rgba(225, 125, 135, 0.12); color: #E17D87; border: 1px solid rgba(225, 125, 135, 0.35); border-radius: 13px; padding: 0 12px; font-size: 10.5px; font-weight: 600;"
        )
        self.delete_btn.setCursor(Qt.PointingHandCursor)
        self.delete_btn.clicked.connect(self._show_delete_confirm)
        rh_row.addWidget(self.delete_btn)

        right_layout.addLayout(rh_row)

        # Inline Rename Bar
        self.rename_bar = QFrame()
        self.rename_bar.setStyleSheet("background-color: #131829; border: 1px solid #2A3557; border-radius: 10px;")
        rn_l = QHBoxLayout(self.rename_bar)
        rn_l.setContentsMargins(10, 6, 10, 6)
        rn_l.setSpacing(8)
        self.rename_input = QLineEdit()
        self.rename_input.setFixedHeight(28)
        self.rename_input.setStyleSheet(
            "background-color: #0C0F18; border: 1px solid #222B45; border-radius: 13px; color: #F8FAFC; padding: 0 10px; font-size: 10.5px;"
        )
        self.rename_input.returnPressed.connect(self._commit_rename)
        rn_l.addWidget(self.rename_input, stretch=1)

        self.rn_ok_btn = QPushButton(tr("settings.confirm_btn"))
        self.rn_ok_btn.setFixedHeight(26)
        self.rn_ok_btn.setFocusPolicy(Qt.NoFocus)
        self.rn_ok_btn.setStyleSheet(
            "background-color: #7480F5; color: #FFFFFF; border: none; border-radius: 12px; padding: 0 12px; font-size: 10px; font-weight: 600;"
        )
        self.rn_ok_btn.clicked.connect(self._commit_rename)
        rn_l.addWidget(self.rn_ok_btn)

        self.rn_cancel_btn = QPushButton(tr("settings.cancel_btn"))
        self.rn_cancel_btn.setFixedHeight(26)
        self.rn_cancel_btn.setFocusPolicy(Qt.NoFocus)
        self.rn_cancel_btn.setStyleSheet("border-radius: 12px; padding: 0 12px; font-size: 10px;")
        self.rn_cancel_btn.clicked.connect(lambda: self.rename_bar.hide())
        rn_l.addWidget(self.rn_cancel_btn)
        self.rename_bar.hide()
        right_layout.addWidget(self.rename_bar)

        # Inline Delete Confirmation Bar
        self.del_confirm_bar = QFrame()
        self.del_confirm_bar.setStyleSheet(
            "background-color: rgba(225, 125, 135, 0.12); border: 1px solid rgba(225, 125, 135, 0.4); border-radius: 10px;"
        )
        dl_l = QHBoxLayout(self.del_confirm_bar)
        dl_l.setContentsMargins(12, 6, 12, 6)
        dl_l.setSpacing(8)
        self.del_confirm_lbl = QLabel()
        self.del_confirm_lbl.setStyleSheet("color: #FCA5A5; font-size: 10.5px; font-weight: 600; border: none; background: transparent;")
        dl_l.addWidget(self.del_confirm_lbl, stretch=1)

        self.del_yes_btn = QPushButton(tr("settings.confirm_btn"))
        self.del_yes_btn.setFixedHeight(26)
        self.del_yes_btn.setFocusPolicy(Qt.NoFocus)
        self.del_yes_btn.setProperty("danger", "true")
        self.del_yes_btn.setStyleSheet(
            "background-color: #E17D87; color: #0B0E17; border: none; border-radius: 12px; padding: 0 12px; font-size: 10px; font-weight: 700;"
        )
        self.del_yes_btn.clicked.connect(self._commit_delete)
        dl_l.addWidget(self.del_yes_btn)

        self.del_no_btn = QPushButton(tr("settings.cancel_btn"))
        self.del_no_btn.setFixedHeight(26)
        self.del_no_btn.setFocusPolicy(Qt.NoFocus)
        self.del_no_btn.setStyleSheet("border-radius: 12px; padding: 0 12px; font-size: 10px;")
        self.del_no_btn.clicked.connect(lambda: self.del_confirm_bar.hide())
        dl_l.addWidget(self.del_no_btn)
        self.del_confirm_bar.hide()
        right_layout.addWidget(self.del_confirm_bar)

        # Scrollable area for maps
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet("background: transparent; border: none;")

        self.maps_container = QWidget()
        self.maps_container.setStyleSheet("background: transparent;")
        self.maps_layout = QVBoxLayout(self.maps_container)
        self.maps_layout.setContentsMargins(0, 0, 2, 0)
        self.maps_layout.setSpacing(7)
        self.scroll.setWidget(self.maps_container)
        right_layout.addWidget(self.scroll, stretch=1)

        main_layout.addWidget(right_box, stretch=1)

    def retranslate_ui(self):
        self.title_lbl.setText(tr("coll.title"))
        self.add_btn.setText(tr("coll.new"))
        self.new_input.setPlaceholderText(tr("coll.new_placeholder"))
        self.new_ok_btn.setText(tr("coll.create"))
        self.new_cancel_btn.setText(tr("settings.cancel_btn"))
        self.play_all_btn.setText(tr("coll.play_all"))
        self.export_btn.setText(tr("coll.export"))
        self.rename_btn.setText(tr("coll.rename"))
        self.delete_btn.setText(tr("coll.delete"))
        self.rn_ok_btn.setText(tr("settings.confirm_btn"))
        self.rn_cancel_btn.setText(tr("settings.cancel_btn"))
        self.del_yes_btn.setText(tr("settings.confirm_btn"))
        self.del_no_btn.setText(tr("settings.cancel_btn"))
        self._display_collection_maps()

    def set_all_maps(self, maps: List[MapMetadata]):
        self.all_maps = maps
        self.refresh_collections()

    def refresh_collections(self):
        current_idx = self.coll_list.currentRow()
        self.coll_list.blockSignals(True)
        self.coll_list.clear()
        collections = self.mgr.get_collections()

        map_id_set = {m.id for m in self.all_maps}
        for c in collections:
            present_count = len([mid for mid in c.map_ids if mid in map_id_set]) if self.all_maps else len(c.map_ids)
            item = QListWidgetItem(get_icon("heart-filled", c.color, 13), f"{c.name} ({present_count})")
            self.coll_list.addItem(item)

        if collections:
            new_idx = max(0, min(current_idx, len(collections) - 1))
            self.coll_list.setCurrentRow(new_idx)
            self.coll_list.blockSignals(False)
            self._on_collection_selected(new_idx)
        else:
            self.coll_list.blockSignals(False)

    def _on_collection_selected(self, row: int):
        collections = self.mgr.get_collections()
        self.rename_bar.hide()
        self.del_confirm_bar.hide()
        if 0 <= row < len(collections):
            self._current_collection = collections[row]
            self.coll_title.setText(self._current_collection.name)
            self.coll_desc.setText(self._current_collection.description or "Custom beatmap collection")
            is_fav = (self._current_collection.name == "Favorites")
            self.rename_btn.setVisible(not is_fav)
            self.delete_btn.setVisible(not is_fav)
            self._display_collection_maps()

    def _display_collection_maps(self):
        while self.maps_layout.count():
            item = self.maps_layout.takeAt(0)
            w = item.widget()
            if w:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        self._rendered_cards.clear()

        if not self._current_collection:
            return

        map_dict = {m.id: m for m in self.all_maps}
        matched_maps = [map_dict[mid] for mid in self._current_collection.map_ids if mid in map_dict]

        if not matched_maps:
            empty_lbl = QLabel(tr("coll.empty"))
            empty_lbl.setFont(QFont("Segoe UI", 10.5))
            empty_lbl.setWordWrap(True)
            empty_lbl.setStyleSheet("color: #64748B; padding: 48px;")
            empty_lbl.setAlignment(Qt.AlignCenter)
            self.maps_layout.addWidget(empty_lbl)
        else:
            for meta in matched_maps:
                card = MapCard(meta, collections_mgr=self.mgr, collection_context=self._current_collection.name)
                if self._is_playing and self._playing_path == meta.file_path:
                    card.set_playing(True)
                card.clicked.connect(self.map_selected.emit)
                card.play_requested.connect(self.play_requested.emit)
                card.double_clicked.connect(self.play_requested.emit)
                card.context_action.connect(self.context_action.emit)
                card.remove_from_collection.connect(self._remove_map)
                self.maps_layout.addWidget(card)
                self._rendered_cards.append(card)

        self.maps_layout.addStretch()

    def set_playing_state(self, playing_path: Optional[str], is_playing: bool):
        self._playing_path = playing_path
        self._is_playing = is_playing
        for card in self._rendered_cards:
            card.set_playing(bool(is_playing and playing_path == card.meta.file_path))

    def _play_first_in_collection(self):
        if self._rendered_cards:
            self.play_requested.emit(self._rendered_cards[0].meta)
        else:
            self.status_notice.emit(tr("empty.no_matches"), True)

    def _export_collection_list(self):
        if not self._current_collection:
            return
        map_dict = {m.id: m for m in self.all_maps}
        matched = [map_dict[mid] for mid in self._current_collection.map_ids if mid in map_dict]
        lines = [f"# {self._current_collection.name} ({len(matched)} maps)"]
        for m in matched:
            lines.append(f"{m.artist} - {m.title} [{m.difficulty_name}] ({round(m.bpm)} BPM) - {m.mapper}")
        QApplication.clipboard().setText("\n".join(lines))
        self.status_notice.emit(f"Copied {len(matched)} map(s) to clipboard", False)

    def _remove_map(self, collection_name: str, meta: MapMetadata):
        if self.mgr.remove_from_collection(collection_name, meta.id):
            self.refresh_collections()

    def _toggle_new_bar(self):
        vis = self.new_bar.isHidden()
        self.new_bar.setVisible(vis)
        if vis:
            self.new_input.clear()
            self.new_input.setFocus()

    def _create_new_collection(self):
        clean = self.new_input.text().strip()
        if not clean:
            return
        if self.mgr.create_collection(clean):
            self.new_bar.hide()
            self.refresh_collections()
            self.coll_list.setCurrentRow(self.coll_list.count() - 1)
        else:
            self.status_notice.emit(f"'{clean}' already exists", True)

    def _toggle_rename_bar(self):
        if not self._current_collection or self._current_collection.name == "Favorites":
            return
        vis = self.rename_bar.isHidden()
        self.del_confirm_bar.hide()
        self.rename_bar.setVisible(vis)
        if vis:
            self.rename_input.setText(self._current_collection.name)
            self.rename_input.setFocus()
            self.rename_input.selectAll()

    def _commit_rename(self):
        if not self._current_collection or self._current_collection.name == "Favorites":
            return
        old_name = self._current_collection.name
        clean = self.rename_input.text().strip()
        if not clean or clean == old_name:
            self.rename_bar.hide()
            return
        if self.mgr.get_collection(clean):
            self.status_notice.emit(f"'{clean}' already exists", True)
            return
        col = self._current_collection
        self.mgr._collections.pop(old_name, None)
        col.name = clean
        self.mgr._collections[clean] = col
        self.mgr.save()
        self.rename_bar.hide()
        self.refresh_collections()

    def _show_delete_confirm(self):
        if not self._current_collection or self._current_collection.name == "Favorites":
            return
        self.rename_bar.hide()
        self.del_confirm_lbl.setText(tr("coll.confirm_del", name=self._current_collection.name))
        self.del_confirm_bar.show()

    def _commit_delete(self):
        if not self._current_collection or self._current_collection.name == "Favorites":
            return
        name = self._current_collection.name
        self.mgr.delete_collection(name)
        self._current_collection = None
        self.del_confirm_bar.hide()
        self.refresh_collections()
