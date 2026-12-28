"""Các widget giao diện PyQt6 gọn nhẹ: LedDot, Stepper, DeviceCard, ForecastTable, StatusItem."""

from __future__ import annotations

from collections.abc import Sequence

from PyQt6.QtCore import QLocale, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QAbstractSpinBox,
    QDoubleSpinBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.models import ForecastHour
from app.ui.theme import LED_COLORS

C_LOCALE = QLocale(QLocale.Language.C)


def _repolish(widget: QWidget) -> None:
    style = widget.style()
    if style is not None:
        style.unpolish(widget)
        style.polish(widget)


class LedDot(QWidget):
    """Chấm tròn phẳng hiển thị trạng thái LED/kết nối (đặc khi BẬT, viền rỗng khi TẮT)."""

    def __init__(self, hex_color: str, size: int = 12, filled: bool = False) -> None:
        super().__init__()
        self._color = QColor(hex_color)
        self._filled = filled
        self.setFixedSize(size, size)

    def set_state(self, filled: bool, hex_color: str | None = None) -> None:
        if hex_color is not None:
            self._color = QColor(hex_color)
        self._filled = bool(filled)
        self.update()

    def paintEvent(self, event) -> None:  # type: ignore[override]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(1.5, 1.5, self.width() - 3.0, self.height() - 3.0)
        if self._filled:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(self._color)
        else:
            painter.setPen(QPen(self._color, 1.8))
            painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(rect)


class StatusItem(QWidget):
    """Một mục trạng thái nhỏ (chấm màu + nhãn) đặt trên thanh QStatusBar."""

    def __init__(self, text: str, dot_color: str) -> None:
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 0, 6, 0)
        layout.setSpacing(6)

        self._dot = LedDot(dot_color, size=9, filled=True)
        self._label = QLabel(text)
        layout.addWidget(self._dot, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(self._label, 0, Qt.AlignmentFlag.AlignVCenter)

    def text(self) -> str:
        return self._label.text()

    def set_status(self, text: str, dot_color: str) -> None:
        self._label.setText(text)
        self._dot.set_state(True, dot_color)


class MetricCell(QWidget):
    """Một ô số liệu thời tiết nằm trong thanh thời tiết phẳng."""

    def __init__(self, title: str, value: str = "--", subtitle: str = "") -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 6, 12, 6)
        layout.setSpacing(2)

        self._title = QLabel(title)
        self._title.setObjectName("metricTitle")
        self._value = QLabel(value)
        self._value.setObjectName("metricValue")
        self._subtitle = QLabel(subtitle)
        self._subtitle.setObjectName("muted")
        self._subtitle.setWordWrap(True)

        layout.addWidget(self._title)
        layout.addWidget(self._value)
        layout.addWidget(self._subtitle)

    def set_value(self, value: str, subtitle: str | None = None) -> None:
        self._value.setText(value)
        if subtitle is not None:
            self._subtitle.setText(subtitle)


class Stepper(QFrame):
    """Ô nhập ngưỡng dùng QLocale.C (dấu chấm thập phân) kèm hai nút − / + rõ nét."""

    def __init__(self, spinbox: QDoubleSpinBox | QSpinBox) -> None:
        super().__init__()
        self.spinbox = spinbox
        self.setObjectName("stepperBox")
        self.setFixedHeight(28)
        self.setFixedWidth(134)

        spinbox.setObjectName("stepperInput")
        spinbox.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        spinbox.setLocale(C_LOCALE)
        spinbox.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.minus_btn = QPushButton("−")
        self.minus_btn.setObjectName("stepBtn")
        self.minus_btn.setFixedSize(24, 24)
        self.minus_btn.setAutoRepeat(True)
        self.minus_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.minus_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.minus_btn.clicked.connect(spinbox.stepDown)

        self.plus_btn = QPushButton("+")
        self.plus_btn.setObjectName("stepBtn")
        self.plus_btn.setFixedSize(24, 24)
        self.plus_btn.setAutoRepeat(True)
        self.plus_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.plus_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.plus_btn.clicked.connect(spinbox.stepUp)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(2, 1, 2, 1)
        layout.setSpacing(2)
        layout.addWidget(self.minus_btn)
        layout.addWidget(spinbox, 1)
        layout.addWidget(self.plus_btn)


