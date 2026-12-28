"""Bộ luật tự động hóa thuần túy cho từng thiết bị dựa theo thời tiết."""

from __future__ import annotations

from app.config import DEVICE_KEYS
from app.models import DeviceModes, DeviceState, Thresholds, WeatherData


def evaluate_device(
    device_key: str,
    weather: WeatherData,
    thresholds: Thresholds = Thresholds(),
) -> tuple[bool, str]:
    """Đánh giá 1 thiết bị theo ngưỡng thời tiết, trả về (nên_bật, lý_do_tiếng_Việt)."""
    if device_key == "fan":
        hot_feel = weather.apparent_temp_c >= thresholds.fan_apparent_temp_c
        hot_air = weather.temp_c >= thresholds.fan_temp_c
        if hot_feel and hot_air:
            return True, (
                f"Cảm nhận {weather.apparent_temp_c:.1f}°C ≥ {thresholds.fan_apparent_temp_c:.1f}°C, "
                f"nhiệt độ {weather.temp_c:.1f}°C ≥ {thresholds.fan_temp_c:.1f}°C"
            )
        if hot_feel:
            return True, f"Cảm nhận {weather.apparent_temp_c:.1f}°C ≥ {thresholds.fan_apparent_temp_c:.1f}°C"
        if hot_air:
            return True, f"Nhiệt độ {weather.temp_c:.1f}°C ≥ {thresholds.fan_temp_c:.1f}°C"
        return False, f"Mát mẻ ({weather.temp_c:.1f}°C, cảm nhận {weather.apparent_temp_c:.1f}°C)"

    if device_key == "dehumidifier":
        humid = weather.humidity >= thresholds.dehumidifier_humidity_pct
        op = "≥" if humid else "<"
        return humid, f"Độ ẩm {weather.humidity:.0f}% {op} {thresholds.dehumidifier_humidity_pct:.0f}%"

    if device_key == "light":
        is_night = weather.is_day == 0
        cloudy = weather.cloud_cover >= thresholds.light_cloud_cover_pct
        if is_night and cloudy:
            return True, f"Ban đêm & mây dày {weather.cloud_cover:.0f}%"
        if is_night:
            return True, "Ban đêm (trời tối)"
        if cloudy:
            return True, f"Độ phủ mây {weather.cloud_cover:.0f}% ≥ {thresholds.light_cloud_cover_pct:.0f}%"
        return False, f"Ban ngày, mây {weather.cloud_cover:.0f}% < {thresholds.light_cloud_cover_pct:.0f}%"

    if device_key == "curtain":
        raining = weather.rain > 0 or weather.showers > 0
        high_prob = weather.next_hour_rain_prob >= thresholds.curtain_rain_prob_pct
        if raining:
            total = weather.rain + weather.showers
            return True, f"Đang có mưa ({total:.1f} mm) — cần đóng rèm"
        if high_prob:
            return True, (
                f"Xác suất mưa giờ tới {weather.next_hour_rain_prob}% "
                f"≥ {thresholds.curtain_rain_prob_pct:.0f}%"
            )
        return False, (
            f"Trời khô, xác suất mưa {weather.next_hour_rain_prob}% "
            f"< {thresholds.curtain_rain_prob_pct:.0f}%"
        )

    raise KeyError(f"Thiết bị không hợp lệ: {device_key!r}")


def apply_auto_rules(
    current_devices: DeviceState,
    modes: DeviceModes,
    weather: WeatherData,
    thresholds: Thresholds = Thresholds(),
) -> tuple[DeviceState, dict[str, str]]:
    """Phân xử Thủ công vs Tự động cho từng thiết bị.

    Chỉ các thiết bị ở chế độ `auto` mới được cập nhật theo thời tiết;
    thiết bị ở chế độ `manual` luôn giữ nguyên trạng thái người dùng đã chọn.
    """
    next_values: dict[str, bool] = {}
    reasons: dict[str, str] = {}

    for key in DEVICE_KEYS:
        auto_on, reason = evaluate_device(key, weather, thresholds)
        reasons[key] = reason
        next_values[key] = auto_on if modes.get(key) == "auto" else current_devices.get(key)

    return DeviceState(**next_values), reasons
