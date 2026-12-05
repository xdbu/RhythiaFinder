"""
RhythiaFinder - Inline Collapsible Advanced Filters Panel
Displays cleanly inside the main Beatmaps view without opening separate modal windows.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Optional
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QSpinBox, QCheckBox, QWidget
)

from src.core.models import FilterCriteria, MapFormat
from src.utils.i18n import tr


class AdvancedFiltersPanel(QFrame):
    """Collapsible inline filter drawer inside the Beatmaps library page."""
    criteria_applied = Signal(object)  # FilterCriteria
    close_requested = Signal()

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._criteria = FilterCriteria()
        self.setObjectName("AdvFilterDrawer")
        self.setStyleSheet("""
            #AdvFilterDrawer {
                background-color: #111524;
                border: 1px solid #222B45;
                border-radius: 12px;
            }
            #AdvFilterDrawer QLabel {
                border: none;
                background: transparent;
                color: #CBD5E1;
                font-size: 10.5px;
            }
        """)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(10)

        # Row 1: BPM, Note Count, Format toggles
        row1 = QHBoxLayout()
        row1.setSpacing(10)

        self.lbl_bpm = QLabel(tr("adv.bpm_range"))
        self.lbl_bpm.setStyleSheet("color: #8E99FF; font-weight: 600;")
        row1.addWidget(self.lbl_bpm)

        self.min_bpm_spin = QSpinBox()
        self.min_bpm_spin.setRange(0, 600)
        self.min_bpm_spin.setSpecialValueText(tr("adv.any_min"))
        row1.addWidget(self.min_bpm_spin)

        self.lbl_to = QLabel(tr("adv.to"))
        row1.addWidget(self.lbl_to)

        self.max_bpm_spin = QSpinBox()
        self.max_bpm_spin.setRange(0, 600)
        self.max_bpm_spin.setSpecialValueText(tr("adv.any_max"))
        row1.addWidget(self.max_bpm_spin)

        row1.addSpacing(8)
        self.lbl_notes = QLabel(tr("adv.min_notes"))
        self.lbl_notes.setStyleSheet("color: #8E99FF; font-weight: 600;")
        row1.addWidget(self.lbl_notes)

        self.min_notes_spin = QSpinBox()
        self.min_notes_spin.setRange(0, 50000)
        self.min_notes_spin.setSingleStep(50)
        self.min_notes_spin.setSpecialValueText(tr("adv.no_limit"))
        row1.addWidget(self.min_notes_spin)

        self.lbl_to2 = QLabel(tr("adv.to"))
        row1.addWidget(self.lbl_to2)

        self.max_notes_spin = QSpinBox()
        self.max_notes_spin.setRange(0, 50000)
        self.max_notes_spin.setSingleStep(50)
        self.max_notes_spin.setSpecialValueText(tr("adv.no_limit"))
        row1.addWidget(self.max_notes_spin)

        row1.addStretch()
        layout.addLayout(row1)

        # Row 2: Formats & Integrity flags
        row2 = QHBoxLayout()
        row2.setSpacing(12)

        self.lbl_fmt = QLabel(tr("adv.formats"))
        self.lbl_fmt.setStyleSheet("color: #8E99FF; font-weight: 600;")
        row2.addWidget(self.lbl_fmt)

        self.fmt_checks = {}
        for label, val in [
            ("SSPM v2", MapFormat.SSPM_V2.value),
            ("SSPM v1", MapFormat.SSPM_V1.value),
            ("RHM / ZIP", MapFormat.ZIP_ARCHIVE.value),
            ("Folder", MapFormat.DIRECTORY.value),
        ]:
            cb = QCheckBox(label)
            cb.setChecked(True)
            cb.setFocusPolicy(Qt.NoFocus)
            self.fmt_checks[val] = cb
            row2.addWidget(cb)

        row2.addStretch()
        layout.addLayout(row2)

        # Row 3: Integrity Flags (full readable width, zero truncation)
        row3 = QHBoxLayout()
        row3.setSpacing(14)

        self.chk_quantum = QCheckBox(tr("adv.quantum_only"))
        self.chk_audio = QCheckBox(tr("adv.has_audio"))
        self.chk_cover = QCheckBox(tr("adv.has_cover"))
        self.chk_hide_corrupt = QCheckBox(tr("adv.hide_corrupt"))
        self.chk_hide_dups = QCheckBox(tr("adv.hide_dups"))
        for cb in (self.chk_quantum, self.chk_audio, self.chk_cover, self.chk_hide_corrupt, self.chk_hide_dups):
            cb.setFocusPolicy(Qt.NoFocus)
            row3.addWidget(cb)

        row3.addStretch()
        layout.addLayout(row3)

        # Row 4: Right-Aligned Pill Action Buttons
        row4 = QHBoxLayout()
        row4.setSpacing(8)
        row4.addStretch()

        sec_pill = """
            QPushButton {
                background-color: #161B2E;
                border: 1px solid #252E4D;
                border-radius: 13px;
                color: #F8FAFC;
                padding: 0 14px;
                min-height: 26px;
                font-size: 10.5px;
                font-weight: 500;
            }
            QPushButton:hover {
                background-color: #1E2640;
                border: 1px solid #6F7DF6;
            }
        """

        self.reset_btn = QPushButton(tr("adv.reset"))
        self.reset_btn.setFixedHeight(28)
        self.reset_btn.setFocusPolicy(Qt.NoFocus)
        self.reset_btn.setCursor(Qt.PointingHandCursor)
        self.reset_btn.setStyleSheet(sec_pill)
        self.reset_btn.clicked.connect(self._reset)
        row4.addWidget(self.reset_btn)

        self.close_btn = QPushButton(tr("adv.close"))
        self.close_btn.setFixedHeight(28)
        self.close_btn.setFocusPolicy(Qt.NoFocus)
        self.close_btn.setCursor(Qt.PointingHandCursor)
        self.close_btn.setStyleSheet(sec_pill)
        self.close_btn.clicked.connect(self.close_requested.emit)
        row4.addWidget(self.close_btn)

        self.apply_btn = QPushButton(tr("adv.apply"))
        self.apply_btn.setFixedHeight(28)
        self.apply_btn.setFocusPolicy(Qt.NoFocus)
        self.apply_btn.setCursor(Qt.PointingHandCursor)
        self.apply_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #7480F5, stop:1 #98A2FF);
                color: #FFFFFF;
                border: none;
                border-radius: 13px;
                padding: 0 16px;
                min-height: 28px;
                font-size: 10.5px;
                font-weight: 600;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #838EF8, stop:1 #AAB3FF);
            }
        """)
        self.apply_btn.clicked.connect(self._apply)
        row4.addWidget(self.apply_btn)

        layout.addLayout(row4)

    def load_criteria(self, criteria: FilterCriteria):
        self._criteria = deepcopy(criteria)
        self.min_bpm_spin.setValue(int(criteria.min_bpm or 0))
        self.max_bpm_spin.setValue(int(criteria.max_bpm or 0))
        self.min_notes_spin.setValue(int(criteria.min_notes or 0))
        self.max_notes_spin.setValue(int(criteria.max_notes or 0))
        for val, cb in self.fmt_checks.items():
            cb.setChecked(criteria.allowed_formats is None or val in criteria.allowed_formats)
        self.chk_quantum.setChecked(criteria.quantum_only)
        self.chk_audio.setChecked(criteria.require_audio)
        self.chk_cover.setChecked(criteria.require_cover)
        self.chk_hide_corrupt.setChecked(criteria.hide_corrupt)
        self.chk_hide_dups.setChecked(criteria.hide_duplicates)

    def retranslate_ui(self):
        self.lbl_bpm.setText(tr("adv.bpm_range"))
        self.lbl_to.setText(tr("adv.to"))
        self.lbl_to2.setText(tr("adv.to"))
        self.lbl_notes.setText(tr("adv.min_notes"))
        self.min_bpm_spin.setSpecialValueText(tr("adv.any_min"))
        self.max_bpm_spin.setSpecialValueText(tr("adv.any_max"))
        self.min_notes_spin.setSpecialValueText(tr("adv.no_limit"))
        self.max_notes_spin.setSpecialValueText(tr("adv.no_limit"))
        self.lbl_fmt.setText(tr("adv.formats"))
        self.chk_quantum.setText(tr("adv.quantum_only"))
        self.chk_audio.setText(tr("adv.has_audio"))
        self.chk_cover.setText(tr("adv.has_cover"))
        self.chk_hide_corrupt.setText(tr("adv.hide_corrupt"))
        self.chk_hide_dups.setText(tr("adv.hide_dups"))
        self.reset_btn.setText(tr("adv.reset"))
        self.close_btn.setText(tr("adv.close"))
        self.apply_btn.setText(tr("adv.apply"))

    def _reset(self):
        self.min_bpm_spin.setValue(0)
        self.max_bpm_spin.setValue(0)
        self.min_notes_spin.setValue(0)
        self.max_notes_spin.setValue(0)
        for cb in self.fmt_checks.values():
            cb.setChecked(True)
        for cb in (self.chk_quantum, self.chk_audio, self.chk_cover, self.chk_hide_corrupt, self.chk_hide_dups):
            cb.setChecked(False)
        self._apply()

    def _apply(self):
        self._criteria.min_bpm = float(self.min_bpm_spin.value()) if self.min_bpm_spin.value() > 0 else None
        self._criteria.max_bpm = float(self.max_bpm_spin.value()) if self.max_bpm_spin.value() > 0 else None
        self._criteria.min_notes = int(self.min_notes_spin.value()) if self.min_notes_spin.value() > 0 else None
        self._criteria.max_notes = int(self.max_notes_spin.value()) if self.max_notes_spin.value() > 0 else None

        checked_fmts = {fmt for fmt, cb in self.fmt_checks.items() if cb.isChecked()}
        self._criteria.allowed_formats = None if len(checked_fmts) == len(self.fmt_checks) else checked_fmts

        self._criteria.quantum_only = self.chk_quantum.isChecked()
        self._criteria.require_audio = self.chk_audio.isChecked()
        self._criteria.require_cover = self.chk_cover.isChecked()
        self._criteria.hide_corrupt = self.chk_hide_corrupt.isChecked()
        self._criteria.hide_duplicates = self.chk_hide_dups.isChecked()

        self.criteria_applied.emit(self._criteria)
