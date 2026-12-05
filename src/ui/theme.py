"""
RhythiaFinder - Design System & Theme
Deep Midnight Indigo color tokens calibrated to the exact reference screenshot.
"""

from __future__ import annotations

from dataclasses import dataclass
from src.utils.paths import get_asset_path


@dataclass
class ThemeColors:
    # Elevated Midnight Indigo Palette (synced with Figma Design Foundations)
    bg_main: str = "#090C14"            # Deep obsidian-indigo main backdrop
    bg_sidebar: str = "#0D111C"         # Left navigation chrome surface
    bg_right_sidebar: str = "#0D111C"   # Right inspector / queue chrome
    bg_secondary: str = "#111624"       # Cards, panels, elevated containers
    bg_elevated: str = "#151B2E"        # Stats card, queue card, secondary buttons
    bg_card_unselected: str = "#111624" # Beatmap card resting surface
    bg_card_selected: str = "#172242"   # Selected beatmap card luminous fill
    bg_hover: str = "#171F34"           # Hovered controls & cards
    bg_active: str = "#222C4A"          # Pressed states
    bg_input: str = "#0B0F1A"           # Recessed search bar & text inputs
    bg_bottom_bar: str = "#0D111C"      # Global bottom player chrome

    # Borders & Dividers
    border: str = "#242E4C"             # Standard crisp 1px border
    border_subtle: str = "#1B2238"      # Subtle hairline dividers & resting cards
    border_hover: str = "#364470"       # Hovered control border
    border_focus: str = "#7480F5"       # Active focus ring
    border_active_card: str = "#6F7DF6" # Selected beatmap luminous indigo border

    # Typography Ramp (elevated contrast on dark surfaces)
    text_primary: str = "#F8FAFC"       # Primary headings & titles
    text_secondary: str = "#A1AEC4"     # Artist, mapper, secondary copy
    text_muted: str = "#73839E"         # Metadata keys, file sizes, captions
    text_disabled: str = "#475569"

    # Signature Accents & Semantic Status
    accent_primary: str = "#7480F5"     # Signature indigo accent
    accent_light: str = "#98A2FF"       # Periwinkle / lavender highlight
    accent_link: str = "#8E99FF"        # Interactive text links
    accent_secondary: str = "#70B9C8"   # Cyan / Quantum badge
    accent_purple: str = "#A78BFA"      # Soft violet glow
    warning: str = "#E3A66B"            # Medium difficulty / warning
    error: str = "#E17D87"              # Hard difficulty / errors
    success: str = "#34D399"            # Easy difficulty / online / valid


THEME = ThemeColors()


