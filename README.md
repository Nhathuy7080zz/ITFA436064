# Điều khiển 4 thiết bị IoT theo thời tiết

Ứng dụng desktop **PyQt6** (tiếng Việt, giao diện Windows tối giản Sáng/Tối) điều khiển 4 thiết bị trong nhà theo chế độ **Thủ công / Tự động độc lập cho từng thiết bị**, tích hợp dữ liệu thời tiết **Open-Meteo** và đồng bộ thời gian thực qua **Firebase Realtime Database** (`/iot_4devices`) với mạch mô phỏng **Wokwi ESP32-S3**.

## Tính năng chính
- **Chế độ Thủ công / Tự động theo từng thiết bị**: Mỗi thẻ (`Quạt làm mát`, `Máy hút ẩm`, `Đèn phòng`, `Rèm cửa thông minh`) có nút chuyển `Thủ công` / `Tự động` riêng, kèm nút tiện ích `Tất cả thủ công` / `Tất cả tự động`. Thiết bị ở `Thủ công` không bao giờ bị thời tiết hay poll nền ghi đè.
- **Tích hợp Open-Meteo**: Lấy thời tiết hiện tại và dự báo 12 giờ tới tại TP. Hồ Chí Minh (`10.823, 106.6296`, `Asia/Bangkok`), tự động cập nhật mỗi 5 phút + nút `Cập nhật thời tiết`.
- **Không làm treo giao diện**: Toàn bộ HTTP (`requests`) chạy trên luồng nền `QThread` (`TaskThread`), báo lỗi qua thanh cảnh báo mà không làm sập ứng dụng.
- **Đồng bộ Firebase RTDB an toàn**: Chỉ thao tác trong `/iot_4devices` (chặn ghi lên `/`), tương thích 100% với `wokwi/sketch.ino` đọc `/iot_4devices/devices.json`.
- **Mô phỏng Wokwi ESP32-S3**: 4 LED màu + điện trở 220 Ω nối vào 4 GPIO an toàn (`4, 5, 6, 7`).

## Cấu trúc mã nguồn & Luồng dữ liệu

| Tập tin | Vai trò |
|---|---|
| `app/main.py` | Điểm khởi chạy: đặt `QLocale.C`, tạo `QApplication`, nạp cấu hình và mở `MainWindow`. |
| `app/config.py` | Hằng số API/Firebase, danh sách 4 thiết bị (tên, GPIO, LED), ngưỡng mặc định và đọc `.env`. |
| `app/models.py` | Các `@dataclass(frozen=True)` bất biến: `WeatherData`, `ForecastHour`, `Thresholds`, `DeviceState`, `DeviceModes`, `FirebaseState`. |
| `app/services/weather_service.py` | Gọi Open-Meteo REST API, tách dự báo 12 giờ tới và đổi mã WMO sang tiếng Việt. |
| `app/services/automation.py` | Bộ luật thuần túy `evaluate_device()` và `apply_auto_rules()` phân xử từng thiết bị `manual` vs `auto`. |
| `app/services/firebase_service.py` | Wrapper `requests` (`GET`/`PUT`/`PATCH`) chỉ thao tác dưới `/iot_4devices`, xử lý lỗi 401/403/timeout. |
| `app/ui/theme.py` | Bảng màu Windows 11 Fluent (Tối/Sáng) và hàm `build_stylesheet()` sinh QSS hợp lệ cho PyQt6. |
| `app/ui/widgets.py` | Các widget gọn nhẹ: `LedDot`, `Stepper`, `DeviceCard`, `ForecastTable`, `StatusItem`. |
| `app/ui/main_window.py` | Cửa sổ chính: bố cục giao diện, `TaskThread(QThread)`, bộ đếm `QTimer`, thanh `QStatusBar` và xử lý đồng bộ. |
| `wokwi/diagram.json` & `sketch.ino` | Mạch ESP32-S3-DevKitC-1 với 4 LED (GPIO 4–7) giữ kết nối TLS Keep-Alive (`setReuse(true)`), poll `/iot_4devices/devices.json` mỗi 250 ms và gửi nhịp `esp32_last_sync` mỗi 10 s. |

