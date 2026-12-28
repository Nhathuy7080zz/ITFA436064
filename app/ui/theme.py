"""Bảng màu Windows 11 Fluent tối giản (Sáng/Tối) và hàm tạo QSS hợp lệ cho PyQt6."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Theme:
    name: str
    window_bg: str
    panel_bg: str
    card_bg: str
    input_bg: str
    table_alt_bg: str
    segment_bg: str
    border: str
    border_hover: str
    divider: str
    text: str
    text_secondary: str
    text_muted: str
    accent: str
    accent_hover: str
    accent_pressed: str
    btn_bg: str
    btn_hover: str
    btn_pressed: str
    disabled_bg: str
    disabled_text: str
    on_bg: str
    on_hover: str
    on_pressed: str
    on_text: str
    on_disabled_bg: str
    on_disabled_text: str
    error_bg: str
    error_border: str
    error_text: str
    status_ok: str
    status_warn: str
    status_error: str
    status_neutral: str
    scroll_handle: str
    scroll_hover: str


# Màu LED vật lý khớp với 4 LED trên mạch Wokwi ESP32-S3 (GPIO 4, 5, 6, 7)
LED_COLORS = {
    "blue": "#3b8eea",
    "green": "#38a169",
    "yellow": "#d69e2e",
    "red": "#dc4c4c",
}

DARK_THEME = Theme(
    name="dark",
    window_bg="#1e1e1e",
    panel_bg="#252526",
    card_bg="#2d2d30",
    input_bg="#1e1e1e",
    table_alt_bg="#242426",
    segment_bg="#1e1e1e",
    border="#3a3a3d",
    border_hover="#525257",
    divider="#333337",
    text="#f0f0f0",
    text_secondary="#c8c8cc",
    text_muted="#96969a",
    accent="#2b7cd3",
    accent_hover="#3588e0",
    accent_pressed="#2368b3",
    btn_bg="#323236",
    btn_hover="#3e3e42",
    btn_pressed="#29292c",
    disabled_bg="#262629",
    disabled_text="#76767a",
    on_bg="#2e7d52",
    on_hover="#368f5e",
    on_pressed="#256643",
    on_text="#f2fbf6",
    on_disabled_bg="#254836",
    on_disabled_text="#9ecbb2",
    error_bg="#3a2224",
    error_border="#8c3b40",
    error_text="#f5c6c9",
    status_ok="#4caf7a",
    status_warn="#d49b38",
    status_error="#d95c5c",
    status_neutral="#7a7a80",
    scroll_handle="#45454a",
    scroll_hover="#5a5a60",
)

LIGHT_THEME = Theme(
    name="light",
    window_bg="#f3f3f3",
    panel_bg="#ffffff",
    card_bg="#fafafa",
    input_bg="#ffffff",
    table_alt_bg="#f6f6f7",
    segment_bg="#ededef",
    border="#dcdcdc",
    border_hover="#b8b8bc",
    divider="#e6e6e8",
    text="#1f1f1f",
    text_secondary="#424245",
    text_muted="#66666a",
    accent="#2b7cd3",
    accent_hover="#226ab8",
    accent_pressed="#1c589a",
    btn_bg="#f7f7f7",
    btn_hover="#eaeaea",
    btn_pressed="#dddddd",
    disabled_bg="#f0f0f2",
    disabled_text="#8a8a90",
    on_bg="#267a4d",
    on_hover="#1f6841",
    on_pressed="#195535",
    on_text="#ffffff",
    on_disabled_bg="#dff1e7",
    on_disabled_text="#1e5f3c",
    error_bg="#fdecec",
    error_border="#d97c7c",
    error_text="#8a2222",
    status_ok="#2e8b57",
    status_warn="#c4841d",
    status_error="#c63d3d",
    status_neutral="#8a8a90",
    scroll_handle="#c8c8cc",
    scroll_hover="#a8a8ae",
)


def get_theme(is_dark: bool) -> Theme:
    return DARK_THEME if is_dark else LIGHT_THEME


def status_color(theme: Theme, level: str) -> str:
    return {
        "ok": theme.status_ok,
        "warn": theme.status_warn,
        "error": theme.status_error,
    }.get(level, theme.status_neutral)


def build_stylesheet(t: Theme) -> str:
    """Sinh chuỗi Qt Style Sheet thuần PyQt6 từ một đối tượng Theme duy nhất."""
    return f"""