def build_qss_stylesheet(c: ThemeColors = THEME) -> str:
    """Generates the unified Midnight Indigo Qt stylesheet across all views and modals."""
    chevron_up = get_asset_path("chevron_up_sm.svg")
    chevron_down = get_asset_path("chevron_down_sm.svg")
    check_white = get_asset_path("check_white.svg")
    return f"""
    /* Global Base */
    QWidget {{
        background-color: {c.bg_main};
        color: {c.text_primary};
        font-family: "Segoe UI", -apple-system, BlinkMacSystemFont, "Inter", sans-serif;
        font-size: 13px;
        selection-background-color: {c.accent_primary};
        selection-color: #0B0E17;
    }}

    QLabel {{
        border: none;
        background: transparent;
    }}

    QMainWindow {{
        background-color: {c.bg_main};
    }}

    /* Tooltips */
    QToolTip {{
        background-color: {c.bg_secondary};
        color: {c.text_primary};
        border: 1px solid {c.border};
        padding: 5px 8px;
        border-radius: 6px;
        font-size: 11px;
    }}

    /* Menus */
    QMenu {{
        background-color: {c.bg_secondary};
        color: {c.text_primary};
        border: 1px solid {c.border};
        border-radius: 8px;
        padding: 5px;
    }}
    QMenu::item {{
        padding: 6px 14px;
        border-radius: 5px;
        font-size: 11.5px;
    }}
    QMenu::item:selected {{
        background-color: {c.bg_hover};
        color: {c.text_primary};
    }}
    QMenu::separator {{
        height: 1px;
        background: {c.border_subtle};
        margin: 4px 8px;
    }}

    /* Scrollbars */
    QScrollBar:vertical {{
        background: transparent;
        width: 6px;
        margin: 0px;
    }}
    QScrollBar::handle:vertical {{
        background: {c.border};
        min-height: 28px;
        border-radius: 3px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: {c.text_muted};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
        background: transparent;
    }}

    QScrollBar:horizontal {{
        background: transparent;
        height: 6px;
        margin: 0px;
    }}
    QScrollBar::handle:horizontal {{
        background: {c.border};
        min-width: 28px;
        border-radius: 3px;
    }}
    QScrollBar::handle:horizontal:hover {{
        background: {c.text_muted};
    }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        width: 0px;
    }}

    /* Search & Inputs */
    QLineEdit {{
        background-color: {c.bg_input};
        color: {c.text_primary};
        border: 1px solid {c.border};
        border-radius: 16px;
        padding: 6px 14px;
        font-size: 12px;
    }}
    QLineEdit:hover {{
        border: 1px solid {c.border_hover};
    }}
    QLineEdit:focus {{
        border: 1px solid {c.border_focus};
        background-color: {c.bg_secondary};
    }}

    /* SpinBoxes & Combos */
    QSpinBox, QDoubleSpinBox, QComboBox {{
        background-color: {c.bg_input};
        color: {c.text_primary};
        border: 1px solid {c.border};
        border-radius: 7px;
        padding: 4px 10px;
        min-height: 22px;
        font-size: 11.5px;
    }}
    QSpinBox {{
        padding-right: 20px;
        min-width: 96px;
    }}
    QSpinBox QLineEdit, QDoubleSpinBox QLineEdit {{
        background: transparent;
        border: none;
        border-radius: 0px;
        padding: 0px 2px;
        font-size: 11.5px;
    }}
    QSpinBox::up-button, QSpinBox::down-button {{
        subcontrol-origin: border;
        width: 18px;
        background-color: {c.bg_secondary};
        border-left: 1px solid {c.border};
    }}
    QSpinBox::up-button {{
        subcontrol-position: top right;
        border-top-right-radius: 6px;
        border-bottom: 1px solid {c.border_subtle};
    }}
    QSpinBox::down-button {{
        subcontrol-position: bottom right;
        border-bottom-right-radius: 6px;
    }}
    QSpinBox::up-arrow {{
        image: url({chevron_up});
        width: 9px;
        height: 9px;
    }}
    QSpinBox::down-arrow {{
        image: url({chevron_down});
        width: 9px;
        height: 9px;
    }}
    QSpinBox::up-button:hover, QSpinBox::down-button:hover {{
        background-color: {c.bg_hover};
    }}
    QSpinBox:hover, QDoubleSpinBox:hover, QComboBox:hover {{
        border: 1px solid {c.border_hover};
        background-color: {c.bg_secondary};
    }}
    QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
        border: 1px solid {c.border_focus};
    }}
    QComboBox::drop-down {{
        border: none;
        width: 20px;
    }}
    QComboBox::down-arrow {{
        image: url({chevron_down});
        width: 10px;
        height: 10px;
        margin-right: 6px;
    }}
    QComboBox QAbstractItemView {{
        background-color: {c.bg_secondary};
        color: {c.text_primary};
        border: 1px solid {c.border};
        border-radius: 8px;
        selection-background-color: {c.bg_hover};
        selection-color: {c.text_primary};
        outline: none;
        padding: 4px;
    }}

    /* Checkboxes */
    QCheckBox {{
        color: {c.text_primary};
        spacing: 8px;
        font-size: 11.5px;
        background: transparent;
        min-height: 20px;
    }}
    QCheckBox::indicator {{
        width: 15px;
        height: 15px;
        border-radius: 4px;
        border: 1px solid {c.border_hover};
        background-color: {c.bg_input};
    }}
    QCheckBox::indicator:hover {{
        border: 1px solid {c.accent_primary};
    }}
    QCheckBox::indicator:checked {{
        background-color: {c.accent_primary};
        border: 1px solid {c.accent_light};
        image: url({check_white});
    }}

    /* Standard Push Buttons (sleek pill geometry without Qt clipping) */
    QPushButton {{
        background-color: {c.bg_secondary};
        color: {c.text_primary};
        border: 1px solid {c.border};
        border-radius: 13px;
        padding: 5px 15px;
        font-weight: 500;
        outline: none;
    }}
    QPushButton::menu-indicator {{
        image: none;
        width: 0px;
        height: 0px;
    }}
    QPushButton:hover {{
        background-color: {c.bg_hover};
        border: 1px solid {c.border_hover};
    }}
    QPushButton:pressed {{
        background-color: {c.bg_active};
    }}
    QPushButton:disabled {{
        background-color: {c.bg_main};
        color: {c.text_disabled};
        border: 1px solid {c.border_subtle};
    }}

    /* Primary Gradient Accent Button */
    QPushButton[primary="true"] {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #7480F5, stop:1 #98A2FF);
        color: #FFFFFF;
        border: none;
        border-radius: 14px;
        font-weight: 600;
        padding: 6px 18px;
    }}
    QPushButton[primary="true"]:hover {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #838EF8, stop:1 #AAB3FF);
    }}
    QPushButton[primary="true"]:pressed {{
        background: #5E6AE0;
    }}

    /* Danger Button */
    QPushButton[danger="true"] {{
        background-color: rgba(225, 125, 135, 0.12);
        color: {c.error};
        border: 1px solid rgba(225, 125, 135, 0.35);
        border-radius: 13px;
        padding: 5px 15px;
        font-weight: 600;
    }}
    QPushButton[danger="true"]:hover {{
        background-color: rgba(225, 125, 135, 0.22);
        border: 1px solid {c.error};
    }}

    /* Navigation Sidebar Items */
    QPushButton[nav_item="true"] {{
        background-color: transparent;
        color: {c.text_secondary};
        border: none;
        border-radius: 12px;
        padding: 9px 14px;
        text-align: left;
        font-size: 12.5px;
        font-weight: 500;
    }}
    QPushButton[nav_item="true"]:hover {{
        color: {c.text_primary};
        background-color: rgba(116, 128, 245, 0.08);
    }}
    QPushButton[nav_item="true"][active="true"] {{
        color: {c.text_primary};
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgba(116, 128, 245, 0.24), stop:1 rgba(116, 128, 245, 0.03));
        border-left: 3px solid {c.accent_link};
        border-top-left-radius: 2px;
        border-bottom-left-radius: 2px;
        border-top-right-radius: 8px;
        border-bottom-right-radius: 8px;
        padding-left: 11px;
        font-weight: 600;
    }}

    /* Data Table View */
    QTableWidget {{
        background-color: {c.bg_main};
        border: 1px solid {c.border};
        border-radius: 8px;
        gridline-color: {c.border_subtle};
        outline: none;
    }}
    QTableWidget::item {{
        padding: 7px 12px;
        border-bottom: 1px solid {c.border_subtle};
    }}
    QTableWidget::item:selected {{
        background-color: {c.bg_card_selected};
        color: {c.text_primary};
    }}
    QHeaderView::section {{
        background-color: {c.bg_secondary};
        color: {c.text_secondary};
        font-weight: 600;
        font-size: 11px;
        padding: 8px 12px;
        border: none;
        border-right: 1px solid {c.border_subtle};
        border-bottom: 1px solid {c.border};
    }}

    /* Message Box & Input Dialogs */
    QMessageBox, QInputDialog, QDialog {{
        background-color: {c.bg_sidebar};
        color: {c.text_primary};
    }}

    /* Sliders */
    QSlider::groove:horizontal {{
        height: 4px;
        background: #232A42;
        border-radius: 2px;
    }}
    QSlider::sub-page:horizontal {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #7480F5, stop:1 #98A2FF);
        border-radius: 2px;
    }}
    QSlider::handle:horizontal {{
        background: #F8FAFC;
        width: 10px;
        height: 10px;
        margin: -3px 0;
        border-radius: 5px;
    }}
    QSlider::handle:horizontal:hover {{
        background: #FFFFFF;
        width: 12px;
        height: 12px;
        margin: -4px 0;
    }}

    /* Progress Bars */
    QProgressBar {{
        background-color: #1E253D;
        border: none;
        border-radius: 2px;
        height: 4px;
        text-align: center;
    }}
    QProgressBar::chunk {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #7480F5, stop:1 #98A2FF);
        border-radius: 2px;
    }}
    """
