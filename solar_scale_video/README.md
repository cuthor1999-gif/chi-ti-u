# Mô hình tỷ lệ Hệ Mặt Trời trên mặt đất — cú máy pull-back (9:16, 30 giây)

Script Blender/Cycles dựng cảnh 3D chân thực rồi **xuất thẳng ra file `.mp4`** (H.264, dọc 1080×1920, 30 fps).
Không có giao diện, không có nút bật/tắt: chạy lệnh là render.

## Tỷ lệ mô hình (Mặt Trời Ø 1.0 m, 1 AU ≈ 107.42 m)

| Vật thể | Khoảng cách tới Mặt Trời | Đường kính theo tỷ lệ |
|---|---|---|
| Mặt Trời | 0 m | 1.0 m |
| Người đứng cạnh | 0 m | cao 1.75 m |
| Sao Thủy | 41.6 m | 3.5 mm |
| Sao Kim | 77.7 m | 8.7 mm |
| Trái Đất | 107.4 m | 9.2 mm |
| Sao Hỏa | 163.7 m | 4.9 mm |
| Sao Mộc | 559 m | 100.4 mm |
| Sao Thổ (kèm vành) | 1029.7 m | 83.6 mm |
| Sao Thiên Vương | 2063.6 m | 36.4 mm |
| Sao Hải Vương | 3229.4 m | 35.3 mm |

Cả khoảng cách lẫn kích thước đều **đúng tỷ lệ thật** so với Mặt Trời 1 m: Trái Đất chỉ là viên bi 9.2 mm
cách Mặt Trời 107 m. Mặt Trời và các hành tinh **lơ lửng cách mặt đất khoảng 1 m**, cùng nằm trên một mặt
phẳng quỹ đạo; **quỹ đạo** của từng hành tinh là một vòng tròn mảnh màu trắng quanh Mặt Trời, đi qua tâm
hành tinh. Nét quỹ đạo luôn mảnh và rõ dù máy quay ở sát hành tinh hay bay cao (khi lên cao sẽ thấy các vòng
quỹ đạo đồng tâm quanh Mặt Trời).

Vì hành tinh quá nhỏ, máy quay không "phóng to" hành tinh mà tự bay tới gần: đến mỗi hành tinh, máy quay
hạ xuống ngay phía sau nó (nhìn ngược về Mặt Trời ở cuối đường chân trời), chậm lại để đọc nhãn nhỏ nằm trên
đất ngay dưới hành tinh (tên, khoảng cách, đường kính thật), rồi lùi xa dần và bay cung tới hành tinh kế tiếp.

Trên mặt đất (lòng hồ khô rộng mênh mông, ban ngày): tại mỗi hành tinh có cọc mốc sọc đỏ-trắng cắm cờ, nhãn
chữ 3D lớn ("SAO THỦY / 41.6m" …) để đọc khi máy quay ở xa, vạch tuyến thẳng từ Mặt Trời và vạch chia.
Video mở đầu ngang tầm mắt cạnh người và Mặt Trời; kết thúc khi máy quay lùi ra sau mốc 3229.4 m và nâng lên
khoảng 400 m, mở ra toàn cảnh mô hình cùng các vòng quỹ đạo.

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
PLANET_DWELL_SEC = 1.2                              # số giây máy quay chậm lại ở mỗi hành tinh
PLANET_HEIGHT = 1.0                                 # hành tinh (và tâm Mặt Trời) lơ lửng cách mặt đất (m)
ORBIT_LINE_PX = 3.0                                 # độ dày nét quỹ đạo trên khung cao 1920 px
```

Muốn nhịp chậm hơn nữa: tăng `PLANET_DWELL_SEC` hoặc `DURATION_SEC` (ví dụ 40 giây) — đường bay và
nhịp chậm/nhanh được tính tự động. Muốn hành tinh hiện to hơn khi máy quay đến gần: tăng `CLOSEUP_PX`
(máy quay sẽ bay gần hơn; kích thước thật của hành tinh không đổi). Đổi độ cao lơ lửng bằng `PLANET_HEIGHT`
(đường bay, nhãn và quỹ đạo tự tính lại); nét quỹ đạo đậm/nhạt hơn bằng `ORBIT_LINE_PX`, `ORBIT_GLOW`.

Mẹo:
- MacBook chip M dùng GPU Metal tự động (không có GPU thì render bằng CPU).
- Thời gian render tuỳ máy: 900 khung hình, CPU 4 nhân mất khoảng 1–1.5 phút/khung ở 32 mẫu;
  GPU nhanh hơn nhiều. Muốn thử nhanh, đặt `SAMPLES = 8` hoặc `RESOLUTION = (540, 960)`.
- Khử nhiễu OpenImageDenoise luôn bật nên số mẫu thấp vẫn sạch.