QMainWindow, QWidget#scrollContent {{
    background-color: {t.window_bg};
    color: {t.text};
    font-family: "Segoe UI", sans-serif;
    font-size: 13px;
}}

QScrollArea#mainScroll {{
    background-color: {t.window_bg};
    border: none;
}}

QLabel {{
    color: {t.text};
    background-color: transparent;
}}

QFrame#topHeaderBar {{
    background-color: {t.panel_bg};
    border: none;
    border-bottom: 1px solid {t.border};
    border-radius: 0px;
}}

QLabel#headerSchool {{
    color: {t.text_muted};
    font-size: 11px;
    font-weight: 500;
}}

QLabel#headerCourse {{
    color: {t.text};
    font-size: 14px;
    font-weight: 600;
}}

QLabel#headerStudentName {{
    color: {t.text};
    font-size: 13px;
    font-weight: 600;
}}

QLabel#headerStudentId {{
    color: {t.text_muted};
    font-family: "Cascadia Mono", "Consolas", monospace;
    font-size: 11px;
}}

QLabel#muted {{
    color: {t.text_muted};
    font-size: 12px;
}}

QLabel#sectionTitle {{
    font-size: 13px;
    font-weight: 700;
}}

QLabel#metricTitle {{
    color: {t.text_muted};
    font-size: 11px;
    font-weight: 600;
}}

QLabel#metricValue {{
    color: {t.text};
    font-size: 17px;
    font-weight: 700;
}}

QLabel#deviceName {{
    font-size: 14px;
    font-weight: 700;
}}

QLabel#deviceState {{
    font-size: 11px;
    font-weight: 700;
    padding: 2px 8px;
    border-radius: 4px;
    background-color: {t.segment_bg};
    border: 1px solid {t.border};
    color: {t.text_muted};
}}

QLabel#deviceState[active="true"] {{
    background-color: {t.on_disabled_bg};
    border: 1px solid {t.on_bg};
    color: {t.on_disabled_text};
}}

QLabel#deviceReason {{
    color: {t.text_secondary};
    font-size: 12px;
}}

QFrame#panel {{
    background-color: {t.panel_bg};
    border: 1px solid {t.border};
    border-radius: 8px;
}}

QFrame#deviceCard {{
    background-color: {t.card_bg};
    border: 1px solid {t.border};
    border-radius: 6px;
}}

QFrame#deviceCard:hover {{
    border: 1px solid {t.border_hover};
}}

QFrame#divider {{
    background-color: {t.divider};
    border: none;
}}

QFrame#errorBanner {{
    background-color: {t.error_bg};
    border: 1px solid {t.error_border};
    border-radius: 6px;
}}

QLabel#errorText {{
    color: {t.error_text};
    font-size: 12px;
    font-weight: 600;
}}

QPushButton {{
    background-color: {t.btn_bg};
    border: 1px solid {t.border};
    border-radius: 5px;
    color: {t.text};
    font-size: 12px;
    font-weight: 600;
    padding: 4px 12px;
}}

QPushButton:hover {{
    background-color: {t.btn_hover};
    border-color: {t.border_hover};
}}

QPushButton:pressed {{
    background-color: {t.btn_pressed};
}}

QPushButton:disabled {{
    background-color: {t.disabled_bg};
    border-color: {t.border};
    color: {t.disabled_text};
}}

QPushButton#primaryBtn {{
    background-color: {t.accent};
    border: 1px solid {t.accent};
    color: #ffffff;
}}

QPushButton#primaryBtn:hover {{
    background-color: {t.accent_hover};
    border-color: {t.accent_hover};
}}

QPushButton#primaryBtn:pressed {{
    background-color: {t.accent_pressed};
}}

QPushButton#compactBtn {{
    font-size: 11px;
    padding: 2px 9px;
}}

