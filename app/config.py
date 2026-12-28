"""Cấu hình ứng dụng: hằng số, tọa độ, thiết bị và đọc file .env."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

# Thông tin trường, khoa, môn học và sinh viên hiển thị trên thanh đầu cửa sổ
UNIVERSITY_NAME = "Trường ĐH Sư phạm Kỹ thuật TP.HCM"
FACULTY_NAME = "Khoa Điện - Điện tử"
COURSE_NAME = "Cơ sở và Ứng dụng IoT (ITFA436064)"
STUDENT_NAME = "Phan Nhật Huy"
STUDENT_ID = "24119138"

DEVICE_KEYS = ("fan", "dehumidifier", "light", "curtain")

# Ánh xạ 4 thiết bị giữa giao diện PyQt6, Firebase /iot_4devices/devices và GPIO 4-7 trên ESP32-S3
DEVICE_INFO = {
    "fan": {
        "name": "Quạt làm mát",
        "gpio": 4,
        "led_color": "blue",
        "led_label": "LED xanh dương",
        "is_curtain": False,
    },
    "dehumidifier": {
        "name": "Máy hút ẩm",
        "gpio": 5,
        "led_color": "green",
        "led_label": "LED xanh lá",
        "is_curtain": False,
    },
    "light": {
        "name": "Đèn phòng",
        "gpio": 6,
        "led_color": "yellow",
        "led_label": "LED vàng",
        "is_curtain": False,
    },
    "curtain": {
        "name": "Rèm cửa thông minh",
        "gpio": 7,
        "led_color": "red",
        "led_label": "LED đỏ",
        "is_curtain": True,
    },
}

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
DEFAULT_LATITUDE = 10.823
DEFAULT_LONGITUDE = 106.6296
DEFAULT_TIMEZONE = "Asia/Bangkok"

# Open-Meteo chỉ hỗ trợ precipitation_probability trong `hourly`, không hỗ trợ trong `current`
DEFAULT_CURRENT_FIELDS = (
    "temperature_2m",
    "apparent_temperature",
    "relative_humidity_2m",
    "precipitation",
    "rain",
    "showers",
    "weather_code",
    "cloud_cover",
    "is_day",
    "wind_speed_10m",
    "wind_gusts_10m",
    "pressure_msl",
)

DEFAULT_HOURLY_FIELDS = (
    "temperature_2m",
    "apparent_temperature",
    "relative_humidity_2m",
    "precipitation",
    "precipitation_probability",
    "rain",
    "showers",
    "weather_code",
    "cloud_cover",
    "is_day",
    "wind_speed_10m",
    "wind_gusts_10m",
    "pressure_msl",
)

DEFAULT_FIREBASE_BASE_URL = (
    "https://itfa436064-default-rtdb.asia-southeast1.firebasedatabase.app"
)
DEFAULT_FIREBASE_ROOT_PATH = "/iot_4devices"

DEFAULT_WEATHER_REFRESH_SECONDS = 300
DEFAULT_FIREBASE_POLL_SECONDS = 2
DEFAULT_HTTP_TIMEOUT_SECONDS = 10.0

DEFAULT_THRESHOLDS = {
    "fan_apparent_temp_c": 30.0,
    "fan_temp_c": 29.0,
    "dehumidifier_humidity_pct": 75.0,
    "light_cloud_cover_pct": 80.0,
    "curtain_rain_prob_pct": 60.0,
}

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def normalize_firebase_root_path(path: str) -> str:
    """Chuẩn hóa đường dẫn Firebase và chặn ghi đè lên nút gốc `/`."""
    cleaned = path.strip()
    if not cleaned:
        raise ValueError("Đường dẫn Firebase không được để trống.")
    if not cleaned.startswith("/"):
        cleaned = f"/{cleaned}"
    cleaned = cleaned.rstrip("/")
    if not cleaned or cleaned == "/":
        raise ValueError("Không được phép thao tác trực tiếp trên nút gốc '/' của Firebase.")
    return cleaned


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name, "").strip()
    return float(raw) if raw else default


def _env_int(name: str, default: int, minimum: int = 1) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    val = int(raw)
    return val if val >= minimum else default


@dataclass(frozen=True)
class AppConfig:
    open_meteo_url: str = OPEN_METEO_URL
    latitude: float = DEFAULT_LATITUDE
    longitude: float = DEFAULT_LONGITUDE
    timezone: str = DEFAULT_TIMEZONE
    current_fields: tuple[str, ...] = DEFAULT_CURRENT_FIELDS
    hourly_fields: tuple[str, ...] = DEFAULT_HOURLY_FIELDS
    firebase_base_url: str = DEFAULT_FIREBASE_BASE_URL
    firebase_root_path: str = DEFAULT_FIREBASE_ROOT_PATH
    firebase_auth: str | None = None
    weather_refresh_seconds: int = DEFAULT_WEATHER_REFRESH_SECONDS
    firebase_poll_seconds: int = DEFAULT_FIREBASE_POLL_SECONDS
    http_timeout_seconds: float = DEFAULT_HTTP_TIMEOUT_SECONDS

    def __post_init__(self) -> None:
        base = self.firebase_base_url.strip().rstrip("/")
        if not base:
            raise ValueError("firebase_base_url không được để trống.")
        root = normalize_firebase_root_path(self.firebase_root_path)
        object.__setattr__(self, "firebase_base_url", base)
        object.__setattr__(self, "firebase_root_path", root)


def load_config(env_path: str | Path | None = None) -> AppConfig:
    """Nạp cấu hình từ `.env` (biến môi trường hệ thống vẫn được ưu tiên hơn)."""
    target = Path(env_path) if env_path is not None else PROJECT_ROOT / ".env"
    if target.exists():
        load_dotenv(dotenv_path=target, override=False)

    auth = os.getenv("FIREBASE_AUTH", "").strip() or None
    timeout = _env_float("HTTP_TIMEOUT_SECONDS", DEFAULT_HTTP_TIMEOUT_SECONDS)

    return AppConfig(
        open_meteo_url=os.getenv("OPEN_METEO_URL", OPEN_METEO_URL).strip() or OPEN_METEO_URL,
        latitude=_env_float("LATITUDE", DEFAULT_LATITUDE),
        longitude=_env_float("LONGITUDE", DEFAULT_LONGITUDE),
        timezone=os.getenv("TIMEZONE", DEFAULT_TIMEZONE).strip() or DEFAULT_TIMEZONE,
        firebase_base_url=os.getenv("FIREBASE_BASE_URL", DEFAULT_FIREBASE_BASE_URL).strip()
        or DEFAULT_FIREBASE_BASE_URL,
        firebase_root_path=normalize_firebase_root_path(
            os.getenv("FIREBASE_ROOT_PATH", DEFAULT_FIREBASE_ROOT_PATH)
        ),
        firebase_auth=auth,
        weather_refresh_seconds=_env_int(
            "WEATHER_REFRESH_SECONDS", DEFAULT_WEATHER_REFRESH_SECONDS, minimum=10
        ),
        firebase_poll_seconds=_env_int(
            "FIREBASE_POLL_SECONDS", DEFAULT_FIREBASE_POLL_SECONDS, minimum=1
        ),
        http_timeout_seconds=timeout if timeout > 0 else DEFAULT_HTTP_TIMEOUT_SECONDS,
    )
