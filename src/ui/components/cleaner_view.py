"""
RhythiaFinder - Storage Cleaner View Component
Deep Midnight Indigo disk optimization dashboard with inline confirmations (zero popups),
rounded pill controls, safe Windows Recycle Bin cleanup, and live i18n support.
"""

from __future__ import annotations

from typing import Optional, List
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont, QColor
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTreeWidget, QTreeWidgetItem, QFrame, QTabWidget, QHeaderView
)

from src.core.models import CleanerReport
from src.core.cleaner import StorageCleaner
from src.utils.file_utils import reveal_in_explorer
from src.utils.i18n import tr
from src.ui.icons import get_icon


class CleanerView(QWidget):
    """Storage Cleanup Manager interface."""
    files_cleaned = Signal(list)           # list of cleaned file paths
    status_notice = Signal(str, bool)      # message, is_error

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._report = CleanerReport()
        self._pending_paths: List[str] = []
        self.setStyleSheet("CleanerView { background-color: #0B0E17; } QLabel { border: none; background: transparent; }")
        self._init_ui()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(16, 14, 16, 14)
        main_layout.setSpacing(12)

        # 1. Top Summary KPI Cards
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(12)

        self.kpi_dups = self._create_kpi_card(tr("cleaner.dup_storage"), "0.0 KB", "0")
        self.kpi_corrupt = self._create_kpi_card(tr("cleaner.corrupt_files"), "0.0 KB", "0", is_danger=True)
        self.kpi_total_reclaim = self._create_kpi_card(tr("cleaner.reclaimable"), "0.0 KB", "Windows Recycle Bin")

        kpi_row.addWidget(self.kpi_dups[0])
        kpi_row.addWidget(self.kpi_corrupt[0])
        kpi_row.addWidget(self.kpi_total_reclaim[0])
        main_layout.addLayout(kpi_row)

        # 1b. Inline Recycle Confirmation Bar (zero modal popups!)
        self.confirm_bar = QFrame()
        self.confirm_bar.setStyleSheet(
            "background-color: rgba(225, 125, 135, 0.12); border: 1px solid rgba(225, 125, 135, 0.45); border-radius: 12px;"
        )
        cb_l = QHBoxLayout(self.confirm_bar)
        cb_l.setContentsMargins(14, 8, 14, 8)
        cb_l.setSpacing(10)
        self.confirm_lbl = QLabel()
        self.confirm_lbl.setStyleSheet("color: #FCA5A5; font-size: 11px; font-weight: 600;")
        cb_l.addWidget(self.confirm_lbl, stretch=1)

        self.confirm_yes_btn = QPushButton(tr("settings.confirm_btn"))
        self.confirm_yes_btn.setFixedHeight(28)
        self.confirm_yes_btn.setFocusPolicy(Qt.NoFocus)
        self.confirm_yes_btn.setCursor(Qt.PointingHandCursor)
        self.confirm_yes_btn.setStyleSheet(
            "background-color: #E17D87; color: #0B0E17; border: none; border-radius: 13px; padding: 0 14px; font-weight: 700; font-size: 10.5px;"
        )
        self.confirm_yes_btn.clicked.connect(self._execute_pending_clean)
        cb_l.addWidget(self.confirm_yes_btn)

        self.confirm_no_btn = QPushButton(tr("settings.cancel_btn"))
        self.confirm_no_btn.setFixedHeight(28)
        self.confirm_no_btn.setFocusPolicy(Qt.NoFocus)
        self.confirm_no_btn.setCursor(Qt.PointingHandCursor)
        self.confirm_no_btn.setStyleSheet("border-radius: 13px; padding: 0 14px; font-size: 10.5px;")
        self.confirm_no_btn.clicked.connect(self._cancel_pending_clean)
        cb_l.addWidget(self.confirm_no_btn)

        self.confirm_bar.hide()
        main_layout.addWidget(self.confirm_bar)

        # 2. Main Tab Widget
        self.tabs = QTabWidget()
        self.tabs.setStyleSheet("""
            QTabWidget::pane {
                border: 1px solid #222B45;
                border-radius: 12px;
                background-color: #0E121E;
            }
            QTabBar::tab {
                background-color: #131829;
                color: #94A3B8;
                border: 1px solid #222B45;
                border-bottom: none;
                padding: 7px 16px;
                border-top-left-radius: 10px;
                border-top-right-radius: 10px;
                margin-right: 4px;
                font-weight: 500;
            }
            QTabBar::tab:selected {
                color: #F8FAFC;
                background-color: #0E121E;
                border-bottom: 1px solid #0E121E;
                font-weight: 600;
            }
        """)

        self.dup_widget = self._create_duplicates_tab()
        self.tabs.addTab(self.dup_widget, tr("cleaner.tab_dups"))

        self.corrupt_widget = self._create_corrupted_tab()
        self.tabs.addTab(self.corrupt_widget, tr("cleaner.tab_corrupt"))

        main_layout.addWidget(self.tabs, stretch=1)

    def _create_kpi_card(self, title: str, main_stat: str, sub_text: str, is_danger: bool = False):
        card = QFrame()
        card.setObjectName("KpiCard")
        border_col = "rgba(225, 125, 135, 0.35)" if is_danger else "#222B45"
        card.setStyleSheet(f"""
            #KpiCard {{
                background-color: #131829;
                border: 1px solid {border_col};
                border-radius: 12px;
            }}
            #KpiCard QLabel {{
                border: none;
                background: transparent;
            }}
        """)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(3)

        t_lbl = QLabel(title)
        t_lbl.setFont(QFont("Segoe UI", 9.5, QFont.DemiBold))
        t_lbl.setStyleSheet(f"color: {'#E17D87' if is_danger else '#94A3B8'};")
        layout.addWidget(t_lbl)

        stat_lbl = QLabel(main_stat)
        stat_lbl.setFont(QFont("Segoe UI", 17, QFont.Bold))
        stat_lbl.setStyleSheet(f"color: {'#FCA5A5' if is_danger else '#F8FAFC'};")
        layout.addWidget(stat_lbl)

        sub_lbl = QLabel(sub_text)
        sub_lbl.setFont(QFont("Segoe UI", 9.5))
        sub_lbl.setStyleSheet("color: #64748B;")
        layout.addWidget(sub_lbl)

        return card, stat_lbl, sub_lbl, t_lbl

    def _create_duplicates_tab(self) -> QWidget:
        widget = QWidget()
        widget.setStyleSheet("background: transparent;")
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        bar = QHBoxLayout()
        bar.setSpacing(8)
        self.sel_dups_btn = QPushButton(tr("cleaner.sel_dups"))
        self.sel_dups_btn.setFixedHeight(28)
        self.sel_dups_btn.setFocusPolicy(Qt.NoFocus)
        self.sel_dups_btn.setCursor(Qt.PointingHandCursor)
        self.sel_dups_btn.setStyleSheet("border-radius: 13px; padding: 0 12px; font-size: 10.5px;")
        self.sel_dups_btn.clicked.connect(self._select_all_duplicates)
        bar.addWidget(self.sel_dups_btn)

        self.desel_dups_btn = QPushButton(tr("cleaner.desel_all"))
        self.desel_dups_btn.setFixedHeight(28)
        self.desel_dups_btn.setFocusPolicy(Qt.NoFocus)
        self.desel_dups_btn.setCursor(Qt.PointingHandCursor)
        self.desel_dups_btn.setStyleSheet("border-radius: 13px; padding: 0 12px; font-size: 10.5px;")
        self.desel_dups_btn.clicked.connect(self._deselect_all_duplicates)
        bar.addWidget(self.desel_dups_btn)

        bar.addStretch()

        self.clean_dup_btn = QPushButton(tr("cleaner.recycle_dups"))
        self.clean_dup_btn.setIcon(get_icon("trash", "#E17D87", 13))
        self.clean_dup_btn.setProperty("danger", "true")
        self.clean_dup_btn.setFixedHeight(30)
        self.clean_dup_btn.setFocusPolicy(Qt.NoFocus)
        self.clean_dup_btn.setCursor(Qt.PointingHandCursor)
        self.clean_dup_btn.setStyleSheet(
            "background-color: rgba(225, 125, 135, 0.12); color: #E17D87; border: 1px solid rgba(225, 125, 135, 0.35); border-radius: 14px; padding: 0 14px; font-weight: 600; font-size: 10.5px;"
        )
        self.clean_dup_btn.clicked.connect(self._clean_selected_duplicates)
        bar.addWidget(self.clean_dup_btn)

        layout.addLayout(bar)

        self.dup_tree = QTreeWidget()
        self.dup_tree.setHeaderLabels(["Beatmap / File Name", "Status", "Difficulty", "Size", "File Path"])
        self.dup_tree.setColumnCount(5)
        self.dup_tree.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.dup_tree.setColumnWidth(1, 120)
        self.dup_tree.setColumnWidth(2, 90)
        self.dup_tree.setColumnWidth(3, 80)
        self.dup_tree.setColumnWidth(4, 210)
        self.dup_tree.setStyleSheet("""
            QTreeWidget {
                background-color: #0B0E17;
                border: 1px solid #1E253D;
                border-radius: 10px;
                outline: none;
            }
            QTreeWidget::item {
                padding: 4px;
            }
        """)
        self.dup_tree.itemDoubleClicked.connect(self._on_item_double_clicked)
        layout.addWidget(self.dup_tree)
        return widget

    def _create_corrupted_tab(self) -> QWidget:
        widget = QWidget()
        widget.setStyleSheet("background: transparent;")
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        bar = QHBoxLayout()
        bar.setSpacing(8)
        self.sel_corr_btn = QPushButton(tr("cleaner.sel_all"))
        self.sel_corr_btn.setFixedHeight(28)
        self.sel_corr_btn.setFocusPolicy(Qt.NoFocus)
        self.sel_corr_btn.setCursor(Qt.PointingHandCursor)
        self.sel_corr_btn.setStyleSheet("border-radius: 13px; padding: 0 12px; font-size: 10.5px;")
        self.sel_corr_btn.clicked.connect(self._select_all_corrupted)
        bar.addWidget(self.sel_corr_btn)

        self.desel_corr_btn = QPushButton(tr("cleaner.desel_all"))
        self.desel_corr_btn.setFixedHeight(28)
        self.desel_corr_btn.setFocusPolicy(Qt.NoFocus)
        self.desel_corr_btn.setCursor(Qt.PointingHandCursor)
        self.desel_corr_btn.setStyleSheet("border-radius: 13px; padding: 0 12px; font-size: 10.5px;")
        self.desel_corr_btn.clicked.connect(self._deselect_all_corrupted)
        bar.addWidget(self.desel_corr_btn)

        bar.addStretch()

        self.clean_corrupt_btn = QPushButton(tr("cleaner.recycle_corrupt"))
        self.clean_corrupt_btn.setIcon(get_icon("trash", "#E17D87", 13))
        self.clean_corrupt_btn.setProperty("danger", "true")
        self.clean_corrupt_btn.setFixedHeight(30)
        self.clean_corrupt_btn.setFocusPolicy(Qt.NoFocus)
        self.clean_corrupt_btn.setCursor(Qt.PointingHandCursor)
        self.clean_corrupt_btn.setStyleSheet(
            "background-color: rgba(225, 125, 135, 0.12); color: #E17D87; border: 1px solid rgba(225, 125, 135, 0.35); border-radius: 14px; padding: 0 14px; font-weight: 600; font-size: 10.5px;"
        )
        self.clean_corrupt_btn.clicked.connect(self._clean_selected_corrupted)
        bar.addWidget(self.clean_corrupt_btn)

        layout.addLayout(bar)

        self.corrupt_tree = QTreeWidget()
        self.corrupt_tree.setHeaderLabels(["File Name", "Diagnostic Error", "Size", "File Path"])
        self.corrupt_tree.setColumnCount(4)
        self.corrupt_tree.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.corrupt_tree.setColumnWidth(1, 240)
        self.corrupt_tree.setColumnWidth(2, 80)
        self.corrupt_tree.setColumnWidth(3, 220)
        self.corrupt_tree.setStyleSheet("""
            QTreeWidget {
                background-color: #0B0E17;
                border: 1px solid #1E253D;
                border-radius: 10px;
                outline: none;
            }
            QTreeWidget::item {
                padding: 4px;
            }
        """)
        self.corrupt_tree.itemDoubleClicked.connect(self._on_item_double_clicked)
        layout.addWidget(self.corrupt_tree)
        return widget

    def retranslate_ui(self):
        self.kpi_dups[3].setText(tr("cleaner.dup_storage"))
        self.kpi_corrupt[3].setText(tr("cleaner.corrupt_files"))
        self.kpi_total_reclaim[3].setText(tr("cleaner.reclaimable"))
        self.tabs.setTabText(0, tr("cleaner.tab_dups"))
        self.tabs.setTabText(1, tr("cleaner.tab_corrupt"))
        self.sel_dups_btn.setText(tr("cleaner.sel_dups"))
        self.desel_dups_btn.setText(tr("cleaner.desel_all"))
        self.clean_dup_btn.setText(tr("cleaner.recycle_dups"))
        self.sel_corr_btn.setText(tr("cleaner.sel_all"))
        self.desel_corr_btn.setText(tr("cleaner.desel_all"))
        self.clean_corrupt_btn.setText(tr("cleaner.recycle_corrupt"))
        self.confirm_yes_btn.setText(tr("settings.confirm_btn"))
        self.confirm_no_btn.setText(tr("settings.cancel_btn"))
        self.set_report(self._report)

    def set_report(self, report: CleanerReport):
        self._report = report
        self._cancel_pending_clean()

        wasted_mb = report.wasted_duplicate_bytes / (1024 * 1024)
        dup_count = sum(len(g.items) - 1 for g in report.duplicate_groups)
        self.kpi_dups[1].setText(f"{wasted_mb:.1f} MB" if wasted_mb >= 0.1 else f"{report.wasted_duplicate_bytes / 1024:.1f} KB")
        self.kpi_dups[2].setText(f"{dup_count} duplicate(s) · {len(report.duplicate_groups)} group(s)")

        corrupt_mb = report.wasted_corrupted_bytes / (1024 * 1024)
        self.kpi_corrupt[1].setText(f"{corrupt_mb:.1f} MB" if corrupt_mb >= 0.1 else f"{report.wasted_corrupted_bytes / 1024:.1f} KB")
        self.kpi_corrupt[2].setText(f"{len(report.corrupted_files)} broken file(s)")

        total_reclaim_mb = report.total_reclaimable_bytes / (1024 * 1024)
        self.kpi_total_reclaim[1].setText(f"{total_reclaim_mb:.1f} MB" if total_reclaim_mb >= 0.1 else f"{report.total_reclaimable_bytes / 1024:.1f} KB")

        self.dup_tree.clear()
        for g in report.duplicate_groups:
            parent_item = QTreeWidgetItem(self.dup_tree)
            primary = g.items[0]
            parent_item.setText(0, f"{primary.title} — {primary.artist} ({len(g.items)} copies)")
            parent_item.setText(1, g.match_reason)
            parent_item.setForeground(1, QColor("#94A3B8"))
            parent_item.setFont(0, QFont("Segoe UI", 9.5, QFont.DemiBold))
            parent_item.setExpanded(True)

            for idx, item in enumerate(g.items):
                child = QTreeWidgetItem(parent_item)
                child.setData(0, Qt.UserRole, item)
                child.setText(0, item.file_name)
                if idx == 0:
                    child.setText(1, tr("cleaner.keep_orig"))
                    child.setForeground(1, QColor("#34D399"))
                    child.setCheckState(0, Qt.Unchecked)
                else:
                    child.setText(1, tr("cleaner.duplicate"))
                    child.setForeground(1, QColor("#E3A66B"))
                    child.setCheckState(0, Qt.Checked)

                child.setText(2, item.difficulty_name)
                child.setForeground(2, QColor(item.difficulty.badge_color))
                child.setText(3, item.formatted_size)
                child.setText(4, item.file_path)

        self.corrupt_tree.clear()
        for item in report.corrupted_files:
            c_item = QTreeWidgetItem(self.corrupt_tree)
            c_item.setData(0, Qt.UserRole, item)
            c_item.setText(0, item.file_name)
            c_item.setText(1, item.error_message)
            c_item.setForeground(1, QColor("#E17D87"))
            c_item.setText(2, item.formatted_size)
            c_item.setText(3, item.file_path)
            c_item.setCheckState(0, Qt.Checked)

    def _select_all_duplicates(self):
        root = self.dup_tree.invisibleRootItem()
        for i in range(root.childCount()):
            group = root.child(i)
            for j in range(group.childCount()):
                if j > 0:
                    group.child(j).setCheckState(0, Qt.Checked)

    def _deselect_all_duplicates(self):
        root = self.dup_tree.invisibleRootItem()
        for i in range(root.childCount()):
            group = root.child(i)
            for j in range(group.childCount()):
                group.child(j).setCheckState(0, Qt.Unchecked)

    def _select_all_corrupted(self):
        root = self.corrupt_tree.invisibleRootItem()
        for i in range(root.childCount()):
            root.child(i).setCheckState(0, Qt.Checked)

    def _deselect_all_corrupted(self):
        root = self.corrupt_tree.invisibleRootItem()
        for i in range(root.childCount()):
            root.child(i).setCheckState(0, Qt.Unchecked)

    def _clean_selected_duplicates(self):
        selected_paths = []
        root = self.dup_tree.invisibleRootItem()
        for i in range(root.childCount()):
            group = root.child(i)
            for j in range(group.childCount()):
                child = group.child(j)
                if child.checkState(0) == Qt.Checked:
                    meta = child.data(0, Qt.UserRole)
                    if meta:
                        selected_paths.append(meta.file_path)
        self._request_inline_clean(selected_paths)

    def _clean_selected_corrupted(self):
        selected_paths = []
        root = self.corrupt_tree.invisibleRootItem()
        for i in range(root.childCount()):
            child = root.child(i)
            if child.checkState(0) == Qt.Checked:
                meta = child.data(0, Qt.UserRole)
                if meta:
                    selected_paths.append(meta.file_path)
        self._request_inline_clean(selected_paths)

    def _request_inline_clean(self, paths: List[str]):
        if not paths:
            self.status_notice.emit("No files selected", True)
            return
        self._pending_paths = paths
        self.confirm_lbl.setText(tr("cleaner.confirm_recycle", n=len(paths)))
        self.confirm_bar.show()

    def _cancel_pending_clean(self):
        self._pending_paths = []
        self.confirm_bar.hide()

    def _execute_pending_clean(self):
        paths = list(self._pending_paths)
        self._pending_paths = []
        self.confirm_bar.hide()
        if not paths:
            return
        success, errors = StorageCleaner.clean_files(paths)
        if errors:
            self.status_notice.emit(f"Cleaned {success} file(s), {len(errors)} error(s)", True)
        else:
            self.status_notice.emit(f"Moved {success} file(s) to Recycle Bin", False)
        self.files_cleaned.emit(paths)

    def _on_item_double_clicked(self, item: QTreeWidgetItem, col: int):
        meta = item.data(0, Qt.UserRole)
        if meta and hasattr(meta, "file_path"):
            reveal_in_explorer(meta.file_path)
