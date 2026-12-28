"""Client REST cho Firebase RTDB với kết nối Keep-Alive (giảm độ trễ bật/tắt)."""

from __future__ import annotations

import threading
from typing import Any

import requests
from requests.adapters import HTTPAdapter

from app.config import DEVICE_KEYS, AppConfig, normalize_firebase_root_path
from app.models import (
    VALID_MODES,
    DeviceModes,
    DeviceState,
    FirebaseState,
    WeatherData,
)


class FirebaseServiceError(RuntimeError):
    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


def _make_keepalive_session() -> requests.Session:
    session = requests.Session()
    adapter = HTTPAdapter(pool_connections=4, pool_maxsize=4)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    session.headers.update({"Connection": "keep-alive"})
    return session


class FirebaseService:
    """Chỉ thao tác dưới `{base_url}{root_path}/...json` bằng 2 Session Keep-Alive riêng.

    Tách riêng phiên ghi (`_write_client`) và phiên đọc nền (`_poll_client`) giúp
    thao tác bấm nút của người dùng không bao giờ phải chờ vòng poll nền hoàn tất.
    """

    def __init__(self, config: AppConfig, http_client: Any = None) -> None:
        self._base_url = config.firebase_base_url.rstrip("/")
        self._root_path = normalize_firebase_root_path(config.firebase_root_path)
        self._auth = config.firebase_auth
        self._timeout = config.http_timeout_seconds

        self._owns_sessions = http_client is None
        if http_client is not None:
            self._write_client = http_client
            self._poll_client = http_client
        else:
            self._write_client = _make_keepalive_session()
            self._poll_client = _make_keepalive_session()

        self._write_lock = threading.Lock()
        self._poll_lock = threading.Lock()

    @property
    def root_path(self) -> str:
        return self._root_path

    def close(self) -> None:
        if self._owns_sessions:
            self._write_client.close()
            self._poll_client.close()

    def _url(self, subpath: str = "") -> str:
        sub = subpath.strip().strip("/")
        if sub:
            return f"{self._base_url}{self._root_path}/{sub}.json"
        return f"{self._base_url}{self._root_path}.json"

    def _request(
        self,
        method: str,
        subpath: str = "",
        body: Any = None,
        use_poll_channel: bool = False,
    ) -> Any:
        params = {"auth": self._auth} if self._auth else None
        client = self._poll_client if use_poll_channel else self._write_client
        lock = self._poll_lock if use_poll_channel else self._write_lock

        try:
            with lock:
                resp = client.request(
                    method,
                    self._url(subpath),
                    params=params,
                    json=body,
                    timeout=self._timeout,
                )
        except requests.Timeout as exc:
            raise FirebaseServiceError(
                f"Hết thời gian chờ kết nối Firebase ({method} {self._root_path})."
            ) from exc
        except requests.RequestException as exc:
            raise FirebaseServiceError(
                f"Lỗi mạng khi kết nối Firebase ({type(exc).__name__})."
            ) from exc

        status = int(resp.status_code)
        if status in (401, 403):
            raise FirebaseServiceError(
                f"Firebase từ chối truy cập (HTTP {status}). Kiểm tra RTDB rules hoặc FIREBASE_AUTH trong .env.",
                status_code=status,
            )
        if status >= 400:
            raise FirebaseServiceError(
                f"Lỗi Firebase HTTP {status} ({method} {self._root_path}).",
                status_code=status,
            )

        try:
            return resp.json()
        except ValueError as exc:
            raise FirebaseServiceError(
                f"Firebase trả về JSON không hợp lệ (HTTP {status}).",
                status_code=status,
            ) from exc

    def fetch_state(self) -> FirebaseState:
        data = self._request("GET", use_poll_channel=True)
        return FirebaseState() if data is None else FirebaseState.from_dict(data)

    def init_if_missing(self) -> FirebaseState:
        existing = self._request("GET", use_poll_channel=False)
        if existing is not None:
            return FirebaseState.from_dict(existing)
        initial = FirebaseState()
        self._request("PUT", body=initial.to_dict())
        return initial

    def put_device(self, key: str, enabled: bool) -> bool:
        """Ghi tối giản đúng 1 thiết bị: PUT /iot_4devices/devices/{key}.json."""
        if key not in DEVICE_KEYS:
            raise KeyError(f"Thiết bị không hợp lệ: {key!r}")
        value = bool(enabled)
        self._request("PUT", subpath=f"devices/{key}", body=value)
        return value

    def patch_device_mode(self, key: str, mode: str) -> dict[str, str]:
        if key not in DEVICE_KEYS:
            raise KeyError(f"Thiết bị không hợp lệ: {key!r}")
        clean = mode.strip().lower()
        if clean not in VALID_MODES:
            raise ValueError(f"Chế độ không hợp lệ: {mode!r}")
        payload = {key: clean}
        self._request("PATCH", subpath="device_modes", body=payload)
        return payload

    def sync_devices_and_modes(
        self, devices: DeviceState, modes: DeviceModes
    ) -> dict[str, Any]:
        payload = {
            "devices": devices.to_dict(),
            "device_modes": modes.to_dict(),
        }
        self._request("PATCH", body=payload)
        return payload

    def update_devices(self, devices: DeviceState) -> dict[str, bool]:
        payload = devices.to_dict()
        self._request("PUT", subpath="devices", body=payload)
        return payload

    def update_weather(self, weather: WeatherData) -> dict[str, Any]:
        payload = weather.to_firebase_dict()
        self._request("PUT", subpath="weather", body=payload)
        return payload
