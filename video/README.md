# Video cấu tạo động cơ Airbus A380 (dọc 9:16, 25 giây)

| File | Nội dung |
|---|---|
| `a380_engine.mp4` | Bản 1: hình cắt 2D động (pycairo), nhạc tổng hợp (`engine.py`, `music.py`) |
| `a380_engine_3d.mp4` | Bản 2: mô hình 3D dựng bằng code, render Cycles (`engine3d.py`, `music_v2.py`) |

Bản 2 gồm: cận cảnh quạt → tấm che nhấc lên để lộ hình cắt → luồng khí (xanh: luồng vòng ngoài, cam: khí nóng qua lõi)
→ tách rời 7 cụm theo trục (quạt, máy nén áp trung, máy nén áp cao, buồng đốt, tuabin áp cao/trung, tuabin áp thấp,
ống xả) với 3 trục lồng nhau tô màu (xanh dương = trục thấp áp, xanh lá = trung áp, cam = cao áp) → ráp lại → toàn cảnh.

Dựng lại bản 2: `./video/build_v2.sh` (cần python3 và ffmpeg; tự cài `bpy` vào virtualenv; render ~1–2 giờ trên 4 nhân).

# Video mô phỏng động cơ 2 kỳ (dọc 9:16, 20 giây) — thư mục `twostroke/`

Mô hình 3D dựng hoàn toàn bằng code (bpy, Cycles): hình cắt động cơ 2 kỳ quét vòng, piston có gờ chắn,
van lưỡi gà, chế hoà khí, bugi, ống xả buồng giãn nở; khí hiển thị bằng khối phát sáng
(xanh = hỗn hợp mới, cam = lửa, đỏ nâu = khí đã cháy), hạt dòng chảy, tia lửa điện, tàn lửa.

| File | Nội dung |
|---|---|
| `twostroke/dong_co_2_ky.mp4` | Video đã render trên cloud (720x1280, 8 mẫu, phóng lên 1080x1920; H.264 + AAC) |
| `twostroke/twostroke.py` | Dựng cảnh + hoạt hình + render khung PNG (Metal/OptiX/CUDA/CPU tự chọn) |
| `twostroke/music_2t.py` | Nhạc + hiệu ứng tổng hợp bằng numpy, mốc thời gian lấy từ chuyển động động cơ |
| `twostroke/assemble.py` | Ghép PNG + WAV thành MP4 bằng Blender (không cần ffmpeg) |
| `twostroke/render_mac.sh`, `HUONG_DAN.txt` | Chạy cả quy trình trên MacBook |
| `twostroke/build_cloud.sh` | Chạy cả quy trình trên Linux chỉ có CPU (bpy + ffmpeg), ~3 giờ với 4 nhân |

Kịch bản: 0–3 s hook (cận cảnh bugi → tia lửa → quả cầu lửa slow-motion → lùi ra toàn cảnh),
3–5 s quay nhanh, 5–15 s quay chậm một vòng trọn (quét, nạp, nén, đánh lửa, xả), 15–19 s tăng tốc, ống xả nóng đỏ,
19–20 s quay về bugi để lặp vòng liền mạch.
