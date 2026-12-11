# Video 2D: Động cơ 2 kỳ (9:16)

File video: `out/dong-co-2-ky_9x16.mp4`: 1080×1920, 30 fps, khoảng 55 giây, H.264 + AAC, âm lượng chuẩn −14 LUFS.

## Kịch bản

| Thời gian | Nội dung |
|---|---|
| 0–3 s | **HOOK**: "KHÔNG XU-PÁP · KHÔNG TRỤC CAM → NỔ MỖI VÒNG QUAY!", có tiếng nổ và tiếng rồ ga |
| 3–6 s | Tiêu đề: Động cơ 2 kỳ hoạt động thế nào? |
| 6–10 s | Cấu tạo: bugi, xi-lanh, pít-tông, thanh truyền, trục khuỷu, các-te |
| 10–15 s | 3 cửa (xả, quét, nạp) được pít-tông tự đóng/mở |
| 15–25 s | Kỳ 1, pít-tông đi xuống: đánh lửa, cháy nổ sinh công, mở cửa xả, quét khí |
| 25–35 s | Kỳ 2, pít-tông đi lên: nén hòa khí, các-te hút hòa khí mới, bugi đánh lửa |
| 35–41 s | Tóm lại: 2 kỳ = 1 vòng quay = 1 lần nổ (so với 4 kỳ) |
| 41–50 s | Ưu và nhược điểm |
| 50–55 s | Ứng dụng và lời kêu gọi lưu lại, chia sẻ |

## Dựng lại

```bash
./build.sh
```

- `src/anim.js`: toàn bộ hoạt hình (canvas 2D), gồm hình học động cơ, dòng khí, chữ và cảnh.
- `src/render.cjs`: render từng khung bằng Chromium (Playwright), mã hoá bằng ffmpeg.
- `src/audio.py`: tự tổng hợp nhạc nền, tiếng máy và hiệu ứng, khớp với `timeline.json`.
- `src/mux.py`: ghép hình với tiếng và chuẩn hoá âm lượng.
- Xem thử một khung: mở `src/index.html#t=17.8` trong trình duyệt.
