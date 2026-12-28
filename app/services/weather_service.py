"""Gọi REST API Open-Meteo và giải mã mã thời tiết WMO sang tiếng Việt."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import requests

from app.config import AppConfig
from app.models import ForecastHour, WeatherData

WMO_CODES = {
    0: "Trời quang",
    1: "Ít mây",
    2: "Có mây",
    3: "Nhiều mây",
    45: "Sương mù",
    48: "Sương mù đọng sương",
    51: "Mưa phùn nhẹ",
    53: "Mưa phùn vừa",
    55: "Mưa phùn dày",
    56: "Mưa phùn lạnh nhẹ",
    57: "Mưa phùn lạnh dày",
    61: "Mưa nhẹ",
    63: "Mưa vừa",
    65: "Mưa to",
    66: "Mưa lạnh nhẹ",
    67: "Mưa lạnh to",
    71: "Tuyết nhẹ",
    73: "Tuyết vừa",
    75: "Tuyết dày",
    77: "Hạt tuyết",
    80: "Mưa rào nhẹ",
    81: "Mưa rào vừa",
    82: "Mưa rào rất to",
    85: "Mưa tuyết nhẹ",
    86: "Mưa tuyết to",
    95: "Dông",
    96: "Dông kèm mưa đá nhẹ",
    99: "Dông kèm mưa đá to",
}


class WeatherServiceError(RuntimeError):
    """Lỗi khi gọi hoặc phân tích dữ liệu Open-Meteo."""


def describe_wmo_code(code: int) -> str:
    return WMO_CODES.get(int(code), f"Không rõ ({code})")


def _num(mapping: dict[str, Any], key: str, default: float = 0.0) -> float:
    raw = mapping.get(key)
    if raw is None:
        return default
    try:
        return float(raw)
    except (TypeError, ValueError):
        return default


def _at(series: list[Any], index: int, default: Any = 0) -> Any:
    if index < 0 or index >= len(series):
        return default
    val = series[index]
    return default if val is None else val


def _extract_next_12h(hourly: dict[str, Any], observed_at: str) -> tuple[ForecastHour, ...]:
    times = hourly.get("time") or []
    if not isinstance(times, list) or not times:
        return ()

    temps = hourly.get("temperature_2m") or []
    rain_probs = hourly.get("precipitation_probability") or []
    humidities = hourly.get("relative_humidity_2m") or []
    codes = hourly.get("weather_code") or []

    # Chọn mốc giờ đầu tiên lớn hơn thời điểm đo hiện tại
    start = 0
    if observed_at:
        try:
            now_dt = datetime.fromisoformat(observed_at)
            future = [i for i, t in enumerate(times) if datetime.fromisoformat(str(t)) > now_dt]
            if future:
                start = future[0]
        except ValueError:
            start = 0

    rows: list[ForecastHour] = []
    for idx in range(start, min(len(times), start + 12)):
        code = int(round(float(_at(codes, idx, 0))))
        prob = max(0, min(100, int(round(float(_at(rain_probs, idx, 0))))))
        hum = max(0, min(100, int(round(float(_at(humidities, idx, 0))))))
        rows.append(
            ForecastHour(
                time=str(times[idx]),
                temp_c=float(_at(temps, idx, 0.0)),
                rain_prob=prob,
                humidity=hum,
                weather_code=code,
                condition=describe_wmo_code(code),
            )
        )
    return tuple(rows)


def parse_weather_payload(
    payload: dict[str, Any], updated_at: str | None = None
) -> WeatherData:
    """Chuyển JSON trả về từ Open-Meteo thành đối tượng WeatherData."""
    if not isinstance(payload, dict) or not isinstance(payload.get("current"), dict):
        raise WeatherServiceError("Phản hồi Open-Meteo thiếu dữ liệu thời tiết hiện tại.")

    current = payload["current"]
    hourly = payload.get("hourly") if isinstance(payload.get("hourly"), dict) else {}

    observed_at = str(current.get("time") or "")
    forecast = _extract_next_12h(hourly, observed_at)
    next_rain_prob = forecast[0].rain_prob if forecast else 0
    code = int(round(_num(current, "weather_code", 0.0)))
    stamp = (
        updated_at
        if updated_at is not None
        else datetime.now().astimezone().isoformat(timespec="seconds")
    )

    return WeatherData(
        temp_c=_num(current, "temperature_2m"),
        apparent_temp_c=_num(current, "apparent_temperature"),
        humidity=_num(current, "relative_humidity_2m"),
        precipitation=_num(current, "precipitation"),
        rain=_num(current, "rain"),
        showers=_num(current, "showers"),
        weather_code=code,
        condition=describe_wmo_code(code),
        cloud_cover=_num(current, "cloud_cover"),
        is_day=1 if int(round(_num(current, "is_day", 1.0))) else 0,
        wind_speed=_num(current, "wind_speed_10m"),
        wind_gusts=_num(current, "wind_gusts_10m"),
        pressure_msl=_num(current, "pressure_msl"),
        next_hour_rain_prob=next_rain_prob,
        observed_at=observed_at,
        updated_at=stamp,
        forecast=forecast,
    )


class WeatherService:
    def __init__(self, config: AppConfig, http_client: Any = requests) -> None:
        self._config = config
        self._http = http_client

    def build_params(self) -> dict[str, Any]:
        return {
            "latitude": self._config.latitude,
            "longitude": self._config.longitude,
            "timezone": self._config.timezone,
            "current": ",".join(self._config.current_fields),
            "hourly": ",".join(self._config.hourly_fields),
            "forecast_days": 2,
        }

    def fetch_weather(self) -> WeatherData:
        try:
            resp = self._http.get(
                self._config.open_meteo_url,
                params=self.build_params(),
                timeout=self._config.http_timeout_seconds,
            )
            resp.raise_for_status()
        except requests.Timeout as exc:
            raise WeatherServiceError("Hết thời gian chờ khi tải dữ liệu Open-Meteo.") from exc
        except requests.HTTPError as exc:
            status = getattr(getattr(exc, "response", None), "status_code", None)
            if status is None:
                status = getattr(locals().get("resp"), "status_code", "?")
            raise WeatherServiceError(f"Lỗi HTTP {status} từ Open-Meteo.") from exc
        except requests.RequestException as exc:
            raise WeatherServiceError(f"Không thể kết nối Open-Meteo: {type(exc).__name__}") from exc

        try:
            payload = resp.json()
        except ValueError as exc:
            raise WeatherServiceError("Open-Meteo trả về dữ liệu JSON không hợp lệ.") from exc

        return parse_weather_payload(payload)