class DeviceCard(QFrame):
    """Thẻ điều khiển độc lập cho 1 thiết bị: chọn Thủ công/Tự động và bật/tắt."""

    toggled = pyqtSignal(str, bool)
    mode_changed = pyqtSignal(str, str)

    def __init__(
        self,
        device_key: str,
        name: str,
        gpio: int,
        led_color: str,
        led_label: str,
        is_curtain: bool = False,
    ) -> None:
        super().__init__()
        self.device_key = device_key
        self._is_curtain = is_curtain
        self._is_on = False
        self._mode = "manual"

        self.setObjectName("deviceCard")
        self.setMinimumHeight(184)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)

        # Hàng 1: chấm LED phẳng + tên thiết bị/GPIO + nhãn trạng thái hiện tại
        top = QHBoxLayout()
        top.setSpacing(10)

        self._led = LedDot(LED_COLORS.get(led_color, "#3b8eea"), size=13, filled=False)

        name_col = QVBoxLayout()
        name_col.setSpacing(1)
        name_lbl = QLabel(name)
        name_lbl.setObjectName("deviceName")
        gpio_lbl = QLabel(f"GPIO {gpio} · {led_label}")
        gpio_lbl.setObjectName("muted")
        name_col.addWidget(name_lbl)
        name_col.addWidget(gpio_lbl)

        self._state_label = QLabel()
        self._state_label.setObjectName("deviceState")
        self._state_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._state_label.setFixedHeight(22)

        top.addWidget(self._led, 0, Qt.AlignmentFlag.AlignVCenter)
        top.addLayout(name_col, 1)
        top.addWidget(self._state_label, 0, Qt.AlignmentFlag.AlignTop)

        # Hàng 2: bộ chọn chế độ riêng của thiết bị (Thủ công | Tự động)
        mode_row = QHBoxLayout()
        mode_row.setSpacing(8)
        mode_caption = QLabel("Chế độ:")
        mode_caption.setObjectName("muted")

        switch = QFrame()
        switch.setObjectName("modeSwitch")
        switch.setFixedHeight(26)
        sw_layout = QHBoxLayout(switch)
        sw_layout.setContentsMargins(2, 2, 2, 2)
        sw_layout.setSpacing(2)

        self.manual_btn = QPushButton("Thủ công")
        self.manual_btn.setObjectName("modeBtn")
        self.manual_btn.setCheckable(True)
        self.manual_btn.setFixedHeight(20)
        self.manual_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.manual_btn.clicked.connect(lambda: self._emit_mode("manual"))

        self.auto_btn = QPushButton("Tự động")
        self.auto_btn.setObjectName("modeBtn")
        self.auto_btn.setCheckable(True)
        self.auto_btn.setFixedHeight(20)
        self.auto_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.auto_btn.clicked.connect(lambda: self._emit_mode("auto"))

        sw_layout.addWidget(self.manual_btn)
        sw_layout.addWidget(self.auto_btn)

        mode_row.addWidget(mode_caption)
        mode_row.addWidget(switch)
        mode_row.addStretch(1)

        # Hàng 3: giải thích điều kiện thời tiết / luật tự động
        self._reason_label = QLabel("Chưa có dữ liệu thời tiết.")
        self._reason_label.setObjectName("deviceReason")
        self._reason_label.setWordWrap(True)
        self._reason_label.setAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop
        )
        self._reason_label.setMinimumHeight(32)

        # Hàng 4: nút bật/tắt thủ công (bị khóa khi thiết bị ở chế độ Tự động)
        self.toggle_btn = QPushButton()
        self.toggle_btn.setObjectName("deviceToggle")
        self.toggle_btn.setCheckable(True)
        self.toggle_btn.setFixedHeight(36)
        self.toggle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.toggle_btn.clicked.connect(self._on_toggle_clicked)

        layout.addLayout(top)
        layout.addLayout(mode_row)
        layout.addWidget(self._reason_label)
        layout.addStretch(1)
        layout.addWidget(self.toggle_btn)

        self.set_mode("manual")
        self.set_state(False)

    @property
    def is_on(self) -> bool:
        return self._is_on

    @property
    def mode(self) -> str:
        return self._mode

    def _emit_mode(self, next_mode: str) -> None:
        self.set_mode(next_mode)
        self.mode_changed.emit(self.device_key, next_mode)

    def _on_toggle_clicked(self, checked: bool) -> None:
        self.toggled.emit(self.device_key, bool(checked))

    def _state_text(self) -> str:
        if self._is_curtain:
            return "ĐÓNG" if self._is_on else "MỞ"
        return "BẬT" if self._is_on else "TẮT"

    def _button_text(self) -> str:
        if self._mode == "auto":
            return f"Tự động: {self._state_text()}"
        if self._is_curtain:
            return "Mở rèm" if self._is_on else "Đóng rèm"
        return "Tắt" if self._is_on else "Bật"

    def _refresh_button(self) -> None:
        is_manual = self._mode == "manual"
        self.toggle_btn.blockSignals(True)
        self.toggle_btn.setChecked(self._is_on)
        self.toggle_btn.setEnabled(is_manual)
        self.toggle_btn.setText(self._button_text())
        self.toggle_btn.blockSignals(False)
        self.toggle_btn.setToolTip(
            "Nhấn để bật/tắt thủ công"
            if is_manual
            else "Đang ở chế độ Tự động — chuyển sang Thủ công để điều khiển trực tiếp"
        )

    def set_state(self, is_on: bool) -> None:
        self._is_on = bool(is_on)
        self._led.set_state(self._is_on)
        self._state_label.setText(self._state_text())
        self._state_label.setProperty("active", "true" if self._is_on else "false")
        _repolish(self._state_label)
        self._refresh_button()

    def set_mode(self, mode: str) -> None:
        self._mode = "auto" if mode == "auto" else "manual"
        is_manual = self._mode == "manual"
        self.manual_btn.blockSignals(True)
        self.auto_btn.blockSignals(True)
        self.manual_btn.setChecked(is_manual)
        self.auto_btn.setChecked(not is_manual)
        self.manual_btn.blockSignals(False)
        self.auto_btn.blockSignals(False)
        self._refresh_button()

    def set_reason(self, reason: str) -> None:
        self._reason_label.setText(reason)


