# Video cấu tạo động cơ Airbus A380 (dọc 9:16, 25 giây)

| File | Nội dung |
|---|---|
| `a380_engine.mp4` | Bản 1: hình cắt 2D động (pycairo), nhạc tổng hợp (`engine.py`, `music.py`) |
| `a380_engine_3d.mp4` | Bản 2: mô hình 3D dựng bằng code, render Cycles (`engine3d.py`, `music_v2.py`) |

Bản 2 gồm: cận cảnh quạt → tấm che nhấc lên để lộ hình cắt → luồng khí (xanh: luồng vòng ngoài, cam: khí nóng qua lõi)
→ tách rời 7 cụm theo trục (quạt, máy nén áp trung, máy nén áp cao, buồng đốt, tuabin áp cao/trung, tuabin áp thấp,
ống xả) với 3 trục lồng nhau tô màu (xanh dương = trục thấp áp, xanh lá = trung áp, cam = cao áp) → ráp lại → toàn cảnh.

Dựng lại bản 2: `./video/build_v2.sh` (cần python3 và ffmpeg; tự cài `bpy` vào virtualenv; render ~1–2 giờ trên 4 nhân).
