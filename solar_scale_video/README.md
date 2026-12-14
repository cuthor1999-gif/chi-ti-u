# Mô hình tỷ lệ Hệ Mặt Trời trên mặt đất — cú máy pull-back (9:16, 30 giây)

Script Blender/Cycles dựng cảnh 3D chân thực rồi **xuất thẳng ra file `.mp4`** (H.264, dọc 1080×1920, 30 fps).
Không có giao diện, không có nút bật/tắt: chạy lệnh là render.

## Tỷ lệ mô hình (Mặt Trời Ø 1.0 m, 1 AU ≈ 107.42 m)

| Vật thể | Khoảng cách tới Mặt Trời | Đường kính thật theo tỷ lệ | Đường kính hiển thị (phóng to) |
|---|---|---|---|
| Mặt Trời | 0 m | 1.0 m | 1.0 m |
| Người đứng cạnh | 0 m | cao 1.75 m | cao 1.75 m |
| Sao Thủy | 41.6 m | 0.0035 m | 0.27 m |
| Sao Kim | 77.7 m | 0.0087 m | 0.69 m |
| Trái Đất | 107.4 m | 0.0092 m | 1.10 m |
| Sao Hỏa | 163.7 m | 0.0049 m | 1.50 m |
| Sao Mộc | 559 m | 0.1004 m | 20 m |
| Sao Thổ (kèm vành) | 1029.7 m | 0.0836 m | 41 m |
| Sao Thiên Vương | 2063.6 m | 0.0364 m | 95 m |
| Sao Hải Vương | 3229.4 m | 0.0353 m | 160 m |

Khoảng cách giữ đúng tỷ lệ. Hành tinh thật chỉ vài milimét nên không thể nhìn thấy khi máy quay ở xa,
vì vậy trong video chúng được phóng to (cột cuối) để luôn thấy rõ trên màn hình khi máy quay lướt qua.

Mọi vật thể nằm trên mặt đất (lòng hồ khô rộng mênh mông, ban ngày): tại mỗi hành tinh có cọc mốc sọc
đỏ-trắng cắm cờ và nhãn chữ 3D nằm trên mặt đất ("SAO THỦY / 41.6m" …), cùng vạch tuyến thẳng, vạch chia
và các vòng quỹ đạo vẽ trên nền đất. Máy quay bắt đầu ngang tầm mắt cạnh người và Mặt Trời, lùi liên tục
(theo thang logarit) và nâng dần độ cao qua từng mốc tới quá 3229.4 m, mở ra toàn cảnh mô hình.
Đến mỗi hành tinh, máy quay chậm lại khi nhãn nằm ở phần dưới khung hình để người xem kịp đọc, rồi lướt
nhanh sang hành tinh kế tiếp; cuối video chậm dần và dừng trên toàn cảnh.

## Chạy render từ terminal

Cần Blender 4.2 trở lên (đã kiểm tra với Blender 5.3), không cần tải thêm tài nguyên nào.

```bash
cd solar_scale_video

# macOS
/Applications/Blender.app/Contents/MacOS/Blender -b -P solar_system_pullback.py

# Linux
blender -b -P solar_system_pullback.py

# Hoặc dùng module Python của Blender
pip install bpy && python solar_system_pullback.py
```

Video được ghi cạnh file script: `solar_system_pullback_9x16.mp4`. Trong lúc render, terminal in tiến độ
từng khung và thời gian còn lại.

## Chỉnh nhanh (đầu file `solar_system_pullback.py`)

```python
FPS          = 30                                   # khung hình / giây
DURATION_SEC = 30.0                                 # độ dài video (giây)
RESOLUTION   = (1080, 1920)                         # (rộng, cao) — dọc 9:16
OUTPUT_PATH  = "solar_system_pullback_9x16.mp4"     # đường dẫn tương đối = cạnh file .py
SAMPLES      = 32                                   # mẫu Cycles / pixel (64–128: mịn hơn nhưng lâu hơn)
USE_GPU      = True                                 # tự dùng Metal / OptiX / CUDA / HIP nếu có
VIDEO_CRF    = "HIGH"                               # chất lượng H.264
PLANET_DWELL_SEC = 1.2                              # số giây máy quay lướt chậm qua mỗi hành tinh
```

Muốn nhịp chậm hơn nữa: tăng `PLANET_DWELL_SEC` hoặc `DURATION_SEC` (ví dụ 40 giây) — điểm dừng ở
từng hành tinh được tính tự động.

Mẹo:
- MacBook chip M dùng GPU Metal tự động (không có GPU thì render bằng CPU).
- Thời gian render tuỳ máy: 900 khung hình, CPU 4 nhân mất khoảng 1–1.5 phút/khung ở 32 mẫu;
  GPU nhanh hơn nhiều. Muốn thử nhanh, đặt `SAMPLES = 8` hoặc `RESOLUTION = (540, 960)`.
- Khử nhiễu OpenImageDenoise luôn bật nên số mẫu thấp vẫn sạch.
