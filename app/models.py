"""Các kiểu dữ liệu bất biến (dataclass) dùng chung giữa dịch vụ và giao diện."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any

from app.config import DEFAULT_THRESHOLDS, DEVICE_KEYS

VALID_MODES = ("manual", "auto")


def _to_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        return value.strip().lower() in ("true", "1", "on", "yes")
    return False


def _to_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value) if value is not None else default
    except (TypeError, ValueError):
        return default


def _to_int(value: Any, default: int = 0) -> int:
    try:
        return int(round(float(value))) if value is not None else default
    except (TypeError, ValueError):
        return default


def _clean_mode(value: Any) -> str:
    mode = str(value).strip().lower() if value is not None else "manual"
    return mode if mode in VALID_MODES else "manual"


@dataclass(frozen=True)
class DeviceState:
    """Trạng thái BẬT/TẮT của 4 thiết bị (tương ứng GPIO 4, 5, 6, 7 trên ESP32-S3)."""

    fan: bool = False
    dehumidifier: bool = False
    light: bool = False
    curtain: bool = False

    def to_dict(self) -> dict[str, bool]:
        return {key: getattr(self, key) for key in DEVICE_KEYS}

    @classmethod
    def from_dict(cls, raw: dict[str, Any] | None) -> DeviceState:
        data = raw if isinstance(raw, dict) else {}
        return cls(**{key: _to_bool(data.get(key, False)) for key in DEVICE_KEYS})

    def get(self, key: str) -> bool:
        if key not in DEVICE_KEYS:
            raise KeyError(f"Thiết bị không hợp lệ: {key!r}")
        return bool(getattr(self, key))

    def with_value(self, key: str, enabled: bool) -> DeviceState:
        if key not in DEVICE_KEYS:
            raise KeyError(f"Thiết bị không hợp lệ: {key!r}")
        return replace(self, **{key: bool(enabled)})


@dataclass(frozen=True)
class DeviceModes:
    """Chế độ hoạt động độc lập (manual/auto) cho từng thiết bị."""

    fan: str = "manual"
    dehumidifier: str = "manual"
    light: str = "manual"
    curtain: str = "manual"

    def to_dict(self) -> dict[str, str]:
        return {key: getattr(self, key) for key in DEVICE_KEYS}

    @classmethod
    def from_dict(cls, raw: dict[str, Any] | None) -> DeviceModes:
        # Dữ liệu Firebase cũ chưa có `device_modes` sẽ tự mặc định về `manual`
        data = raw if isinstance(raw, dict) else {}
        return cls(**{key: _clean_mode(data.get(key, "manual")) for key in DEVICE_KEYS})

    def get(self, key: str) -> str:
        if key not in DEVICE_KEYS:
            raise KeyError(f"Thiết bị không hợp lệ: {key!r}")
        return str(getattr(self, key))

    def with_mode(self, key: str, mode: str) -> DeviceModes:
        if key not in DEVICE_KEYS:
            raise KeyError(f"Thiết bị không hợp lệ: {key!r}")
        return replace(self, **{key: _clean_mode(mode)})

    @classmethod
    def all_with(cls, mode: str) -> DeviceModes:
        clean = _clean_mode(mode)
        return cls(**{key: clean for key in DEVICE_KEYS})


@dataclass(frozen=True)
class Thresholds:
    """Ngưỡng thời tiết để kích hoạt tự động cho từng thiết bị."""

    fan_apparent_temp_c: float = DEFAULT_THRESHOLDS["fan_apparent_temp_c"]
    fan_temp_c: float = DEFAULT_THRESHOLDS["fan_temp_c"]
    dehumidifier_humidity_pct: float = DEFAULT_THRESHOLDS["dehumidifier_humidity_pct"]
    light_cloud_cover_pct: float = DEFAULT_THRESHOLDS["light_cloud_cover_pct"]
    curtain_rain_prob_pct: float = DEFAULT_THRESHOLDS["curtain_rain_prob_pct"]


@dataclass(frozen=True)
class ForecastHour:
    """Một dòng dự báo theo giờ trong bảng 12 giờ tới."""

    time: str
    temp_c: float
    rain_prob: int
    humidity: int
    weather_code: int
    condition: str


@dataclass(frozen=True)
class WeatherData:
    """Dữ liệu thời tiết hiện tại kèm danh sách dự báo 12 giờ tiếp theo."""

    temp_c: float = 0.0
    apparent_temp_c: float = 0.0
    humidity: float = 0.0
    precipitation: float = 0.0
    rain: float = 0.0
    showers: float = 0.0
    weather_code: int = 0
    condition: str = "Không rõ"
    cloud_cover: float = 0.0
    is_day: int = 1
    wind_speed: float = 0.0
    wind_gusts: float = 0.0
    pressure_msl: float = 0.0
    next_hour_rain_prob: int = 0
    observed_at: str = ""
    updated_at: str = ""
    forecast: tuple[ForecastHour, ...] = ()

    def to_firebase_dict(self) -> dict[str, Any]:
        return {
            "temp_c": round(float(self.temp_c), 1),
            "apparent_temp_c": round(float(self.apparent_temp_c), 1),
            "humidity": int(round(float(self.humidity))),
            "rain_prob": max(0, min(100, int(round(float(self.next_hour_rain_prob))))),
            "weather_code": int(self.weather_code),
            "updated_at": str(self.updated_at),
        }


@dataclass(frozen=True)
class FirebaseWeather:
    """Khối thời tiết rút gọn lưu trong `/iot_4devices/weather`."""

    temp_c: float = 0.0
    apparent_temp_c: float = 0.0
    humidity: int = 0
    rain_prob: int = 0
    weather_code: int = 0
    updated_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "temp_c": round(float(self.temp_c), 1),
            "apparent_temp_c": round(float(self.apparent_temp_c), 1),
            "humidity": int(self.humidity),
            "rain_prob": int(self.rain_prob),
            "weather_code": int(self.weather_code),
            "updated_at": str(self.updated_at),
        }

    @classmethod
    def from_dict(cls, raw: dict[str, Any] | None) -> FirebaseWeather:
        data = raw if isinstance(raw, dict) else {}
        return cls(
            temp_c=_to_float(data.get("temp_c"), 0.0),
            apparent_temp_c=_to_float(data.get("apparent_temp_c"), 0.0),
            humidity=_to_int(data.get("humidity"), 0),
            rain_prob=_to_int(data.get("rain_prob"), 0),
            weather_code=_to_int(data.get("weather_code"), 0),
            updated_at=str(data.get("updated_at") or ""),
        )


@dataclass(frozen=True)
class FirebaseState:
    """Cấu trúc JSON chia sẻ tại `/iot_4devices` giữa Desktop App và ESP32-S3."""

    devices: DeviceState = field(default_factory=DeviceState)
    device_modes: DeviceModes = field(default_factory=DeviceModes)
    weather: FirebaseWeather = field(default_factory=FirebaseWeather)
    esp32_last_sync: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "devices": self.devices.to_dict(),
            "device_modes": self.device_modes.to_dict(),
            "weather": self.weather.to_dict(),
            "esp32_last_sync": int(self.esp32_last_sync),
        }

    @classmethod
    def from_dict(cls, raw: dict[str, Any] | None) -> FirebaseState:
        data = raw if isinstance(raw, dict) else {}
        return cls(
            devices=DeviceState.from_dict(data.get("devices")),
            device_modes=DeviceModes.from_dict(data.get("device_modes")),
            weather=FirebaseWeather.from_dict(data.get("weather")),
            esp32_last_sync=_to_int(data.get("esp32_last_sync"), 0),
        )
