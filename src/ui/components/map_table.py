"""
RhythiaFinder - Map Table Component
High-density tabular view matching Deep Midnight Indigo with full right-click context menu.
"""

from __future__ import annotations

from typing import List, Optional
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QTableWidget, QTableWidgetItem, QHeaderView, QWidget, QAbstractItemView, QMenu
)

from src.core.models import MapMetadata
from src.core.collections import CollectionsManager
from src.ui.icons import get_icon
from src.utils.i18n import tr


class MapTable(QTableWidget):
    """High-density tabular view for indexed beatmaps."""
    item_selected = Signal(object)               # MapMetadata
    item_double_clicked = Signal(object)         # MapMetadata
    context_action = Signal(str, object)         # action_name, MapMetadata
    add_to_collection = Signal(str, object)      # collection_name, MapMetadata

    COLUMNS = [
        ("table.title", 240),
        ("table.artist", 140),
        ("table.mapper", 120),
        ("table.difficulty", 92),
        ("table.bpm", 65),
        ("table.notes", 75),
        ("table.duration", 72),
        ("table.format", 82),
        ("table.size", 75),
        ("table.status", 82),
    ]

    def __init__(self, collections_mgr: Optional[CollectionsManager] = None, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.collections_mgr = collections_mgr
        self._maps: List[MapMetadata] = []
        self._init_table()

    def _init_table(self):
        self.setColumnCount(len(self.COLUMNS))
        self.setHorizontalHeaderLabels([tr(c[0]) for c in self.COLUMNS])

        header = self.horizontalHeader()
        header.setHighlightSections(False)
        header.setStretchLastSection(True)

        for col_idx, (_, width) in enumerate(self.COLUMNS):
            if col_idx == 0:
                header.setSectionResizeMode(col_idx, QHeaderView.Stretch)
            else:
                self.setColumnWidth(col_idx, width)

        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(34)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setShowGrid(False)
        self.setAlternatingRowColors(False)

        self.itemSelectionChanged.connect(self._on_selection_changed)
        self.itemDoubleClicked.connect(self._on_double_clicked)

    def load_maps(self, maps: List[MapMetadata]):
        self._maps = maps
        self.setRowCount(len(maps))

        for row, m in enumerate(maps):
            t_item = QTableWidgetItem(m.title)
            t_item.setData(Qt.UserRole, m)
            t_item.setFont(QFont("Segoe UI", 9.5, QFont.DemiBold))
            self.setItem(row, 0, t_item)

            a_item = QTableWidgetItem(m.artist)
            a_item.setForeground(QColor("#94A3B8"))
            self.setItem(row, 1, a_item)

            m_item = QTableWidgetItem(m.mapper)
            m_item.setForeground(QColor("#94A3B8"))
            self.setItem(row, 2, m_item)

            d_item = QTableWidgetItem(m.difficulty_name)
            d_item.setTextAlignment(Qt.AlignCenter)
            d_item.setForeground(QColor(m.difficulty.badge_color))
            d_item.setFont(QFont("Segoe UI", 9, QFont.DemiBold))
            self.setItem(row, 3, d_item)

            bpm_text = f"{round(m.bpm)}" if m.bpm > 0 else "—"
            bpm_item = QTableWidgetItem(bpm_text)
            bpm_item.setTextAlignment(Qt.AlignCenter)
            bpm_item.setForeground(QColor("#F8FAFC"))
            self.setItem(row, 4, bpm_item)

            n_item = QTableWidgetItem(f"{m.note_count:,}")
            n_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            n_item.setForeground(QColor("#F8FAFC"))
            self.setItem(row, 5, n_item)

            dur_item = QTableWidgetItem(m.formatted_duration)
            dur_item.setTextAlignment(Qt.AlignCenter)
            dur_item.setForeground(QColor("#94A3B8"))
            self.setItem(row, 6, dur_item)

            fmt_text = "RHM" if m.file_name.lower().endswith(".rhm") else m.format.label
            fmt_item = QTableWidgetItem(fmt_text)
            fmt_item.setTextAlignment(Qt.AlignCenter)
            fmt_item.setForeground(QColor("#64748B"))
            self.setItem(row, 7, fmt_item)

            sz_item = QTableWidgetItem(m.formatted_size)
            sz_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            sz_item.setForeground(QColor("#64748B"))
            self.setItem(row, 8, sz_item)

            if m.is_corrupt:
                st_item = QTableWidgetItem(tr("card.corrupted"))
                st_item.setForeground(QColor("#E17D87"))
                st_item.setFont(QFont("Segoe UI", 9, QFont.DemiBold))
            elif m.is_duplicate:
                st_item = QTableWidgetItem(tr("cleaner.duplicate"))
                st_item.setForeground(QColor("#E3A66B"))
                st_item.setFont(QFont("Segoe UI", 9, QFont.DemiBold))
            else:
                st_item = QTableWidgetItem(tr("table.valid"))
                st_item.setForeground(QColor("#34D399"))
            st_item.setTextAlignment(Qt.AlignCenter)
            self.setItem(row, 9, st_item)

    def retranslate_ui(self):
        self.setHorizontalHeaderLabels([tr(c[0]) for c in self.COLUMNS])
        if self._maps:
            self.load_maps(self._maps)

    def contextMenuEvent(self, event):
        row = self.rowAt(event.pos().y())
        if row < 0 or row >= len(self._maps):
            return
        meta = self._maps[row]

        menu = QMenu(self)
        a_play = menu.addAction(get_icon("play", "#F8FAFC", 13), tr("right.play_preview"))
        a_play.triggered.connect(lambda: self.item_double_clicked.emit(meta))

        if self.collections_mgr:
            c_menu = menu.addMenu(get_icon("heart", "#E17D87", 13), tr("card.add_to_coll"))
            for col in self.collections_mgr.get_collections():
                icon_name = "check" if meta.id in col.map_ids else "plus"
                act = c_menu.addAction(get_icon(icon_name, col.color, 13), col.name)
                act.triggered.connect(lambda _, cn=col.name: self.add_to_collection.emit(cn, meta))

        menu.addSeparator()
        menu.addAction(get_icon("folder", "#94A3B8", 13), tr("card.reveal")).triggered.connect(
            lambda: self.context_action.emit("reveal", meta)
        )
        menu.addAction(get_icon("copy", "#94A3B8", 13), tr("right.copy_path")).triggered.connect(
            lambda: self.context_action.emit("copy_path", meta)
        )
        menu.addAction(get_icon("info", "#94A3B8", 13), tr("right.show_details")).triggered.connect(
            lambda: self.context_action.emit("show_details", meta)
        )
        menu.addSeparator()
        menu.addAction(get_icon("trash", "#E17D87", 13), tr("card.recycle")).triggered.connect(
            lambda: self.context_action.emit("delete", meta)
        )
        menu.exec(event.globalPos())

    def _on_selection_changed(self):
        rows = self.selectedIndexes()
        if rows:
            row = rows[0].row()
            if 0 <= row < len(self._maps):
                self.item_selected.emit(self._maps[row])

    def _on_double_clicked(self, item: QTableWidgetItem):
        row = item.row()
        if 0 <= row < len(self._maps):
            self.item_double_clicked.emit(self._maps[row])