class ForecastTable(QTableWidget):
    """Bảng dự báo 12 giờ tới; tự giãn đều chiều cao dòng khi cửa sổ phóng to."""

    def __init__(self) -> None:
        super().__init__(0, 5)
        self.setObjectName("forecastTable")
        headers = ["Giờ", "Nhiệt độ", "Mưa", "Độ ẩm", "Trạng thái"]
        self.setHorizontalHeaderLabels(headers)
        for col in range(len(headers)):
            item = self.horizontalHeaderItem(col)
            if item is not None:
                align = (
                    Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
                    if col == 4
                    else Qt.AlignmentFlag.AlignCenter
                )
                item.setTextAlignment(align)

        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAlternatingRowColors(True)
        self.setShowGrid(False)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        v_header = self.verticalHeader()
        if v_header is not None:
            v_header.setVisible(False)
            v_header.setDefaultSectionSize(30)
            v_header.setMinimumSectionSize(30)

        h_header = self.horizontalHeader()
        if h_header is not None:
            h_header.setFixedHeight(30)
            for col in range(4):
                h_header.setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
            h_header.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)

        self.setMinimumHeight(212)

    def _sync_row_heights(self) -> None:
        rows = self.rowCount()
        if rows <= 0:
            return
        viewport = self.viewport()
        avail = viewport.height() if viewport is not None else 0
        if avail <= 0:
            return
        if avail >= rows * 30:
            row_h = max(30, avail // rows)
        else:
            # Chọn chiều cao hàng vừa khít vùng hiển thị để không cắt đôi hàng cuối
            visible = max(1, avail // 30)
            row_h = max(30, avail // visible)
        for row in range(rows):
            self.setRowHeight(row, row_h)

    def resizeEvent(self, event) -> None:  # type: ignore[override]
        super().resizeEvent(event)
        self._sync_row_heights()

    def update_forecast(self, items: Sequence[ForecastHour]) -> None:
        self.setRowCount(len(items))
        for row, item in enumerate(items):
            hhmm = item.time.split("T")[-1][:5] if "T" in item.time else item.time
            cells = [
                hhmm,
                f"{item.temp_c:.1f}°C",
                f"{item.rain_prob}%",
                f"{item.humidity}%",
                item.condition,
            ]
            for col, text in enumerate(cells):
                cell = QTableWidgetItem(text)
                align = (
                    Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
                    if col == 4
                    else Qt.AlignmentFlag.AlignCenter
                )
                cell.setTextAlignment(align)
                self.setItem(row, col, cell)
        self._sync_row_heights()
