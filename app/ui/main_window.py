"""Cửa sổ chính PyQt6 điều phối thời tiết, luật tự động theo từng thiết bị và Firebase."""

from __future__ import annotations

import time
from collections.abc import Callable
from datetime import datetime
from typing import Any

from PyQt6.QtCore import QLocale, Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtWidgets import (
    QApplication,
    QDoubleSpinBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from app.config import (
    COURSE_NAME,
    DEVICE_INFO,
    DEVICE_KEYS,
    FACULTY_NAME,
    STUDENT_ID,
    STUDENT_NAME,
    UNIVERSITY_NAME,
    AppConfig,
)
from app.models import DeviceModes, DeviceState, FirebaseState, Thresholds, WeatherData
from app.services.automation import apply_auto_rules, evaluate_device
from app.services.firebase_service import FirebaseService
from app.services.weather_service import WeatherService
from app.ui.theme import build_stylesheet, get_theme, status_color
from app.ui.widgets import (
    C_LOCALE,
    DeviceCard,
    ForecastTable,
    MetricCell,
    StatusItem,
    Stepper,
)

# ESP32 gửi nhịp esp32_last_sync mỗi 10s -> ngưỡng 30s để không nhấp nháy ngoại tuyến giữa các nhịp
ESP32_STALE_SECONDS = 30.0
MAX_LOG_LINES = 200
WINDOW_MIN_WIDTH = 1160
WINDOW_MIN_HEIGHT = 740


class TaskThread(QThread):
    """Chạy các lời gọi HTTP trên luồng nền (QThread) để giao diện PyQt6 không bị đứng."""

    succeeded = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(self, fn: Callable[[], Any], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._fn = fn

    def run(self) -> None:
        try:
            self.succeeded.emit(self._fn())
        except Exception as exc:  # noqa: BLE001 — chuyển toàn bộ lỗi ra banner UI
            self.failed.emit(str(exc))


def format_esp32_status(
    last_sync: int,
    now_ts: float,
    last_changed_ts: float | None,
) -> tuple[str, str]:
    """Đổi mốc `esp32_last_sync` từ Firebase thành nhãn tiếng Việt và mức trạng thái."""
    if last_sync <= 0:
        return ("ESP32-S3: Ngoại tuyến", "neutral")

    if last_sync >= 100_000_000_000:  # Unix epoch milliseconds từ Firebase {.sv: timestamp}
        age = max(0.0, now_ts - last_sync / 1000.0)
        if age <= ESP32_STALE_SECONDS:
            return (f"ESP32-S3: Trực tuyến ({age:.0f}s trước)", "ok")
        return (f"ESP32-S3: Mất đồng bộ ({int(age)}s trước)", "warn")

    if last_sync >= 1_000_000_000:  # Unix epoch seconds
        age = max(0.0, now_ts - float(last_sync))
        if age <= ESP32_STALE_SECONDS:
            return (f"ESP32-S3: Trực tuyến ({age:.0f}s trước)", "ok")
        return (f"ESP32-S3: Mất đồng bộ ({int(age)}s trước)", "warn")

    if last_changed_ts is not None and (now_ts - last_changed_ts) <= ESP32_STALE_SECONDS:
        return (f"ESP32-S3: Trực tuyến (#{last_sync})", "ok")
    return (f"ESP32-S3: Mất đồng bộ (#{last_sync})", "warn")


def _v_divider(height: int | None = None) -> QFrame:
    line = QFrame()
    line.setObjectName("divider")
    line.setFixedWidth(1)
    if height is not None:
        line.setFixedHeight(height)
    else:
        line.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
    return line


class MainWindow(QMainWindow):
    def __init__(
        self,
        config: AppConfig,
        weather_service: WeatherService,
        firebase_service: FirebaseService,
        auto_start: bool = True,
    ) -> None:
        super().__init__()
        self.setLocale(C_LOCALE)
        QLocale.setDefault(C_LOCALE)

        self._config = config
        self._weather_service = weather_service
        self._firebase_service = firebase_service

        self._threads: set[TaskThread] = set()
        self._devices = DeviceState()
        self._modes = DeviceModes()
        self._weather: WeatherData | None = None
        self._last_esp32_raw = 0
        self._last_esp32_changed_ts: float | None = None

        # Chống ghi đè lạc hậu: poll nền bắt đầu trước thao tác tay sẽ bỏ qua phần devices/modes
        self._weather_busy = False
        self._poll_busy = False
        self._pending_writes = 0
        self._write_epoch = 0
        self._is_dark = True

        self._status_levels = {"api": "neutral", "firebase": "neutral", "esp32": "neutral"}

        self.setWindowTitle("Điều khiển 4 thiết bị IoT theo thời tiết")
        self.setMinimumSize(WINDOW_MIN_WIDTH, WINDOW_MIN_HEIGHT)
        self.resize(1280, 800)

        self._weather_timer = QTimer(self)
        self._weather_timer.setInterval(config.weather_refresh_seconds * 1000)
        self._weather_timer.timeout.connect(self.refresh_weather)

        self._poll_timer = QTimer(self)
        self._poll_timer.setInterval(config.firebase_poll_seconds * 1000)
        self._poll_timer.timeout.connect(self.poll_firebase)

        self._threshold_timer = QTimer(self)
        self._threshold_timer.setSingleShot(True)
        self._threshold_timer.setInterval(300)
        self._threshold_timer.timeout.connect(self._on_thresholds_changed)

        self._build_ui()
        self._build_status_bar()
        self._apply_theme()
        self._render_all_cards()

        self.log_event(f"Đã khởi tạo ứng dụng (Firebase: {config.firebase_root_path}).")

        if auto_start:
            self._weather_timer.start()
            self._poll_timer.start()
            self._bootstrap_firebase()

    # ------------------------------------------------------------------
    # Xây dựng giao diện: thanh thông tin học vụ mỏng ở trên cùng + vùng nội dung
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        shell = QWidget(self)
        shell_layout = QVBoxLayout(shell)
        shell_layout.setContentsMargins(0, 0, 0, 0)
        shell_layout.setSpacing(0)

        self.top_header = self._build_academic_header()
        shell_layout.addWidget(self.top_header)

        scroll = QScrollArea(shell)
        scroll.setObjectName("mainScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        content = QWidget()
        content.setObjectName("scrollContent")
        scroll.setWidget(content)
        shell_layout.addWidget(scroll, 1)
        self.setCentralWidget(shell)

        root = QVBoxLayout(content)
        root.setContentsMargins(14, 10, 14, 10)
        root.setSpacing(10)

        root.addWidget(self._build_error_banner())
        root.addWidget(self._build_weather_strip())
        root.addLayout(self._build_workspace(), 4)
        root.addWidget(self._build_log_panel(), 1)

    def _build_academic_header(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("topHeaderBar")
        bar.setFixedHeight(52)

        row = QHBoxLayout(bar)
        row.setContentsMargins(16, 6, 16, 6)
        row.setSpacing(12)

        # Khối trái: trường/khoa + tên môn học
        course_col = QVBoxLayout()
        course_col.setContentsMargins(0, 0, 0, 0)
        course_col.setSpacing(1)
        self.school_label = QLabel(f"{UNIVERSITY_NAME} · {FACULTY_NAME}")
        self.school_label.setObjectName("headerSchool")
        self.course_label = QLabel(f"Môn học: {COURSE_NAME}")
        self.course_label.setObjectName("headerCourse")
        course_col.addWidget(self.school_label)
        course_col.addWidget(self.course_label)

        # Khối sinh viên: họ tên + MSSV
        student_col = QVBoxLayout()
        student_col.setContentsMargins(0, 0, 0, 0)
        student_col.setSpacing(1)
        self.student_name_label = QLabel(STUDENT_NAME)
        self.student_name_label.setObjectName("headerStudentName")
        self.student_name_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        self.student_id_label = QLabel(f"MSSV: {STUDENT_ID}")
        self.student_id_label.setObjectName("headerStudentId")
        self.student_id_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        student_col.addWidget(self.student_name_label)
        student_col.addWidget(self.student_id_label)

        # Nút tiện ích bên phải
        self.refresh_btn = QPushButton("Cập nhật thời tiết")
        self.refresh_btn.setObjectName("primaryBtn")
        self.refresh_btn.setFixedHeight(28)
        self.refresh_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.refresh_btn.clicked.connect(self.refresh_weather)

        self.theme_btn = QPushButton("Giao diện sáng")
        self.theme_btn.setFixedHeight(28)
        self.theme_btn.setMinimumWidth(108)
        self.theme_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.theme_btn.clicked.connect(self._toggle_theme)

        row.addLayout(course_col, 1)
        row.addWidget(_v_divider(height=28), 0, Qt.AlignmentFlag.AlignVCenter)
        row.addLayout(student_col)
        row.addWidget(_v_divider(height=28), 0, Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(self.refresh_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(self.theme_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        return bar

    def _build_error_banner(self) -> QFrame:
        self.error_banner = QFrame()
        self.error_banner.setObjectName("errorBanner")
        row = QHBoxLayout(self.error_banner)
        row.setContentsMargins(12, 6, 10, 6)

        self.error_label = QLabel("")
        self.error_label.setObjectName("errorText")
        self.error_label.setWordWrap(True)

        close_btn = QPushButton("Đóng")
        close_btn.setObjectName("compactBtn")
        close_btn.setFixedHeight(24)
        close_btn.clicked.connect(self.clear_error)

        row.addWidget(self.error_label, 1)
        row.addWidget(close_btn)
        self.error_banner.setVisible(False)
        return self.error_banner

    def _build_weather_strip(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("panel")
        panel.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        metrics_row = QHBoxLayout(panel)
        metrics_row.setContentsMargins(4, 6, 4, 6)
        metrics_row.setSpacing(0)

        self.temp_cell = MetricCell("Nhiệt độ", "--°C", "Cảm nhận --°C")
        self.humidity_cell = MetricCell("Độ ẩm", "--%", "Độ phủ mây --%")
        self.rain_cell = MetricCell("Mưa & Xác suất giờ tới", "--%", "Mưa -- mm · Mưa rào -- mm")
        self.wind_cell = MetricCell("Gió & Áp suất", "-- km/h", "Giật -- km/h · -- hPa")
        self.condition_cell = MetricCell("Thời tiết", "--", "Chưa cập nhật")

        cells = (
            self.temp_cell,
            self.humidity_cell,
            self.rain_cell,
            self.wind_cell,
            self.condition_cell,
        )
        for idx, cell in enumerate(cells):
            metrics_row.addWidget(cell, 1)
            if idx < len(cells) - 1:
                metrics_row.addWidget(_v_divider())
        return panel

    def _build_workspace(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(self._build_devices_panel(), 3)
        row.addLayout(self._build_right_column(), 2)
        return row

    def _build_devices_panel(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("panel")
        vbox = QVBoxLayout(panel)
        vbox.setContentsMargins(14, 10, 14, 12)
        vbox.setSpacing(10)

        header = QHBoxLayout()
        header.setSpacing(8)
        title = QLabel("Thiết bị trong nhà (ESP32-S3 GPIO 4–7)")
        title.setObjectName("sectionTitle")

        self.all_manual_btn = QPushButton("Tất cả thủ công")
        self.all_manual_btn.setObjectName("compactBtn")
        self.all_manual_btn.setFixedHeight(26)
        self.all_manual_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.all_manual_btn.clicked.connect(lambda: self.set_all_modes("manual"))

        self.all_auto_btn = QPushButton("Tất cả tự động")
        self.all_auto_btn.setObjectName("compactBtn")
        self.all_auto_btn.setFixedHeight(26)
        self.all_auto_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.all_auto_btn.clicked.connect(lambda: self.set_all_modes("auto"))

        header.addWidget(title, 1)
        header.addWidget(self.all_manual_btn)
        header.addWidget(self.all_auto_btn)

        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(10)
        grid.setRowStretch(0, 1)
        grid.setRowStretch(1, 1)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)

        self.device_cards: dict[str, DeviceCard] = {}
        for idx, key in enumerate(DEVICE_KEYS):
            info = DEVICE_INFO[key]
            card = DeviceCard(
                device_key=key,
                name=str(info["name"]),
                gpio=int(info["gpio"]),  # type: ignore[arg-type]
                led_color=str(info["led_color"]),
                led_label=str(info["led_label"]),
                is_curtain=bool(info["is_curtain"]),
            )
            card.toggled.connect(self._on_device_toggled)
            card.mode_changed.connect(self.set_device_mode)
            self.device_cards[key] = card
            grid.addWidget(card, idx // 2, idx % 2)

        vbox.addLayout(header)
        vbox.addLayout(grid, 1)
        return panel

    def _build_right_column(self) -> QVBoxLayout:
        col = QVBoxLayout()
        col.setSpacing(10)
        col.addWidget(self._build_thresholds_panel())
        col.addWidget(self._build_forecast_panel(), 1)
        return col

    def _build_thresholds_panel(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("panel")
        panel.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        vbox = QVBoxLayout(panel)
        vbox.setContentsMargins(14, 10, 14, 10)
        vbox.setSpacing(6)

        title = QLabel("Ngưỡng tự động")
        title.setObjectName("sectionTitle")
        vbox.addWidget(title)

        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(5)
        grid.setColumnStretch(0, 1)

        self.fan_apparent_spin = self._make_temp_spin(30.0)
        self.fan_temp_spin = self._make_temp_spin(29.0)
        self.humidity_spin = self._make_pct_spin(75, minimum=20)
        self.cloud_spin = self._make_pct_spin(80)
        self.rain_prob_spin = self._make_pct_spin(60)

        self._steppers: list[Stepper] = []
        rows = [
            ("Quạt (cảm nhận ≥)", self.fan_apparent_spin),
            ("Quạt (nhiệt độ ≥)", self.fan_temp_spin),
            ("Máy hút ẩm (độ ẩm ≥)", self.humidity_spin),
            ("Đèn (độ phủ mây ≥)", self.cloud_spin),
            ("Rèm (xác suất mưa ≥)", self.rain_prob_spin),
        ]
        for row_idx, (caption, spin) in enumerate(rows):
            stepper = Stepper(spin)
            self._steppers.append(stepper)
            label = QLabel(caption)
            label.setObjectName("deviceReason")
            grid.addWidget(label, row_idx, 0, Qt.AlignmentFlag.AlignVCenter)
            grid.addWidget(stepper, row_idx, 1, Qt.AlignmentFlag.AlignRight)
            spin.valueChanged.connect(self._threshold_timer.start)

        vbox.addLayout(grid)
        return panel

    def _make_temp_spin(self, value: float) -> QDoubleSpinBox:
        spin = QDoubleSpinBox()
        spin.setLocale(C_LOCALE)
        spin.setDecimals(1)
        spin.setRange(15.0, 50.0)
        spin.setSingleStep(0.5)
        spin.setSuffix("°C")
        spin.setValue(value)
        return spin

    def _make_pct_spin(self, value: int, minimum: int = 0) -> QSpinBox:
        spin = QSpinBox()
        spin.setLocale(C_LOCALE)
        spin.setRange(minimum, 100)
        spin.setSuffix("%")
        spin.setValue(value)
        return spin

    def _build_forecast_panel(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("panel")
        vbox = QVBoxLayout(panel)
        vbox.setContentsMargins(14, 10, 14, 10)
        vbox.setSpacing(6)

        title = QLabel("Dự báo 12 giờ tới")
        title.setObjectName("sectionTitle")
        self.forecast_table = ForecastTable()

        vbox.addWidget(title)
        vbox.addWidget(self.forecast_table, 1)
        return panel

    def _build_log_panel(self) -> QFrame:
        self.log_panel = QFrame()
        self.log_panel.setObjectName("panel")
        self.log_panel.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )
        self.log_panel.setMinimumHeight(104)
        self.log_panel.setMaximumHeight(196)

        vbox = QVBoxLayout(self.log_panel)
        vbox.setContentsMargins(14, 8, 14, 8)
        vbox.setSpacing(6)

        header = QHBoxLayout()
        header.setSpacing(6)
        title = QLabel("Nhật ký hoạt động")
        title.setObjectName("sectionTitle")

        self.clear_log_btn = QPushButton("Xóa")
        self.clear_log_btn.setObjectName("compactBtn")
        self.clear_log_btn.setFixedHeight(24)
        self.clear_log_btn.setCursor(Qt.CursorShape.PointingHandCursor)

        self.toggle_log_btn = QPushButton("Ẩn")
        self.toggle_log_btn.setObjectName("compactBtn")
        self.toggle_log_btn.setFixedHeight(24)
        self.toggle_log_btn.setCursor(Qt.CursorShape.PointingHandCursor)

        header.addWidget(title)
        header.addStretch(1)
        header.addWidget(self.clear_log_btn)
        header.addWidget(self.toggle_log_btn)

        self.log_view = QPlainTextEdit()
        self.log_view.setObjectName("logView")
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(MAX_LOG_LINES)
        self.log_view.setMinimumHeight(60)
        self.log_view.setMaximumHeight(152)

        self.clear_log_btn.clicked.connect(self.log_view.clear)
        self.toggle_log_btn.clicked.connect(self._toggle_log)

        vbox.addLayout(header)
        vbox.addWidget(self.log_view, 1)
        return self.log_panel

    def _build_status_bar(self) -> None:
        bar = self.statusBar()
        assert bar is not None
        bar.setSizeGripEnabled(False)
        neutral = get_theme(self._is_dark).status_neutral

        self.api_status = StatusItem("Thời tiết: Sẵn sàng", neutral)
        self.firebase_status = StatusItem("Firebase: Sẵn sàng", neutral)
        self.esp32_status = StatusItem("ESP32-S3: Ngoại tuyến", neutral)
        self.sync_info_label = QLabel(
            f"{self._config.latitude:.3f}, {self._config.longitude:.4f} · "
            f"{self._config.firebase_root_path} · Đồng bộ: --:--:--"
        )
        self.sync_info_label.setObjectName("muted")

        bar.addWidget(self.api_status)
        bar.addWidget(_v_divider(height=14))
        bar.addWidget(self.firebase_status)
        bar.addWidget(_v_divider(height=14))
        bar.addWidget(self.esp32_status)
        bar.addPermanentWidget(self.sync_info_label)

    # ------------------------------------------------------------------
    # Giao diện Sáng / Tối, thông báo lỗi, nhật ký & thanh trạng thái
    # ------------------------------------------------------------------
    def _apply_theme(self) -> None:
        theme = get_theme(self._is_dark)
        sheet = build_stylesheet(theme)
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(sheet)
        else:
            self.setStyleSheet(sheet)

        self.theme_btn.setText("Giao diện sáng" if self._is_dark else "Giao diện tối")
        self._set_status("api", self.api_status.text(), self._status_levels["api"])
        self._set_status("firebase", self.firebase_status.text(), self._status_levels["firebase"])
        self._set_status("esp32", self.esp32_status.text(), self._status_levels["esp32"])

    def _toggle_theme(self) -> None:
        self._is_dark = not self._is_dark
        self._apply_theme()

    def _toggle_log(self) -> None:
        show = not self.log_view.isVisible()
        self.log_view.setVisible(show)
        self.log_panel.setMinimumHeight(104 if show else 40)
        self.log_panel.setMaximumHeight(196 if show else 42)
        self.toggle_log_btn.setText("Ẩn" if show else "Hiện")

    def _set_status(self, target: str, text: str, level: str) -> None:
        self._status_levels[target] = level
        color = status_color(get_theme(self._is_dark), level)
        widget = {
            "api": self.api_status,
            "firebase": self.firebase_status,
            "esp32": self.esp32_status,
        }[target]
        widget.set_status(text, color)

    def _touch_sync_clock(self) -> None:
        now_str = datetime.now().strftime("%H:%M:%S")
        self.sync_info_label.setText(
            f"{self._config.latitude:.3f}, {self._config.longitude:.4f} · "
            f"{self._config.firebase_root_path} · Đồng bộ: {now_str}"
        )

    def show_error(self, message: str) -> None:
        self.error_label.setText(message)
        self.error_banner.setVisible(True)
        self.log_event(f"LỖI: {message}")

    def clear_error(self) -> None:
        self.error_banner.setVisible(False)
        self.error_label.setText("")

    def log_event(self, message: str) -> None:
        stamp = datetime.now().strftime("%H:%M:%S")
        self.log_view.appendPlainText(f"[{stamp}] {message}")

    # ------------------------------------------------------------------
    # Chạy tác vụ mạng trên QThread nền
    # ------------------------------------------------------------------
    def _run_async(
        self,
        fn: Callable[[], Any],
        on_ok: Callable[[Any], None] | None = None,
        on_err: Callable[[str], None] | None = None,
        on_done: Callable[[], None] | None = None,
    ) -> None:
        thread = TaskThread(fn, parent=self)
        self._threads.add(thread)

        if on_ok is not None:
            thread.succeeded.connect(on_ok)
        if on_err is not None:
            thread.failed.connect(on_err)

        def _cleanup() -> None:
            self._threads.discard(thread)
            if on_done is not None:
                on_done()
            thread.deleteLater()

        thread.finished.connect(_cleanup)
        thread.start()

    # ------------------------------------------------------------------
    # Đồng bộ trạng thái UI & phân xử Thủ công / Tự động theo từng thiết bị
    # ------------------------------------------------------------------
    def current_thresholds(self) -> Thresholds:
        return Thresholds(
            fan_apparent_temp_c=float(self.fan_apparent_spin.value()),
            fan_temp_c=float(self.fan_temp_spin.value()),
            dehumidifier_humidity_pct=float(self.humidity_spin.value()),
            light_cloud_cover_pct=float(self.cloud_spin.value()),
            curtain_rain_prob_pct=float(self.rain_prob_spin.value()),
        )

    def _render_all_cards(self) -> None:
        for key in DEVICE_KEYS:
            card = self.device_cards[key]
            card.set_mode(self._modes.get(key))
            card.set_state(self._devices.get(key))

    def _render_weather(self, data: WeatherData) -> None:
        self.temp_cell.set_value(f"{data.temp_c:.1f}°C", f"Cảm nhận {data.apparent_temp_c:.1f}°C")
        day_txt = "Ban ngày" if data.is_day else "Ban đêm"
        self.humidity_cell.set_value(f"{data.humidity:.0f}%", f"Mây {data.cloud_cover:.0f}% · {day_txt}")
        self.rain_cell.set_value(
            f"{data.next_hour_rain_prob}%",
            f"Mưa {data.rain:.1f} mm · Mưa rào {data.showers:.1f} mm",
        )
        self.wind_cell.set_value(
            f"{data.wind_speed:.1f} km/h",
            f"Giật {data.wind_gusts:.1f} km/h · {data.pressure_msl:.0f} hPa",
        )
        hhmmss = data.updated_at.split("T")[-1][:8] if "T" in data.updated_at else data.updated_at
        self.condition_cell.set_value(data.condition, f"WMO {data.weather_code} · {hhmmss}")
        self.forecast_table.update_forecast(data.forecast)

        thresholds = self.current_thresholds()
        for key in DEVICE_KEYS:
            _, reason = evaluate_device(key, data, thresholds)
            self.device_cards[key].set_reason(reason)

    def _update_esp32_status(self, last_sync: int) -> None:
        now_ts = time.time()
        if last_sync != self._last_esp32_raw and last_sync > 0:
            self._last_esp32_raw = last_sync
            self._last_esp32_changed_ts = now_ts
        label, level = format_esp32_status(last_sync, now_ts, self._last_esp32_changed_ts)
        self._set_status("esp32", label, level)

    def _bootstrap_firebase(self) -> None:
        self._write_epoch += 1
        self._pending_writes += 1
        self._set_status("firebase", "Firebase: Đang kết nối", "neutral")

        def _on_ok(state: FirebaseState) -> None:
            self._devices = state.devices
            self._modes = state.device_modes
            self._render_all_cards()
            self._update_esp32_status(state.esp32_last_sync)
            self._set_status("firebase", "Firebase: Đã kết nối", "ok")
            self._touch_sync_clock()
            self.log_event("Đã đồng bộ trạng thái ban đầu từ Firebase.")

        def _on_done() -> None:
            self._pending_writes = max(0, self._pending_writes - 1)
            self.refresh_weather()

        self._run_async(
            self._firebase_service.init_if_missing,
            on_ok=_on_ok,
            on_err=self._on_firebase_error,
            on_done=_on_done,
        )

    def refresh_weather(self) -> None:
        if self._weather_busy:
            return
        self._weather_busy = True
        self.refresh_btn.setEnabled(False)
        self._set_status("api", "Thời tiết: Đang tải", "neutral")

        def _on_err(msg: str) -> None:
            self._set_status("api", "Thời tiết: Lỗi", "error")
            self.show_error(msg)

        def _on_done() -> None:
            self._weather_busy = False
            self.refresh_btn.setEnabled(True)

        self._run_async(
            self._weather_service.fetch_weather,
            on_ok=self.apply_weather_data,
            on_err=_on_err,
            on_done=_on_done,
        )

    def apply_weather_data(self, data: WeatherData) -> None:
        self._weather = data
        self._set_status("api", "Thời tiết: Trực tiếp", "ok")
        self._render_weather(data)
        self.log_event(
            f"Đã cập nhật thời tiết: {data.temp_c:.1f}°C, độ ẩm {data.humidity:.0f}%, "
            f"{data.condition}, mưa giờ tới {data.next_hour_rain_prob}%."
        )
        self._run_async(
            lambda: self._firebase_service.update_weather(data),
            on_ok=lambda _: self._on_firebase_ok(),
            on_err=self._on_firebase_error,
        )
        self._evaluate_auto_devices(force_sync=False)

    def _on_device_toggled(self, key: str, enabled: bool) -> None:
        if self._modes.get(key) != "manual":
            return
        # Cập nhật UI lạc quan ngay lập tức; chỉ hoàn tác nếu ghi Firebase thất bại
        prev_state = self._devices.get(key)
        self._devices = self._devices.with_value(key, enabled)
        self.device_cards[key].set_state(enabled)
        self._write_epoch += 1
        click_epoch = self._write_epoch
        self._pending_writes += 1

        info = DEVICE_INFO[key]
        state_word = ("ĐÓNG" if enabled else "MỞ") if info["is_curtain"] else ("BẬT" if enabled else "TẮT")
        self.log_event(f"Thủ công: {info['name']} → {state_word}")

        def _on_toggle_err(msg: str) -> None:
            if self._write_epoch == click_epoch:
                self._devices = self._devices.with_value(key, prev_state)
                self.device_cards[key].set_state(prev_state)
                self.log_event(f"Hoàn tác {info['name']} do không gửi được lên Firebase.")
            self._on_firebase_error(msg)

        # Chỉ gửi 1 HTTP PUT tối giản tới /iot_4devices/devices/{key}.json trên Session Keep-Alive
        self._run_async(
            lambda: self._firebase_service.put_device(key, enabled),
            on_ok=lambda _: self._on_firebase_ok(),
            on_err=_on_toggle_err,
            on_done=self._dec_pending_writes,
        )

    def set_device_mode(self, key: str, mode: str) -> None:
        """Chuyển chế độ Thủ công/Tự động độc lập cho đúng 1 thiết bị."""
        next_mode = "auto" if mode == "auto" else "manual"
        if self._modes.get(key) == next_mode:
            return

        self._modes = self._modes.with_mode(key, next_mode)
        self.device_cards[key].set_mode(next_mode)
        name = DEVICE_INFO[key]["name"]

        if next_mode == "manual":
            self._write_epoch += 1
            self._pending_writes += 1
            self.log_event(f"Chế độ {name} → Thủ công (giữ nguyên trạng thái hiện tại).")
            self._run_async(
                lambda: self._firebase_service.patch_device_mode(key, "manual"),
                on_ok=lambda _: self._on_firebase_ok(),
                on_err=self._on_firebase_error,
                on_done=self._dec_pending_writes,
            )
            return

        self.log_event(f"Chế độ {name} → Tự động.")
        if self._weather is not None:
            self._evaluate_auto_devices(force_sync=True)
        else:
            self._write_epoch += 1
            self._pending_writes += 1
            self._run_async(
                lambda: self._firebase_service.patch_device_mode(key, "auto"),
                on_ok=lambda _: self._on_firebase_ok(),
                on_err=self._on_firebase_error,
                on_done=self._dec_pending_writes,
            )

    def set_all_modes(self, mode: str) -> None:
        """Nút tiện ích chuyển cả 4 thiết bị cùng lúc sang Thủ công hoặc Tự động."""
        next_mode = "auto" if mode == "auto" else "manual"
        self._modes = DeviceModes.all_with(next_mode)
        for key in DEVICE_KEYS:
            self.device_cards[key].set_mode(next_mode)

        if next_mode == "manual":
            self._write_epoch += 1
            self._pending_writes += 1
            self.log_event("Đã chuyển tất cả thiết bị → Thủ công.")
            self._run_async(
                lambda: self._firebase_service.sync_devices_and_modes(self._devices, self._modes),
                on_ok=lambda _: self._on_firebase_ok(),
                on_err=self._on_firebase_error,
                on_done=self._dec_pending_writes,
            )
            return

        self.log_event("Đã chuyển tất cả thiết bị → Tự động.")
        if self._weather is not None:
            self._evaluate_auto_devices(force_sync=True)
        else:
            self._write_epoch += 1
            self._pending_writes += 1
            self._run_async(
                lambda: self._firebase_service.sync_devices_and_modes(self._devices, self._modes),
                on_ok=lambda _: self._on_firebase_ok(),
                on_err=self._on_firebase_error,
                on_done=self._dec_pending_writes,
            )

    def _on_thresholds_changed(self) -> None:
        if self._weather is None:
            return
        self._evaluate_auto_devices(force_sync=False)

    def _evaluate_auto_devices(self, force_sync: bool) -> None:
        if self._weather is None:
            return
        next_devices, reasons = apply_auto_rules(
            self._devices, self._modes, self._weather, self.current_thresholds()
        )
        for key, reason in reasons.items():
            self.device_cards[key].set_reason(reason)

        if next_devices == self._devices and not force_sync:
            return

        self._devices = next_devices
        self._render_all_cards()
        self._write_epoch += 1
        self._pending_writes += 1
        self.log_event(f"Tự động đồng bộ thiết bị: {self._devices.to_dict()}")

        devices_snapshot = self._devices
        modes_snapshot = self._modes
        self._run_async(
            lambda: self._firebase_service.sync_devices_and_modes(
                devices_snapshot, modes_snapshot
            ),
            on_ok=lambda _: self._on_firebase_ok(),
            on_err=self._on_firebase_error,
            on_done=self._dec_pending_writes,
        )

    def poll_firebase(self) -> None:
        if self._poll_busy:
            return
        self._poll_busy = True
        poll_epoch = self._write_epoch

        def _on_ok(state: FirebaseState) -> None:
            self._on_firebase_ok()
            self._update_esp32_status(state.esp32_last_sync)
            if self._pending_writes > 0 or poll_epoch != self._write_epoch:
                return
            if state.device_modes != self._modes or state.devices != self._devices:
                self._modes = state.device_modes
                self._devices = state.devices
                self._render_all_cards()
                self.log_event("Đã nhận cập nhật mới từ Firebase.")

        def _on_done() -> None:
            self._poll_busy = False

        self._run_async(
            self._firebase_service.fetch_state,
            on_ok=_on_ok,
            on_err=self._on_firebase_error,
            on_done=_on_done,
        )

    def _dec_pending_writes(self) -> None:
        self._pending_writes = max(0, self._pending_writes - 1)

    def _on_firebase_ok(self) -> None:
        self._set_status("firebase", "Firebase: Đã kết nối", "ok")
        self._touch_sync_clock()

    def _on_firebase_error(self, message: str) -> None:
        self._set_status("firebase", "Firebase: Lỗi", "error")
        self.show_error(message)

    def closeEvent(self, event) -> None:  # type: ignore[override]
        self._weather_timer.stop()
        self._poll_timer.stop()
        self._threshold_timer.stop()
        for thread in list(self._threads):
            thread.wait(1500)
        self._firebase_service.close()
        super().closeEvent(event)
