"""
RhythiaFinder - Main Desktop Application Entry Point
A sleek, modern beatmap manager, community browser, and storage cleaner for Rhythia.
"""

from __future__ import annotations

import os
import argparse
import sys
from pathlib import Path

# Add project root to sys.path when running from source
if not getattr(sys, "frozen", False):
    PROJECT_ROOT = Path(__file__).parent.resolve()
    if str(PROJECT_ROOT) not in sys.path:
        sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QIcon
from PySide6.QtWidgets import QApplication

from src.ui.main_window import MainWindow
from src.core.scanner import DirectoryScanner
from src.core.cleaner import StorageCleaner
from src.ui.components.sidebar import render_brand_monogram
from src.utils.paths import get_asset_path, get_sample_maps_dir


def run_cli_scan(directory: str):
    """Command-line interface mode for headless indexing and diagnostics."""
    print("-" * 64)
    print(f"RhythiaFinder CLI — Indexing: {directory}")
    print("-" * 64)

    scanner = DirectoryScanner()
    maps = scanner.scan(directory, progress_callback=lambda cur, tot, name: print(f"[{cur}/{tot}] Indexing: {name}"))
    print(f"\nIndexed {len(maps)} beatmaps.")

    report = StorageCleaner.analyze(maps)
    print("\n--- Diagnostic Report ---")
    print(f"Total maps: {report.total_files}")
    print(f"Corrupted files: {len(report.corrupted_files)} ({report.wasted_corrupted_bytes / 1024:.1f} KB)")
    print(f"Duplicate groups: {len(report.duplicate_groups)} ({report.wasted_duplicate_bytes / 1024:.1f} KB)")
    for g in report.duplicate_groups:
        print(f"  · {g.items[0].title} — {len(g.items)} copies ({g.match_reason})")


def main():
    parser = argparse.ArgumentParser(description="RhythiaFinder - Map manager and search utility for Rhythia")
    parser.add_argument("--path", type=str, help="Initial maps folder path to load")
    parser.add_argument("--cli", action="store_true", help="Run in terminal CLI mode without opening GUI")
    args = parser.parse_args()

    if args.cli:
        dir_to_scan = args.path or str(get_sample_maps_dir())
        run_cli_scan(dir_to_scan)
        return

    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setApplicationName("RhythiaFinder")
    app.setOrganizationName("RhythiaCommunity")
    app.setFont(QFont("Segoe UI", 10))

    ico_path = get_asset_path("app_icon.ico")
    logo_path = get_asset_path("app_logo.png")
    if os.path.exists(ico_path):
        app_icon = QIcon(ico_path)
    elif os.path.exists(logo_path):
        app_icon = QIcon(logo_path)
    else:
        app_icon = QIcon(render_brand_monogram(64, 2.0))
    app.setWindowIcon(app_icon)

    window = MainWindow(initial_path=args.path)
    window.setWindowIcon(app_icon)
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