QFrame#modeSwitch {{
    background-color: {t.segment_bg};
    border: 1px solid {t.border};
    border-radius: 5px;
}}

QPushButton#modeBtn {{
    background-color: transparent;
    border: none;
    border-radius: 4px;
    color: {t.text_muted};
    font-size: 11px;
    font-weight: 600;
    padding: 2px 8px;
}}

QPushButton#modeBtn:hover {{
    color: {t.text};
}}

QPushButton#modeBtn:checked {{
    background-color: {t.accent};
    color: #ffffff;
}}

QPushButton#deviceToggle {{
    font-size: 13px;
    font-weight: 600;
    border-radius: 5px;
    padding: 4px 12px;
}}

QPushButton#deviceToggle:checked {{
    background-color: {t.on_bg};
    border: 1px solid {t.on_bg};
    color: {t.on_text};
}}

QPushButton#deviceToggle:hover:checked {{
    background-color: {t.on_hover};
}}

QPushButton#deviceToggle:pressed:checked {{
    background-color: {t.on_pressed};
}}

QPushButton#deviceToggle:checked:disabled {{
    background-color: {t.on_disabled_bg};
    border: 1px solid {t.on_bg};
    color: {t.on_disabled_text};
}}

QFrame#stepperBox {{
    background-color: {t.input_bg};
    border: 1px solid {t.border};
    border-radius: 5px;
}}

QFrame#stepperBox:hover {{
    border-color: {t.border_hover};
}}

QDoubleSpinBox#stepperInput, QSpinBox#stepperInput {{
    background-color: transparent;
    border: none;
    color: {t.text};
    font-size: 12px;
    font-weight: 600;
    padding: 0px 4px;
}}

QPushButton#stepBtn {{
    background-color: {t.btn_bg};
    border: none;
    border-radius: 3px;
    color: {t.text};
    font-size: 14px;
    font-weight: 700;
    padding: 0px;
}}

QPushButton#stepBtn:hover {{
    background-color: {t.btn_hover};
}}

QPushButton#stepBtn:pressed {{
    background-color: {t.btn_pressed};
}}

QTableWidget#forecastTable {{
    background-color: {t.input_bg};
    alternate-background-color: {t.table_alt_bg};
    color: {t.text};
    border: 1px solid {t.border};
    border-radius: 5px;
    font-size: 12px;
}}

QTableWidget#forecastTable::item {{
    border-bottom: 1px solid {t.divider};
    padding: 0px 6px;
}}

QHeaderView::section {{
    background-color: {t.panel_bg};
    color: {t.text_secondary};
    border: none;
    border-bottom: 1px solid {t.border};
    padding: 4px 6px;
    font-size: 11px;
    font-weight: 700;
}}

QPlainTextEdit#logView {{
    background-color: {t.input_bg};
    color: {t.text_secondary};
    border: 1px solid {t.border};
    border-radius: 5px;
    padding: 4px 6px;
    font-family: "Cascadia Mono", "Consolas", monospace;
    font-size: 11px;
}}

QStatusBar {{
    background-color: {t.panel_bg};
    border-top: 1px solid {t.border};
    color: {t.text_secondary};
    font-size: 11px;
}}

QStatusBar::item {{
    border: none;
}}

QScrollBar:vertical {{
    background-color: {t.input_bg};
    width: 8px;
    margin: 2px;
    border-radius: 4px;
}}

QScrollBar::handle:vertical {{
    background-color: {t.scroll_handle};
    min-height: 24px;
    border-radius: 4px;
}}

QScrollBar::handle:vertical:hover {{
    background-color: {t.scroll_hover};
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}

QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: none;
}}

QScrollBar:horizontal {{
    background-color: {t.input_bg};
    height: 8px;
    margin: 2px;
    border-radius: 4px;
}}

QScrollBar::handle:horizontal {{
    background-color: {t.scroll_handle};
    min-width: 24px;
    border-radius: 4px;
}}

QScrollBar::handle:horizontal:hover {{
    background-color: {t.scroll_hover};
}}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0px;
}}

QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
    background: none;
}}
"""
