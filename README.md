# Điều khiển 4 thiết bị IoT theo thời tiết

Ứng dụng desktop viết bằng PyQt6 để bật/tắt 4 thiết bị trong nhà theo chế độ thủ công hoặc tự động dựa trên dữ liệu thời tiết từ Open-Meteo, đồng bộ thời gian thực qua Firebase Realtime Database tại nhánh `/iot_4devices`.

## Tính năng

- Điều khiển độc lập 4 thiết bị (Quạt làm mát, Máy hút ẩm, Đèn phòng, Rèm cửa thông minh) với chế độ Thủ công hoặc Tự động riêng cho từng thiết bị, kèm hai nút chuyển nhanh cả 4 cùng lúc.
- Tự động bật/tắt thiết bị theo thời tiết hiện tại và dự báo giờ tới tại TP.HCM (Open-Meteo), có 5 ô chỉnh ngưỡng trực tiếp trên giao diện; thiết bị đặt ở Thủ công luôn giữ nguyên trạng thái người dùng chọn.
- Hiển thị các chỉ số thời tiết hiện tại (nhiệt độ, cảm nhận, độ ẩm, độ phủ mây, mưa, gió, áp suất) cùng bảng dự báo 12 giờ tới; tự cập nhật mỗi 5 phút hoặc khi bấm nút làm mới.
- Đồng bộ trạng thái thiết bị (`devices`), chế độ (`device_modes`) và thời tiết (`weather`) với Firebase RTDB bằng kết nối Keep-Alive, tương ứng với 4 chân GPIO 4–7 trên ESP32-S3.
- Chuyển đổi giao diện Sáng/Tối, theo dõi trạng thái kết nối Thời tiết, Firebase, ESP32-S3 trên thanh trạng thái phía dưới và xem/ẩn/xóa nhật ký hoạt động.
- Toàn bộ yêu cầu mạng chạy trên luồng nền (`QThread`) nên giao diện không bị đơ; nếu gửi lệnh lên Firebase thất bại, nút bấm tự hoàn tác và hiện thanh báo lỗi.

## Thiết bị và ngưỡng tự động mặc định

| Thiết bị | Khóa Firebase | GPIO / LED | Tự động bật (hoặc đóng rèm) khi |
|---|---|---|---|
| Quạt làm mát | `fan` | GPIO 4 · Xanh dương | Cảm nhận `≥ 30.0°C` hoặc nhiệt độ `≥ 29.0°C` |
| Máy hút ẩm | `dehumidifier` | GPIO 5 · Xanh lá | Độ ẩm `≥ 75%` |
| Đèn phòng | `light` | GPIO 6 · Vàng | Ban đêm hoặc độ phủ mây `≥ 80%` |
| Rèm cửa thông minh | `curtain` | GPIO 7 · Đỏ | Đang có mưa / mưa rào hoặc xác suất mưa giờ tới `≥ 60%` |

## Cài đặt và chạy

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app/main.py
```

Nếu Firebase yêu cầu xác thực, tạo file `.env` ở thư mục gốc và thêm `FIREBASE_AUTH=<token>`.
