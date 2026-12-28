"""Điểm khởi chạy ứng dụng PyQt6 điều khiển 4 thiết bị IoT theo thời tiết."""

from __future__ import annotations

import sys
from pathlib import Path

# Hỗ trợ chạy cả `python -m app.main` và `python app/main.py`
if __package__ in (None, ""):
    root = str(Path(__file__).resolve().parent.parent)
    if root not in sys.path:
        sys.path.insert(0, root)

from PyQt6.QtCore import QLocale
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import QApplication

from app.config import load_config
from app.services.firebase_service import FirebaseService
from app.services.weather_service import WeatherService
from app.ui.main_window import MainWindow
from app.ui.theme import DARK_THEME, build_stylesheet


def main() -> int:
    QLocale.setDefault(QLocale(QLocale.Language.C))
    config = load_config()
    app = QApplication(sys.argv)
    app.setApplicationName("Điều khiển 4 thiết bị IoT theo thời tiết")
    app.setFont(QFont("Arial"))
    app.setStyleSheet(build_stylesheet(DARK_THEME))

    window = MainWindow(
        config=config,
        weather_service=WeatherService(config),
        firebase_service=FirebaseService(config),
        auto_start=True,
    )
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