**Luồng dữ liệu tổng quát:**
1. `WeatherService` tải JSON từ Open-Meteo trên `QThread` → trả về `WeatherData` → hiển thị lên thanh thời tiết & bảng 12 giờ tới → ghi `/iot_4devices/weather.json`.
2. `apply_auto_rules()` chỉ tính lại trạng thái các thiết bị có `device_modes[key] == "auto"`; các thiết bị `"manual"` giữ nguyên trạng thái người dùng đã bật/tắt.
3. Khi người dùng bấm bật/tắt hoặc luật tự động thay đổi trạng thái, `FirebaseService` gửi `PATCH` lên `/iot_4devices` (`devices` và `device_modes`).
4. `wokwi/sketch.ino` trên ESP32-S3 tái sử dụng 1 kết nối TLS Keep-Alive đọc `/iot_4devices/devices.json` mỗi 250 ms, xuất mức `HIGH/LOW` ra GPIO `4, 5, 6, 7` và gửi nhịp `esp32_last_sync` mỗi 10 s lên thanh trạng thái `QStatusBar`.

## Cài đặt & Chạy (Môi trường ảo `.venv`)

```powershell
# Tạo .venv riêng trong thư mục dự án và cài thư viện
uv venv .venv --python 3.12
uv pip install --python .venv\Scripts\python.exe -r requirements.txt

# (Tuỳ chọn) Sao chép .env.example sang .env nếu cần truyền FIREBASE_AUTH
Copy-Item .env.example .env

# Chạy ứng dụng desktop (chọn 1 trong 2 lệnh)
.\.venv\Scripts\python.exe -m app.main
.\.venv\Scripts\python.exe app/main.py

# Chạy toàn bộ kiểm thử tự động + độ phủ mã nguồn
.\.venv\Scripts\python.exe -m pytest -v --cov=app --cov-report=term-missing
```

## Cấu trúc JSON trên Firebase RTDB (`/iot_4devices`)

```json
{
  "devices": {
    "fan": false,
    "dehumidifier": false,
    "light": false,
    "curtain": false
  },
  "device_modes": {
    "fan": "manual",
    "dehumidifier": "manual",
    "light": "auto",
    "curtain": "auto"
  },
  "weather": {
    "temp_c": 0.0,
    "apparent_temp_c": 0.0,
    "humidity": 0,
    "rain_prob": 0,
    "weather_code": 0,
    "updated_at": ""
  },
  "esp32_last_sync": 0
}
```

> **Tương thích ngược:** Nếu dữ liệu Firebase cũ chưa có nút `device_modes`, ứng dụng tự mặc định cả 4 thiết bị về `"manual"`. ESP32-S3 chỉ đọc `/iot_4devices/devices.json` nên firmware Wokwi không cần thay đổi giao thức.

## Bảng ánh xạ 4 thiết bị & Luật tự động mặc định

| Khóa JSON | Tên hiển thị | GPIO / LED Wokwi | Điều kiện tự động BẬT (hoặc ĐÓNG rèm) |
|---|---|---|---|
| `fan` | Quạt làm mát | GPIO 4 · LED xanh dương | Cảm nhận `≥ 30.0°C` hoặc nhiệt độ `≥ 29.0°C` |
| `dehumidifier` | Máy hút ẩm | GPIO 5 · LED xanh lá | Độ ẩm `≥ 75%` |
| `light` | Đèn phòng | GPIO 6 · LED vàng | Ban đêm (`is_day == 0`) hoặc độ phủ mây `≥ 80%` |
| `curtain` | Rèm cửa thông minh | GPIO 7 · LED đỏ | Có mưa (`rain > 0` / `showers > 0`) hoặc xác suất mưa giờ tới `≥ 60%` (`true` = ĐÓNG) |

## Mô phỏng phần cứng Wokwi ESP32-S3
Xem chi tiết sơ đồ chân và cách nạp lên Wokwi tại [wokwi/README.md](wokwi/README.md).
